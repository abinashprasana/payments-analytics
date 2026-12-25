-- A p-chart read against each currency's own recent history. The centre line is
-- the pooled exception rate of up to 120 earlier closes and the spread is
-- binomial, so a small close gets a wider limit than a large one. The window is
-- long because a short one absorbs a multi-week incident into its own baseline
-- and stops seeing it. The first 28 closes only build the baseline.
CREATE OR REPLACE VIEW mart_quality_screens AS
WITH daily AS (
    SELECT
        close_date,
        currency,
        eligible_count,
        exception_count,
        CAST(exception_count AS DECIMAL(12, 6)) / NULLIF(eligible_count, 0)
            AS exception_rate
    FROM mart_daily_close
), rolling AS (
    SELECT
        daily.*,
        CAST(
            CAST(SUM(exception_count) OVER baseline AS DECIMAL(18, 6))
            / NULLIF(SUM(eligible_count) OVER baseline, 0)
            AS DECIMAL(12, 6)
        ) AS rolling_mean_exception_rate,
        COUNT(*) OVER baseline AS baseline_days
    FROM daily
    WINDOW baseline AS (
        PARTITION BY currency
        ORDER BY close_date
        ROWS BETWEEN 120 PRECEDING AND 1 PRECEDING
    )
), spread AS (
    SELECT
        rolling.*,
        CAST(
            SQRT(
                rolling_mean_exception_rate * (1 - rolling_mean_exception_rate)
                / NULLIF(eligible_count, 0)
            )
            AS DECIMAL(12, 6)
        ) AS rolling_stddev_exception_rate
    FROM rolling
), limits AS (
    SELECT
        spread.*,
        CASE
            WHEN baseline_days < 28 THEN NULL
            ELSE rolling_mean_exception_rate + 3 * rolling_stddev_exception_rate
        END AS control_limit_upper
    FROM spread
)
SELECT
    close_date,
    currency,
    eligible_count,
    exception_count,
    exception_rate,
    baseline_days,
    rolling_mean_exception_rate,
    rolling_stddev_exception_rate,
    control_limit_upper,
    CASE
        WHEN control_limit_upper IS NULL OR rolling_stddev_exception_rate = 0
            THEN NULL
        ELSE CAST(
            (exception_rate - rolling_mean_exception_rate)
            / rolling_stddev_exception_rate
            AS DECIMAL(12, 6)
        )
    END AS z_score,
    (exception_rate > control_limit_upper) AS breached
FROM limits;
