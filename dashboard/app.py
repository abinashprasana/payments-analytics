"""Settlement Operations Workbench.

The application is a task-oriented reader for the repository's canonical SQL
marts. Business rules stay in SQL; Pandas only formats and presents returned
rows.
"""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import date
from html import escape
from pathlib import Path
from typing import Any, Mapping

import altair as alt
import pandas as pd
import streamlit as st


PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))


def current_release() -> str:
    """Name the commit being served, or "local" outside a checkout."""

    named = os.getenv("BUILD_SHA") or os.getenv("GITHUB_SHA")
    if named:
        return named
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short=12", "HEAD"],
            cwd=PROJECT_DIR,
            check=True,
            capture_output=True,
            text=True,
            timeout=3,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "local"


# Streamlit Cloud loads a new release without restarting Python, so this file is new
# while the modules it imports are still the old ones. Drop those, so they load again.
RELEASE = current_release()
if getattr(sys, "_settlement_gap_release", None) != RELEASE:
    for module_name in list(sys.modules):
        if module_name.startswith(("dashboard.", "scripts.")):
            del sys.modules[module_name]
    sys._settlement_gap_release = RELEASE  # type: ignore[attr-defined]

from dashboard.workbench_ui import (  # noqa: E402
    DEFAULT_VIEW,
    PRIMARY_REASON_ORDER,
    VALID_VIEWS,
    VIEW_LABELS,
    apply_workbench_theme,
    default_scenario,
    display_frame,
    first_present,
    format_count,
    format_minor_units,
    format_percent,
    normalise_reasons,
    parse_date,
    reason_label,
    reason_tone,
    render_counters,
    render_deadline,
    render_facts,
    render_header,
    render_rules,
    render_section,
    render_state,
    render_tally,
    scalar,
    scenario_options,
    trace_money_table,
)
from scripts.tally import long_date, tally_record  # noqa: E402
from scripts.wording import METRICS, MODELS, QUALITY_CHECKS  # noqa: E402

try:
    from scripts.analytics_engine import AnalyticsEngine

    ENGINE_IMPORT_ERROR: Exception | None = None
except Exception as exc:  # pragma: no cover - actionable runtime state
    AnalyticsEngine = None  # type: ignore[assignment,misc]
    ENGINE_IMPORT_ERROR = exc


BRAND_ICON = str(
    PROJECT_DIR
    / "dashboard"
    / "static"
    / "brand"
    / "settlement-gap-tab.svg"
)
CASE_STUDY_URL = os.getenv(
    "CASE_STUDY_URL",
    "https://abinashprasana.github.io/payments-analytics/",
).strip()
REPOSITORY_URL = os.getenv(
    "REPOSITORY_URL",
    "https://github.com/abinashprasana/payments-analytics",
).strip()
# The hosted MCP server (docs/deployment.md). Set it to empty if the server is ever
# taken down, and the catalog shows how to run it locally instead.
MCP_PUBLIC_URL = os.getenv("MCP_PUBLIC_URL", "https://settlement-gap-mcp.onrender.com/mcp").strip()

st.set_page_config(
    page_title="Settlement Operations Workbench",
    page_icon=BRAND_ICON,
    layout="wide",
)
apply_workbench_theme()


def query_value(name: str, default: str = "") -> str:
    """Read one query-string value across Streamlit representations."""

    value = st.query_params.get(name, default)
    if isinstance(value, list):
        value = value[-1] if value else default
    return str(value).strip()


def update_location(**changes: str | None) -> None:
    """Update only the documented workbench deep-link parameters."""

    for name, value in changes.items():
        if name not in {"view", "scenario", "payment_id"}:
            continue
        if value is None or value == "":
            if name in st.query_params:
                del st.query_params[name]
        else:
            st.query_params[name] = value


def navigate_to_view(view: str, payment_id: str | None = None) -> None:
    """Keep the navigation widget and documented deep link in sync."""

    st.session_state["workbench_navigation"] = view
    update_location(view=view, payment_id=payment_id)


def navigation_changed() -> None:
    """Mirror a user-selected view into the deep-link contract."""

    view = str(st.session_state.get("workbench_navigation", DEFAULT_VIEW))
    payment_id = query_value("payment_id") if view == "trace" else None
    update_location(view=view, payment_id=payment_id)


def scenario_changed() -> None:
    """Make the scenario selector update the documented deep link."""

    scenario = str(st.session_state.get("workbench_scenario", ""))
    update_location(scenario=scenario, payment_id=None)


@st.cache_resource(show_spinner=False, max_entries=1)
def get_engine(release: str) -> Any:
    """Build the in-memory snapshot and SQL marts, once per release.

    Cached without its release, it would go on serving the previous one.
    """

    if AnalyticsEngine is None:
        raise RuntimeError("The canonical analytics engine could not be imported.")
    return AnalyticsEngine(repo_root=None, build_sha=release)


