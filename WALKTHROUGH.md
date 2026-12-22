# Walkthrough: how this project was built, step by step

This file explains every step behind the project, in the order it was done, so you can rebuild it, change it, and explain any part of it in an interview.

---

## Step 1 · Start from the questions a research desk asks

The project is modelled on the weekly work of an on-chain research analyst at a crypto media or investment firm. The questions come first; every query, table and chart has to answer one of them:

1. Is new dollar liquidity coming into crypto, or leaving? (supply and net issuance)
2. Which chains hold stablecoins, and which chains actually use them? (supply against activity)
3. How safe is the peg, and what happens to supply when it breaks? (stress events)
4. How much DeFi trading runs through stablecoins, and where? (DEX liquidity)

Questions 1 to 3 can be answered from free daily data. Question 4, plus the finer detail behind question 1 (mints, burns, whales, exchange flows), needs transaction-level data, which is what Dune is for.

## Step 2 · Choose the data sources (and be honest about them)

Three options were weighed:

| Source | Strength | Problem |
|---|---|---|
| **Dune** (SQL on raw blockchain data) | Every transfer, mint and swap; the industry tool for on-chain SQL | Needs an account; running queries uses credits; results have to be exported |
| **DefiLlama** (free API) | Clean stablecoin supply by chain, DeFi TVL | Wasn't reachable from the machine this was built on |
| **Coin Metrics Community** (free daily CSVs on GitHub) | Real daily supply, price, transfers and active addresses per coin and per chain since 2014 | Fewer chains broken out; the free archive stops at May 23, 2026 |

The decision: **build the committed dataset from Coin Metrics, and write the Dune queries for what Coin Metrics can't show.** That way every number in the README is real and reproducible today, and the Dune part adds the transaction-level depth once it's run.

What's real and what isn't is stated at the top of the README. In an interview, being clear about where a number came from matters more than the number.

## Step 3 · Download and trim the raw files (`scripts/fetch_coinmetrics.py`)

Coin Metrics publishes one CSV per asset (`usdt.csv`, all chains) and per asset per chain (`usdt_trx.csv`, USDT on Tron). The script:

1. Downloads 18 of them: totals for eight coins, per-chain files for USDT (Ethereum, Tron, Avalanche, Omni) and USDC (Ethereum, Tron, Avalanche), and Ethereum price files for the three newer coins.
2. Keeps only the 7 columns needed: `SplyCur` (supply), `AdrActCnt` (active addresses), `TxTfrCnt` (transfers), `PriceUSD`, `CapMrktEstUSD` (estimated market cap), `volume_reported_spot_usd_1d` (exchange trading volume), and the date.
3. Keeps 2020 onward and writes the trimmed files to `data/raw/coinmetrics/` (2.3 MB, small enough to commit).

```bash
python scripts/fetch_coinmetrics.py                 # download from GitHub
python scripts/fetch_coinmetrics.py --source DIR    # or trim a local copy
```

Why trim and commit: anyone can rerun the analysis offline and get the same numbers, even if Coin Metrics changes its files later.

## Step 4 · Clean into tidy tables (`scripts/build_dataset.py`)

The raw files are "wide" (one file per coin). Tableau works best with "long" (tidy) tables: one row per thing per day, with a `token` or `chain` column to filter and colour by.

**Table 1, `token_supply_daily.csv`** (one row per coin per day):

* `supply_usd`: on-chain supply for USDT, USDC, DAI, BUSD and TUSD. For USDe, PYUSD and FDUSD the free aggregate files have no supply column, so the estimated market cap is used instead, and the `supply_method` column says which is which. At a $1 price the two are almost identical.
* `net_change_usd`: today's supply minus yesterday's. This is net issuance (mints minus burns), the key "is money coming in?" measure.
* `peg_deviation_bps`: `(price − 1) × 10,000`. Basis points (100 bps = 1 cent) make small moves readable: $0.9706 becomes −294 bps.
* Days before a coin launched (supply 0) are dropped.

**Table 2, `supply_by_chain_daily.csv`** (one row per coin per chain per day, USDT and USDC):

* The per-chain files give supply, active addresses and transfers on Ethereum, Tron, Avalanche and Omni.
* **"Other chains"** is calculated: the coin's all-chain total minus the chains broken out. For USDC that captures Solana, Base, Arbitrum and the rest. It has no activity data, so those columns are empty.
* Rows under $1M of supply are dropped. That removes test mints at launch (Avalanche USDT started with a $1 test) and rounding residue.

**Table 3, `events.csv`**: four dated events for chart annotations (UST collapse, BUSD halted, SVB failure, GENIUS Act).

**One cut-off date for everything:** the aggregate files run one day longer than the per-chain files, so everything stops at May 23, 2026. Mixing end dates would make totals and chains disagree on the last day.

