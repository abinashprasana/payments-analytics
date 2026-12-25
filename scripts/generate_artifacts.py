"""Generate the case-study payload and optional canonical mart exports.

The analytical content is deterministic. ``--check`` ignores only the two
build-identity fields that legitimately differ between a checked-in local
artifact and a Pages build. Deployments should pass ``--build-sha`` (or set
``BUILD_SHA``/``GITHUB_SHA``); ordinary local generation uses ``development``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path
from typing import Any

import pandas as pd

try:
    from scripts.analytics_engine import AnalyticsEngine, SOURCE_TABLES
except ModuleNotFoundError:  # pragma: no cover - direct script execution
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.analytics_engine import AnalyticsEngine, SOURCE_TABLES

from mcp_eval.metrics import paired_accuracy  # noqa: E402
from scripts.wording import METRICS, MODELS, QUALITY_CHECKS  # noqa: E402
from scripts.tally import (  # noqa: E402
    display_money as _display_money,
    integer as _integer,
    iso_date as _date,
    long_date as _long_date,
    missing as _missing,
    tally_record,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = PROJECT_ROOT / "site" / "src" / "data" / "project-data.json"
DEFAULT_MART_DIR = PROJECT_ROOT / "outputs" / "marts"

SELECTED_SCENARIO_ID = "stale_electronics_eur_fee"
PRIMARY_PRECEDENCE = (
    "missing",
    "currency_mismatch",
    "amount_mismatch",
    "fee_mismatch",
    "late",
    "disputed",
)

# Narrative fragments that differ by which exception a scenario injects. The
# earlier version of this payload hardcoded the "late settlement" story
# regardless of which scenario was selected, so switching scenarios produced
# copy that named the wrong currency, category and outcome. Keyed by
# expectedSignal.primaryReason from data/scenarios.json.
# "success_metric" is the metric that moves with that incident. Settlement
# coverage ignores fees and deadlines, so it stayed flat through both.
REASON_NARRATIVE = {
    "late": {
        "count_field": "late_count",
        "success_metric": "overdue_value",
        "reason_label": "late payments",
        "question": "Why did so many {currency} payments from {date} settle late?",
        "outcome": "{count} of the {eligible} missed their deadline.",
        "finding": (
            "{count} {currency} payments from {date} settled late, across {categories} categories. "
            "Most went through the settlement partner that stopped processing. The rest were "
            "ordinary holds. The amounts, currencies and fees are all right."
        ),
        "action": (
            "Chase the partner for the stalled batch. Keep the late flags for deadline "
            "reporting, then export the list and send it to operations."
        ),
    },
    "fee_mismatch": {
        "count_field": "fee_mismatch_count",
        "success_metric": "fee_delta",
        "reason_label": "fee mismatches",
        "question": "Why do so many {currency} payments from {date} have the wrong fee?",
        "outcome": (
            "It wasn't. {count} of the {eligible} have the wrong fee, mostly because their "
            "merchants had moved to a new contract and were still charged the old rate."
        ),
        "finding": (
            "{count} {currency} payments from {date} have the wrong fee, across {categories} "
            "categories. Most belong to merchants whose rate changed on 1 Oct, but the "
            "processor's fee table never got the new one. The rest are ordinary cross-border charges."
        ),
        "action": (
            "Update the fee table, then recalculate the fee on everything those merchants "
            "have taken since the change. Export the list and send it to operations."
        ),
    },
    "missing": {
        "count_field": "missing_count",
        "success_metric": "overdue_value",
        "reason_label": "missing settlements",
        "question": "Why did so many {currency} payments from {date} never settle?",
        "outcome": "{count} of the {eligible} had passed their deadline with nothing to show for it.",
        "finding": (
            "{count} {currency} payments from {date} never settled, across {categories} categories. "
            "Most were in one acquirer's settlement file, and that file never arrived. The rest "
            "were ordinary compliance holds."
        ),
        "action": (
            "Ask the acquirer to resend the file and find out whether the money is delayed or "
            "lost. Export the list and send it to operations."
        ),
    },
}

SQL_EXCERPTS = {
    "close_summary": """-- analytics_context.as_of_date = :investigation_as_of_date
SELECT
  close_date, currency, eligible_count, matched_count,
  coverage_rate, overdue_minor_units, fee_delta_minor_units
