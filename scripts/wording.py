"""Plain-language wording shared by the walkthrough and the workbench.

The precise contracts stay in `AnalyticsEngine` (`catalog_metrics`, `quality_results`)
and docs/metric_catalog.md, where tests and the MCP server read them. These say the
same things the way a person would.
"""

from __future__ import annotations

METRICS = {
    "settlement_coverage": {
        "definition": "The share of purchases where the money arrived in the right currency and for the right amount, to within a cent.",
        "population": "Completed purchases. Refunds and transfers don't count.",
        "grain": "day and currency",
        "currency": "Never mixed",
    },
    "overdue_value": {
        "definition": "Money that came in after its deadline, or still hasn't.",
        "population": "Completed purchases",
        "grain": "day and currency",
        "currency": "Never mixed",
    },
    "fee_delta": {
        "definition": "The recorded fee minus the contract fee. Above zero, too much was charged.",
        "population": "Completed purchases that have settled",
        "grain": "payment, then day and currency",
        "currency": "Never mixed",
    },
    "exception_count": {
        "definition": "How many payments break at least one rule.",
        "population": "Completed purchases",
        "grain": "payment",
        "currency": "Each payment keeps its own",
    },
}

QUALITY_CHECKS = {
    "accepted_currencies": "Every currency code is a real one",
    "anomaly_features_complete": "No payment is missing the fields used for scoring",
    "daily_close_unique": "Each day and currency appears once",
    "effective_term_join": "Every purchase finds exactly one contract",
    "eligible_purchase_unique": "No purchase is counted twice",
    "exception_mix_coverage": "Every currency, category and kind of problem turns up each month",
    "fraud_reason_coverage": "Each review reason makes up at least 5% of reviews",
    "matched_monetary_identity": "Payments marked as matched really do match",
    "merchant_nullability": "Only transfers have no merchant",
    "quality_screens_populated": "Every day has a control limit",
    "reconciliation_unique": "Each purchase is still there once after the join",
    "resolved_date_consistency": "A review has an end date only if it's closed",
}

MODELS = [
    ("int_expected_settlements", "purchase", "Works out what should arrive, and when."),
    ("int_settlement_reconciliation", "purchase", "Compares that with what did arrive and flags every difference."),
    ("mart_daily_close", "day and currency", "Adds up each day, one currency at a time."),
    ("mart_exception_queue", "payment", "Lists the payments that broke a rule, in the order to look at them."),
    ("mart_merchant_health", "merchant, day and currency", "Shows whether one merchant keeps going wrong."),
    ("mart_payment_trace", "payment", "Puts everything known about a payment on one row."),
    ("mart_category_health", "category, day and currency", "Shows whether one kind of merchant is to blame."),
]