def engine_metadata(engine: Any) -> dict[str, Any]:
    """Read non-analytical build metadata exposed by the engine."""

    metadata: dict[str, Any] = {}
    for attribute_name in ("build_metadata", "metadata"):
        attribute = getattr(engine, attribute_name, None)
        if callable(attribute):
            try:
                attribute = attribute()
            except Exception:
                attribute = None
        if isinstance(attribute, Mapping):
            metadata.update(attribute)

    metadata.setdefault("dataset_version", os.getenv("DATASET_VERSION", "unversioned"))
    metadata.setdefault(
        "build_sha", os.getenv("GITHUB_SHA", os.getenv("BUILD_SHA", "local"))
    )
    metadata.setdefault("runtime_mode", "DuckDB · in-memory repository snapshot")
    return metadata


def run_query(
    engine: Any,
    query_id: str,
    params: Mapping[str, Any] | None = None,
    *,
    show_error: bool = True,
) -> pd.DataFrame:
    """Execute a registered query and expose a safe, useful error state."""

    clean_params = {
        key: value
        for key, value in dict(params or {}).items()
        if value is not None and value != ""
    }
    try:
        result = engine.query(query_id, clean_params)
    except Exception as exc:  # pragma: no cover - environment-dependent
        if show_error:
            st.error(
                f"The `{query_id}` SQL result is unavailable. "
                "The source snapshot was not changed."
            )
            with st.expander("Technical detail"):
                st.code(f"{type(exc).__name__}: {exc}", language="text")
        return pd.DataFrame()
    if not isinstance(result, pd.DataFrame):
        if show_error:
            st.error(f"The `{query_id}` query returned an unsupported result type.")
        return pd.DataFrame()
    return result.copy()


def canonical_view() -> str:
    requested = query_value("view", DEFAULT_VIEW).lower()
    selected = requested if requested in VALID_VIEWS else DEFAULT_VIEW
    if requested != selected or query_value("view") != selected:
        update_location(view=selected, payment_id=None)
    return selected


def render_history(history: pd.DataFrame, as_of_date: str) -> None:
    """Exception rate for the days around the close, against its control limit."""

    if history.empty:
        return
    history = history.loc[
        pd.to_datetime(history["close_date"]) <= pd.Timestamp(as_of_date)
    ].copy()
    history["State"] = "Within the limit"
    history.loc[history["breached"].astype(bool), "State"] = "Over the limit"
    history.loc[history["awaiting_count"].fillna(0) > 0, "State"] = "Still settling"

    st.subheader("Is this day unusual?")
    st.caption(
        "The share of payments that broke a rule each day, two weeks either side. The dashed "
        "line is the most an ordinary day should reach, judging by the 120 days before it."
    )
    dates = alt.X("close_date:T", title=None, axis=alt.Axis(format="%-d %b", grid=False, tickCount=8))
    rate = alt.Y("exception_rate:Q", title=None, axis=alt.Axis(format=".0%", tickCount=5), scale=alt.Scale(zero=True))
    base = alt.Chart(history)
    limit = base.mark_line(strokeDash=[6, 4], strokeWidth=2, color="#A3A8B3", interpolate="step-after").encode(
        x=dates, y=alt.Y("control_limit_upper:Q", title=None)
    )
    line = base.mark_line(strokeWidth=2, color="#ECEDE9").encode(x=dates, y=rate)
    states = ["Within the limit", "Over the limit", "Still settling"]
    points = base.mark_point(size=130, filled=True, opacity=1, stroke="#14161D", strokeWidth=2).encode(
        x=dates,
        y=rate,
        color=alt.Color("State:N", scale=alt.Scale(domain=states, range=["#ECEDE9", "#F47C66", "#A3A8B3"]), legend=alt.Legend(orient="top", title=None)),
        shape=alt.Shape("State:N", scale=alt.Scale(domain=states, range=["circle", "diamond", "square"]), legend=alt.Legend(orient="top", title=None)),
        tooltip=[
            alt.Tooltip("close_date:T", title="Close", format="%-d %b %Y"),
            alt.Tooltip("exception_rate:Q", title="With an exception", format=".1%"),
            alt.Tooltip("control_limit_upper:Q", title="Control limit", format=".1%"),
            alt.Tooltip("exception_count:Q", title="Payments"),
            alt.Tooltip("State:N"),
        ],
    )
    chosen = base.transform_filter("datum.is_scenario_close")
    ring = chosen.mark_point(size=480, filled=False, stroke="#ECEDE9", strokeWidth=2).encode(x=dates, y=rate)
    label = chosen.mark_text(dy=-24, color="#ECEDE9", fontSize=13, text="This close").encode(x=dates, y=rate)
    st.altair_chart((limit + line + ring + points + label).properties(height=280, background="transparent"), width="stretch")
    with st.expander("Show these days as a table"):
        st.dataframe(
            history[["close_date", "eligible_count", "exception_count", "exception_rate", "control_limit_upper", "State"]],
            width="stretch",
            hide_index=True,
            column_config={
                "close_date": st.column_config.DateColumn("Close", format="D MMM YYYY"),
                "eligible_count": "Payments",
                "exception_count": "With an exception",
                "exception_rate": st.column_config.NumberColumn("Share", format="percent"),
                "control_limit_upper": st.column_config.NumberColumn("Control limit", format="percent"),
            },
        )


