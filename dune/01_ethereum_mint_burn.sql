-- =============================================================================
-- 01 · Daily stablecoin mints, burns and net issuance on Ethereum
-- -----------------------------------------------------------------------------
-- Question : How much USDT, USDC and DAI is being created (minted) or destroyed
--            (burned) each day? Net issuance is the cleanest signal of new dollar
--            liquidity entering or leaving crypto.
-- Engine   : DuneSQL (Trino). Free tables only.
-- Output   : day, token, minted, burned, net_issued   (one row per day per token)
-- Tableau  : data/dune/01_ethereum_mint_burn.csv
--
-- How mints and burns show up on-chain:
--   * USDC and DAI follow the ERC-20 convention: a mint is a Transfer FROM the zero
--     address, a burn is a Transfer TO the zero address.
--   * USDT does not. Tether's 2017 contract emits separate Issue and Redeem events,
--     so it needs Dune's decoded event tables instead of the transfers table.
-- =============================================================================

WITH params AS (
    SELECT DATE '2024-01-01' AS start_date            -- change to widen the window
),

-- The three contracts, written as addresses (not symbols) so look-alike tokens
-- with the same symbol can't sneak in.
tokens (token, contract_address) AS (
    VALUES
        ('USDC', 0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48),
        ('DAI',  0x6b175474e89094c44da98b954eedeac495271d0f)
),

-- USDC and DAI: mints and burns from the curated transfers table.
erc20_mint_burn AS (
    SELECT
        t.block_date                                                    AS day,
        k.token,
        SUM(CASE WHEN t."from" = 0x0000000000000000000000000000000000000000
                 THEN t.amount ELSE 0 END)                              AS minted,
        SUM(CASE WHEN t."to"   = 0x0000000000000000000000000000000000000000
                 THEN t.amount ELSE 0 END)                              AS burned
    FROM tokens_evm.transfers t                  -- older queries call this tokens.transfers
    JOIN tokens k ON t.contract_address = k.contract_address
    CROSS JOIN params p
    WHERE t.blockchain  = 'ethereum'
      AND t.block_month >= date_trunc('month', p.start_date)   -- partition filter: scans far less data
      AND t.block_date  >= p.start_date
      AND (t."from" = 0x0000000000000000000000000000000000000000
           OR t."to" = 0x0000000000000000000000000000000000000000)
    GROUP BY 1, 2
),

-- USDT: Issue and Redeem events from the decoded Tether contract.
-- The raw amount has 6 decimals, so divide by 1e6.
-- If Dune renames these tables, search "TetherToken" in the data explorer.
usdt_issue AS (
    SELECT CAST(date_trunc('day', evt_block_time) AS DATE) AS day,
           SUM(CAST(amount AS DOUBLE) / 1e6)              AS minted
    FROM tether_ethereum.TetherToken_evt_Issue, params p
    WHERE evt_block_time >= p.start_date
    GROUP BY 1
),
usdt_redeem AS (
    SELECT CAST(date_trunc('day', evt_block_time) AS DATE) AS day,
           SUM(CAST(amount AS DOUBLE) / 1e6)              AS burned
    FROM tether_ethereum.TetherToken_evt_Redeem, params p
    WHERE evt_block_time >= p.start_date
    GROUP BY 1
),
usdt_mint_burn AS (
    SELECT COALESCE(i.day, r.day)       AS day,
           'USDT'                       AS token,
           COALESCE(i.minted, 0)        AS minted,
           COALESCE(r.burned, 0)        AS burned
    FROM usdt_issue i
    FULL OUTER JOIN usdt_redeem r ON i.day = r.day   -- keep days with only mints or only burns
),

combined AS (
    SELECT * FROM erc20_mint_burn
    UNION ALL
    SELECT * FROM usdt_mint_burn
)

SELECT
    day,
    token,
    minted,
    burned,
    minted - burned                                                     AS net_issued,
    -- running total inside the window: "how much new supply since start_date"
    SUM(minted - burned) OVER (PARTITION BY token ORDER BY day
                               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cumulative_net_issued
FROM combined
ORDER BY day, token;
