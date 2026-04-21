import asyncio
import csv
import os
import random
import re
import urllib.parse
from dataclasses import dataclass
from typing import Callable

import pandas as pd
from playwright.async_api import async_playwright, Page, BrowserContext


@dataclass
class ScraperConfig:
    keyword: str
    city_file: str
    output_dir: str
    maps_domain: str = "www.google.com"
    cdp_url: str = "http://127.0.0.1:9222"
    start_from_city: str | None = None
    step_pause: float = 2.0
    settle_time: float = 10.0
    min_success_ratio: float = 0.9
    city_max_retry: int = 2


def normalize_string(s) -> str:
    if not s or pd.isna(s):
        return ""
    return re.sub(r"[^a-zA-Z0-9]", "", str(s)).lower()


def clean_url(url: str | None) -> str:
    if not url:
        return "N/A"
    if "/url?q=" in url:
        try:
            return urllib.parse.unquote(url.split("url?q=")[1].split("&")[0]).split("?")[0].rstrip("/")
        except Exception:
            pass
    return url.split("?")[0].rstrip("/")


def extract_place_key(url: str | None) -> str:
    if not url:
        return "unknown"
    decoded = urllib.parse.unquote(url)
    ftid = re.search(r"!1s([^!]+)", decoded)
    if ftid:
        return ftid.group(1)
    q = urllib.parse.urlparse(decoded).query
    cid = urllib.parse.parse_qs(q).get("cid", [None])[0]
    if cid:
        return f"cid:{cid}"
    return clean_url(decoded).lower()


