-- =============================================================================
-- 05 · DEX liquidity: how much decentralised-exchange volume runs through stablecoins?
-- -----------------------------------------------------------------------------
-- Question : Stablecoins are the base currency of DeFi. What share of DEX trading
--            volume has a stablecoin on at least one side, and on which chains?
-- Engine   : DuneSQL (Trino). dex.trades is Dune's curated table of every swap on
--            the major DEXs (Uniswap, Curve, Aerodrome, PancakeSwap and so on).
-- Output   : week, blockchain, total_volume_usd, stable_volume_usd,
--            stable_to_stable_volume_usd, stable_share
-- Tableau  : data/dune/05_dex_stablecoin_share.csv
-- =============================================================================

WITH params AS (
    SELECT CURRENT_DATE - INTERVAL '365' DAY AS start_date
),

stables (symbol) AS (
    VALUES ('USDT'), ('USDC'), ('DAI'), ('USDS'), ('USDe'), ('PYUSD'), ('FDUSD'),
           ('USDC.e'), ('USDbC'), ('FRAX'), ('GHO'), ('crvUSD'), ('TUSD')
),

trades AS (
    SELECT
        CAST(date_trunc('week', d.block_time) AS DATE)                    AS week,
        d.blockchain,
        d.amount_usd,
        d.token_bought_symbol IN (SELECT symbol FROM stables)             AS bought_stable,
        d.token_sold_symbol   IN (SELECT symbol FROM stables)             AS sold_stable
    FROM dex.trades d
    CROSS JOIN params p
    WHERE d.block_month >= date_trunc('month', p.start_date)
      AND d.block_time  >= p.start_date
      AND d.blockchain IN ('ethereum', 'arbitrum', 'base', 'optimism',
                           'polygon', 'bnb', 'avalanche_c')
      AND d.amount_usd > 0
      AND d.amount_usd < 100000000   -- drop the rare mis-priced trade that would swamp a week
)

SELECT
    week,
    blockchain,
    SUM(amount_usd)                                                       AS total_volume_usd,
    SUM(CASE WHEN bought_stable OR sold_stable THEN amount_usd ELSE 0 END) AS stable_volume_usd,
    SUM(CASE WHEN bought_stable AND sold_stable THEN amount_usd ELSE 0 END) AS stable_to_stable_volume_usd,
    SUM(CASE WHEN bought_stable OR sold_stable THEN amount_usd ELSE 0 END)
        / SUM(amount_usd)                                                 AS stable_share
FROM trades
GROUP BY 1, 2
ORDER BY 1, 2;