FROM mart_daily_close
WHERE close_date = :scenario_date
  AND currency = :currency
ORDER BY close_date, currency;""",
    "segment_isolation": """SELECT
  merchant_category, currency, eligible_count,
  exception_count, exception_rate, primary_reason,
  overdue_minor_units, fee_delta_minor_units
FROM mart_category_health
WHERE close_date = :scenario_date
  AND currency = :currency
ORDER BY exception_count DESC, eligible_count DESC, merchant_category;""",
    "exception_queue": """SELECT
  payment_id, primary_reason, exception_reasons, currency,
  gross_minor_units, expected_settlement_date, actual_settlement_date
FROM mart_exception_queue
WHERE CAST(transaction_date AS DATE) = :scenario_date
  AND currency = :currency
ORDER BY priority_rank, gross_minor_units DESC, payment_id;""",
}


def _money(currency: str, minor_units: Any) -> dict[str, Any]:
    return {"currency": currency, "minorUnits": _integer(minor_units)}


def _basis_points(rate: Any) -> int:
    return _integer(float(rate) * 10_000)


def _scenario_copy(item: dict[str, Any]) -> dict[str, Any]:
    reason = item["expectedSignal"]["primaryReason"]
    count = int(item["expectedSignal"]["affectedPayments"])
    kind = {
        "matched": "control",
        "late": "late settlement",
        "fee_mismatch": "fee mismatch",
        "missing": "missing settlement",
    }[reason]
    if count:
        happened = {
            "late": "settled late", "fee_mismatch": "have the wrong fee", "missing": "never arrived",
        }[reason]
        expected = (
            f"{count} {item['defaultCurrency']} payments {happened}, most of them because of "
            f"the incident. {item['focusCategory']} has the most."
        )
    else:
        expected = "Nothing unusual happened. A few payments still went wrong, as they do on any day."
    return {
        "id": item["scenarioId"],
        "label": item["name"],
        "kind": kind,
        "date": item["closeDate"],
        "currency": item["defaultCurrency"],
        "merchantCategory": item["focusCategory"],
        "expectedSignal": expected,
        "disclosure": (
            "I scripted these incidents in data/scenarios.json and ran them over "
            "generated payments. None of them really happened."
        ),
    }


def _record_counts(engine: AnalyticsEngine) -> tuple[dict[str, Any], str, str]:
    transaction_count, first_date, last_date = engine.connection.execute(
        """
        SELECT COUNT(*), MIN(CAST(transaction_date AS DATE)),
               MAX(CAST(transaction_date AS DATE))
        FROM stg_transactions
        """
    ).fetchone()
    eligible_count = engine.connection.execute(
        "SELECT COUNT(*) FROM int_expected_settlements"
    ).fetchone()[0]
    settlement_count = engine.connection.execute(
        "SELECT COUNT(*) FROM stg_settlements"
    ).fetchone()[0]
    return (
        {
            "sourceTables": len(SOURCE_TABLES),
            "transactions": _integer(transaction_count),
            "eligiblePurchases": _integer(eligible_count),
            "settlements": _integer(settlement_count),
        },
        _date(first_date) or "",
        _date(last_date) or "",
    )


def _daily_rows(frame: pd.DataFrame) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for record in frame.to_dict("records"):
        currency = str(record["currency"])
        rows.append({
            "closeDate": _date(record["close_date"]),
            "analysisAsOfDate": _date(record["as_of_date"]),
            "currency": currency,
            "eligibleCount": _integer(record["eligible_count"]),
            "matchedCount": _integer(record["matched_count"]),
            "coverageBps": _basis_points(record["coverage_rate"]),
            "overdueValue": _money(currency, record["overdue_minor_units"]),
            "feeDelta": _money(currency, record["fee_delta_minor_units"]),
        })
    return rows


def _segment_rows(frame: pd.DataFrame) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for record in frame.to_dict("records"):
        currency = str(record["currency"])
        rows.append({
            "merchantCategory": str(record["merchant_category"]),
            "currency": currency,
            "eligibleCount": _integer(record["eligible_count"]),
            "exceptionCount": _integer(record["exception_count"]),
            "exceptionRateBps": _basis_points(record["exception_rate"]),
            "primaryReason": str(record["primary_reason"]),
            "overdueValue": _money(currency, record["overdue_minor_units"]),
        })
    return rows


def _exception_summary(close_record: dict[str, Any]) -> list[dict[str, Any]]:
    currency = str(close_record["currency"])
    labels = {
        "missing": "Missing",
        "currency_mismatch": "Currency mismatch",
        "amount_mismatch": "Amount mismatch",
        "fee_mismatch": "Fee mismatch",
        "late": "Late",
        "disputed": "Disputed",
    }
    return [
        {
            "id": reason,
            "label": labels[reason],
            "count": _integer(close_record[f"{reason}_count"]),
            "affectedValue": _money(
                currency, close_record[f"{reason}_minor_units"]
            ),
        }
        for reason in PRIMARY_PRECEDENCE
    ]


ASK_RULE_SENTENCES = {
    "missing": "It was due on {expected_date}, and {days} days later nothing had arrived.",
    "currency_mismatch": "The settlement came back in a different currency.",
    "amount_mismatch": "The settled amount plus the fee doesn't add up to what was paid.",
    "fee_mismatch": (
        "It settled on {settled} with a fee of {recorded}. The contract rate was {rate}, so the "
        "fee should have been {expected}. That's {delta} off."
    ),
    "late": "It settled on {settled}, {days} days after it was due.",
    "disputed": "The customer is disputing it.",
}


def _close_payments(engine: AnalyticsEngine, scenario: dict[str, Any]) -> list[dict[str, Any]]:
    """Every payment on the walkthrough's close, for the counter cloth."""
    rows = engine.connection.execute(
        "SELECT payment_id, merchant_category, primary_reason, is_match, gross_minor_units "
        "FROM mart_payment_trace WHERE close_date = ? AND currency = ? ORDER BY payment_id",
        [dt.date.fromisoformat(scenario["closeDate"]), scenario["defaultCurrency"]],
    ).fetchall()
    return [
        {
            "id": str(payment_id), "category": category, "reason": reason,
            "matched": bool(matched), "grossMinorUnits": _integer(gross),
        }
        for payment_id, category, reason, matched, gross in rows
    ]