class ScraperRunner:
    def __init__(self, config: ScraperConfig, logger: Callable[[str], None], progress_cb: Callable[[str], None]) -> None:
        self.cfg = config
        self.log = logger
        self.progress_cb = progress_cb
        self.pause_event = asyncio.Event()
        self.pause_event.set()
        self.stop_requested = False

        os.makedirs(self.cfg.output_dir, exist_ok=True)
        self.master_csv = os.path.join(self.cfg.output_dir, "Raw_Leads.csv")
        self.view_csv = os.path.join(self.cfg.output_dir, "Live_Scrape_View.csv")
        self.progress_log = os.path.join(self.cfg.output_dir, "scanned_cities.log")

    def request_pause(self) -> None:
        self.pause_event.clear()
        self.log("Paused.")

    def request_resume(self) -> None:
        self.pause_event.set()
        self.log("Resumed.")

    def request_stop(self) -> None:
        self.stop_requested = True
        self.pause_event.set()
        self.log("Stop requested.")

    async def maybe_pause_or_stop(self) -> bool:
        while not self.pause_event.is_set():
            await asyncio.sleep(0.2)
        return not self.stop_requested

    def append_to_csv(self, data: dict) -> None:
        file_exists = os.path.isfile(self.master_csv)
        with open(self.master_csv, "a", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=data.keys())
            if not file_exists:
                writer.writeheader()
            writer.writerow(data)
        pd.DataFrame([data]).to_csv(self.view_csv, index=False, encoding="utf-8-sig")

    def mark_city_as_scanned(self, city_norm: str) -> None:
        with open(self.progress_log, "a", encoding="utf-8") as f:
            f.write(city_norm + "\n")

    def load_finished_progress(self) -> tuple[set[str], set[str]]:
        done_cities: set[str] = set()
        done_shops: set[str] = set()
        if os.path.exists(self.master_csv):
            try:
                df = pd.read_csv(self.master_csv, encoding="utf-8-sig", on_bad_lines="skip")
                if not df.empty:
                    city_col = next((c for c in df.columns if c.lower() == "city"), "City")
                    name_col = next((c for c in df.columns if c.lower() == "shop name"), "Shop Name")
                    key_col = next((c for c in df.columns if c.lower() == "placekey"), None)
                    done_cities.update(df[city_col].apply(normalize_string).unique())
                    for _, row in df.iterrows():
                        if key_col and key_col in row and pd.notna(row[key_col]):
                            key = f"{normalize_string(row[key_col])}_{normalize_string(row[city_col])}"
                        else:
                            key = f"{normalize_string(row[name_col])}_{normalize_string(row[city_col])}"
                        done_shops.add(key)
            except Exception as e:
                self.log(f"load csv progress failed: {e}")
        if os.path.exists(self.progress_log):
            try:
                with open(self.progress_log, "r", encoding="utf-8") as f:
                    for line in f:
                        if line.strip():
                            done_cities.add(line.strip())
            except Exception as e:
                self.log(f"load progress log failed: {e}")
        return done_cities, done_shops

    async def extract_socials(self, page: Page) -> dict:
        result = {"ig": "N/A", "fb": "N/A", "emails": set()}
        try:
            html = await page.content()
            ig_m = re.search(r"https?://(?:www\.)?instagram\.com/([a-zA-Z0-9._-]+)", html)
            if ig_m:
                url = ig_m.group(0).rstrip("/")
                if not any(x in url.lower() for x in ["/reels", "/p/", "/explore", "/accounts"]):
                    result["ig"] = url
            fb_m = re.search(r"https?://(?:www\.)?(?:facebook\.com|fb\.com)/([a-zA-Z0-9._-]+)", html)
            if fb_m:
                url = fb_m.group(0).rstrip("/")
                if not any(x in url.lower() for x in ["/tr", "/sharer", "/plugins"]):
                    result["fb"] = url
            emails = re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", html)
            for e in emails:
                if not any(x in e.lower() for x in [".png", ".jpg", ".jpeg", ".gif", "sentry.io", "wixpress"]):
                    result["emails"].add(e)
        except Exception:
            pass
        return result

    async def deep_website_probe(self, context: BrowserContext, url: str) -> tuple[str, str, str]:
        if not url or "N/A" in url or "google.com" in url:
            return "N/A", "N/A", "N/A"
        page = await context.new_page()
        data = {"emails": set(), "ig": "N/A", "fb": "N/A"}
        try:
            await page.goto(url, timeout=30000, wait_until="domcontentloaded")
            await asyncio.sleep(3)
            s1 = await self.extract_socials(page)
            data["emails"].update(s1["emails"])
            data["ig"], data["fb"] = s1["ig"], s1["fb"]
        except Exception:
            pass
        finally:
            await page.close()
        emails = "; ".join(list(data["emails"])) if data["emails"] else "N/A"
        return emails, data["ig"], data["fb"]

    async def ultra_slow_scroll(self, page: Page) -> None:
        try:
            title_loc = page.locator("h1.DUwDvf").first
            await title_loc.wait_for(state="visible", timeout=10000)
            box = await title_loc.bounding_box()
            if box:
                await page.mouse.click(box["x"] + 100, box["y"] + 10)
            for _ in range(25):
                if not await self.maybe_pause_or_stop():
                    return
                await page.mouse.wheel(0, 250)
                await asyncio.sleep(self.cfg.step_pause)
                html = await page.content()
                if "About this data" in html or "instagram.com" in html:
                    await asyncio.sleep(self.cfg.settle_time)
                    break
        except Exception:
            pass

    async def run_city_task(self, page: Page, context: BrowserContext, city: str, done_shops: set[str]) -> dict:
        stats = {"detected": 0, "success": 0, "failed": 0, "skipped": 0, "new_keys": 0}
        query = f"{self.cfg.keyword} in {city}"
        self.log(f"Search: {query}")
        url = f"https://{self.cfg.maps_domain.strip().replace('https://', '').replace('http://', '').strip('/')}/maps/search/{urllib.parse.quote(query)}?hl=en"
        await page.goto(url, wait_until="domcontentloaded")
        await asyncio.sleep(8)

        if "/maps/place/" in page.url:
            urls = [page.url]
        else:
            await page.mouse.move(200, 500)
            for _ in range(8):
                if not await self.maybe_pause_or_stop():
                    return stats
                await page.mouse.wheel(0, 3000)
                await asyncio.sleep(1.5)
            links = await page.locator('a[href*="/maps/place/"]').all()
            urls = list(dict.fromkeys([await l.get_attribute("href") for l in links if await l.get_attribute("href")]))

        if not urls:
            self.log("No search results in this city.")
            return stats
        stats["detected"] = len(urls)
        self.log(f"Detected {len(urls)} candidates")

        for u in urls:
            if not await self.maybe_pause_or_stop():
                return stats
            try:
                await page.goto(u, wait_until="commit", timeout=50000)
                await page.wait_for_selector("h1.DUwDvf", timeout=15000)
                name = (await page.locator("h1.DUwDvf").inner_text()).strip()
                place_key = extract_place_key(u)
                shop_key = f"{normalize_string(place_key)}_{normalize_string(city)}"
                if shop_key in done_shops:
                    stats["skipped"] += 1
                    continue

                row = {
                    "Shop Name": name,
                    "Reviews": "0",
                    "Address": "N/A",
                    "Phone": "N/A",
                    "Instagram": "N/A",
                    "Facebook": "N/A",
                    "Website": "N/A",
                    "City": city,
                    "Email": "N/A",
                    "PlaceKey": place_key,
                }
                try:
                    rev_el = page.locator('span[aria-label*="review"]').first
                    if await rev_el.count() > 0:
                        nums = re.findall(r"[\d,]+", await rev_el.get_attribute("aria-label") or "")
                        if nums:
                            row["Reviews"] = nums[0].replace(",", "")
                    addr_btn = page.locator('button[data-item-id="address"]').first
                    if await addr_btn.count() > 0:
                        row["Address"] = (await addr_btn.inner_text()).strip()
                    phone_btn = page.locator('button[data-item-id^="phone:tel:"]').first
                    if await phone_btn.count() > 0:
                        row["Phone"] = (await phone_btn.inner_text()).strip()
                    web_btn = page.locator('a[data-item-id="authority"]').first
                    if await web_btn.count() > 0:
                        row["Website"] = clean_url(await web_btn.get_attribute("href"))
                except Exception:
                    pass

                await self.ultra_slow_scroll(page)
                socials = await self.extract_socials(page)
                row["Instagram"], row["Facebook"] = socials["ig"], socials["fb"]

                if row["Website"] != "N/A":
                    em, ig, fb = await self.deep_website_probe(context, row["Website"])
                    row["Email"] = em
                    if row["Instagram"] == "N/A":
                        row["Instagram"] = ig
                    if row["Facebook"] == "N/A":
                        row["Facebook"] = fb

                self.append_to_csv(row)
                done_shops.add(shop_key)
                stats["success"] += 1
                stats["new_keys"] += 1
            except Exception as e:
                stats["failed"] += 1
                self.log(f"Single shop failed: {e}")
        return stats

    async def run(self) -> None:
        if not os.path.exists(self.cfg.city_file):
            raise FileNotFoundError(f"City file not found: {self.cfg.city_file}")

        with open(self.cfg.city_file, "r", encoding="utf-8") as f:
            all_cities = [x.strip() for x in f if x.strip()]
        done_cities, done_shops = self.load_finished_progress()
        self.log(f"Loaded progress: {len(done_cities)} cities, {len(done_shops)} shops")

        start_idx = 0
        if self.cfg.start_from_city:
            target_norm = normalize_string(self.cfg.start_from_city)
            for idx, c in enumerate(all_cities):
                if normalize_string(c) == target_norm:
                    start_idx = idx
                    break
        tasks = all_cities[start_idx:]
        self.progress_cb(f"Queue cities: {len(tasks)}")

        async with async_playwright() as p:
            browser = await p.chromium.connect_over_cdp(self.cfg.cdp_url)
            context = browser.contexts[0]
            page = context.pages[0] if context.pages else await context.new_page()
            await page.set_viewport_size({"width": 1920, "height": 1080})

            for idx, city in enumerate(tasks, start=1):
                if not await self.maybe_pause_or_stop():
                    break
                city_norm = normalize_string(city)
                if city_norm in done_cities:
                    self.log(f"Skip completed city: {city}")
                    continue

                self.progress_cb(f"[{idx}/{len(tasks)}] {city}")
                city_done = False
                for attempt in range(self.cfg.city_max_retry + 1):
                    if not await self.maybe_pause_or_stop():
                        break
                    stats = await self.run_city_task(page, context, city, done_shops)
                    detected = stats["detected"]
                    success = stats["success"]
                    ratio = (success / detected) if detected > 0 else 1.0
                    self.log(
                        f"{city}: detected={detected}, success={success}, failed={stats['failed']}, skipped={stats['skipped']}, ratio={ratio:.1%}"
                    )
                    if ratio >= self.cfg.min_success_ratio or stats["new_keys"] == 0:
                        city_done = True
                        break
                    self.log(f"Retry city {city} ({attempt + 1}/{self.cfg.city_max_retry})")
                    await asyncio.sleep(random.uniform(2, 4))

                if city_done:
                    self.mark_city_as_scanned(city_norm)
                    done_cities.add(city_norm)
                    self.log(f"City marked done: {city}")
                else:
                    self.log(f"City not completed yet: {city}")
                await asyncio.sleep(random.uniform(1, 2))

        self.progress_cb("Finished.")
        self.log("All done.")

