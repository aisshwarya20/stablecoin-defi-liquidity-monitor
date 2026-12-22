"""
Step 1: get the raw data.

Downloads the daily Coin Metrics Community CSVs for the stablecoins used in
this project and keeps only the columns and dates the project needs.
Writes one small CSV per file to data/raw/coinmetrics/.

Source: https://github.com/coinmetrics/data (Coin Metrics Community data,
CC BY-NC 4.0). Each file holds one asset, or one asset on one chain
(for example usdt_trx = USDT on Tron).

Usage:
    python scripts/fetch_coinmetrics.py                 # download from GitHub
    python scripts/fetch_coinmetrics.py --source DIR    # trim from a local clone's csv/ folder
"""
import argparse
import io
import pathlib

import pandas as pd

RAW_URL = "https://raw.githubusercontent.com/coinmetrics/data/master/csv/{name}.csv"
OUT_DIR = pathlib.Path(__file__).resolve().parents[1] / "data" / "raw" / "coinmetrics"
START = "2020-01-01"

# file name -> why it is needed
FILES = {
    # aggregate files: total supply across every chain Coin Metrics tracks, plus price
    "usdt": "USDT total", "usdc": "USDC total", "dai": "DAI total",
    "busd": "BUSD total", "tusd": "TUSD total",
    "usde": "USDe market cap", "pyusd": "PYUSD market cap", "fdusd": "FDUSD market cap",
    # per-chain files: supply and activity on one chain
    "usdt_eth": "USDT on Ethereum", "usdt_trx": "USDT on Tron",
    "usdt_avaxc": "USDT on Avalanche", "usdt_omni": "USDT on Omni (Bitcoin layer)",
    "usdc_eth": "USDC on Ethereum", "usdc_trx": "USDC on Tron", "usdc_avaxc": "USDC on Avalanche",
    # Ethereum price files for the newer coins (their aggregate files carry no price)
    "usde_eth": "USDe price", "pyusd_eth": "PYUSD price", "fdusd_eth": "FDUSD price",
}

KEEP = ["time", "SplyCur", "AdrActCnt", "TxTfrCnt", "PriceUSD",
        "CapMrktEstUSD", "volume_reported_spot_usd_1d"]


def load(name, source):
    if source:
        return pd.read_csv(pathlib.Path(source) / f"{name}.csv", low_memory=False)
    import requests  # only needed when downloading
    r = requests.get(RAW_URL.format(name=name), timeout=60)
    r.raise_for_status()
    return pd.read_csv(io.StringIO(r.text), low_memory=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", help="local folder holding the Coin Metrics csv files")
    args = ap.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, label in FILES.items():
        df = load(name, args.source)
        cols = [c for c in KEEP if c in df.columns]
        df = df[cols]
        df = df[df["time"] >= START]
        df.to_csv(OUT_DIR / f"{name}.csv", index=False)
        print(f"{name:11} {label:30} {len(df):5} rows  {df['time'].min()} to {df['time'].max()}")


if __name__ == "__main__":
    main()