def close_piles(row: Mapping[str, Any], queue: pd.DataFrame) -> list[dict[str, Any]]:
    """Sort the queue's rows into one pile per primary reason, plus the rest."""

    by_reason: dict[str, list[dict[str, str]]] = {}
    pending_but_flagged = 0
    for record in queue.to_dict(orient="records"):
        reason = str(record["primary_reason"])
        note = (
            f"{record['merchant_category']}, "
            f"{format_minor_units(record['gross_minor_units'], record['currency'])}"
        )
        by_reason.setdefault(reason, []).append({"id": str(record["payment_id"]), "note": note})
        if parse_date(record["actual_settlement_date"]) is None and reason != "missing":
            pending_but_flagged += 1
    piles = [
        {"label": reason_label(reason), "tone": reason_tone(reason), "count": len(items), "items": items}
        for reason, items in sorted(by_reason.items(), key=lambda pile: -len(pile[1]))
    ]
    awaiting = int(scalar(row.get("awaiting_count"), 0)) - pending_but_flagged
    clean = int(row["eligible_count"]) - len(queue) - awaiting
    if awaiting > 0:
        piles.append({"label": "Not due yet", "tone": "awaiting", "count": awaiting})
    if clean > 0:
        piles.append({"label": "No exception", "tone": "plain", "count": clean})
    return piles


def render_close_view(engine: Any, params: Mapping[str, Any], scenario_id: str) -> None:
    close_frame = run_query(engine, "close_summary", params)
    if close_frame.empty:
        st.info("There's no close for this scenario.")
        return
    row = close_frame.iloc[-1].to_dict()
    currency = str(row["currency"])
    eligible = int(scalar(row["eligible_count"], 0))
    exceptions = int(scalar(row["exception_count"], 0))
    awaiting = int(scalar(row.get("awaiting_count"), 0))
    overdue = scalar(row["overdue_minor_units"], 0)
    fee_delta = scalar(row["fee_delta_minor_units"], 0)

    render_section(
        "How the day closed",
        f"{format_count(eligible)} {currency} purchases from {long_date(row['close_date'])}, "
        f"checked against what had settled by {long_date(params['as_of_date'])}.",
    )
    history = run_query(engine, "close_history", {name: params[name] for name in ("scenario", "as_of_date")})
    this_day = history.loc[history["is_scenario_close"].astype(bool)] if not history.empty else history
    unusual = bool(this_day["breached"].iloc[0]) if len(this_day) else True
    # Waiting is not the same as matching, so an early read never looks clean.
    if exceptions:
        if awaiting:
            context = f"{format_count(awaiting)} more aren't due yet."
        elif unusual:
            context = "That's more than an ordinary day should have."
        else:
            context = "That's normal for a day this size."
        render_state(
            f"{format_count(exceptions)} payments need work",
            f"Each one broke at least one rule. {context}",
            "broken" if unusual else "attention",
        )
    elif awaiting:
        render_state(
            "Too early to call",
            f"{format_count(awaiting)} of {format_count(eligible)} payments aren't due yet, so there's nothing to judge.",
            "waiting",
        )
    else:
        render_state("This close is clean", "Every payment arrived and nothing broke a rule.", "matched")

    render_facts(
        [
            ("Settlement coverage", format_percent(row["coverage_rate"]), f"{format_count(row['matched_count'])} of {format_count(eligible)} have the right amount and currency"),
            ("Exceptions", format_count(exceptions), "Payments that broke a rule"),
            ("Overdue value", format_minor_units(overdue, currency), "Came in late, or never came"),
            ("Fee delta", format_minor_units(fee_delta, currency), "What was charged minus what was agreed"),
        ],
        "wb-figures",
    )

    st.subheader("Every payment from the day")
    queue = run_query(engine, "exception_queue", params)
    picked = render_counters(close_piles(row, queue), key=f"counters_{scenario_id}")
    if picked:
        # The view switch already exists in this run, so its state is set on the next one.
        update_location(view="trace", payment_id=str(picked))
        st.rerun()
    if exceptions:
        st.button(
            "Work through the exceptions",
            type="primary",
            on_click=navigate_to_view,
            args=("exceptions",),
            key="investigate_close",
        )

    render_history(history, params["as_of_date"])

    with st.expander("Where these numbers come from"):
        st.markdown(
            "Queries `close_summary`, `exception_queue` and `close_history`, from the models "
            "`mart_daily_close`, `mart_exception_queue` and `mart_quality_screens`. "
            "One row per processing date and currency."
        )
        st.code(
            "population = completed merchant purchases\n"
            "match      = settlement present\n"
            "             AND settlement.currency = payment.currency\n"
            "             AND abs(gross - settled_amount - processing_fee) <= 0.01\n"
            "sla_breach = missing past the deadline OR settled after it",
            language="text",
        )