```bash
python scripts/build_dataset.py
```

Output: 14,392 token rows and 18,258 chain rows.

## Step 5 · Check the data before analysing it

Three checks were run, and they're worth describing in an interview because they show judgement:

1. **Do the chains add up?** Per-chain supply should be less than or equal to the total. It is; the gap is "Other chains". For USDC on May 23, 2026: Ethereum $52.7B + Tron + Avalanche $0.5B, total $72.6B, so "Other chains" is $19.4B.
2. **Odd jumps.** USDC "Other chains" drops $3.3B in a single day on February 15, 2024, with no matching move elsewhere. Real redemptions don't look like that; a change in which chains Coin Metrics counts does. It stays in the data but is flagged in the README and on the dashboard.
3. **Spiky activity.** USDT transfer counts on Ethereum jump around a lot from late 2025 (the daily median in December 2025 was about 629K, the maximum 1.35M). So the Ethereum and Tron comparison uses 30-day averages, not single days.

BUSD's price after its wind-down comes from very thin trading (one day shows $2.68), so BUSD is left out of the peg analysis.

## Step 6 · The analysis (`scripts/analysis.py`)

Every number in the README is computed here and saved in `results/key_numbers.json`. `results/findings.md` is written from that file, so the words can't drift from the numbers.

```bash
python scripts/analysis.py
```

How each finding is computed:

1. **Growth:** pivot the token table to one column per coin, add across coins for total supply, compare May 23, 2026 with May 23, 2025. Result: $226.3B to $278.9B, +23.2%.
2. **The stall:** split the year at October 31, 2025. $51.6B was added before, $1.0B after. Then compare each coin over the second period: USDT +$7.2B, USDe −$5.1B, USDC −$1.0B. The total hid a rotation between coins.
3. **Ethereum vs Tron:** find every day where the lead between Ethereum and Tron USDT supply flipped (`diff > 0` compared with the day before). The last flip was August 27, 2025. Then compare 30-day average transfers and active addresses: Tron 3.6 times the transfers, 4.4 times the addresses. Supply tells you where money is parked; transfers tell you where it's used.
4. **USDC chain mix:** "Other chains" share of USDC supply at three dates plus its peak: 9.3% (May 2022), 21.7% (May 2024), peak 34.8% (October 12, 2025), 26.7% now. The honest reading is "spreading, but not in a straight line".
5. **SVB stress test:** lowest USDC daily close in March 2023 ($0.9706 on March 11), supply on March 9 against April 30 (−26.7%), the lowest point afterwards ($27.9B, February 22, 2024) and the first day supply was back above the pre-SVB level (January 21, 2025). The price recovered in two days; supply took almost two years.
6. **BUSD:** supply the day before the February 13, 2023 order against December 31, 2023: $16.1B to $1.0B.

It also writes `monthly_net_issuance.csv` (month-end supply minus the previous month-end, per coin), `usdt_chain_activity.csv` and `peg_last_12_months.csv`, which are useful extra sources in Tableau.

## Step 7 · Write the Dune queries (`dune/*.sql`)

Coin Metrics shows daily totals. Dune shows every transaction, which answers the "how" behind the totals. Six queries, all in DuneSQL (Trino) on free tables:

| Query | What it adds |
|---|---|
| 01 Mint and burn | Daily mints, burns and net issuance on Ethereum. Checks Coin Metrics' net change from a second source. |
| 02 Multichain activity | Transfers, volume, unique senders and median transfer size across seven EVM chains, which Coin Metrics doesn't break out (Arbitrum, Base and so on). |
| 03 Whale transfers | Share of USDT/USDC volume in $10M+ transfers each week. |
| 04 Exchange flows | Net stablecoin deposits to exchanges, the "dry powder" signal. |
| 05 DEX stablecoin share | Share of DEX volume with a stablecoin on one side, by chain. This is the DeFi liquidity question. |
| 06 Top venues | The 25 DEX pools carrying the most stablecoin volume, with cumulative share (how concentrated liquidity is). |

Design decisions to be able to explain:

* **Free tables only.** Dune's `stablecoins_*` tables are a paid dataset. Rebuilding the metrics from `tokens_evm.transfers` and `dex.trades` is more work but runs on a free account, and shows you understand how the curated tables are built.
* **USDT needs special handling.** Most tokens record a mint as a transfer from the zero address. Tether's 2017 contract doesn't; it emits separate `Issue` and `Redeem` events. Query 01 uses Dune's decoded Tether tables for USDT.
* **Partition filters.** Every query filters `block_month` as well as the date. Dune's tables are split by month, so this keeps queries fast and cheap.
* **Spam filtering.** Scammers deploy fake "USDT" tokens. Query 02 keeps only rows Dune priced close to $1 (fakes have no price); queries 01 and 03 use the real contract addresses.
* **Window functions:** running totals (01), share within a group with `SUM(SUM(x)) OVER (PARTITION BY ...)` (03, 06), ranking with `RANK()` and `ROW_NUMBER()` (04, 06).

