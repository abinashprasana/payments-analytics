"""Presentation helpers for the Settlement Operations Workbench.

This module deliberately contains no analytical joins or aggregations.  It only
normalises values already returned by the canonical SQL query registry and
renders compact, accessible Streamlit components.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from html import escape
from pathlib import Path
from typing import Any, Iterable, Mapping

import pandas as pd
import streamlit as st

from scripts.tally import day_count, long_date


VIEW_LABELS: dict[str, str] = {
    "close": "Daily close",
    "exceptions": "Exceptions",
    "trace": "Payment trace",
    "catalog": "Metric catalog",
}
VALID_VIEWS = tuple(VIEW_LABELS)
DEFAULT_VIEW = "close"

PRIMARY_REASON_ORDER = (
    "missing",
    "currency_mismatch",
    "amount_mismatch",
    "fee_mismatch",
    "late",
    "disputed",
)

REASON_LABELS = {
    "missing": "Missing settlement",
    "late": "Late settlement",
    "currency_mismatch": "Currency mismatch",
    "amount_mismatch": "Amount mismatch",
    "fee_mismatch": "Fee mismatch",
    "disputed": "Disputed",
}
FLAGGED = {"missing": "Nothing arrived", "late": "Late", "disputed": "In dispute"}
RULE_LABELS = {
    "missing": "Arrived at all",
    "currency_mismatch": "Same currency",
    "amount_mismatch": "Same amount",
    "fee_mismatch": "Contract fee",
    "late": "On time",
    "disputed": "Undisputed",
}

APP_CSS = """
<style>
  /* Mirror of the token block in site/src/app/globals.css :root, so both
     surfaces read as one product. tests/test_ui_integrity.py catches drift.
     Colours, fonts, radii and widget borders are set in .streamlit/config.toml,
     which reaches widget internals that CSS cannot. */
  :root {
    --wb-sp-1: 4px;
    --wb-sp-2: 8px;
    --wb-sp-3: 12px;
    --wb-sp-4: 16px;
    --wb-sp-5: 24px;
    --wb-sp-6: 32px;
    --wb-sp-7: 48px;
    --wb-sp-8: 64px;
    --wb-fs-50: 0.8125rem;
    --wb-fs-75: 0.875rem;
    --wb-fs-100: 1rem;
    --wb-fs-200: 1.0625rem;
    --wb-fs-300: 1.25rem;
    --wb-fs-400: 1.5rem;
    --wb-fs-500: 1.875rem;
    --wb-fs-600: 2.375rem;
    --wb-radius-control: 4px;
    --wb-radius-panel: 6px;
    --wb-radius-pill: 999px;
    --wb-surface-sunken: #0f1117;
    --wb-surface-0: #14161d;
    --wb-surface-1: #1a1d25;
    --wb-surface-2: #1d2029;
    --wb-surface-3: #272b36;
    --wb-ink: #ecede9;
    --wb-ink-soft: #cfd2d3;
    --wb-muted: #a3a8b3;
    --wb-line: rgba(236, 237, 233, 0.14);
    --wb-line-strong: rgba(236, 237, 233, 0.34);
    --wb-matched: #7fb0ea;
    --wb-broken: #f47c66;
    --wb-attention: #ebcb52;
    --wb-display: "faculty-glyphic", Optima, Candara, sans-serif;
  }

  .stApp { background: var(--wb-surface-0) url("app/static/art/wool.webp") 0 0 / 420px; }
  header[data-testid="stHeader"] { background: transparent; }
  .block-container { max-width: 1240px; margin-inline: auto; padding: var(--wb-sp-5) var(--wb-sp-5) var(--wb-sp-8); }
  h1, h2, h3 { font-weight: 400 !important; line-height: 1.15; text-wrap: balance; }
  p, li, label { line-height: 1.55; }

  a:focus-visible, button:focus-visible, [role="button"]:focus-visible,
  input:focus-visible, textarea:focus-visible, label:has(input:focus-visible) {
    outline: 3px solid var(--wb-attention) !important;
    outline-offset: 2px;
    box-shadow: none;
  }
  .stButton > button, .stDownloadButton > button, .stLinkButton > a, .stFormSubmitButton > button { min-height: 44px; font-weight: 600; }
  /* Streamlit always writes white on the primary colour, and ours is pale. */
  button[data-testid*="rimary"], button[data-testid*="rimary"] * { color: var(--wb-surface-0) !important; }

  .wb-header {
    position: relative;
    display: grid;
    align-content: center;
    min-height: 148px;
    overflow: clip;
    padding: var(--wb-sp-4) 0;
    border-bottom: 1px solid var(--wb-line);
  }
  .wb-header::before {
    position: absolute;
    inset: 0 0 0 auto;
    width: min(62%, 700px);
    background: url("app/static/art/bundle-sm.webp") 100% 42% / cover;
    content: "";
    mask-image: linear-gradient(to right, transparent, #000 60%);
  }
  .wb-header > * { position: relative; }
  .wb-name { display: flex; align-items: center; gap: var(--wb-sp-4); }
  .wb-header h1 { margin: 0; padding: 0; font-size: clamp(var(--wb-fs-500), 4.4vw, 3.25rem); }
  .wb-meta { display: flex; flex-wrap: wrap; gap: 0 var(--wb-sp-4); max-width: 460px; margin-top: var(--wb-sp-2); color: var(--wb-muted); font-size: var(--wb-fs-75); }

  /* The view switch is a radio group underneath, so it keeps its keyboard keys.
     The open view is a notch cut into the rule, as on the walkthrough. */
  [data-testid="stElementContainer"]:has(> [data-testid="stRadio"]), [data-testid="stRadio"], [data-testid="stRadio"] > div { width: 100% !important; }
  div[role="radiogroup"] { gap: 0 var(--wb-sp-6); width: 100%; border-bottom: 1px solid var(--wb-line-strong); }
  [data-testid="stRadioOption"] { position: relative; display: flex; min-height: 48px; align-items: center; margin: 0; padding: 0; cursor: pointer; }
  [data-testid="stRadioOption"] > div > div:first-child:not([data-testid]) { display: none; }
  [data-testid="stRadioOption"] p { color: var(--wb-muted); font-size: var(--wb-fs-200); }
  [data-testid="stRadioOption"]:is(:hover, :has(input:checked)) p { color: var(--wb-ink); }
  [data-testid="stRadioOption"]::after {
    position: absolute;
    bottom: 0;
    left: 50%;
    width: 14px;
    height: 9px;
    background: var(--wb-ink);
    clip-path: polygon(0 100%, 22% 0, 78% 0, 100% 100%);
    content: "";
    transform: translateX(-50%) scaleY(0);
    transform-origin: bottom;
    transition: transform 240ms cubic-bezier(.2, .8, .2, 1);
  }
  [data-testid="stRadioOption"]:has(input:checked)::after { transform: translateX(-50%) scaleY(1); }

  .wb-section h2 { margin: 0; padding: var(--wb-sp-4) 0 var(--wb-sp-2); font-size: var(--wb-fs-600); }
  .wb-section { margin-bottom: var(--wb-sp-4); }
  .stApp [data-testid="stHeading"] h3 { padding-top: var(--wb-sp-6); font-size: var(--wb-fs-400); }
  .wb-section p { max-width: 68ch; margin: 0; color: var(--wb-muted); }

  .wb-state { display: grid; gap: var(--wb-sp-1); padding: var(--wb-sp-4) var(--wb-sp-5); background: var(--wb-surface-2); border-top: 4px solid var(--tone, var(--wb-muted)); }
  .wb-state strong { font-family: var(--wb-display); font-size: var(--wb-fs-500); font-weight: 400; line-height: 1.2; }
  .wb-state span { color: var(--wb-ink-soft); }
  [data-tone="matched"] { --tone: var(--wb-matched); }
  [data-tone="broken"] { --tone: var(--wb-broken); }
  [data-tone="attention"] { --tone: var(--wb-attention); }

  .wb-figures { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--wb-sp-5); margin: var(--wb-sp-5) 0 0; }
  .wb-figures dt, .wb-facts dt { color: var(--wb-muted); font-size: var(--wb-fs-75); font-weight: 400; }
  .wb-figures dd, .wb-facts dd { margin: 0; }
  .wb-figures dd { font-family: var(--wb-display); font-size: clamp(var(--wb-fs-500), 3.2vw, var(--wb-fs-600)); line-height: 1.25; }
  .wb-figures small, .wb-facts small { display: block; color: var(--wb-muted); font-family: "ibm-plex-sans", sans-serif; font-size: var(--wb-fs-75); line-height: 1.5; }
  .wb-facts { display: grid; margin-bottom: var(--wb-sp-5) !important; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: var(--wb-sp-4) var(--wb-sp-5); margin: 0; }
  .wb-facts dd { overflow-wrap: anywhere; font-size: var(--wb-fs-200); }

  .wb-verdict { display: grid; gap: var(--wb-sp-1); margin-bottom: var(--wb-sp-3); }
  .wb-verdict h3 { margin: 0; padding: 0; font-size: var(--wb-fs-600); }
  .wb-verdict p { margin: 0; color: var(--wb-ink-soft); font-size: var(--wb-fs-300); }

  .wb-rules { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: var(--wb-sp-3); margin: var(--wb-sp-3) 0 0; padding: 0; list-style: none; }
  .wb-rules li { display: grid; align-content: start; margin: 0; padding: var(--wb-sp-3) 0; border-top: 3px solid var(--tone, var(--wb-line-strong)); font-size: var(--wb-fs-75); }
  .wb-rules strong { font-size: var(--wb-fs-100); font-weight: 600; }
  .wb-rules span { color: var(--wb-muted); }
  .wb-rules [data-tone="broken"] span, .wb-rules [data-tone="attention"] span { color: var(--tone); font-weight: 600; }

  .wb-days { position: relative; height: 34px; margin: var(--wb-sp-4) 7px var(--wb-sp-2); }
  .wb-days::before { position: absolute; top: 16px; right: 0; left: 0; height: 2px; background: var(--wb-line-strong); content: ""; }
  .wb-days i { position: absolute; }
  .wb-days .run { top: 14px; height: 6px; background: var(--wb-ink-soft); }
  .wb-days .over { top: 14px; height: 6px; background: repeating-linear-gradient(90deg, var(--tone) 0 8px, transparent 8px 12px); }
  .wb-days .mark { top: 9px; width: 16px; height: 16px; margin-left: -8px; border-radius: 50%; background: var(--wb-ink); }
  .wb-days .due { top: 0; width: 0; height: 34px; margin-left: -1px; border-left: 3px dashed var(--wb-attention); }

  .wb-checks { display: flex; height: 58px; align-items: flex-start; justify-content: space-around; padding-inline: 2%; background: url("app/static/art/foil.webp") center / 100% 100%; }
  .wb-checks i { width: 14px; height: 34px; background: var(--wb-surface-0); clip-path: polygon(0 0, 100% 0, 80% 100%, 20% 100%); }
  .wb-checks i[data-status="fail"] { background: var(--wb-broken); }

  .wb-note { max-width: 80ch; color: var(--wb-muted); font-size: var(--wb-fs-75); }

  /* Same breakpoint as the site, so the two surfaces reflow together. */
  @media (max-width: 900px) {
    .block-container { padding-inline: var(--wb-sp-4); }
    .wb-figures { grid-template-columns: 1fr 1fr; }
    .wb-rules { grid-template-columns: repeat(3, minmax(0, 1fr)); }
    div[role="radiogroup"] { flex-wrap: nowrap !important; gap: var(--wb-sp-5); overflow-x: auto; scrollbar-width: none; }
    div[role="radiogroup"] > div { flex: 0 0 auto; }
  }
  @media (min-width: 901px) and (max-height: 820px) {
    .wb-header { min-height: 112px; padding: var(--wb-sp-3) 0; }
    .wb-section h2 { padding-top: var(--wb-sp-2); }
  }
  @media (max-width: 620px) {
    .wb-header::before { width: 100%; opacity: .28; }
    .wb-rules { grid-template-columns: 1fr 1fr; }
  }

  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
      scroll-behavior: auto !important;
      animation-duration: .01ms !important;
      transition-duration: .01ms !important;
    }
  }