def queue_reason_set(frame: pd.DataFrame) -> list[str]:
    reasons: set[str] = set()
    if "exception_reasons" in frame.columns:
        for value in frame["exception_reasons"].tolist():
            reasons.update(normalise_reasons(value))
    elif "primary_reason" in frame.columns:
        reasons.update(frame["primary_reason"].dropna().astype(str).tolist())
    order = {reason: index for index, reason in enumerate(PRIMARY_REASON_ORDER)}
    return sorted(reasons, key=lambda reason: order.get(reason, 99))


def session_reviews() -> dict[str, dict[str, str]]:
    if "settlement_review_state" not in st.session_state:
        st.session_state["settlement_review_state"] = {}
    return st.session_state["settlement_review_state"]


def clear_session_review(payment_id: str) -> None:
    """Clear one review and its widget drafts before the app reruns."""

    session_reviews().pop(payment_id, None)
    for widget_key in list(st.session_state):
        if (
            widget_key.startswith(("review_status_", "review_note_"))
            and widget_key.endswith(f"_{payment_id}")
        ):
            del st.session_state[widget_key]


def reset_session_reviews() -> None:
    """Reset all browser-session review data and draft widgets."""

    st.session_state["settlement_review_state"] = {}
    for widget_key in list(st.session_state):
        if widget_key.startswith(("review_status_", "review_note_")):
            del st.session_state[widget_key]
    # A fresh widget identity prevents the browser from replaying the old form
    # value into the rerun after the session data has been cleared.
    st.session_state["review_widget_generation"] = (
        int(st.session_state.get("review_widget_generation", 0)) + 1
    )
    st.session_state["review_reset_notice"] = True


def render_review_panel(payment_id: str) -> None:
    reviews = session_reviews()
    existing = reviews.get(payment_id, {})
    generation = int(st.session_state.get("review_widget_generation", 0))
    status_key = f"review_status_{generation}_{payment_id}"
    note_key = f"review_note_{generation}_{payment_id}"
    st.caption(
        "Your status and notes stay in this browser session. They never touch the data, "
        "and nothing here acts on a real payment."
    )
    with st.form(f"review_{payment_id}", border=True):
        status_options = [
            "Unreviewed",
            "Investigating",
            "Needs evidence",
            "Resolved in demo",
        ]
        current_status = existing.get("status", status_options[0])
        status = st.selectbox(
            "Session review status",
            status_options,
            index=(
                status_options.index(current_status)
                if current_status in status_options
                else 0
            ),
            key=status_key,
        )
        notes = st.text_area(
            "Session note",
            value=existing.get("notes", ""),
            placeholder="What did you check? This clears when the session ends.",
            max_chars=600,
            key=note_key,
        )
        if st.form_submit_button("Save session note", type="primary"):
            reviews[payment_id] = {"status": status, "notes": notes.strip()}
            st.success("Saved for this session only.")
    clear, reset = st.columns(2)
    if payment_id in reviews:
        clear.button(
            "Clear this session review",
            key=f"clear_{payment_id}",
            width="stretch",
            on_click=clear_session_review,
            args=(payment_id,),
        )
    reset.button(
        "Reset session-only reviews",
        width="stretch",
        on_click=reset_session_reviews,
        key="reset_session_reviews",
    )
    if st.session_state.pop("review_reset_notice", False):
        st.success("Session review state cleared.")