def _tally_examples(engine: AnalyticsEngine, scenario: dict[str, Any], trace_id: int) -> list[dict[str, Any]]:
    """One real payment per outcome from the same close: single-flag, under 1,000,
    largest first so the notches read clearly. The fee example is the traced payment."""
    rows = engine.connection.execute(
        "SELECT * FROM mart_payment_trace WHERE close_date = ? AND currency = ? "
        "AND gross_minor_units < 100000 AND POSITION(',' IN exception_reasons) = 0 "
        "ORDER BY gross_minor_units DESC, payment_id",
        [dt.date.fromisoformat(scenario["closeDate"]), scenario["defaultCurrency"]],
    ).df().to_dict("records")
    examples = []
    for outcome in ("matched", "fee_mismatch", "missing", "amount_mismatch", "currency_mismatch", "late", "disputed"):
        pool = [row for row in rows if row["primary_reason"] == outcome]
        if outcome == "fee_mismatch":
            pool = [row for row in pool if _integer(row["payment_id"]) == trace_id] or pool
        if not pool:
            raise RuntimeError(f"No single-flag {outcome} payment on {scenario['closeDate']}")
        examples.append(tally_record(pool[0]))
    return examples


def _ask_payload(record: dict[str, Any], scenario_id: str) -> dict[str, Any]:
    """The MCP chapter's replay: the fields trace_payment returns for the traced payment.

    mcp_server/tests/test_payload_parity.py calls the real tool and asserts equality,
    so the site never shows a tool result the server would not produce.
    """
    currency = str(record["transaction_currency"])
    payment_id = _integer(record["payment_id"])
    reasons = [r for r in str(record.get("exception_reasons") or "").split(",") if r]
    primary = str(record["primary_reason"])
    detail = ASK_RULE_SENTENCES[primary].format(
        days=_integer(record["days_overdue"]),
        settled=None if _missing(record["actual_settlement_date"]) else _long_date(record["actual_settlement_date"]),
        expected_date=_long_date(record["expected_settlement_date"]),
        recorded=_display_money(currency, record["recorded_fee_minor_units"]),
        expected=_display_money(currency, record["expected_fee_minor_units"]),
        rate=f"{_integer(record['fee_rate_bps']) / 100:.2f}%",
        delta=_display_money(currency, record["fee_delta_minor_units"]),
    )
    others = "No other rule broke." if len(reasons) == 1 else f"It also broke {', '.join(r for r in reasons if r != primary)}."
    return {
        "question": f"Why was payment {payment_id} flagged?",
        "call": {"tool": "trace_payment", "arguments": {"payment_id": payment_id}},
        "result": {
            "scenario": scenario_id,
            "as_of_date": _date(record["as_of_date"]),
            "primary_reason": primary,
            "exception_reasons": reasons,
            "days_overdue": _integer(record["days_overdue"]),
            "settlement_status": None if _missing(record["settlement_status"]) else str(record["settlement_status"]),
            "fee_delta_minor_units": None if _missing(record["fee_delta_minor_units"]) else _integer(record["fee_delta_minor_units"]),
        },
        "answer": (
            f"Payment {payment_id} is a {_display_money(currency, record['gross_minor_units'])} "
            f"{record['merchant_category']} purchase from {_long_date(record['close_date'])}. "
            f"{detail} {others}"
        ),
        "tools": [
            {"name": "list_queries", "purpose": "Lists the queries and what each one accepts."},
            {"name": "run_query", "purpose": "Runs one of them and returns up to 200 rows."},
            {"name": "trace_payment", "purpose": "Explains one payment: its contract, its settlement and each rule."},
        ],
    }


