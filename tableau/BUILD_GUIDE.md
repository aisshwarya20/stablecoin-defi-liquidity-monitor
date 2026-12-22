# Tableau Public build guide

This guide turns the CSV files in `data/tableau/` into a published, clickable Tableau Public dashboard. Building and publishing it happens on your own computer in Tableau Public, so the workbook itself is not in this repository yet. Plan on 2 to 3 hours the first time.

What you need:

* **Tableau Public** (the free desktop app for Mac or Windows) from public.tableau.com, and a free Tableau Public account to save to.
* This repository downloaded or cloned to your computer.

Everything you publish to Tableau Public is public. That is fine here, because every file is built from public on-chain data.

The finished workbook has three dashboards:

| Dashboard | Question it answers | Data |
|---|---|---|
| 1 · Supply monitor | How much dollar liquidity is on-chain, and is it growing? | `token_supply_daily.csv`, `events.csv` |
| 2 · Chains and activity | Where do stablecoins live, and where are they used? | `supply_by_chain_daily.csv` |
| 3 · DeFi liquidity (Dune) | How much DEX and exchange activity runs through stablecoins? | `data/dune/*.csv` from the Dune queries |

Build dashboards 1 and 2 first. Dashboard 3 needs the Dune exports described in `dune/README.md`.

---

## Step 1 · Connect the data

1. Open Tableau Public. Under **Connect > To a File**, choose **Text file** and pick `data/tableau/token_supply_daily.csv`.
2. On the Data Source page, check the column types (the small icon above each column):
   * `date`: **Date** (click the icon and change it if it shows as a string)
   * `supply_usd`, `net_change_usd`, `price_usd`, `peg_deviation_bps`, `cex_spot_volume_usd`: **Number (decimal)**
   * `token`, `issuer_model`, `supply_method`: **String**
3. Rename the data source (top left) to **Tokens**.
4. **Data > New Data Source**, and repeat for `supply_by_chain_daily.csv`. Name it **Chains**. Check `active_addresses` and `transfers` are numbers.
5. Repeat for `events.csv` and name it **Events**.

Why three separate data sources instead of joining them: the files have different grains (one row per token per day, one row per token per chain per day, one row per event). Joining them would repeat rows and double-count supply. Keeping them separate is the simplest way to stay correct.

## Step 2 · Calculated fields

Create each field with **Analysis > Create Calculated Field** while the named data source is selected. Paste the formula exactly.

### In Tokens

| Name | Formula | What it does |
|---|---|---|
| `Supply ($B)` | `SUM([supply_usd]) / 1e9` | Supply in billions, easier to read |
| `Latest Date` | `{ FIXED : MAX([date]) }` | The last day in the file (a level-of-detail expression, so it ignores filters on the view) |
| `Is Latest Day` | `[date] = [Latest Date]` | True only on the last day; used for KPI tiles |
| `Supply Latest ($B)` | `SUM(IF [Is Latest Day] THEN [supply_usd] END) / 1e9` | Supply on the last day only |
| `Supply Year Ago ($B)` | `SUM(IF [date] = DATEADD('year', -1, [Latest Date]) THEN [supply_usd] END) / 1e9` | Supply exactly one year before |
| `12-Month Growth %` | `([Supply Latest ($B)] - [Supply Year Ago ($B)]) / [Supply Year Ago ($B)]` | Format as percentage, 1 decimal |
| `Net Change ($B)` | `SUM([net_change_usd]) / 1e9` | Mints minus burns |
| `Growth or Shrink` | `IF SUM([net_change_usd]) >= 0 THEN "Growth" ELSE "Shrink" END` | Colours the issuance bars |
| `Token Group` | `IF [token] = "USDT" OR [token] = "USDC" THEN [token] ELSE "Other 6" END` | Keeps the stacked chart to three colours |
| `Peg Deviation (bps)` | `AVG([peg_deviation_bps])` | Distance from $1, in basis points (100 bps = 1 cent) |
| `Worst Peg Deviation (bps)` | `IF ABS(MIN([peg_deviation_bps])) > ABS(MAX([peg_deviation_bps])) THEN MIN([peg_deviation_bps]) ELSE MAX([peg_deviation_bps]) END` | The day furthest from $1 in whatever period the view shows (an average would hide a one-day depeg) |
| `Peg Status` | `IF ABS(AVG([peg_deviation_bps])) > 50 THEN "Off peg (>50 bps)" ELSE "On peg" END` | Flags days more than half a cent away from $1 |

### In Chains

| Name | Formula | What it does |
|---|---|---|
| `Supply ($B)` | `SUM([supply_usd]) / 1e9` | Same as above, for this source |
| `Transfers per $1B` | `SUM([transfers]) / (SUM([supply_usd]) / 1e9)` | How hard each dollar works on that chain (a velocity measure) |
| `Transfers 30-Day Avg` | `WINDOW_AVG(SUM([transfers]), -29, 0)` | Smooths spiky daily counts (a table calculation) |
| `Chain Group` | `IF [chain] = "Tron" OR [chain] = "Avalanche" OR [chain] = "Omni" THEN "Tron, Avalanche and Omni" ELSE [chain] END` | Groups the small chains |