</style>
"""


@dataclass(frozen=True)
class ScenarioOption:
    """Scenario metadata returned by the canonical scenario registry."""

    scenario_id: str
    name: str
    description: str
    close_date: date | None = None
    as_of_date: date | None = None
    default_currency: str | None = None
    is_default: bool = False


def apply_workbench_theme() -> None:
    """Mount the small CSS layer used by the workbench."""

    st.markdown(APP_CSS, unsafe_allow_html=True)


def scalar(value: Any, default: Any = None) -> Any:
    """Return a display-safe scalar from nullable dataframe values."""

    if value is None:
        return default
    try:
        if pd.isna(value):
            return default
    except (TypeError, ValueError):
        pass
    return value


def first_present(
    row: Mapping[str, Any], names: Iterable[str], default: Any = None
) -> Any:
    """Read the first populated alias in a SQL result row."""

    for name in names:
        if name in row:
            value = scalar(row[name])
            if value is not None:
                return value
    return default


def parse_date(value: Any) -> date | None:
    value = scalar(value)
    if value is None:
        return None
    try:
        return pd.Timestamp(value).date()
    except (TypeError, ValueError):
        return None


def to_decimal(value: Any) -> Decimal:
    value = scalar(value, 0)
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal(0)


def format_minor_units(value: Any, currency: str | None) -> str:
    """Format integer minor units without using floats."""

    minor_units = to_decimal(value).quantize(Decimal("1"))
    major_units = minor_units / Decimal(100)
    prefix = f"{currency} " if currency else ""
    return f"{prefix}{major_units:,.2f}"


def format_percent(value: Any, places: int = 1) -> str:
    percent = to_decimal(value)
    if abs(percent) <= 1:
        percent *= Decimal(100)
    return f"{percent:.{places}f}%"


def format_count(value: Any) -> str:
    return f"{int(to_decimal(value)):,}"


def normalise_reasons(value: Any, row: Mapping[str, Any] | None = None) -> list[str]:
    """Return stable exception tags without changing their SQL-defined meaning."""

    raw = scalar(value, "")
    if isinstance(raw, (list, tuple, set)):
        candidates = [str(item).strip() for item in raw]
    else:
        text = str(raw).replace("|", ",").replace(";", ",")
        candidates = [item.strip() for item in text.split(",")]

    reasons = [item for item in candidates if item]
    if not reasons and row is not None:
        for reason in PRIMARY_REASON_ORDER:
            flag_names = (f"is_{reason}", f"{reason}_flag", reason)
            if any(bool(first_present(row, (name,), False)) for name in flag_names):
                reasons.append(reason)

    # SQL owns the classification.  Sorting only keeps its display deterministic.
    order = {reason: index for index, reason in enumerate(PRIMARY_REASON_ORDER)}
    return sorted(dict.fromkeys(reasons), key=lambda reason: order.get(reason, 99))


def reason_label(reason: str) -> str:
    return REASON_LABELS.get(reason, reason.replace("_", " ").title())


def reason_tone(reason: str) -> str:
    """Late and disputed need attention; the other reasons are broken matches."""

    return "attention" if reason in {"late", "disputed"} else "broken"


def render_header(metadata: Mapping[str, Any]) -> None:
    version = first_present(metadata, ("dataset_version", "version"), "unversioned")
    build_sha = str(first_present(metadata, ("build_sha", "commit_sha", "sha"), "local"))
    st.markdown(
        '<div class="wb-header"><div class="wb-name">'
        '<img src="app/static/brand/settlement-gap-mark-animated.svg" alt="" width="48" height="48">'
        "<h1>Settlement workbench</h1></div>"
        '<div class="wb-meta" aria-label="Snapshot metadata">'
        f"<span>Synthetic demo snapshot</span><span>{escape(str(version))}</span>"
        f"<span>Build {escape(build_sha[:8])}</span></div></div>",
        unsafe_allow_html=True,
    )


def render_section(title: str, description: str) -> None:
    st.markdown(
        f'<div class="wb-section"><h2>{escape(title)}</h2><p>{escape(description)}</p></div>',
        unsafe_allow_html=True,
    )


def render_state(title: str, detail: str, tone: str) -> None:
    """The one-line answer for a close: needs work, too early, or clean."""

    st.markdown(
        f'<div class="wb-state" role="status" data-tone="{escape(tone)}">'
        f"<strong>{escape(title)}</strong><span>{escape(detail)}</span></div>",
        unsafe_allow_html=True,
    )


def render_facts(facts: Iterable[tuple[str, str, str]], css_class: str = "wb-facts") -> None:
    """Label, value and an optional note, in full. Nothing is truncated."""

    items = "".join(
        f"<div><dt>{escape(label)}</dt><dd>{escape(value)}"
        + (f"<small>{escape(note)}</small>" if note else "")
        + "</dd></div>"
        for label, value, note in facts
    )
    st.markdown(f'<dl class="{css_class}">{items}</dl>', unsafe_allow_html=True)


def render_rules(row: Mapping[str, Any], settled: bool) -> None:
    """Six rules, each with what SQL decided. Rules that need a settlement say so."""

    items = []
    for reason in PRIMARY_REASON_ORDER:
        flagged = bool(first_present(row, (f"is_{reason}",), False))
        needs_settlement = reason in {"currency_mismatch", "amount_mismatch", "fee_mismatch", "late"}
        verdict = FLAGGED.get(reason, "Broken") if flagged else "Not checked yet" if needs_settlement and not settled else "Passes"
        tone = f' data-tone="{reason_tone(reason)}"' if flagged else ""
        items.append(f"<li{tone}><strong>{escape(RULE_LABELS[reason])}</strong><span>{verdict}</span></li>")
    st.markdown(f'<ul class="wb-rules" aria-label="Rules checked">{"".join(items)}</ul>', unsafe_allow_html=True)


def render_deadline(row: Mapping[str, Any]) -> None:
    """Purchase, deadline and arrival on one line of days."""

    paid = parse_date(row.get("close_date"))
    due = parse_date(row.get("expected_settlement_date"))
    arrived = parse_date(row.get("actual_settlement_date"))
    as_of = parse_date(row.get("as_of_date"))
    if not (paid and due and as_of):
        return
    end = arrived or as_of
    span = max((max(due, end) - paid).days, 1)
    at = lambda day: f"{(day - paid).days / span * 100:.2f}%"  # noqa: E731
    parts = [f'<i class="run" style="left:0;width:{at(min(end, due))}"></i>']
    if end > due:
        width = f"{(end - due).days / span * 100:.2f}%"
        tone = "attention" if arrived else "broken"
        parts.append(f'<i class="over" data-tone="{tone}" style="left:{at(due)};width:{width}"></i>')
    parts.append(f'<i class="due" style="left:{at(due)}"></i><i class="mark" style="left:0"></i>')
    if arrived:
        parts.append(f'<i class="mark" style="left:{at(arrived)}"></i>')
    late = (end - due).days
    if arrived:
        arrival = ("Arrived", long_date(arrived), f"{day_count(late)} late" if late > 0 else "On time")
    else:
        arrival = ("Arrived", "Not yet", f"{day_count(late)} overdue on {long_date(as_of)}" if late > 0 else f"Not due on {long_date(as_of)}")
    st.markdown(f'<div class="wb-days" aria-hidden="true">{"".join(parts)}</div>', unsafe_allow_html=True)
    days = first_present(row, ("settlement_sla_days",), "")
    render_facts([("Paid", long_date(paid), ""), ("Due", long_date(due), f"{days}-day deadline in the contract"), arrival])


COMPONENTS = Path(__file__).resolve().parent / "components"


def _component(name: str, html: str) -> Any:
    return st.components.v2.component(
        f"settlement_{name}",
        html=html,
        css=(COMPONENTS / f"{name}.css").read_text(encoding="utf-8"),
        js=(COMPONENTS / f"{name}.js").read_text(encoding="utf-8"),
    )


def render_tally(record: Mapping[str, Any]) -> None:
    component = _component("tally", '<div class="wrap"><div class="tally"></div><button type="button"></button></div>')
    component(
        data={name: record[name] for name in ("outcome", "stock", "foil")},
        key=f"tally_{record['paymentId']}",
    )


def render_counters(piles: list[dict[str, Any]], key: str) -> str | None:
    """Draw the close as counters and return the payment a reader picked."""

    component = _component(
        "counters",
        '<div class="wrap"><div class="cloth"></div><output>Pick a coloured counter to trace its payment.</output></div>',
    )
    result = component(data={"piles": piles}, key=key, on_open_change=lambda: None)
    return getattr(result, "open", None)


def scenario_options(frame: pd.DataFrame) -> list[ScenarioOption]:
    """Convert the engine registry into typed presentation options."""

    options: list[ScenarioOption] = []
    for record in frame.to_dict(orient="records"):
        scenario_id = str(
            first_present(record, ("scenario_id", "id", "scenario"), "")
        ).strip()
        if not scenario_id:
            continue
        options.append(
            ScenarioOption(
                scenario_id=scenario_id,
                name=str(first_present(record, ("name", "label"), scenario_id)),
                description=str(
                    first_present(record, ("description", "summary"), "")
                ),
                close_date=parse_date(
                    first_present(record, ("close_date", "scenario_date", "date"))
                ),
                as_of_date=parse_date(
                    first_present(record, ("as_of_date", "snapshot_date"))
                ),
                default_currency=(
                    str(first_present(record, ("default_currency",), "")).strip()
                    or None
                ),
                is_default=bool(first_present(record, ("is_default", "default"), False)),
            )
        )
    return options


def default_scenario(options: Iterable[ScenarioOption]) -> str:
    materialised = list(options)
    selected = next((option for option in materialised if option.is_default), None)
    if selected:
        return selected.scenario_id
    normal = next(
        (
            option
            for option in materialised
            if "normal" in option.scenario_id.lower()
            or "normal" in option.name.lower()
        ),
        None,
    )
    return normal.scenario_id if normal else materialised[0].scenario_id


def render_disclosure(text: str) -> None:
    st.markdown(
        f'<div class="wb-disclosure">{escape(text)}</div>',
        unsafe_allow_html=True,
    )


def display_frame(frame: pd.DataFrame, columns: Iterable[str]) -> pd.DataFrame:
    """Select requested columns without inventing missing analytical values."""

    available = [column for column in columns if column in frame.columns]
    return frame.loc[:, available].copy()


def trace_money_table(row: Mapping[str, Any]) -> pd.DataFrame:
    """Format SQL-returned trace money without crossing currency boundaries."""

    expected_currency = str(
        first_present(row, ("transaction_currency", "currency"), "")
    )
    recorded_currency = str(first_present(row, ("settlement_currency",), ""))
    fields = (
        (
            "Amount paid",
            (
                "expected_gross_minor_units",
                "gross_minor_units",
                "transaction_minor_units",
            ),
            ("recorded_gross_minor_units",),
        ),
        (
            "Fee",
            ("expected_fee_minor_units", "term_fee_minor_units"),
            (
                "recorded_fee_minor_units",
                "processing_fee_minor_units",
                "processing_fee",
            ),
        ),
        (
            "Paid out after the fee",
            ("expected_settled_minor_units", "expected_net_minor_units"),
            (
                "recorded_settled_minor_units",
                "settled_minor_units",
                "settled_amount_minor_units",
            ),
        ),
    )
    records: list[dict[str, str]] = []
    for label, expected_aliases, recorded_aliases in fields:
        expected = first_present(row, expected_aliases)
        recorded = first_present(row, recorded_aliases)
        if expected is None and recorded is None:
            continue
        records.append(
            {
                "Measure": label,
                "Expected": (
                    format_minor_units(expected, expected_currency)
                    if expected is not None
                    else "Not available"
                ),
                "Recorded": (
                    format_minor_units(recorded, recorded_currency)
                    if recorded is not None
                    else "Missing"
                ),
            }
        )
    return pd.DataFrame.from_records(records)
