-- =============================================================================
-- 04 · Stablecoin flows into and out of centralised exchanges
-- -----------------------------------------------------------------------------
-- Question : Are stablecoins moving onto exchanges (cash ready to buy crypto) or
--            leaving them (into wallets and DeFi)? Analysts call net exchange
--            inflows of stablecoins "dry powder".
-- Engine   : DuneSQL (Trino). cex.flows is Dune's curated table of deposits to
--            and withdrawals from labelled exchange wallets.
-- Output   : week, cex_name, token, deposits_usd, withdrawals_usd, net_flow_usd
-- Tableau  : data/dune/04_cex_stablecoin_flows.csv
-- Caveat   : only exchange wallets Dune has labelled are counted, so treat totals
--            as a lower bound and focus on direction and change over time.
-- =============================================================================

WITH params AS (
    SELECT CURRENT_DATE - INTERVAL '365' DAY AS start_date
),

weekly AS (
    SELECT
        CAST(date_trunc('week', f.block_time) AS DATE)                         AS week,
        f.cex_name,
        f.token_symbol                                                         AS token,
        SUM(CASE WHEN f.flow_type = 'deposit'    THEN f.amount_usd ELSE 0 END) AS deposits_usd,
        SUM(CASE WHEN f.flow_type = 'withdrawal' THEN f.amount_usd ELSE 0 END) AS withdrawals_usd
    FROM cex.flows f
    CROSS JOIN params p
    WHERE f.block_month >= date_trunc('month', p.start_date)
      AND f.block_time  >= p.start_date
      AND f.token_symbol IN ('USDT', 'USDC', 'DAI', 'FDUSD', 'PYUSD', 'USDe')
      AND f.amount_usd IS NOT NULL
      -- Check the distinct flow_type values once with:
      -- SELECT DISTINCT flow_type FROM cex.flows WHERE block_month = DATE '2026-11-01'
    GROUP BY 1, 2, 3
)

SELECT
    week,
    cex_name,
    token,
    deposits_usd,
    withdrawals_usd,
    deposits_usd - withdrawals_usd                          AS net_flow_usd,
    -- rank exchanges by absolute net flow each week, for a "top movers" view
    RANK() OVER (PARTITION BY week ORDER BY ABS(deposits_usd - withdrawals_usd) DESC) AS weekly_rank
FROM weekly
ORDER BY week, weekly_rank;