def apply_queue_display_filters(
    frame: pd.DataFrame,
    reasons: list[str],
    merchant_search: str,
) -> pd.DataFrame:
    """Apply presentation filters to already classified SQL rows."""

    filtered = frame.copy()
    if reasons:
        selected = set(reasons)
        if "exception_reasons" in filtered.columns:
            mask = filtered["exception_reasons"].map(
                lambda value: bool(selected.intersection(normalise_reasons(value)))
            )
            filtered = filtered.loc[mask]
        elif "primary_reason" in filtered.columns:
            filtered = filtered.loc[filtered["primary_reason"].isin(reasons)]
    search = merchant_search.strip().casefold()
    if search:
        search_columns = [
            column
            for column in ("merchant_name", "merchant_category", "payment_id")
            if column in filtered.columns
        ]
        if search_columns:
            mask = pd.Series(False, index=filtered.index)
            for column in search_columns:
                mask |= filtered[column].astype(str).str.casefold().str.contains(
                    search, regex=False
                )
            filtered = filtered.loc[mask]
    return filtered


def sort_queue_for_display(frame: pd.DataFrame, choice: str) -> pd.DataFrame:
    """Sort rows already classified by SQL without recomputing priority."""

    sort_contract = {
        "Oldest purchase first": ("transaction_date", True),
        "Most overdue first": ("days_overdue", False),
        "Largest gross first": ("gross_minor_units", False),
    }
    column_and_direction = sort_contract.get(choice)
    if column_and_direction is None:
        return frame
    column, ascending = column_and_direction
    if column not in frame.columns:
        return frame
    return frame.sort_values(
        column,
        ascending=ascending,
        kind="stable",
        na_position="last",
    )


def render_exceptions_view(
    engine: Any,
    params: Mapping[str, Any],
    scenario_id: str,
) -> None:
    render_section(
        "Exception queue",
        "Every payment that broke a rule, in the order to work through them. Pick a reason to "
        "narrow the list, or tick a row to open that payment.",
    )
    queue = run_query(engine, "exception_queue", params)
    if queue.empty:
        st.info(f"Nothing had broken a rule by {long_date(params['as_of_date'])}.")
        return

    all_reasons = queue_reason_set(queue)
    reason_filter_key = f"exception_reason_filter_{scenario_id}"
    stored_reasons = st.session_state.get(reason_filter_key, [])
    if any(reason not in all_reasons for reason in stored_reasons):
        st.session_state[reason_filter_key] = [
            reason for reason in stored_reasons if reason in all_reasons
        ]
    selected_reasons = st.pills(
        "Exception reasons",
        options=all_reasons,
        format_func=reason_label,
        selection_mode="multi",
        key=reason_filter_key,
    )
    filter_columns = st.columns(2)
    with filter_columns[0]:
        merchant_search = st.text_input(
            "Merchant or payment",
            placeholder="Name, category or payment ID",
            key=f"exception_text_filter_{scenario_id}",
        )
    with filter_columns[1]:
        sort_choice = st.selectbox(
            "Sort queue by",
            (
                "SQL priority",
                "Oldest purchase first",
                "Most overdue first",
                "Largest gross first",
            ),
            key=f"exception_sort_{scenario_id}",
        )
    filtered = apply_queue_display_filters(
        queue, selected_reasons, merchant_search
    )
    filtered = sort_queue_for_display(filtered, sort_choice)
    st.caption(
        f"Showing {len(filtered):,} of {len(queue):,} payments."
    )

    if filtered.empty:
        st.info("Nothing matches those filters. Clear them to see the queue again.")
        return

    evidence = filtered.copy()
    if "exception_reasons" in evidence.columns:
        evidence["exception_reasons"] = evidence["exception_reasons"].map(
            lambda value: " · ".join(
                reason_label(reason) for reason in normalise_reasons(value)
            )
        )
    if "primary_reason" in evidence.columns:
        evidence["primary_reason"] = evidence["primary_reason"].map(
            lambda value: reason_label(str(scalar(value, "")))
        )
    if "gross_minor_units" in evidence.columns:
        evidence["gross"] = evidence.apply(
            lambda row: format_minor_units(
                row["gross_minor_units"], scalar(row.get("currency"), "")
            ),
            axis=1,
        )

    shown = display_frame(
        evidence,
        (
            "payment_id",
            "transaction_date",
            "gross",
            "merchant_name",
            "merchant_category",
            "exception_reasons",
            "days_overdue",
            "expected_settlement_date",
        ),
    )
    if "payment_id" not in filtered.columns:
        st.error("The exception queue did not return a payment_id column.")
        return
    # A new filter or sort is a new list, so an old row choice must not carry over.
    list_key = f"queue_{scenario_id}_{hash((tuple(selected_reasons), merchant_search, sort_choice))}"
    choice = st.dataframe(
        shown,
        width="stretch",
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        key=list_key,
        column_config={
            "payment_id": st.column_config.TextColumn("Payment ID"),
            "transaction_date": st.column_config.DateColumn("Paid", format="D MMM YYYY"),
            "gross": st.column_config.TextColumn("Amount"),
            "merchant_name": st.column_config.TextColumn("Merchant"),
            "merchant_category": st.column_config.TextColumn("Category"),
            "exception_reasons": st.column_config.TextColumn(
                "Broken rules"
            ),
            "days_overdue": st.column_config.NumberColumn(
                "Days overdue", format="%d"
            ),
            "expected_settlement_date": st.column_config.DateColumn("Due", format="D MMM YYYY"),
        },
    )

    payment_ids = filtered["payment_id"].astype(str).tolist()
    rows = choice.selection.rows
    chosen_payment = payment_ids[rows[0]] if rows and rows[0] < len(payment_ids) else payment_ids[0]
    st.caption(
        f"Selected: payment {chosen_payment}." if rows
        else f"Tick a row to choose one. For now this opens the first, {chosen_payment}."
    )
    trace_column, export_column = st.columns(2)
    trace_column.button(
        "Open payment trace",
        type="primary",
        width="stretch",
        on_click=navigate_to_view,
        args=("trace", chosen_payment),
        key=f"open_payment_trace_{scenario_id}",
    )
    export_column.download_button(
        "Export filtered evidence",
        data=filtered.to_csv(index=False).encode("utf-8"),
        file_name=f"settlement-exceptions-{scenario_id}.csv",
        mime="text/csv",
        width="stretch",
        key=f"export_exception_evidence_{scenario_id}",
    )

    with st.expander(f"Review notes for payment {chosen_payment}"):
        render_review_panel(chosen_payment)

    with st.expander("Where these numbers come from"):
        st.markdown(
            "**Query ID:** `exception_queue`  \n"
            "**Source model:** `mart_exception_queue`  \n"
            "**Grain:** one completed merchant purchase with at least one flag"
        )
        st.code(
            "independent flags = missing, currency, amount, fee, late, disputed\n"
            "primary order = missing > currency > amount > fee > late > disputed",
            language="text",
        )


