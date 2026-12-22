-- =============================================================================
-- 02 · Daily stablecoin transfer activity by chain
-- -----------------------------------------------------------------------------
-- Question : Where is stablecoin money actually moving? Supply shows where coins
--            sit; transfer count, volume and unique senders show where they are used.
-- Engine   : DuneSQL (Trino). Free tables only.
-- Output   : day, blockchain, token, transfers, volume_usd, unique_senders,
--            median_transfer_usd
-- Tableau  : data/dune/02_multichain_transfer_activity.csv
--
-- Spam protection: scammers deploy fake tokens called "USDT" or "USDC". Dune only
-- prices real, listed tokens, so keeping rows whose price is close to $1 removes
-- most fakes without hard-coding a contract address for every chain.
-- =============================================================================

WITH params AS (
    SELECT CURRENT_DATE - INTERVAL '180' DAY AS start_date
)

SELECT
    t.block_date                                            AS day,
    t.blockchain,
    t.symbol                                                AS token,
    COUNT(*)                                                AS transfers,
    SUM(t.amount_usd)                                       AS volume_usd,
    COUNT(DISTINCT t."from")                                AS unique_senders,
    approx_percentile(t.amount_usd, 0.5)                    AS median_transfer_usd
FROM tokens_evm.transfers t
CROSS JOIN params p
WHERE t.block_month >= date_trunc('month', p.start_date)    -- partition filter
  AND t.block_date  >= p.start_date
  AND t.blockchain IN ('ethereum', 'arbitrum', 'base', 'optimism',
                       'polygon', 'bnb', 'avalanche_c')
  AND t.symbol IN ('USDT', 'USDC', 'DAI', 'USDS', 'USDe', 'PYUSD', 'FDUSD')
  AND t.price_usd BETWEEN 0.95 AND 1.05                     -- drops unpriced look-alike tokens
  AND t."from" <> 0x0000000000000000000000000000000000000000  -- mints are not payments
  AND t."to"   <> 0x0000000000000000000000000000000000000000  -- nor are burns
GROUP BY 1, 2, 3
ORDER BY 1, 2, 3;
