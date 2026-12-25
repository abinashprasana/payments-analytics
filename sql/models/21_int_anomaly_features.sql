-- Each payment beside its merchant's own history. The history holds only what
-- was known when the payment was made: earlier settlements that had already
-- arrived, in the same currency. A plain "previous rows" window would use
-- settlements still in the future, and would average amounts across currencies.
CREATE OR REPLACE VIEW int_anomaly_features AS
WITH deltas AS (
    SELECT
        r.*,
        CASE
            WHEN r.settlement_currency = r.transaction_currency
                THEN r.recorded_gross_minor_units - r.gross_minor_units
            ELSE NULL
        END AS amount_delta_minor_units,
        CAST(EXTRACT(dow FROM r.transaction_date) AS INTEGER) AS transaction_dow
    FROM int_settlement_reconciliation AS r
), events AS (
    SELECT
        merchant_id,
        transaction_currency,
        actual_settlement_date AS event_at,
        0 AS is_payment,
        CAST(NULL AS BIGINT) AS payment_id,
        days_overdue,
        amount_delta_minor_units
    FROM deltas
    WHERE settlement_id IS NOT NULL
    UNION ALL
    SELECT
        merchant_id,
        transaction_currency,
        transaction_date,
        1,
        payment_id,
        NULL,
        NULL
    FROM deltas
), history AS (
    SELECT
        payment_id,
        is_payment,
        CAST(AVG(days_overdue) OVER known AS DECIMAL(12, 6))
            AS merchant_rolling_avg_delay_days,
        CAST(AVG(amount_delta_minor_units) OVER known AS DECIMAL(18, 6))
            AS merchant_rolling_avg_amount_delta
    FROM events
    WINDOW known AS (
        PARTITION BY merchant_id, transaction_currency
        ORDER BY event_at, is_payment
        ROWS UNBOUNDED PRECEDING
    )
)
SELECT
    d.payment_id,
    d.transaction_id,
    d.merchant_id,
    d.merchant_name,
    d.merchant_category,
    d.transaction_date,
    d.transaction_currency,
    d.gross_minor_units,
    d.days_overdue AS settlement_delay_days,
    d.fee_delta_minor_units,
    d.amount_delta_minor_units,
    d.is_currency_mismatch,
    d.transaction_dow,
    h.merchant_rolling_avg_delay_days,
    h.merchant_rolling_avg_amount_delta,
    (d.days_overdue - h.merchant_rolling_avg_delay_days) AS delay_vs_merchant_avg,
    (d.amount_delta_minor_units - h.merchant_rolling_avg_amount_delta)
        AS amount_delta_vs_merchant_avg,
    d.primary_reason,
    d.is_match,
    d.analysis_as_of_date
FROM deltas AS d
INNER JOIN history AS h
    ON h.payment_id = d.payment_id AND h.is_payment = 1;