## Step 3 · Build the sheets

Create one worksheet per item (right-click the sheet tab > **New Worksheet**, then double-click the tab to name it). "Columns" and "Rows" are the shelves at the top of the sheet.

### Sheet `KPI Total Supply` (Tokens)
1. Drag `Supply Latest ($B)` to **Text** on the Marks card.
2. Marks type: **Text**. Format the number as `$#,##0.0"B"`.
3. Edit the text (click **Text** on the Marks card): add a smaller line under it, "Total supply, 8 stablecoins".
4. Expected value: **$278.9B**.

Make three more tiles the same way:
* `KPI 12-Month Growth`: `12-Month Growth %`. Expected **23.2%**.
* `KPI USDT Share`: create `USDT Share` = `SUM(IF [Is Latest Day] AND [token] = "USDT" THEN [supply_usd] END) / SUM(IF [Is Latest Day] THEN [supply_usd] END)`. Expected **69.2%**.
* `KPI Net Change 30d`: create `Net Change Last 30 Days ($B)` = `SUM(IF [date] > DATEADD('day', -30, [Latest Date]) THEN [net_change_usd] END) / 1e9`.

### Sheet `Supply Over Time` (Tokens)
1. Columns: right-click-drag `date` and choose **DAY(date)** with the green (continuous) pill.
2. Rows: `Supply ($B)`.
3. Marks type: **Area**. Drag `Token Group` to **Color**. Use the order USDT, USDC, Other 6 (drag them in the colour legend).
4. Why daily and not weekly: each day has one row per token, so SUM adds the tokens together for that day, which is right. A WEEK(date) pill would also add the seven days of the week together, which is wrong (see the note below). The file is small (about 14,000 rows), so daily is fast enough.
5. Events: right-click the area at each event date > **Annotate > Point**, and type the event text from `events.csv` (UST collapse May 9, 2022; BUSD minting halted Feb 13, 2023; SVB fails Mar 10, 2023; GENIUS Act Jul 18, 2025).
6. Check: hover the last day; the three areas should add to about **$279B**.

> **Common mistake:** summing a balance over time. Supply is a *stock* (a level on a day), not a *flow*. Summing it across days gives a meaningless number. Whenever a view groups several days (weeks, months), show the day-level total first and then average it, or take the last day's value. Net change is a *flow*, so summing it over a month is right.

### Sheet `Monthly Net Issuance` (Tokens)
1. Columns: **MONTH(date)** as a discrete (blue) pill, or continuous month.
2. Rows: `Net Change ($B)`.
3. Marks type: **Bar**. `Growth or Shrink` on **Color** (blue for Growth, orange for Shrink).
4. Filter `date` to the last 24 months (**Relative dates > Last 24 months**, anchored to the latest date).
5. Check: January 2026 should be about **-$5.7B**, almost all from USDC.

### Sheet `Peg Heatmap` (Tokens)
1. Columns: **MONTH(date)** (continuous). Rows: `token`.
2. Marks type: **Square**. Drag `Worst Peg Deviation (bps)` to **Color**.
3. Colour: **Edit Colors > Orange-Blue Diverging**, tick **Use Full Color Range**, set **Center** to 0. Grey means on peg; colour means off.
4. Filter out BUSD (right-click BUSD > Exclude): it is almost fully wound down and its price on thin markets is meaningless.
5. Check: USDC in March 2023 should stand out at about -294 bps (the $0.9706 close on Mar 11).

### Sheet `USDT Ethereum vs Tron` (Chains)
1. Filter `token` = USDT, and `chain` = Ethereum and Tron.
2. Columns: **DAY(date)** continuous. Rows: `Supply ($B)` (one chain per day, so SUM is fine here).
3. Marks: **Line**, `chain` on **Color**. Turn on mark labels for the last value only (**Label > Marks to label: Line ends**, untick start).
4. Check: on May 23, 2026, Ethereum **$97.1B**, Tron **$89.4B**.

### Sheet `USDT Transfers by Chain` (Chains)
1. Filter `token` = USDT, `chain` = Ethereum and Tron, `date` = last 30 days.
2. Rows: `chain`. Columns: **AVG(transfers)**.
3. Marks: **Bar**, labels on.
4. Check: Ethereum about **668K**, Tron about **2,431K** a day.

### Sheet `USDC Chain Mix` (Chains)
1. Filter `token` = USDC.
2. Columns: **DAY(date)** continuous. Rows: `Supply ($B)`.
3. Marks: **Area**, `Chain Group` on **Color**. (DAY keeps one value per chain per day, so the grouped chains add up correctly.)
4. Right-click the Rows pill > **Quick Table Calculation > Percent of Total**, then **Compute Using > Chain Group**. Each week now adds to 100%.
5. Check: "Other chains" should be about **26.7%** in the last week and peak near **35%** in October 2025.