def trace_payment_id(
    engine: Any,
    params: Mapping[str, Any],
    requested: str,
) -> tuple[str, pd.DataFrame]:
    if requested:
        trace = run_query(
            engine,
            "payment_trace",
            {**params, "payment_id": requested},
            show_error=False,
        )
        if not trace.empty:
            return requested, trace

    queue = run_query(engine, "exception_queue", params, show_error=False)
    if queue.empty or "payment_id" not in queue.columns:
        return requested, pd.DataFrame()
    fallback = str(queue["payment_id"].dropna().astype(str).iloc[0])
    trace = run_query(
        engine,
        "payment_trace",
        {**params, "payment_id": fallback},
        show_error=False,
    )
    return fallback, trace


def render_trace_view(
    engine: Any,
    params: Mapping[str, Any],
    requested_payment_id: str,
) -> None:
    render_section(
        "Payment trace",
        "What should have arrived is on top. What was recorded is below.",
    )
    payment_id, trace = trace_payment_id(engine, params, requested_payment_id)
    if trace.empty:
        st.info("No payment had broken a rule by this date, so there's nothing to trace.")
        return
    if payment_id != requested_payment_id:
        if requested_payment_id:
            st.warning(
                f"Payment `{requested_payment_id}` isn't part of this scenario. "
                f"Showing `{payment_id}` instead."
            )
        update_location(payment_id=payment_id)

    row = trace.iloc[0].to_dict()
    record = tally_record(row)
    settled = record["foil"] is not None
    label = {"matched": "Matched", "awaiting": "Not due yet"}.get(record["outcome"]) or reason_label(record["outcome"])
    st.markdown(
        f'<div class="wb-verdict"><h3>{escape(payment_id)}: {escape(label)}</h3>'
        f"<p>{escape(record['sentence'])}</p></div>",
        unsafe_allow_html=True,
    )
    render_tally(record)
    render_rules(row, settled)

    st.subheader("Against the deadline")
    render_deadline(row)

    st.subheader("Expected and recorded")
    st.table(trace_money_table(row).set_index("Measure"))
    st.caption("On the stick, the amount is on the left and the fee on the right. A deep cut is five, a shallow one is one.")

    st.subheader("The record")
    since = long_date(row["term_valid_from"])
    until = parse_date(row.get("term_valid_to"))
    render_facts(
        [
            ("Merchant", str(first_present(row, ("merchant_name",), "Not linked")), record["merchantCategory"]),
            ("Contract fee", format_percent(int(row["fee_rate_bps"]) / 10_000, places=2), f"Since {since}" + (f", until {long_date(until)}" if until else "")),
            ("Account", str(first_present(row, ("account_id",), "Not linked")), ""),
            ("Settlement", str(first_present(row, ("settlement_id",), "None recorded")), str(first_present(row, ("settlement_status",), ""))),
            ("Linked review", str(first_present(row, ("fraud_reason",), "None")), ""),
        ]
    )

    with st.expander("Where this comes from"):
        st.markdown(
            f"Query `{row['lineage_query_id']}`, rules from `{row['lineage_model']}`. Each rule is "
            "checked on its own. When several break, the queue sorts by the first of: missing, "
            "currency, amount, fee, late, disputed."
        )
        st.dataframe(trace, width="stretch", hide_index=True)
    with st.expander("Review notes", expanded=True):
        render_review_panel(payment_id)
    st.button(
        "Back to exception queue",
        on_click=navigate_to_view,
        args=("exceptions",),
    )


