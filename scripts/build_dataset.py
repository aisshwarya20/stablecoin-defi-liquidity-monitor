"""
Step 2: clean the raw files into three tidy tables for Tableau.

Reads data/raw/coinmetrics/*.csv and writes data/tableau/:

  token_supply_daily.csv   one row per day per stablecoin
                           (supply, net change, price, peg deviation, exchange volume)
  supply_by_chain_daily.csv one row per day per stablecoin per chain, USDT and USDC only
                           (supply, net change, active addresses, transfers)
  events.csv               a few dated market events for chart annotations

"Long" (tidy) format is used on purpose: Tableau filters, colours and
pivots far more easily on a `token` or `chain` column than on one column
per coin.
"""
import pathlib

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "coinmetrics"
OUT = ROOT / "data" / "tableau"

# Last day that every per-chain file has. The aggregate files run one day longer;
# cutting everything to the same day keeps totals and chains consistent.
END = "2026-05-23"


def read(name):
    df = pd.read_csv(RAW / f"{name}.csv", parse_dates=["time"])
    return df[df["time"] <= END].rename(columns={"time": "date"})


# ---------------------------------------------------------------- token table
# Supply source per coin:
#   SplyCur       = units in circulation counted on-chain by Coin Metrics
#   CapMrktEstUSD = Coin Metrics' estimated market cap; used for the newer coins whose
#                   free files have no all-chain supply. At a ~$1 price, cap ~= supply.
TOKENS = {
    #  token  : (aggregate file, supply column, file with price, issuer model)
    "USDT":  ("usdt",  "SplyCur",       "usdt",      "Fiat-backed"),
    "USDC":  ("usdc",  "SplyCur",       "usdc",      "Fiat-backed"),
    "DAI":   ("dai",   "SplyCur",       "dai",       "Crypto-backed"),
    "BUSD":  ("busd",  "SplyCur",       "busd",      "Fiat-backed"),
    "TUSD":  ("tusd",  "SplyCur",       "tusd",      "Fiat-backed"),
    "USDe":  ("usde",  "CapMrktEstUSD", "usde_eth",  "Synthetic (hedged)"),
    "PYUSD": ("pyusd", "CapMrktEstUSD", "pyusd_eth", "Fiat-backed"),
    "FDUSD": ("fdusd", "CapMrktEstUSD", "fdusd_eth", "Fiat-backed"),
}

rows = []
for token, (agg, supply_col, price_file, model) in TOKENS.items():
    a = read(agg)
    p = read(price_file)[["date", "PriceUSD"]]
    df = a[["date", supply_col] + (["volume_reported_spot_usd_1d"]
                                   if "volume_reported_spot_usd_1d" in a else [])]
    df = df.merge(p, on="date", how="left")
    df = df.rename(columns={supply_col: "supply_usd",
                            "PriceUSD": "price_usd",
                            "volume_reported_spot_usd_1d": "cex_spot_volume_usd"})
    df = df[df["supply_usd"].fillna(0) > 0].copy()   # drop days before launch
    df["token"] = token
    df["issuer_model"] = model
    df["supply_method"] = ("On-chain supply" if supply_col == "SplyCur"
                           else "Market cap estimate")
    df = df.sort_values("date")
    df["net_change_usd"] = df["supply_usd"].diff()          # mints minus burns, per day
    df["peg_deviation_bps"] = (df["price_usd"] - 1) * 10_000  # basis points off $1
    rows.append(df)

tokens = pd.concat(rows, ignore_index=True)
tokens = tokens[["date", "token", "issuer_model", "supply_method", "supply_usd",
                 "net_change_usd", "price_usd", "peg_deviation_bps", "cex_spot_volume_usd"]]

# ---------------------------------------------------------------- chain table
CHAINS = {
    "USDT": {"Ethereum": "usdt_eth", "Tron": "usdt_trx",
             "Avalanche": "usdt_avaxc", "Omni": "usdt_omni"},
    "USDC": {"Ethereum": "usdc_eth", "Tron": "usdc_trx", "Avalanche": "usdc_avaxc"},
}
crow = []
for token, chains in CHAINS.items():
    total = read(token.lower())[["date", "SplyCur"]].rename(columns={"SplyCur": "total"})
    per_chain = []
    for chain, f in chains.items():
        c = read(f)[["date", "SplyCur", "AdrActCnt", "TxTfrCnt"]]
        c = c.rename(columns={"SplyCur": "supply_usd", "AdrActCnt": "active_addresses",
                              "TxTfrCnt": "transfers"})
        c["chain"] = chain
        per_chain.append(c)
    pc = pd.concat(per_chain)
    # "Other chains" = total supply minus the chains the free data breaks out
    # (for USDC this is mostly Solana, Base, Arbitrum and so on).
    known = pc.groupby("date", as_index=False)["supply_usd"].sum()
    other = total.merge(known, on="date", how="inner")
    other["supply_usd"] = (other["total"] - other["supply_usd"]).clip(lower=0)
    other = other[["date", "supply_usd"]].assign(chain="Other chains",
                                                  active_addresses=pd.NA, transfers=pd.NA)
    t = pd.concat([pc, other], ignore_index=True)
    t["token"] = token
    # Ignore dust: a chain counts once it holds at least $1M of the coin. This drops
    # test mints at launch and rounding residue in "Other chains".
    t = t[t["supply_usd"].fillna(0) >= 1_000_000].sort_values(["chain", "date"])
    t["net_change_usd"] = t.groupby("chain")["supply_usd"].diff()
    crow.append(t)

chains = pd.concat(crow, ignore_index=True)
chains = chains[["date", "token", "chain", "supply_usd", "net_change_usd",
                 "active_addresses", "transfers"]]

# ---------------------------------------------------------------- events
events = pd.DataFrame([
    ("2022-05-09", "Terra's UST stablecoin loses its peg"),
    ("2023-02-13", "Paxos ordered to stop minting BUSD"),
    ("2023-03-10", "Silicon Valley Bank fails; USDC briefly depegs"),
    ("2025-07-18", "GENIUS Act on US stablecoins signed into law"),
], columns=["date", "event"])

OUT.mkdir(parents=True, exist_ok=True)
tokens.to_csv(OUT / "token_supply_daily.csv", index=False, date_format="%Y-%m-%d")
chains.to_csv(OUT / "supply_by_chain_daily.csv", index=False, date_format="%Y-%m-%d")
events.to_csv(OUT / "events.csv", index=False)
print(f"token_supply_daily.csv    {len(tokens):6} rows, {tokens['token'].nunique()} tokens")
print(f"supply_by_chain_daily.csv {len(chains):6} rows, "
      f"{chains.groupby('token')['chain'].nunique().to_dict()}")
print(f"events.csv                {len(events):6} rows")
print(f"date range {tokens['date'].min().date()} to {tokens['date'].max().date()}")
