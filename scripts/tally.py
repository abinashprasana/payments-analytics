"""One traced payment as a split tally, shared by the site payload and the workbench.

It only reshapes fields SQL already returned. No rule is evaluated here.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

import pandas as pd


def missing(value: Any) -> bool:
    return value is None or bool(pd.isna(value))


def integer(value: Any) -> int:
    if missing(value):
        return 0
    return int(round(float(value)))


def iso_date(value: Any) -> str | None:
    if missing(value):
        return None
    if isinstance(value, str):
        return value[:10]
    if isinstance(value, dt.datetime):
        return value.date().isoformat()
    if isinstance(value, dt.date):
        return value.isoformat()
    return str(value)[:10]


def display_money(currency: str, minor_units: Any) -> str:
    return f"{currency} {abs(integer(minor_units)) / 100:,.2f}"


# One sentence per outcome for the "fit the halves" examples. Every figure is
# filled from the traced row, so nothing here can disagree with the SQL.
TALLY_SENTENCES = {
    "matched": "Right amount, right currency, right fee, on time. The halves close.",
    "missing": "Nothing ever arrived. It was due {due}, and {days} later there was still no settlement.",
    "currency_mismatch": "Paid in {currency}, settled in {settled_currency}.",
    "amount_mismatch": "The customer paid {gross}, but the settlement adds up to {recorded_gross}.",
    "fee_mismatch": "The contract says the fee is {fee}. The record says {recorded_fee}.",
    "late": "The right money, {days} late.",
    "disputed": "Everything adds up, but the customer is disputing it.",
    "awaiting": "Nothing has arrived yet, and it isn't due until {due}.",
}


def long_date(value: Any) -> str:
    day = dt.date.fromisoformat(iso_date(value))
    return f"{day.day} {day:%b %Y}"


def day_count(value: Any) -> str:
    days = integer(value)
    return f"{days} day{'' if days == 1 else 's'}"


def tally_record(record: dict[str, Any]) -> dict[str, Any]:
    """One payment as two halves: what the contract expects and what was recorded."""
    currency = str(record["transaction_currency"])
    settled = not missing(record["settlement_id"])
    settled_currency = str(record["settlement_currency"]) if settled else None
    outcome = str(record["primary_reason"])
    if outcome == "matched" and not settled:
        outcome = "awaiting"  # SQL raises no flag before the due date.

    def recorded(field: str) -> int | None:
        return integer(record[field]) if settled else None

    return {
        "paymentId": str(integer(record["payment_id"])),
        "outcome": outcome,
        "flags": [r for r in str(record["exception_reasons"] or "").split(",") if r],
        "merchantCategory": str(record["merchant_category"]),
        "dueDate": iso_date(record["expected_settlement_date"]),
        "settledDate": iso_date(record["actual_settlement_date"]) if settled else None,
        "stock": {
            "currency": currency,
            "grossMinorUnits": integer(record["gross_minor_units"]),
            "feeMinorUnits": integer(record["expected_fee_minor_units"]),
        },
        "foil": None if not settled else {
            "currency": settled_currency,
            "grossMinorUnits": recorded("recorded_gross_minor_units"),
            "feeMinorUnits": recorded("recorded_fee_minor_units"),
        },
        "sentence": TALLY_SENTENCES[outcome].format(
            due=long_date(record["expected_settlement_date"]),
            days=day_count(record["days_overdue"]),
            currency=currency, settled_currency=settled_currency,
            gross=display_money(currency, record["gross_minor_units"]),
            recorded_gross=display_money(currency, recorded("recorded_gross_minor_units") or 0),
            fee=display_money(currency, record["expected_fee_minor_units"]),
            recorded_fee=display_money(currency, recorded("recorded_fee_minor_units") or 0),
        ),
    }