**Status:** the queries were checked with a Trino SQL parser, which catches syntax errors but not wrong table or column names. They haven't been run on Dune yet. [dune/README.md](dune/README.md) has the steps to run them, fix anything Dune flags, and export the results.

## Step 8 · Preview charts (`scripts/preview_charts.py`)

Six static charts made with Matplotlib so the README shows the story before the Tableau workbook exists. Each one is stamped "Python preview, not the Tableau dashboard" so nobody mistakes it for the Tableau work.

Chart choices:

* **Stacked area** for total supply: shows the total and the split by coin at once. Only three colours (USDT, USDC, the other six) so it stays readable.
* **Bars** for monthly net issuance: a flow that can be negative, so bars from a zero line, blue for growth and orange for shrink.
* **Two lines** for Ethereum against Tron: the crossovers are the story.
* **Horizontal bars** for transfers: one number per chain, easy to compare.
* **100% stacked area** for USDC chain mix: the question is about share, not size.
* **Two panels with a shared date axis** for SVB: price and supply have different units, so they get separate charts instead of one chart with two y-axes (which makes it easy to suggest a relationship that the scales invented).

```bash
python scripts/preview_charts.py
```

## Step 9 · Plan the Tableau dashboard (`tableau/BUILD_GUIDE.md`)

The guide walks through connecting the three CSVs, about 20 calculated fields, 11 sheets (plus 5 for the Dune page), three dashboards, a phone layout and publishing to Tableau Public. A few points that matter:

* **Three separate data sources, not a join.** The tables have different grains; joining them would repeat rows and double-count supply.
* **Supply is a stock, net change is a flow.** Summing supply across days is the most common mistake with balance data. The guide uses DAY(date) so each point is one day, and explains why.
* **Level-of-detail expressions** (`{ FIXED : MAX([date]) }`) make the KPI tiles always show the latest day, whatever filters are applied.
* **Worst deviation, not average,** for the peg heatmap. An average over a month would hide a one-day depeg.
* **A "check your build" table** lists the numbers each tile and chart should show, so you can verify your workbook against the analysis.

Building and publishing the workbook happens in Tableau Public on your own computer.

## Step 10 · Check every number

Before finishing, every number in the README's findings table was compared with `results/key_numbers.json`. The two growth rates for USDT and USDC both come out at 23.8%; that looked like a copy error, so it was checked separately from the raw files (USDT 155.88B to 193.01B, USDC 58.63B to 72.57B). It's a coincidence, not a bug.

---

## How to talk about this project in an interview

A 30-second version:

> "I built a stablecoin liquidity monitor on real on-chain data for eight dollar stablecoins. The headline is that supply grew 23% in a year, but almost all of it came before November 2025. After that the total went flat while USDT kept growing and USDe shrank 70% from its peak, so a flat total was hiding a rotation. I also separated where stablecoins sit from where they're used: Ethereum holds more USDT than Tron, but Tron carries about three and a half times the transfers. And I looked at USDC around the SVB failure: the price recovered in two days but supply took almost two years. I wrote the transaction-level queries in Dune SQL and built the dashboard in Tableau."

Questions you should be ready for:

* *Why Coin Metrics and not only Dune?* Coin Metrics gives clean daily history going back years at no cost; Dune gives transaction detail. Each checks the other: query 01's net issuance should move with Coin Metrics' supply change.
* *How do you know a stablecoin mint from a normal transfer?* A transfer from the zero address, except USDT on Ethereum, which uses Issue and Redeem events.
* *Why is "Other chains" a residual?* The free data only breaks out some chains, so total minus known chains is the honest way to keep the total right. Its weakness is that coverage changes show up as fake jumps, like February 15, 2024.
* *Isn't more transfers on Tron just spam?* Possibly in part. That's why the comparison uses active addresses as well as transfers, and 30-day averages. The next step would be Dune query 02's median transfer size by chain.
* *What would you watch weekly?* Net issuance by coin, exchange net flows (query 04), and the stablecoin share of DEX volume (query 05).

## Ideas to extend it yourself

1. Run Dune query 01 and compare its USDC net issuance with Coin Metrics' daily change on Ethereum. Chart the gap.
2. Add euro stablecoins (`eurc.csv` in Coin Metrics) and compare growth with dollar coins.
3. Add a "days since last depeg" KPI tile per coin.
4. Use query 02 to add Base and Arbitrum to the chain comparison, which Coin Metrics' free files don't break out.