def render_catalog_view(engine: Any, metadata: Mapping[str, Any]) -> None:
    render_section(
        "Metric and model catalog",
        "What each number means, where it comes from, and whether the data behind it holds up.",
    )

    quality = run_query(engine, "quality_results", {})
    if quality.empty:
        st.info("Data-quality results are unavailable.")
    else:
        passed = int((quality["status"] == "pass").sum())
        st.subheader(f"{passed} of {len(quality)} quality checks pass")
        cuts = "".join(f'<i data-status="{escape(str(status))}"></i>' for status in quality["status"])
        st.markdown(f'<div class="wb-checks" aria-hidden="true">{cuts}</div>', unsafe_allow_html=True)

    st.subheader("Which version this is")
    metadata_rows = pd.DataFrame(
        {
            "Field": [
                "Dataset version",
                "As-of date",
                "Commit SHA",
                "Runtime mode",
                "Snapshot",
            ],
            "Value": [
                first_present(
                    metadata, ("dataset_version", "version"), "Unavailable"
                ),
                first_present(metadata, ("as_of_date", "as_of"), "Unavailable"),
                first_present(
                    metadata,
                    ("build_sha", "commit_sha", "sha"),
                    "local",
                ),
                first_present(
                    metadata,
                    ("runtime_mode", "runtime"),
                    "DuckDB in-memory",
                ),
                "Synthetic demo snapshot",
            ],
        }
    )
    st.dataframe(metadata_rows, width="stretch", hide_index=True)

    st.subheader("What the numbers mean")
    metrics = run_query(engine, "catalog_metrics", {})
    if metrics.empty:
        st.info("Metric catalog rows are unavailable.")
    else:
        # A table rather than a grid, so every definition wraps and stays readable.
        st.table(
            pd.DataFrame(
                [
                    {
                        "Metric": row["name"],
                        "What it means": METRICS[row["metric_id"]]["definition"],
                        "Counts": METRICS[row["metric_id"]]["population"],
                        "One row per": METRICS[row["metric_id"]]["grain"],
                        "SQL model": row["sql_model"],
                    }
                    for row in metrics.to_dict(orient="records")
                ]
            )
            .set_index("Metric")
        )

    st.subheader("SQL models, in the order they run")
    grains = pd.DataFrame(
        [(name, purpose, grain) for name, grain, purpose in MODELS],
        columns=["SQL model", "What it does", "One row per"],
    )
    st.table(grains.set_index("SQL model"))

    if not quality.empty:
        with st.expander("Show every quality check"):
            st.dataframe(
                display_frame(
                    quality.assign(label=quality["check_id"].map(QUALITY_CHECKS)),
                    ("label", "status", "checked_rows", "failing_rows"),
                ),
                width="stretch",
                hide_index=True,
                column_config={
                    "label": st.column_config.TextColumn("Check", width="large"),
                    "status": "Result",
                    "checked_rows": st.column_config.NumberColumn("Rows checked", format="localized"),
                    "failing_rows": "Rows failing",
                },
            )

    with st.expander("Ask Claude about this snapshot (MCP)"):
        st.markdown(
            "Claude can use the same queries through a read-only MCP server. It can list "
            "them, run one or trace a payment. It can't write its own SQL, and every "
            "call is logged."
        )
        if MCP_PUBLIC_URL:
            st.code(MCP_PUBLIC_URL, language=None)
            st.caption(
                "This runs on a free server that sleeps when nobody uses it, so the first "
                "call can take up to a minute. In Claude, open Settings, Connectors, Add "
                "custom connector, and paste the address. If connecting fails, open the address "
                "in your browser, wait for the page to load, then connect again."
            )
        else:
            st.code("claude mcp add settlement-gap -- uv --directory ./mcp_server run settlement-gap-mcp", language=None)
            st.caption(
                "It runs on your own machine. Clone the repository, install uv, then run "
                "this from the project folder. The README covers Claude Desktop."
            )

    st.caption(
        "The data is generated. There are no real payments or people in it. "
        "Streamlit Community Cloud may ask you to wake this app after a quiet spell, and "
        "it comes back with the same data."
    )


