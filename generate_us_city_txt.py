import argparse
import io
import os
import re
import requests
import pandas as pd
import zipfile

GAZ_URL = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/2025_Gaz_place_national.zip"

def normalize_name(name: str) -> str:
    n = re.sub(r"\s+", " ", str(name)).strip()
    return n

def read_gazetteer_table(file_obj):
    raw = file_obj.read().decode("utf-8", errors="replace")
    first_line = raw.splitlines()[0] if raw else ""
    sep = "|" if "|" in first_line else "\t"
    return pd.read_csv(io.StringIO(raw), sep=sep, dtype=str)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", default="ALL", help="state code, e.g. WA or ALL")
    parser.add_argument("--out", default="./city_lists", help="output directory")
    parser.add_argument("--exclude_cdp", action="store_true", help="exclude CDP entries")
    args = parser.parse_args()

    os.makedirs(args.out, exist_ok=True)

    print("Downloading Census gazetteer...")
    r = requests.get(GAZ_URL, timeout=60)
    r.raise_for_status()

    with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
        inner = zf.namelist()[0]
        with zf.open(inner) as f:
            df = read_gazetteer_table(f)

    if "USPS" not in df.columns or "NAME" not in df.columns:
        raise RuntimeError(f"Unexpected columns: {df.columns.tolist()}")

    df["USPS"] = df["USPS"].str.upper().str.strip()
    df["NAME"] = df["NAME"].apply(normalize_name)

    if args.exclude_cdp:
        df = df[~df["NAME"].str.contains(r"\bCDP\b", case=False, na=False)]

    target = args.state.upper().strip()
    states = sorted(df["USPS"].dropna().unique()) if target == "ALL" else [target]

    for st in states:
        sdf = df[df["USPS"] == st].copy()
        if sdf.empty:
            print(f"Skip {st}: no data")
            continue

        lines = sorted(set(f"{n}, {st}" for n in sdf["NAME"].dropna()))
        out_path = os.path.join(args.out, f"{st.lower()}_cities.txt")
        with open(out_path, "w", encoding="utf-8") as fw:
            fw.write("\n".join(lines))
        print(f"{st}: {len(lines)} -> {out_path}")

if __name__ == "__main__":
    main()