### Sheet `Transfers per $1B` (Chains)
1. Filter `chain` = Ethereum, Tron. Columns: **MONTH(date)**. Rows: `Transfers per $1B`. Colour by `chain`, split by `token` on Rows.
2. This is the "velocity" view: how many transfers each billion dollars of supply supports. Summing both transfers and supply over the same month and dividing them is fine here, because the month's day count cancels out: it equals average daily transfers divided by average daily supply.

## Step 4 · Assemble the dashboards

**Dashboard > New Dashboard** for each.

### Dashboard 1 · Supply monitor
* **Size:** Fixed, 1200 × 1400 (Tableau Public shows fixed sizes most reliably).
* **Top row:** a Text object with the title "Stablecoin Liquidity Monitor" and a one-line subtitle "Eight dollar stablecoins, daily, Jan 2020 to May 23, 2026. Data: Coin Metrics Community (CC BY-NC 4.0)."
* **Row 2:** a Horizontal container holding the four KPI sheets.
* **Row 3:** `Supply Over Time`, full width.
* **Row 4:** `Monthly Net Issuance` (left, 60%) and `Peg Heatmap` (right, 40%).
* **Filter:** add `token` to the Filters shelf of `Supply Over Time`, show it as a multi-select dropdown, and set **Apply to Worksheets > All Using This Data Source**. Leave the KPI tiles out of it if you want them to always show the full total.

### Dashboard 2 · Chains and activity
* Same size and title style.
* **Row 1:** `USDT Ethereum vs Tron` (left) and `USDT Transfers by Chain` (right).
* **Row 2:** `USDC Chain Mix`, full width.
* **Row 3:** `Transfers per $1B`.
* Add a small Text box under the USDC chart: "Other chains = every chain the free data doesn't break out. The step on Feb 15, 2024 is a change in data coverage, not real redemptions."

### Dashboard 3 · DeFi liquidity (Dune)
After you have exported the Dune results (see `dune/README.md`), connect each CSV in `data/dune/` as its own data source, then:
* `DEX Stablecoin Share` from `05_dex_stablecoin_share.csv`: Columns `week` (continuous), Rows `stable_share` (format %), Color `blockchain`, Marks Line.
* `DEX Volume` from the same file: Rows `stable_volume_usd`, Marks Area, Color `blockchain`.
* `Exchange Net Flows` from `04_cex_stablecoin_flows.csv`: Columns `week`, Rows `SUM(net_flow_usd)`, Marks Bar, colour by the sign (create `IF SUM([net_flow_usd]) >= 0 THEN "Into exchanges" ELSE "Out of exchanges" END`).
* `Top Venues` from `06_top_stablecoin_pools.csv`: Rows `project` and `token_pair`, Columns `volume_usd`, Marks Bar, sorted descending.
* `Whale Share` from `03_whale_transfers.csv`: Columns `week`, Rows `share_of_volume`, Color `size_band`, Marks Area.

### Phone layout
On each dashboard, **Device Preview > Phone > Add Phone Layout**. Stack the sheets vertically. Many recruiters open links on a phone.

### Navigation
Add a **Navigation** button object (Objects pane) on each dashboard that links to the other dashboards, so the workbook reads as one product.

## Step 5 · Check every number

Before publishing, compare the dashboard with `results/key_numbers.json`:

| Check | Expected |
|---|---|
| Total supply on May 23, 2026 | $278.9B |
| 12-month growth | 23.2% |
| USDT share | 69.2% |
| USDT on Ethereum / Tron | $97.1B / $89.4B |
| USDT transfers per day, last 30 days (Ethereum / Tron) | about 668K / 2,431K |
| USDC "Other chains" share, last day | 26.7% |
| USDC lowest daily price in March 2023 | $0.9706 on Mar 11 |
| Net change, January 2026 | about -$5.7B |

If a number is off, the usual cause is summing supply across days (see the note in Step 3).

## Step 6 · Publish to Tableau Public

1. **File > Save to Tableau Public As...** and sign in to your Tableau Public account.
2. Name it "Stablecoin Liquidity Monitor". Tableau extracts the data and uploads it, then opens the workbook in your browser.
3. On the workbook's page, open its settings (the gear or **Edit Details**): add a description, and point to this GitHub repository for the code.
4. Optional: turn on **Show Sheets as Tabs** so viewers can move between the three dashboards.
5. Copy the share link. Paste it into this repository's README (the "Live dashboard" line) and send it to me if you want the portfolio site page to link to it.
6. Take screenshots of each dashboard and save them as `images/tableau_dashboard_1.png`, `_2.png` and `_3.png`, so the README shows the real Tableau work instead of the Python previews.

## Step 7 · Refresh later

Tableau Public stores an extract, so the published dashboard doesn't refresh by itself. To update it:

```bash
python scripts/fetch_coinmetrics.py        # newest Coin Metrics data
python scripts/build_dataset.py            # rebuild data/tableau/
python scripts/analysis.py                 # recompute the findings
python scripts/pull_dune.py --execute      # optional: re-run your Dune queries
```

Then in Tableau Public: **Data > Refresh All Extracts**, and save to Tableau Public again under the same name.