if ENGINE_IMPORT_ERROR is not None:
    st.error(
        "The workbench cannot start because the canonical analytics engine is unavailable."
    )
    st.code(
        f"{type(ENGINE_IMPORT_ERROR).__name__}: {ENGINE_IMPORT_ERROR}",
        language="text",
    )
    st.stop()

try:
    with st.spinner("Building the synthetic settlement snapshot"):
        analytics = get_engine(RELEASE)
except Exception as exc:  # pragma: no cover - deployment-dependent
    st.error(
        "The workbench could not build its in-memory SQL snapshot. "
        "No source data was changed."
    )
    st.code(f"{type(exc).__name__}: {exc}", language="text")
    st.stop()

registry = run_query(analytics, "scenario_options", {})
options = scenario_options(registry)
if not options:
    st.error("The versioned scenario registry did not return any supported scenarios.")
    st.stop()

default_scenario_id = default_scenario(options)
valid_scenario_ids = {option.scenario_id for option in options}
requested_scenario = query_value("scenario", default_scenario_id)
selected_scenario_id = (
    requested_scenario
    if requested_scenario in valid_scenario_ids
    else default_scenario_id
)
if (
    requested_scenario != selected_scenario_id
    or query_value("scenario") != selected_scenario_id
):
    update_location(scenario=selected_scenario_id, payment_id=None)

option_by_id = {option.scenario_id: option for option in options}
# Streamlit forgets a widget's value once a view stops drawing it. Touching the
# value on every run keeps filters and dates when a reader comes back.
for state_key in list(st.session_state):
    if str(state_key).startswith(("exception_reason_filter_", "exception_text_filter_", "exception_sort_", "workbench_as_of_")):
        st.session_state[state_key] = st.session_state[state_key]
selected_scenario = option_by_id[selected_scenario_id]
metadata = engine_metadata(analytics)
default_as_of_date = (
    selected_scenario.as_of_date
    or parse_date(first_present(metadata, ("as_of_date", "as_of")))
    or selected_scenario.close_date
    or date.today()
)
as_of_state_key = f"workbench_as_of_{selected_scenario_id}"
if as_of_state_key not in st.session_state:
    st.session_state[as_of_state_key] = default_as_of_date
selected_as_of = parse_date(
    st.session_state[as_of_state_key]
) or default_as_of_date
snapshot_date = parse_date(metadata.get("as_of_date")) or default_as_of_date
metadata["as_of_date"] = selected_as_of.isoformat()

render_header(metadata)

active_view = canonical_view()
if st.session_state.get("workbench_navigation") != active_view:
    st.session_state["workbench_navigation"] = active_view
st.radio(
    "Workbench view",
    options=list(VALID_VIEWS),
    format_func=lambda view: VIEW_LABELS[view],
    horizontal=True,
    label_visibility="collapsed",
    key="workbench_navigation",
    on_change=navigation_changed,
)

if active_view != "catalog":
    scenario_column, date_column = st.columns([2, 1])
    if st.session_state.get("workbench_scenario") != selected_scenario_id:
        st.session_state["workbench_scenario"] = selected_scenario_id
    scenario_column.selectbox(
        "Synthetic scenario",
        options=list(option_by_id),
        format_func=lambda scenario_id: option_by_id[scenario_id].name,
        help="Four days I scripted in data/scenarios.json. None of them really happened.",
        key="workbench_scenario",
        on_change=scenario_changed,
    )
    selected_as_of = date_column.date_input(
        "As-of date",
        key=as_of_state_key,
        min_value=selected_scenario.close_date,
        max_value=snapshot_date,
        format="DD/MM/YYYY",
        help="See the day as it stood on this date. The data itself doesn't change.",
    )
    st.caption(selected_scenario.description)

params = {
    "scenario": selected_scenario_id,
    "currency": selected_scenario.default_currency,
    "as_of_date": selected_as_of.isoformat(),
}

if active_view == "close":
    render_close_view(analytics, params, selected_scenario_id)
elif active_view == "exceptions":
    render_exceptions_view(analytics, params, selected_scenario_id)
elif active_view == "trace":
    render_trace_view(analytics, params, query_value("payment_id"))
elif active_view == "catalog":
    render_catalog_view(analytics, metadata)

st.divider()
st.caption("Nothing you do here changes the data.")
walkthrough, repository, _ = st.columns([1, 1, 2])
walkthrough.link_button("Read the walkthrough", CASE_STUDY_URL, width="stretch")
repository.link_button("See the SQL", REPOSITORY_URL, width="stretch")
