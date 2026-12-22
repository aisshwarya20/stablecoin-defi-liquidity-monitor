# Stablecoin and DeFi Liquidity Monitor

**How much dollar liquidity is on-chain, where does it live, where is it actually used, and how does it behave under stress?**

A monitoring project for stablecoins: on-chain SQL queries for Dune, a cleaned daily dataset of eight dollar stablecoins across chains, an analysis with six findings, and a build guide for a three-page Tableau Public dashboard.

> **About the data:** everything here is **real public on-chain data**, not simulated.
> * The committed dataset and every number in this README come from **Coin Metrics Community data** (daily, January 2020 to **May 23, 2026**, the latest day in their free archive when this was built), licensed CC BY-NC 4.0.
> * The **Dune queries** in `dune/` cover what the free Coin Metrics files don't: mints and burns, whale transfers, exchange flows and DEX liquidity. They have been written and syntax-checked but **not yet run on Dune**, so no Dune numbers are quoted here yet. See [dune/README.md](dune/README.md).
> * The charts below are **Python previews**. The Tableau Public dashboard is built from [tableau/BUILD_GUIDE.md](tableau/BUILD_GUIDE.md).

**Live dashboard:** _not published yet (add the Tableau Public link here)_

---

## The business problem

Stablecoins are the cash layer of crypto: they fund trading on exchanges, settle DeFi trades and move payments across borders. A research desk at a crypto media or investment firm gets asked the same questions every week:

1. Is new dollar liquidity coming into crypto, or leaving?
2. Which chains hold it, and which chains actually use it?
3. How safe is the peg, and what happens to supply when it breaks?
4. How much DeFi trading runs through stablecoins, and where?

## Key findings

| # | Finding | Evidence |
|---|---|---|
| 1 | **Supply grew 23.2% in a year**, from $226.3B to $278.9B (May 23, 2025 to May 23, 2026). USDT and USDC both grew 23.8% and hold 95.2% of the total. | `analysis.py` §1 |
| 2 | **Almost all of that growth came before November 2025.** $51.6B was added by October 31, 2025, then only $1.0B (0.3%) in the seven months after: USDT added $7.2B while USDe lost $5.1B and USDC $1.0B. USDe, the synthetic dollar, shrank 70% from its $14.8B peak (October 4, 2025) to $4.4B. | §1 |
| 3 | **Ethereum holds more USDT, but Tron does the payments.** Ethereum moved back ahead on August 27, 2025 and holds $97.1B against Tron's $89.4B. Yet Tron carried 3.6 times as many USDT transfers over the last 30 days (2.43M a day against 668K), from 4.4 times as many active addresses. | §2 |
| 4 | **USDC is spreading beyond Ethereum.** Chains outside Ethereum, Tron and Avalanche held 9.3% of USDC in May 2022, peaked at 34.8% in October 2025 and stood at 26.7% on May 23, 2026. | §3 |
| 5 | **A bank failure took over a quarter off USDC supply.** USDC closed at $0.9706 on March 11, 2023 after Silicon Valley Bank failed. Supply fell 26.7% by April 30, 2023, bottomed at $27.9B in February 2024 and didn't pass its pre-SVB $47.5B until January 21, 2025. | §4 |
| 6 | **Regulation can switch a stablecoin off.** BUSD went from $16.1B the day before Paxos was ordered to stop minting (February 13, 2023) to $1.0B by the end of 2023 (-93.7%). | §5 |

Every number is computed by `scripts/analysis.py` and saved in `results/key_numbers.json`; `results/findings.md` is generated from those numbers.

**What this means for a research desk**

* Track net issuance by coin, not only total supply. A flat total since November 2025 hid a rotation: USDT grew while USDe and USDC shrank.
* Report supply and usage separately for each chain. "Largest chain" by supply (Ethereum) and by payments (Tron) are different answers.
* Treat a depeg as a supply event, not only a price event. USDC's price recovered in two days; its supply took almost two years.

![Total supply](images/01_total_supply.png)

![Monthly net issuance](images/06_monthly_net_issuance.png)

