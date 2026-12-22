-- =============================================================================
-- 03 · Whale transfers: how much stablecoin volume moves in $10M+ transfers?
-- -----------------------------------------------------------------------------
-- Question : Is stablecoin volume driven by many small users or a few large
--            players (funds, market makers, exchanges)? A rising whale share often
--            comes before big exchange deposits or DeFi rotations.
-- Engine   : DuneSQL (Trino). Free tables only.
-- Output   : week, token, size_band, transfers, volume_usd, share_of_volume
-- Tableau  : data/dune/03_whale_transfers.csv
-- =============================================================================

WITH params AS (
    SELECT CURRENT_DATE - INTERVAL '365' DAY AS start_date
),

banded AS (
    SELECT
        CAST(date_trunc('week', t.block_time) AS DATE)      AS week,
        t.symbol                                            AS token,
        t.amount_usd,
        CASE                                                -- size buckets, in USD
            WHEN t.amount_usd >= 10000000 THEN '4. $10M+ (whale)'
            WHEN t.amount_usd >=  1000000 THEN '3. $1M-$10M'
            WHEN t.amount_usd >=    10000 THEN '2. $10K-$1M'
            ELSE                               '1. Under $10K'
        END                                                 AS size_band
    FROM tokens_evm.transfers t
    CROSS JOIN params p
    WHERE t.blockchain  = 'ethereum'
      AND t.block_month >= date_trunc('month', p.start_date)
      AND t.block_time  >= p.start_date
      AND t.contract_address IN (0xdac17f958d2ee523a2206206994597c13d831ec7,   -- USDT
                                 0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48)   -- USDC
      AND t."from" <> 0x0000000000000000000000000000000000000000
      AND t."to"   <> 0x0000000000000000000000000000000000000000
      AND t.amount_usd IS NOT NULL
)

SELECT
    week,
    token,
    size_band,
    COUNT(*)                                                AS transfers,
    SUM(amount_usd)                                         AS volume_usd,
    -- window function over the grouped rows: each band's share of that week's volume
    SUM(amount_usd) / SUM(SUM(amount_usd)) OVER (PARTITION BY week, token) AS share_of_volume
FROM banded
GROUP BY 1, 2, 3
ORDER BY 1, 2, 3;
