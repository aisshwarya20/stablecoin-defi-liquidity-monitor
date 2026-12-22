"""
Optional step: download your saved Dune queries' results as CSV files.

You only need this to refresh the Dune part of the dashboard automatically.
Downloading each result from dune.com by hand gives the same files.

Setup (once):
  1. Save each query in dune/ on dune.com and paste its number into dune/query_ids.json.
  2. Create an API key on dune.com (Settings > API) and set it in your terminal ONLY:
         export DUNE_API_KEY=...        # never commit it or paste it anywhere else
Usage:
  python scripts/pull_dune.py             # fetch the latest saved result of each query
  python scripts/pull_dune.py --execute   # re-run each query first (uses Dune credits)

Files are written to data/dune/<query name>.csv, which the Tableau guide uses.
"""
import argparse
import json
import os
import pathlib
import sys
import time

import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
API = "https://api.dune.com/api/v1"
OUT = ROOT / "data" / "dune"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--execute", action="store_true", help="re-run queries before downloading")
    args = ap.parse_args()

    key = os.environ.get("DUNE_API_KEY")
    if not key:
        sys.exit("Set DUNE_API_KEY in your terminal first (see the top of this file).")
    headers = {"X-Dune-API-Key": key}
    ids = json.loads((ROOT / "dune" / "query_ids.json").read_text())
    OUT.mkdir(parents=True, exist_ok=True)

    for name, qid in ids.items():
        if name.startswith("_"):
            continue
        if not qid:
            print(f"skip {name}: no query id in dune/query_ids.json")
            continue
        if args.execute:
            r = requests.post(f"{API}/query/{qid}/execute", headers=headers, timeout=60)
            r.raise_for_status()
            exec_id = r.json()["execution_id"]
            while True:                                   # poll until the run finishes
                s = requests.get(f"{API}/execution/{exec_id}/status",
                                 headers=headers, timeout=60).json()
                state = s.get("state", "")
                if state == "QUERY_STATE_COMPLETED":
                    break
                if state in ("QUERY_STATE_FAILED", "QUERY_STATE_CANCELLED"):
                    sys.exit(f"{name}: run ended in {state}")
                time.sleep(5)
            url = f"{API}/execution/{exec_id}/results/csv"
        else:
            url = f"{API}/query/{qid}/results/csv"        # latest saved result
        r = requests.get(url, headers=headers, timeout=120)
        r.raise_for_status()
        (OUT / f"{name}.csv").write_text(r.text)
        print(f"saved data/dune/{name}.csv ({len(r.text.splitlines()) - 1} rows)")


if __name__ == "__main__":
    main()