![USDT on Ethereum vs Tron](images/02_usdt_eth_vs_tron.png)

![USDT transfers by chain](images/03_usdt_transfers.png)

![USDC chain mix](images/04_usdc_chain_mix.png)

![USDC around the SVB failure](images/05_usdc_svb.png)

---

## What's in the repository

```
dune/                     6 DuneSQL queries + how to run them
  01_ethereum_mint_burn.sql         daily mints, burns, net issuance (USDT, USDC, DAI)
  02_multichain_transfer_activity   transfers, volume and senders by chain
  03_whale_transfers.sql            volume share of $10M+ transfers
  04_cex_stablecoin_flows.sql       net flows into and out of exchanges
  05_dex_stablecoin_share.sql       share of DEX volume through stablecoins
  06_top_stablecoin_pools.sql       top DEX venues by stablecoin volume
scripts/
  fetch_coinmetrics.py    step 1: download and trim the raw Coin Metrics files
  build_dataset.py        step 2: clean them into tidy tables for Tableau
  analysis.py             step 3: compute every finding
  preview_charts.py       step 4: Python preview charts
  pull_dune.py            optional: download your Dune query results by API
data/
  raw/coinmetrics/        trimmed raw files (18 CSVs)
  tableau/                token_supply_daily.csv, supply_by_chain_daily.csv, events.csv
  dune/                   where Dune exports go
results/                  key_numbers.json, findings.md, summary CSVs
tableau/BUILD_GUIDE.md    step-by-step Tableau Public build
WALKTHROUGH.md            every step explained, plus an interview pitch
```

## The data

| Table | Grain | Columns |
|---|---|---|
| `token_supply_daily.csv` | one row per stablecoin per day (14,392 rows) | date, token, issuer_model, supply_method, supply_usd, net_change_usd, price_usd, peg_deviation_bps, cex_spot_volume_usd |
| `supply_by_chain_daily.csv` | one row per stablecoin per chain per day, USDT and USDC (18,258 rows) | date, token, chain, supply_usd, net_change_usd, active_addresses, transfers |
| `events.csv` | one row per market event (4 rows) | date, event |

Coins: USDT, USDC, DAI, BUSD, TUSD, USDe, PYUSD, FDUSD. Chains broken out: Ethereum, Tron, Avalanche and Omni (USDT); Ethereum, Tron and Avalanche (USDC). Everything else is in "Other chains".

**Limits to know about**

* **Data ends May 23, 2026.** Coin Metrics' free archive stopped updating then. Re-run `fetch_coinmetrics.py` to check for newer data, and use the Dune queries for anything recent.
* **"Other chains"** is the coin's total supply minus the chains broken out. It can't be split further with the free data; for USDC it includes Solana, Base and Arbitrum.
* **USDe, PYUSD and FDUSD** use Coin Metrics' estimated market cap as supply, since their free files have no all-chain supply. At a price near $1 the two are almost the same.
* **A one-day $3.3B drop** in USDC "Other chains" on February 15, 2024 looks like a change in data coverage, not real redemptions.
* **Ethereum transfer counts are spiky** in late 2025 and 2026, so the activity comparison uses 30-day averages.
* **BUSD's price** after its wind-down comes from very thin trading and is left out of peg analysis.

## How to reproduce

```bash
pip install -r requirements.txt
python scripts/fetch_coinmetrics.py   # optional: refresh the raw files (they are already committed)
python scripts/build_dataset.py
python scripts/analysis.py
python scripts/preview_charts.py
```

Then follow [dune/README.md](dune/README.md) for the Dune queries and [tableau/BUILD_GUIDE.md](tableau/BUILD_GUIDE.md) for the dashboard.

## Stack

DuneSQL (Trino) · Python (pandas, Matplotlib, requests) · Tableau Public

## Data credit

Coin Metrics Community data, © Coin Metrics, Inc., licensed under CC BY-NC 4.0 (creativecommons.org/licenses/by-nc/4.0). Used here for non-commercial portfolio work. On-chain query tables by Dune.