def _evaluation_payload() -> dict[str, Any] | None:
    """Headline of the latest live MCP evaluation, read from its committed results.

    Only questions both paths answered are counted, because each run stopped at a
    different point. ``datasetVersion`` is the snapshot the run was measured on,
    which can be older than the payload's own. Dry runs are never results.
    """
    results = PROJECT_ROOT / "mcp_eval" / "results"
    questions = sorted(results.glob("questions_*.json"))
    freeform = sorted(results.glob("freeform_questions_*.json"))
    if not questions or not freeform:
        return None
    tool = json.loads(questions[-1].read_text(encoding="utf-8"))
    sql = json.loads(freeform[-1].read_text(encoding="utf-8"))
    if tool["meta"]["dataset"] != sql["meta"]["dataset"]:
        return None
    paired = paired_accuracy(tool, sql)
    tool_path, sql_path = paired["tool_path"], paired["own_sql"]
    return {
        "model": tool["meta"]["model"],
        "datasetVersion": tool["meta"]["dataset"],
        "toolPath": {"correct": tool_path["successes"], "total": tool_path["total"]},
        "ownSql": {"correct": sql_path["successes"], "total": sql_path["total"]},
    }


def _trace_payload(record: dict[str, Any], scenario_id: str) -> dict[str, Any]:
    currency = str(record["transaction_currency"])
    flags = [
        reason for reason in str(record.get("exception_reasons") or "").split(",")
        if reason
    ]
    days_overdue = _integer(record["days_overdue"])

    def money(minor_units: Any) -> str:
        return f"{currency} {_integer(minor_units) / 100:,.2f}"

    # Written from the payment's own trace fields, per primary reason, so the
    # sentence can never describe a different failure than the flags show.
    primary = str(record["primary_reason"])
    if primary == "fee_mismatch":
        why = (
            f"The recorded fee is {money(record['recorded_fee_minor_units'])}. The contract "
            f"that day was {_integer(record['fee_rate_bps']) / 100:.2f}%, which makes it "
            f"{money(record['expected_fee_minor_units'])}. The amount and currency are right."
        )
    elif primary == "late":
        why = f"It settled {days_overdue} days after it was due. The amount, currency and fee are right."
    elif primary == "missing":
        why = (
            f"Nothing has arrived. It was due on {_long_date(record['expected_settlement_date'])}, "
            f"{days_overdue} days before the date this was read."
        )
    else:
        why = f"It broke the {primary.replace('_', ' ')} rule."
    others = [flag.replace("_", " ") for flag in flags if flag != primary]
    why += f" It also broke: {', '.join(others)}." if others else " No other rule broke."
    return {
        "paymentId": str(_integer(record["payment_id"])),
        "scenarioId": scenario_id,
        "transactionDate": _date(record["transaction_date"]),
        "merchantCategory": str(record["merchant_category"]),
        "currency": currency,
        "status": str(record["transaction_status"]),
        "gross": _money(currency, record["gross_minor_units"]),
        "applicableTerm": {
            "validFrom": _date(record["term_valid_from"]),
            "validTo": _date(record["term_valid_to"]),
            "feeRateBps": _integer(record["fee_rate_bps"]),
            "settlementSlaDays": _integer(record["settlement_sla_days"]),
        },
        "expectedFee": _money(currency, record["expected_fee_minor_units"]),
        "recordedFee": _money(currency, record["recorded_fee_minor_units"]),
        "expectedSettlementDate": _date(record["expected_settlement_date"]),
        "recordedSettlementDate": _date(record["actual_settlement_date"]),
        "flags": flags,
        "primaryLabel": str(record["primary_reason"]),
        "whyFlagged": why,
        "queryId": "payment_trace",
        "model": "mart_payment_trace",
    }


