# Running the Dune queries

Six queries in DuneSQL (Dune's SQL dialect, based on Trino). They use only Dune's free tables: `tokens_evm.transfers`, `dex.trades`, `cex.flows` and the decoded Tether contract. Dune's dedicated `stablecoins_*` tables would be easier, but they are a paid ("gated") dataset, so these queries rebuild the same metrics from the free tables.

> **Status:** the queries are written against Dune's published table schemas and pass a Trino SQL parser, but they have **not yet been run on Dune**. Run them, fix anything Dune flags, and then this note can go.

| File | Question | Main table |
|---|---|---|
| `01_ethereum_mint_burn.sql` | How much USDT, USDC and DAI is minted and burned each day? | `tokens_evm.transfers`, `tether_ethereum.TetherToken_evt_Issue` / `_evt_Redeem` |
| `02_multichain_transfer_activity.sql` | Where is stablecoin money moving (transfers, volume, senders by chain)? | `tokens_evm.transfers` |
| `03_whale_transfers.sql` | What share of USDT/USDC volume is in $10M+ transfers? | `tokens_evm.transfers` |
| `04_cex_stablecoin_flows.sql` | Are stablecoins flowing into or out of exchanges? | `cex.flows` |
| `05_dex_stablecoin_share.sql` | What share of DEX volume has a stablecoin on one side? | `dex.trades` |
| `06_top_stablecoin_pools.sql` | Which DEX venues carry the most stablecoin volume? | `dex.trades` |

## Step by step

1. **Make a Dune account.** Go to dune.com and sign up (the free plan is enough to start). This step is yours: it means agreeing to Dune's terms.
2. **Create a query.** Click **Create > New query**. Paste the contents of one `.sql` file into the editor.
3. **Start small.** Each query has a `start_date` at the top. For a first run, shorten it (for example `INTERVAL '30' DAY`) so it finishes quickly and uses fewer credits. Widen it once it works.
4. **Run it** (**Run** button, or Cmd+Enter on a Mac). If Dune shows an error:
   * *Table not found* (most likely in query 01): search the table name in the data explorer on the left (for example "TetherToken") and use the name it shows.
   * *Column not found*: open the table in the data explorer and check the column list; Dune occasionally renames columns.
   * *Timeout*: shorten the date window.
5. **Sanity-check the result.** For query 01, the cumulative USDT + USDC net issuance over the last year should roughly match the change in Ethereum supply in `data/tableau/supply_by_chain_daily.csv` (Coin Metrics). They won't match exactly (different counting rules), but they should point the same way and be the same order of magnitude. Write the comparison down: it makes a good interview story.
6. **Save the query** with a clear name, for example "Stablecoin monitor 05 · DEX stablecoin share". Copy the number from its address (`dune.com/queries/1234567`) into `dune/query_ids.json`.
7. **Export the results** to `data/dune/`, named after the query (for example `05_dex_stablecoin_share.csv`):
   * by hand, from the results panel's export or download option if your plan shows one, or
   * with `python scripts/pull_dune.py` after creating an API key on dune.com and setting it in your terminal as `DUNE_API_KEY`. Keep the key to yourself: never commit it or paste it into a chat.
8. **Optional: make the queries public** on Dune and add a visualization (for example a line chart of `stable_share` by blockchain). A public Dune dashboard is another link you can put on your CV.

## Techniques used (useful for interviews)

* **Partition pruning:** every query filters `block_month` as well as the date. Dune's big tables are partitioned by month, so this stops a query from scanning years of data it doesn't need.
* **Mint and burn detection:** transfers from or to the zero address, except USDT, whose old contract uses separate Issue and Redeem events.
* **Spam filtering:** fake tokens copy real symbols. Query 02 keeps only rows Dune priced close to $1; queries 01 and 03 use the real contract addresses.
* **Window functions:** running totals (`SUM() OVER (ORDER BY ...)`), share of a group (`SUM(SUM(x)) OVER (PARTITION BY ...)`), and ranking (`RANK()`, `ROW_NUMBER()`).
* **Outlier guard:** DEX queries drop single trades above $100M, which are almost always pricing errors.
