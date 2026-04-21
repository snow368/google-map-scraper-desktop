import io
import os
import re
import zipfile
from typing import Callable, Dict, List

import pandas as pd
import requests

GAZ_URL = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/2025_Gaz_place_national.zip"


def normalize_name(name: str) -> str:
    return re.sub(r"\s+", " ", str(name)).strip()


def read_gazetteer_table(raw: str) -> pd.DataFrame:
    first_line = raw.splitlines()[0] if raw else ""
    sep = "|" if "|" in first_line else "\t"
    return pd.read_csv(io.StringIO(raw), sep=sep, dtype=str)


def generate_city_files(
    state: str,
    out_dir: str,
    exclude_cdp: bool = False,
    logger: Callable[[str], None] | None = None,
) -> Dict[str, str]:
    os.makedirs(out_dir, exist_ok=True)
    if logger:
        logger("Downloading Census gazetteer...")
    resp = requests.get(GAZ_URL, timeout=90)
    resp.raise_for_status()

    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        inner = zf.namelist()[0]
        with zf.open(inner) as f:
            raw = f.read().decode("utf-8", errors="replace")
            df = read_gazetteer_table(raw)

    if "USPS" not in df.columns or "NAME" not in df.columns:
        raise RuntimeError(f"Unexpected columns: {df.columns.tolist()}")

    df["USPS"] = df["USPS"].str.upper().str.strip()
    df["NAME"] = df["NAME"].apply(normalize_name)

    if exclude_cdp:
        df = df[~df["NAME"].str.contains(r"\bCDP\b", case=False, na=False)]

    target = state.upper().strip()
    states: List[str] = sorted(df["USPS"].dropna().unique()) if target == "ALL" else [target]
    generated: Dict[str, str] = {}
    for st in states:
        sdf = df[df["USPS"] == st].copy()
        if sdf.empty:
            if logger:
                logger(f"Skip {st}: no data")
            continue

        lines = sorted(set(f"{name}, {st}" for name in sdf["NAME"].dropna()))
        path = os.path.join(out_dir, f"{st.lower()}_cities.txt")
        with open(path, "w", encoding="utf-8") as fw:
            fw.write("\n".join(lines))
        generated[st] = path
        if logger:
            logger(f"{st}: {len(lines)} -> {path}")
    return generated

