"""Contract tests for the deterministic settlement reconciliation core."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import duckdb
import pandas as pd

import data.generate_data as generator
from scripts.analytics_engine import AnalyticsEngine, QUERY_REQUIRED
from scripts.build_snapshot import build as build_snapshot
from scripts.anomaly_scoring import EXPLAINED_PAYMENTS, FEATURE_COLUMNS
from scripts.generate_artifacts import build_payload, export_marts


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PRIMARY_REASONS = (
    "missing", "currency_mismatch", "amount_mismatch", "fee_mismatch", "late", "disputed",
)
COUNT_COLUMNS = tuple(f"{reason}_count" for reason in PRIMARY_REASONS)


class SettlementCoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.engine = AnalyticsEngine(build_sha="test")
        cls.manifest = json.loads(
            (PROJECT_ROOT / "data" / "scenarios.json").read_text(encoding="utf-8")
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls.engine.close()

    @classmethod
    def scored(cls) -> pd.DataFrame:
        """One scoring run shared by the tests that only read it."""
        if not hasattr(cls, "_scored"):
            cls._scored = cls.engine.query("exception_scoring")
        return cls._scored

    def test_a_prepared_snapshot_answers_exactly_like_the_csvs(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "snapshot.duckdb"
            build_snapshot(path)
            with mock.patch.dict(os.environ, {"SETTLEMENT_GAP_SNAPSHOT": str(path)}):
                with mock.patch("scripts.analytics_engine.create_source_tables") as parse:
                    prepared = AnalyticsEngine(build_sha="test")
                parse.assert_not_called()
            with prepared:
                for query_id in ("catalog_metrics", "quality_results", "exception_rate_screen", "benford_conformity"):
                    pd.testing.assert_frame_equal(prepared.query(query_id), self.engine.query(query_id))
                for scenario in (item["scenarioId"] for item in self.manifest["scenarios"]):
                    for query_id in ("close_summary", "close_history", "segment_isolation", "exception_queue"):
                        pd.testing.assert_frame_equal(
                            prepared.query(query_id, {"scenario": scenario}),
                            self.engine.query(query_id, {"scenario": scenario}),
                        )
            # A copy made from other data, or a broken file, is ignored.
            with duckdb.connect(str(path)) as stale:
                stale.execute("UPDATE source SET fingerprint = 'older data'")
            broken = Path(folder) / "broken.duckdb"
            broken.write_bytes(b"not a database")
            for unusable in (path, broken, Path(folder) / "absent.duckdb"):
                with mock.patch.dict(os.environ, {"SETTLEMENT_GAP_SNAPSHOT": str(unusable)}):
                    with mock.patch("scripts.analytics_engine.create_source_tables", side_effect=RuntimeError("parsed")):
                        with self.assertRaisesRegex(RuntimeError, "parsed"):
                            AnalyticsEngine(build_sha="test")

    def test_strict_query_registry_requires_scope(self) -> None:
        self.assertEqual(QUERY_REQUIRED["close_summary"], {"scenario"})
        self.assertEqual(
            QUERY_REQUIRED["payment_trace"], {"scenario", "payment_id"}
        )
        with self.assertRaisesRegex(ValueError, "Missing required parameters"):
            self.engine.query("close_summary")
        with self.assertRaisesRegex(ValueError, "Missing required parameters"):
            self.engine.query("payment_trace", {"scenario": "normal"})
        with self.assertRaisesRegex(ValueError, "Unknown query_id"):
            self.engine.query("select_anything")
        with self.assertRaisesRegex(ValueError, "Unsupported currency"):
            self.engine.query("close_summary", {"scenario": "normal", "currency": "USD"})
        self.assertEqual(QUERY_REQUIRED["exception_scoring"], frozenset())
        self.assertEqual(QUERY_REQUIRED["exception_rate_screen"], frozenset())
        self.assertEqual(QUERY_REQUIRED["benford_conformity"], frozenset())
        with self.assertRaisesRegex(ValueError, "Unsupported parameters"):
            self.engine.query("exception_scoring", {"currency": "EUR"})

    def test_guided_scenarios_have_exact_final_signals(self) -> None:
        column = {"late": "late_count", "fee_mismatch": "fee_mismatch_count",
                  "missing": "missing_count"}
        for item in self.manifest["scenarios"]:
            reason = item["expectedSignal"]["primaryReason"]
            if reason not in column:
                continue
            with self.subTest(scenario=item["scenarioId"]):
                result = self.engine.query("close_summary", {"scenario": item["scenarioId"]})
                self.assertEqual(len(result), 1)
                self.assertEqual(
                    int(result.iloc[0][column[reason]]),
                    int(item["expectedSignal"]["affectedPayments"]),
                )

        # The control has no incident: only the everyday mix, well under a
        # tenth of the close, with no single reason standing out.
        normal = self.engine.query("close_summary", {"scenario": "normal"}).iloc[0]
        self.assertLess(int(normal["exception_count"]), 0.1 * int(normal["eligible_count"]))
        for column in COUNT_COLUMNS:
            self.assertLess(int(normal[column]), 0.5 * int(normal["exception_count"]), column)

    def test_incidents_spread_across_categories(self) -> None:
        for item in self.manifest["scenarios"]:
            if not item.get("incident"):
                continue
            with self.subTest(scenario=item["scenarioId"]):
                segments = self.engine.query("segment_isolation", {"scenario": item["scenarioId"]})
                column = f"{item['expectedSignal']['primaryReason']}_count"
                hit = segments[segments[column] > 0]
                self.assertGreaterEqual(len(hit), 3)
                top = hit.sort_values(column, ascending=False).iloc[0]
                self.assertEqual(top["merchant_category"], item["focusCategory"])
                self.assertLess(int(top[column]), int(hit[column].sum()))

    def test_delayed_batch_progresses_from_gap_to_late_recovery(self) -> None:
        checkpoints = {
            "2024-10-10": (0, 0, 0),
            "2024-10-14": (160, 21, 2),
            "2024-10-16": (180, 15, 22),
            "2025-01-10": (194, 1, 36),
        }
        for as_of, (matched, missing, late) in checkpoints.items():
            with self.subTest(as_of=as_of):
                row = self.engine.query(
                    "close_summary",
                    {"scenario": "delayed_travel_gbp", "as_of_date": as_of},
                ).iloc[0]
                self.assertEqual(int(row["eligible_count"]), 199)
                self.assertEqual(int(row["matched_count"]), matched)
                self.assertEqual(int(row["missing_count"]), missing)
                self.assertEqual(int(row["late_count"]), late)

    def test_manifest_reasons_are_canonical(self) -> None:
        allowed = {
            "matched", "missing", "currency_mismatch", "amount_mismatch",
            "fee_mismatch", "late", "disputed",
        }
        reasons = {
            item["expectedSignal"]["primaryReason"]
            for item in self.manifest["scenarios"]
        }
        self.assertTrue(reasons <= allowed)
        self.assertIn("fee_mismatch", reasons)
        self.assertNotIn("fee", reasons)

    def test_every_close_carries_the_everyday_mix(self) -> None:
        for item in self.manifest["scenarios"]:
            with self.subTest(scenario=item["scenarioId"]):
                close = self.engine.query("close_summary", {"scenario": item["scenarioId"]}).iloc[0]
                for column in COUNT_COLUMNS:
                    self.assertGreaterEqual(int(close[column]), 1, column)
                segments = self.engine.query("segment_isolation", {"scenario": item["scenarioId"]})
                self.assertEqual(len(segments), 8)
                self.assertTrue((segments["eligible_count"] >= 8).all())
                self.assertTrue((segments["exception_count"] >= 1).all())
                if item.get("incident"):
                    reason = item["expectedSignal"]["primaryReason"]
                    self.assertGreater(
                        int(close[f"{reason}_count"]), 0.5 * int(close["exception_count"])
                    )

    def test_background_exceptions_spread_over_ordinary_days(self) -> None:
        days = self.engine.connection.execute(
            """
            SELECT primary_reason, COUNT(DISTINCT CAST(transaction_date AS DATE))
            FROM int_settlement_reconciliation
            WHERE primary_reason <> 'matched'
            GROUP BY primary_reason
            """
        ).fetchall()
        # Every reason turns up across the whole two years, not on a few
        # planted dates.
        self.assertEqual({reason for reason, _ in days}, set(PRIMARY_REASONS))
        for reason, count in days:
            self.assertGreater(count, 400, reason)

    def test_flags_are_independent_and_precedence_is_stable(self) -> None:
        payment_id = self.engine.connection.execute(
            """
            SELECT payment_id FROM int_settlement_reconciliation
            WHERE primary_reason = 'amount_mismatch'
            ORDER BY payment_id LIMIT 1
            """
        ).fetchone()[0]
        self.engine.connection.execute(
            "UPDATE settlements SET status = 'disputed' WHERE transaction_id = ?",
            [payment_id],
        )
        try:
            row = self.engine.connection.execute(
                """
                SELECT primary_reason, exception_reasons, priority_rank
                FROM mart_exception_queue WHERE payment_id = ?
                """,
                [payment_id],
            ).fetchone()
            self.assertEqual(row[0], "amount_mismatch")
            self.assertEqual(row[1], "amount_mismatch,disputed")
            self.assertEqual(row[2], 3)
        finally:
            self.engine.connection.execute(
                "UPDATE settlements SET status = 'settled' WHERE transaction_id = ?",
                [payment_id],
            )

    def test_filters_that_exclude_the_scenario_close_are_refused(self) -> None:
        conflicts = (
            {"scenario": "normal", "start_date": "2025-01-01", "end_date": "2025-01-02"},
            {"scenario": "normal", "end_date": "2024-09-16"},
            {"scenario": "delayed_travel_gbp", "currency": "EUR"},
        )
        for params in conflicts:
            with self.subTest(params=params):
                with self.assertRaisesRegex(ValueError, "delayed_travel_gbp|normal"):
                    self.engine.query("close_summary", params)
        consistent = self.engine.query(
            "close_summary",
            {"scenario": "delayed_travel_gbp", "currency": "gbp",
             "start_date": "2024-10-01", "end_date": "2024-10-10"},
        )
        self.assertEqual(len(consistent), 1)

    def test_unknown_payment_returns_an_empty_trace(self) -> None:
        trace = self.engine.query(
            "payment_trace", {"scenario": "normal", "payment_id": 999_999_999}
        )
        self.assertTrue(trace.empty)

    def test_quality_checks_pass_at_snapshot_as_of(self) -> None:
        quality = self.engine.query("quality_results")
        self.assertFalse(quality.empty)
        self.assertEqual(set(quality["status"]), {"pass"})
        self.assertEqual(int(quality["failing_rows"].sum()), 0)
        self.assertIn("anomaly_features_complete", set(quality["check_id"]))
        self.assertIn("quality_screens_populated", set(quality["check_id"]))
        self.assertIn("exception_mix_coverage", set(quality["check_id"]))
        self.assertIn("fraud_reason_coverage", set(quality["check_id"]))

    def test_exception_scoring_returns_one_row_per_eligible_payment_with_bounded_scores(
        self,
    ) -> None:
        scored = self.scored()
        eligible = self.engine.connection.execute(
            "SELECT COUNT(*) FROM int_settlement_reconciliation"
        ).fetchone()[0]
        self.assertEqual(len(scored), eligible)
        self.assertEqual(
            set(scored.columns),
            {
                "payment_id", "merchant_id", "merchant_category", "transaction_date",
                "anomaly_score", "top_feature", "top_feature_contribution",
                "shap_values_json", "primary_reason", "is_match",
            },
        )
        self.assertTrue((scored["anomaly_score"] >= 0).all())
        self.assertTrue((scored["anomaly_score"] <= 1).all())
        # Exactly the highest scores carry an explanation.
        explained = scored[scored["shap_values_json"].notna()]
        self.assertEqual(len(explained), EXPLAINED_PAYMENTS)
        self.assertGreaterEqual(
            explained["anomaly_score"].min(),
            scored.loc[scored["shap_values_json"].isna(), "anomaly_score"].max(),
        )
        self.assertTrue(set(explained["top_feature"]) <= set(FEATURE_COLUMNS))
        self.assertTrue(explained["top_feature_contribution"].notna().all())
        for blob in explained["shap_values_json"]:
            self.assertEqual(set(json.loads(blob)), set(FEATURE_COLUMNS))

    def test_exception_scoring_is_deterministic_across_repeated_calls(self) -> None:
        pd.testing.assert_frame_equal(self.scored(), self.engine.query("exception_scoring"))

    def test_benford_conformity_returns_nine_digits_per_currency(self) -> None:
        benford = self.engine.query("benford_conformity")
        self.assertFalse(benford.empty)
        for _, group in benford.groupby("currency"):
            self.assertEqual(sorted(group["leading_digit"]), list(range(1, 10)))
            self.assertAlmostEqual(float(group["observed_pct"].sum()), 100.0, places=3)
        first_digit_expected = {
            1: 30.103, 2: 17.609, 3: 12.494, 4: 9.691, 5: 7.918,
            6: 6.695, 7: 5.799, 8: 5.115, 9: 4.576,
        }
        one_currency = benford[benford["currency"] == benford["currency"].iloc[0]]
        for _, row in one_currency.iterrows():
            self.assertAlmostEqual(
                float(row["expected_pct"]),
                first_digit_expected[int(row["leading_digit"])],
                places=2,
            )

    def test_exception_rate_screen_has_null_zscore_during_warmup_then_populates(
        self,
    ) -> None:
        screen = self.engine.query("exception_rate_screen")
        self.assertFalse(screen.empty)
        for _, group in screen.sort_values("close_date").groupby("currency"):
            values = group["z_score"].tolist()
            self.assertTrue(all(pd.isna(value) for value in values[:28]))
            self.assertFalse(any(pd.isna(value) for value in values[28:]))

    def test_exception_rate_screen_catches_every_scripted_incident(self) -> None:
        screen = self.engine.query("exception_rate_screen")
        for item in self.manifest["scenarios"]:
            row = screen[
                (screen["close_date"] == item["closeDate"])
                & (screen["currency"] == item["defaultCurrency"])
            ].iloc[0]
            self.assertEqual(
                bool(row["breached"]), bool(item["incident"]), item["scenarioId"]
            )
        # Alarms stay rare enough to be worth reading.
        self.assertLess(screen["breached"].fillna(False).mean(), 0.04)

    def test_close_history_places_the_close_among_its_neighbours(self) -> None:
        for item in self.manifest["scenarios"]:
            history = self.engine.query("close_history", {"scenario": item["scenarioId"]})
            self.assertEqual(len(history), 29)
            self.assertEqual(set(history["currency"]), {item["defaultCurrency"]})
            close = history[history["is_scenario_close"]]
            self.assertEqual(len(close), 1)
            summary = self.engine.query("close_summary", {"scenario": item["scenarioId"]}).iloc[0]
            self.assertEqual(int(close.iloc[0]["exception_count"]), int(summary["exception_count"]))
            self.assertEqual(bool(close.iloc[0]["breached"]), bool(item["incident"]))

    def test_no_query_inherits_the_previous_callers_as_of_date(self) -> None:
        for query_id in ("exception_rate_screen", "benford_conformity"):
            before = self.engine.query(query_id)
            self.engine.query(
                "close_summary", {"scenario": "normal", "as_of_date": "2024-09-20"}
            )
            pd.testing.assert_frame_equal(before, self.engine.query(query_id))

    def test_same_day_close_counts_payments_still_awaiting_settlement(self) -> None:
        for as_of, awaiting in (("2024-09-17", True), ("2025-01-10", False)):
            row = self.engine.query(
                "close_summary", {"scenario": "normal", "as_of_date": as_of}
            ).iloc[0]
            expected = int(row["eligible_count"]) if awaiting else 0
            self.assertEqual(int(row["awaiting_count"]), expected)

    def test_merchant_history_uses_only_what_was_known_at_the_time(self) -> None:
        # Features for early payments must not change once later settlements arrive.
        sql = """
            SELECT payment_id, merchant_rolling_avg_delay_days,
                merchant_rolling_avg_amount_delta
            FROM int_anomaly_features
            WHERE transaction_date < TIMESTAMP '2024-09-17' ORDER BY payment_id
        """
        frames = []
        for as_of in ("2024-09-17", None):
            self.engine.query(
                "close_summary", {"scenario": "normal", "as_of_date": as_of}
            )
            frames.append(self.engine.connection.execute(sql).df())
        self.assertGreater(len(frames[0]), 100_000)
        pd.testing.assert_frame_equal(*frames)

    def test_merchant_history_never_mixes_currencies(self) -> None:
        self.engine.query("close_summary", {"scenario": "normal"})
        mismatches = self.engine.connection.execute(
            """
            WITH sampled AS (
                SELECT * FROM int_anomaly_features
                WHERE merchant_id IN (27, 545, 2353) AND payment_id % 7 = 0
            )
            SELECT COUNT(*), SUM(CASE
                WHEN s.merchant_rolling_avg_amount_delta IS NOT DISTINCT FROM (
                    SELECT CAST(AVG(CASE WHEN r.settlement_currency = r.transaction_currency
                        THEN r.recorded_gross_minor_units - r.gross_minor_units END)
                        AS DECIMAL(18, 6))
                    FROM int_settlement_reconciliation AS r
                    WHERE r.merchant_id = s.merchant_id
                      AND r.transaction_currency = s.transaction_currency
                      AND r.actual_settlement_date <= s.transaction_date
                ) THEN 0 ELSE 1 END)
            FROM sampled AS s
            """
        ).fetchone()
        self.assertGreater(mismatches[0], 100)
        self.assertEqual(int(mismatches[1]), 0)

    def test_as_of_dates_outside_the_evidence_are_refused(self) -> None:
        for as_of, message in (("2025-01-11", "after the snapshot"), ("2024-09-16", "before any")):
            with self.assertRaisesRegex(ValueError, message):
                self.engine.query("close_summary", {"scenario": "normal", "as_of_date": as_of})
        with self.assertRaisesRegex(ValueError, "after the snapshot"):
            self.engine.query("exception_scoring", {"as_of_date": "2030-01-01"})

    def test_engine_cannot_reach_files_once_loaded(self) -> None:
        for statement in (
            "SELECT * FROM read_csv_auto('data/raw/merchants.csv')",
            "SET enable_external_access = true",
        ):
            with self.assertRaises(duckdb.Error):
                self.engine.connection.execute(statement)

    def test_amount_flags_do_not_favour_a_customer_segment(self) -> None:
        # Businesses simply buy bigger; that alone must not look suspicious.
        rates = dict(self.engine.connection.execute(
            """
            SELECT c.segment, AVG(CASE WHEN f.flag_reason = 'Suspicious Amount Spike'
                THEN 1.0 ELSE 0.0 END)
            FROM stg_transactions AS t
            JOIN stg_accounts AS a USING (account_id)
            JOIN stg_customers AS c USING (customer_id)
            LEFT JOIN stg_fraud_flags AS f USING (transaction_id)
            WHERE t.transaction_type = 'purchase' AND t.status = 'completed'
            GROUP BY c.segment
            """
        ).fetchall())
        self.assertLess(max(rates.values()) / min(rates.values()), 1.5, rates)

    def test_payment_id_rejects_non_ascii_digits(self) -> None:
        with self.assertRaisesRegex(ValueError, "positive integer"):
            self.engine.query(
                "payment_trace", {"scenario": "normal", "payment_id": "\u00b2"}
            )

    def test_generator_reproduces_checked_snapshot(self) -> None:
        checked_raw = PROJECT_ROOT / "data" / "raw"
        previous_output = generator.OUTPUT_DIR
        with tempfile.TemporaryDirectory() as temporary:
            generated = Path(temporary)
            generator.OUTPUT_DIR = generated
            try:
                generator.main()
            finally:
                generator.OUTPUT_DIR = previous_output
            for name in generator.TABLE_NAMES if hasattr(generator, "TABLE_NAMES") else (
                "customers", "accounts", "merchants", "merchant_terms",
                "transactions", "settlements", "fraud_flags",
            ):
                expected = hashlib.sha256(
                    (checked_raw / f"{name}.csv").read_bytes()
                ).hexdigest()
                actual = hashlib.sha256(
                    (generated / f"{name}.csv").read_bytes()
                ).hexdigest()
                self.assertEqual(actual, expected, name)

    def test_generated_payload_uses_sql_evidence_and_money_objects(self) -> None:
        payload = build_payload(build_sha="test-sha")
        self.assertEqual(payload["build"]["commitSha"], "test-sha")
        self.assertEqual(payload["selectedScenarioId"], "stale_electronics_eur_fee")
        self.assertEqual(
            [row["analysisAsOfDate"] for row in payload["dailyClose"]],
            ["2024-11-12", "2024-11-15", "2024-11-18", "2025-01-10"],
        )
        self.assertEqual(payload["dailyClose"][-1]["coverageBps"], 9_785)
        self.assertEqual(payload["exceptionSummary"][3]["count"], 45)
        # The watched metric must be one the incident actually moves.
        self.assertEqual(payload["recommendation"]["successMetricId"], "fee_delta")
        for row in payload["dailyClose"]:
            self.assertEqual(row["overdueValue"]["currency"], row["currency"])
            self.assertIsInstance(row["overdueValue"]["minorUnits"], int)
        self.assertNotIn("executionTimeMs", payload["validation"])

    def test_optional_mart_export_writes_canonical_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            paths = export_marts(self.engine, Path(temporary))
            self.assertEqual(len(paths), 4)
            daily = next(path for path in paths if path.name == "mart_daily_close.csv")
            with daily.open(newline="", encoding="utf-8") as handle:
                header = next(csv.reader(handle))
            self.assertIn("currency", header)
            self.assertIn("overdue_minor_units", header)


if __name__ == "__main__":
    unittest.main()
