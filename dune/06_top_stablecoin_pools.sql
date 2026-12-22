-- =============================================================================
-- 06 · Where the stablecoin liquidity sits: top DEX venues by stablecoin volume
-- -----------------------------------------------------------------------------
-- Question : Which DEX, chain and trading pair carry the most stablecoin volume
--            over the last 30 days, and how concentrated is it?
-- Engine   : DuneSQL (Trino). Free tables only.
-- Output   : rank, blockchain, project, version, token_pair, volume_usd, trades,
--            share_of_stable_volume, cumulative_share   (top 25 rows)
-- Tableau  : data/dune/06_top_stablecoin_pools.csv
-- =============================================================================

WITH stables (symbol) AS (
    VALUES ('USDT'), ('USDC'), ('DAI'), ('USDS'), ('USDe'), ('PYUSD'), ('FDUSD'),
           ('USDC.e'), ('USDbC'), ('FRAX'), ('GHO'), ('crvUSD'), ('TUSD')
),

venue AS (
    SELECT
        d.blockchain,
        d.project,
        d.version,
        d.token_pair,
        SUM(d.amount_usd)           AS volume_usd,
        COUNT(*)                    AS trades
    FROM dex.trades d
    WHERE d.block_month >= date_trunc('month', CURRENT_DATE - INTERVAL '30' DAY)
      AND d.block_time  >= CURRENT_DATE - INTERVAL '30' DAY
      AND (d.token_bought_symbol IN (SELECT symbol FROM stables)
           OR d.token_sold_symbol IN (SELECT symbol FROM stables))
      AND d.amount_usd > 0
      AND d.amount_usd < 100000000
    GROUP BY 1, 2, 3, 4
),

ranked AS (
    SELECT
        *,
        volume_usd / SUM(volume_usd) OVER ()                                  AS share_of_stable_volume,
        ROW_NUMBER() OVER (ORDER BY volume_usd DESC)                           AS rnk
    FROM venue
)

SELECT
    rnk                                                                       AS rank,
    blockchain,
    project,
    version,
    token_pair,
    volume_usd,
    trades,
    share_of_stable_volume,
    -- running share: "the top N venues carry X% of all stablecoin DEX volume"
    SUM(share_of_stable_volume) OVER (ORDER BY rnk)                           AS cumulative_share
FROM ranked
WHERE rnk <= 25
ORDER BY rnk;