def build_payload(*, build_sha: str = "development") -> dict[str, Any]:
    with AnalyticsEngine(build_sha=build_sha) as engine:
        manifest = engine._manifest  # one versioned repository contract
        scenarios = {
            item["scenarioId"]: item for item in manifest["scenarios"]
        }
        selected = scenarios[SELECTED_SCENARIO_ID]
        selected_date = dt.date.fromisoformat(selected["closeDate"])
        # Falling back to the close date itself shows a pre-settlement moment
        # where nothing has arrived yet (0 matched, 0 exceptions) for any
        # scenario that doesn't define an explicit mid-story checkpoint. Three
        # days out is where delayed_travel_gbp's own investigationAsOfDate
        # sits, and it must stay strictly between the close date and
        # close date + 6 below so the four-point progression stays monotonic.
        investigation_as_of = selected.get(
            "investigationAsOfDate",
            (selected_date + dt.timedelta(days=3)).isoformat(),
        )
        narrative = REASON_NARRATIVE[selected["expectedSignal"]["primaryReason"]]

        progression_dates = (
            selected_date,
            dt.date.fromisoformat(investigation_as_of),
            selected_date + dt.timedelta(days=6),
            dt.date.fromisoformat(manifest["asOfDate"]),
        )
        daily = pd.concat(
            [
                engine.query(
                    "close_summary",
                    {
                        "scenario": SELECTED_SCENARIO_ID,
                        "as_of_date": as_of,
                    },
                )
                for as_of in progression_dates
            ],
            ignore_index=True,
        )
        segments = engine.query(
            "segment_isolation", {"scenario": SELECTED_SCENARIO_ID}
        )
        close = engine.query(
            "close_summary", {"scenario": SELECTED_SCENARIO_ID}
        )
        queue = engine.query(
            "exception_queue", {"scenario": SELECTED_SCENARIO_ID}
        )
        if close.empty or queue.empty:
            raise RuntimeError("Selected scenario did not produce its expected evidence")
        expected_reason = selected["expectedSignal"]["primaryReason"]
        incident_rows = queue[queue["primary_reason"] == expected_reason]
        trace_id = _integer((incident_rows if not incident_rows.empty else queue).iloc[0]["payment_id"])
        trace = engine.query(
            "payment_trace",
            {"scenario": SELECTED_SCENARIO_ID, "payment_id": trace_id},
        )
        if trace.empty:
            raise RuntimeError(f"No trace evidence for payment {trace_id}")

        quality = engine.query("quality_results")
        metrics = engine.query("catalog_metrics")
        record_counts, first_date, last_date = _record_counts(engine)
        close_record = close.iloc[0].to_dict()
        count_field = narrative["count_field"]
        hit_segments = sorted(
            (row for row in segments.to_dict("records") if _integer(row[count_field])),
            key=lambda row: (-_integer(row[count_field]), str(row["merchant_category"])),
        )
        with_everyday = sum(
            1 for row in segments.to_dict("records")
            if _integer(row["exception_count"]) > _integer(row[count_field])
        )
        leader, *runners = hit_segments
        spread = (
            f"{leader['merchant_category']} carries {_integer(leader[count_field])} "
            f"of the {_integer(close_record[count_field])} {narrative['reason_label']}"
            + (
                ", then " + ", ".join(
                    f"{row['merchant_category']} ({_integer(row[count_field])})"
                    for row in runners[:3]
                )
                if runners else ""
            )
            + "."
        )
        everyday = [
            (reason, _integer(close_record[f"{reason}_count"]))
            for reason in PRIMARY_PRECEDENCE
            if reason != expected_reason and _integer(close_record[f"{reason}_count"])
        ]
        everyday_text = ", ".join(
            f"{reason.replace('_', ' ')} ({count})" for reason, count in everyday
        )
        investigation_incident = next(
            row for row in daily.to_dict("records")
            if _date(row["as_of_date"]) == investigation_as_of
        )
        incident_matched = _integer(investigation_incident["matched_count"])
        incident_eligible = _integer(investigation_incident["eligible_count"])
        exception_count = _integer(close_record[narrative["count_field"]])

        story = {
            "count": exception_count,
            "eligible": incident_eligible,
            "currency": selected["defaultCurrency"],
            "date": _long_date(selected["closeDate"]),
            "categories": len(hit_segments),
        }
        history = engine.query("close_history", {"scenario": SELECTED_SCENARIO_ID})

        metric_definitions = []
        for row in metrics.to_dict("records"):
            query_id = {
                "settlement_coverage": "close_summary",
                "overdue_value": "close_summary",
                "fee_delta": "segment_isolation",
                "exception_count": "exception_queue",
            }[row["metric_id"]]
            metric = {
                "id": row["metric_id"],
                "label": row["name"],
                "definition": METRICS[row["metric_id"]]["definition"],
                "population": METRICS[row["metric_id"]]["population"],
                "grain": METRICS[row["metric_id"]]["grain"],
                "currencyBoundary": METRICS[row["metric_id"]]["currency"],
                "model": row["sql_model"],
                "queryId": query_id,
            }
            if row["metric_id"] == "settlement_coverage":
                metric["toleranceMinorUnits"] = 1
            metric_definitions.append(metric)

        payload: dict[str, Any] = {
            "schemaVersion": 2,
            "dataset": {
                "label": manifest["snapshotLabel"],
                "version": manifest["datasetVersion"],
                "asOfDate": manifest["asOfDate"],
                "window": {
                    "firstTransactionDate": first_date,
                    "lastTransactionDate": last_date,
                },
                "recordCounts": record_counts,
            },
            "build": {
                "commitSha": build_sha,
                "generatedAt": f"{manifest['asOfDate']}T00:00:00Z",
                "runtimeLabel": "Static payload generated from DuckDB SQL marts",
            },
            "navigation": [
                {"id": "question", "label": "Answer"},
                {"id": "contract", "label": "Contract"},
                {"id": "model", "label": "Data"},
                {"id": "baseline", "label": "Investigation"},
                {"id": "validation", "label": "Proof"},
                {"id": "ask", "label": "Use it"},
            ],
            "question": {
                "stakeholder": narrative["question"].format(**story),
                "conciseAnswer": (
                    f"By {_long_date(investigation_as_of)}, {incident_matched} of "
                    f"{incident_eligible} had settled for the right amount, so the day looked "
                    "fine. " + narrative["outcome"].format(**story)
                ),
                "operationalDecision": (
                    "Fix the cause once and it's fixed for every merchant it reached. "
                    "Whatever is left goes through the exception queue as usual."
                ),
            },
            "metricDefinitions": metric_definitions,
            "sourceModel": {
                "entities": [
                    {"name": "customers", "grain": "One row per customer", "key": "customer_id", "role": "Who owns the account"},
                    {"name": "accounts", "grain": "One row per account", "key": "account_id", "role": "Sets the currency"},
                    {"name": "transactions", "grain": "One row per payment", "key": "transaction_id", "role": "Every payment made"},
                    {"name": "merchants", "grain": "One row per merchant", "key": "merchant_id", "role": "Who was paid"},
                    {"name": "merchant_terms", "grain": "One row per merchant and contract", "key": "merchant_id + valid_from", "role": "The agreed fee and deadline"},
                    {"name": "settlements", "grain": "One row per settlement", "key": "settlement_id", "role": "The money that arrived"},
                    {"name": "fraud_flags", "grain": "One row per review", "key": "flag_id", "role": "Payments someone checked"},
                ],
                "relationships": [
                    {"from": "customers", "to": "accounts", "cardinality": "one to many", "note": "An account belongs to one customer."},
                    {"from": "accounts", "to": "transactions", "cardinality": "one to many", "note": "A payment keeps the currency of its account."},
                    {"from": "transactions", "to": "merchants", "cardinality": "many to zero or one", "note": "Every purchase has a merchant."},
                    {"from": "merchants", "to": "merchant_terms", "cardinality": "one to many over time", "note": "The date picks out the one contract in force."},
                    {"from": "transactions", "to": "settlements", "cardinality": "one to zero or one", "note": "A left join, so a payment with no settlement still shows up."},
                    {"from": "transactions", "to": "fraud_flags", "cardinality": "one to zero or one", "note": "A payment can be under review and break a rule as well."},
                ],
            },
            "scenarios": [_scenario_copy(item) for item in manifest["scenarios"]],
            "selectedScenarioId": SELECTED_SCENARIO_ID,
            "investigationSteps": [
                {
                    "id": "baseline",
                    "label": "Baseline daily close",
                    "question": "Did the close balance inside its own currency?",
                    "queryId": "close_summary",
                    "model": "mart_daily_close",
                    "sql": SQL_EXCERPTS["close_summary"],
                    "reading": (
                        f"At the {investigation_as_of} observation cut, the selected "
                        f"close was {incident_matched}/{incident_eligible} matched. "
                        "Coverage recovers, yet the exceptions stay in the final snapshot."
                    ),
                },
                {
                    "id": "isolation",
                    "label": "Segment isolation",
                    "question": (
                        f"Which merchant segment explains the "
                        f"{selected['defaultCurrency']} gap?"
                    ),
                    "queryId": "segment_isolation",
                    "model": "mart_category_health",
                    "sql": SQL_EXCERPTS["segment_isolation"],
                    "reading": (
                        f"{spread} The {narrative['reason_label']} reach "
                        f"{len(hit_segments)} of {len(segments)} categories, so this is "
                        "one cause reaching many merchants, and no category is at fault. "
                        f"{with_everyday} of {len(segments)} categories also carry "
                        "everyday exceptions of other kinds."
                    ),
                },
                {
                    "id": "classification",
                    "label": "Exception classification",
                    "question": "What does operations look at first?",
                    "queryId": "exception_queue",
                    "model": "mart_exception_queue",
                    "sql": SQL_EXCERPTS["exception_queue"],
                    "reading": (
                        f"{_integer(close_record[count_field])} "
                        f"{narrative['reason_label']} lead the close. The rest is the "
                        f"everyday mix any close carries: {everyday_text}. Each payment "
                        "keeps every flag that fired; the primary label only decides "
                        "where it sits in the queue."
                    ),
                },
            ],
            "dailyClose": _daily_rows(daily),
            "segmentFindings": _segment_rows(segments),
            "exceptionSummary": _exception_summary(close_record),
            "primaryLabelPrecedence": list(PRIMARY_PRECEDENCE),
            "trace": _trace_payload(trace.iloc[0].to_dict(), SELECTED_SCENARIO_ID),
            "tallies": _tally_examples(engine, selected, trace_id),
            "closePayments": _close_payments(engine, selected),
            "dayHistory": {
                "incidentEnd": selected["incident"]["end"],
                "days": [
                    {
                        "date": _date(row["close_date"]),
                        "eligibleCount": _integer(row["eligible_count"]),
                        "exceptionCount": _integer(row["exception_count"]),
                        "exceptionRateBps": _basis_points(row["exception_rate"]),
                        "limitBps": _basis_points(row["control_limit_upper"]),
                        "overLimit": bool(row["breached"]),
                    }
                    for row in history.to_dict("records")
                ],
            },
            "ask": _ask_payload(trace.iloc[0].to_dict(), SELECTED_SCENARIO_ID),
            "evaluation": _evaluation_payload(),
            "recommendation": {
                "finding": narrative["finding"].format(**story),
                "action": narrative["action"],
                "owner": "Settlement operations",
                "successMetricId": narrative["success_metric"],
            },
            "validation": {
                "explainModel": "mart_exception_queue",
                "explainQueryId": "exception_queue",
                "explainSql": (
                    "EXPLAIN ANALYZE\n" + SQL_EXCERPTS["exception_queue"].replace(
                        ":scenario_date", f"DATE '{selected['closeDate']}'"
                    ).replace(":currency", f"'{selected['defaultCurrency']}'")
                ),
                "plan": [
                    "Start from completed purchases, one row each.",
                    "Find the contract in force on the day of each purchase.",
                    "Join only the settlements and reviews that existed by the as-of date.",
                    "Check each rule separately, then put the queue in order.",
                ],
                "qualityResults": [
                    {
                        "checkId": row["check_id"],
                        "label": QUALITY_CHECKS[row["check_id"]],
                        "status": row["status"],
                        "checkedRows": _integer(row["checked_rows"]),
                        "detail": row["detail"],
                    }
                    for row in quality.to_dict("records")
                ],
            },
            "models": [
                {"name": name, "grain": grain, "purpose": purpose}
                for name, grain, purpose in MODELS
            ],
            "limitations": [
                "I generated all of the data. None of the payments, people or incidents are real, so the amounts say nothing about a real business.",
                "It works on finished daily files. It doesn't stream, predict fraud or handle chargebacks, and it isn't a compliance tool.",
                "Money is only compared within its own currency. Nothing is converted, and no total mixes two.",
                "These figures come from DuckDB. The PostgreSQL version is tested separately, by scripts/check_sql_parity.py.",
            ],
            "workbench": {
                "views": [
                    {"id": "close", "label": "Close", "purpose": "Find the unhealthy currency close."},
                    {"id": "exceptions", "label": "Exceptions", "purpose": "Filter and export payment-level evidence."},
                    {"id": "trace", "label": "Trace", "purpose": "Inspect terms, money, settlement, flags, and SQL lineage."},
                    {"id": "catalog", "label": "Catalog", "purpose": "Verify metric contracts, grains, quality, and build identity."},
                ],
                "journey": [
                    f"Open the {selected['defaultCurrency']} close on {selected['closeDate']}.",
                    "Filter the exception queue by reason and category.",
                    "Trace one payment and read the SQL rule that flagged it.",
                    "Export the filtered evidence. The snapshot never changes.",
                ],
                "sleepDisclosure": "It runs on Streamlit's free tier, so it may need a moment to wake after inactivity.",
            },
            "reproduction": {
                "commands": [
                    "python data/generate_data.py",
                    "python scripts/generate_artifacts.py",
                    "python scripts/check_sql_parity.py",
                    "cd site && npm ci && npm run build",
                ],
                "compatibilityEngines": ["DuckDB", "PostgreSQL"],
            },
        }
        return payload


def _normalized_for_check(payload: dict[str, Any]) -> dict[str, Any]:
    normalized = json.loads(json.dumps(payload))
    normalized["build"]["commitSha"] = "<build-sha>"
    normalized["build"]["generatedAt"] = "<generated-at>"
    return normalized


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(f"{path.suffix}.tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def export_marts(engine: AnalyticsEngine, output_dir: Path) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    exported: list[Path] = []
    for name in (
        "mart_daily_close",
        "mart_exception_queue",
        "mart_merchant_health",
        "mart_payment_trace",
    ):
        path = output_dir / f"{name}.csv"
        engine.connection.execute(f"SELECT * FROM {name}").df().to_csv(
            path, index=False
        )
        exported.append(path)
    return exported


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--build-sha",
        help="Build identity for a deployment artifact (defaults to BUILD_SHA, GITHUB_SHA, then development).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Reject analytical drift without comparing build-only identity fields.",
    )
    parser.add_argument(
        "--export-marts",
        action="store_true",
        help="Also export the four canonical public marts as CSV files.",
    )
    parser.add_argument("--marts-dir", type=Path, default=DEFAULT_MART_DIR)
    args = parser.parse_args()

    build_sha = (
        args.build_sha
        or os.getenv("BUILD_SHA")
        or os.getenv("GITHUB_SHA")
        or "development"
    )
    payload = build_payload(build_sha=build_sha)

    if args.check:
        if not args.output.is_file():
            raise SystemExit(f"Artifact check failed: missing {args.output}")
        existing = json.loads(args.output.read_text(encoding="utf-8"))
        if _normalized_for_check(existing) != _normalized_for_check(payload):
            raise SystemExit(
                "Artifact check failed: analytical content is stale; run "
                "python scripts/generate_artifacts.py"
            )
        print(f"Artifact is current: {args.output}")
    else:
        _write_json(args.output, payload)
        print(f"Generated case-study payload: {args.output}")

    if args.export_marts:
        with AnalyticsEngine(build_sha=build_sha) as engine:
            paths = export_marts(engine, args.marts_dir)
        print("Exported marts: " + ", ".join(str(path) for path in paths))


if __name__ == "__main__":
    main()
