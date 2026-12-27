"""Static and AppTest checks for the Settlement Operations Workbench UI."""

from __future__ import annotations

import re
import sys
import unittest
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path
from typing import Any
from unittest import mock

from streamlit.testing.v1 import AppTest


PROJECT_DIR = Path(__file__).resolve().parents[1]
APP_PATH = PROJECT_DIR / "dashboard" / "app.py"
UI_PATH = PROJECT_DIR / "dashboard" / "workbench_ui.py"
BRAND_DIR = PROJECT_DIR / "dashboard" / "static" / "brand"


def new_app(**query_params: str) -> AppTest:
    app = AppTest.from_file(str(APP_PATH), default_timeout=120)
    app.query_params.update(query_params)
    return app.run(timeout=120)


def location(app: AppTest, name: str) -> str:
    """One deep-link value. Older Streamlit releases return it as a list."""
    value = app.query_params[name]
    return value[0] if isinstance(value, list) else value


def by_label(elements: Any, label: str) -> Any:
    return next(element for element in elements if element.label == label)


class WorkbenchStaticContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app_source = APP_PATH.read_text(encoding="utf-8")
        cls.ui_source = UI_PATH.read_text(encoding="utf-8")

    def test_only_the_four_task_oriented_views_are_exposed(self) -> None:
        for view in ("close", "exceptions", "trace", "catalog"):
            self.assertIn(f'"{view}"', self.ui_source)
        for legacy in ('"overview"', '"risk"', '"retention"', '"model"'):
            self.assertNotIn(legacy, self.app_source)
            self.assertNotIn(legacy, self.ui_source)

    def test_application_has_no_pandas_business_logic_or_arbitrary_sql(self) -> None:
        for blocked in (
            ".merge(",
            "pd.merge(",
            ".groupby(",
            ".pivot(",
            ".pivot_table(",
            ".agg(",
            "SELECT *",
            "read_sql",
        ):
            self.assertNotIn(blocked, self.app_source)
            self.assertNotIn(blocked, self.ui_source)
        self.assertIn('run_query(engine, "close_summary"', self.app_source)
        self.assertIn('run_query(engine, "exception_queue"', self.app_source)
        self.assertIn('run_query(engine, "close_history"', self.app_source)
        # Once for the requested payment, once for the fallback.
        self.assertEqual(self.app_source.count('"payment_trace"'), 2)

    def test_deep_link_session_and_export_contracts_are_visible(self) -> None:
        for marker in (
            "st.query_params",
            '{"view", "scenario", "payment_id"}',
            '"Session review status"',
            '"Session note"',
            '"Save session note"',
            '"Reset session-only reviews"',
            '"Export filtered evidence"',
            'mime="text/csv"',
            "nothing here acts on a real payment",
        ):
            self.assertIn(marker, self.app_source)

    def test_drawings_stay_small_and_local(self) -> None:
        combined = (self.app_source + self.ui_source).lower()
        self.assertNotIn("reactor", combined)
        self.assertNotIn("webgl", combined)
        self.assertNotIn("ogl", combined)
        for name in ("tally", "counters"):
            for suffix in ("js", "css"):
                source = (PROJECT_DIR / "dashboard" / "components" / f"{name}.{suffix}").read_text(encoding="utf-8")
                self.assertNotIn("http", source)
                self.assertNotIn("innerHTML = data", source)

    def test_both_surfaces_cut_the_same_notches(self) -> None:
        """The tally is drawn twice, in TSX and in JS, from one set of measurements."""

        site = (PROJECT_DIR / "site" / "src" / "components" / "tally.tsx").read_text(encoding="utf-8")
        workbench = (PROJECT_DIR / "dashboard" / "components" / "tally.js").read_text(encoding="utf-8")
        for zone in ("AMOUNT_ZONE", "FEE_ZONE"):
            measures = [re.search(rf"const {zone} = (\{{.*?\}});", source).group(1) for source in (site, workbench)]
            self.assertEqual(*measures)

    def test_accessibility_and_responsive_guards_remain(self) -> None:
        for marker in (
            ":focus-visible",
            "min-height: 44px",
            "@media (max-width: 900px)",
            "prefers-reduced-motion: reduce",
            'aria-label="Snapshot metadata"',
            'aria-label="Rules checked"',
        ):
            self.assertIn(marker, self.ui_source)

    def test_token_blocks_match(self) -> None:
        """The workbench mirrors the site's tokens by hand, so a test catches drift."""

        site_css = (PROJECT_DIR / "site" / "src" / "app" / "globals.css").read_text(
            encoding="utf-8"
        )

        def tokens(source: str, prefix: str) -> dict[str, str]:
            block = re.search(r":root\s*\{(.*?)\}", source, re.DOTALL)
            self.assertIsNotNone(block, "no :root token block found")
            found = re.findall(
                rf"--{prefix}([a-z0-9-]+)\s*:\s*([^;]+);", block.group(1)
            )
            return {name: value.strip() for name, value in found}

        site = tokens(site_css, "")
        workbench = tokens(self.ui_source, "wb-")

        shared = sorted(set(site) & set(workbench))
        self.assertGreater(len(shared), 15, "token mirror looks suspiciously small")
        for name in shared:
            self.assertEqual(
                workbench[name],
                site[name],
                f"--wb-{name} drifted from the site's --{name}",
            )

    def test_brand_assets_are_safe_local_vectors(self) -> None:
        assets = (
            "settlement-gap-mark.svg",
            "settlement-gap-mark-animated.svg",
            "settlement-gap-tab.svg",
        )
        blocked_tags = {"script", "image", "text", "foreignObject"}
        for filename in assets:
            path = BRAND_DIR / filename
            self.assertTrue(path.is_file(), filename)
            source = path.read_text(encoding="utf-8")
            root = ET.fromstring(source)
            self.assertEqual(root.attrib.get("viewBox"), "0 0 64 64")
            for element in root.iter():
                self.assertNotIn(element.tag.rsplit("}", 1)[-1], blocked_tags)
                for name, value in element.attrib.items():
                    self.assertNotIn("href", name.lower())
                    self.assertNotIn("javascript:", value.lower())

    def test_the_logo_is_one_shape_everywhere(self) -> None:
        shape = re.findall(r' d="([^"]+)"', (BRAND_DIR / "settlement-gap-mark.svg").read_text(encoding="utf-8"))
        self.assertEqual(len(shape), 2)
        site = PROJECT_DIR / "site"
        for path in (
            BRAND_DIR / "settlement-gap-mark-animated.svg",
            site / "public" / "brand" / "settlement-gap-logo-dark.svg",
            site / "public" / "brand" / "settlement-gap-logo-light.svg",
            site / "src" / "components" / "logo.tsx",
            site / "src" / "app" / "opengraph-image.tsx",
        ):
            source = path.read_text(encoding="utf-8")
            for half in shape:
                self.assertIn(half, source, path.name)


class WorkbenchAppTests(unittest.TestCase):
    def assert_clean_run(self, app: AppTest) -> None:
        self.assertEqual([str(item.value) for item in app.exception], [])
        self.assertEqual([item.value for item in app.error], [])

    def test_unknown_deep_link_falls_back_to_close_and_normal(self) -> None:
        app = new_app(view="unknown", scenario="not-a-scenario", payment_id="bad")
        self.assert_clean_run(app)
        self.assertEqual(app.radio[0].value, "close")
        self.assertEqual(location(app, "view"), "close")
        self.assertEqual(location(app, "scenario"), "normal")
        self.assertNotIn("payment_id", app.query_params)
        scenario = by_label(app.selectbox, "Synthetic scenario")
        self.assertEqual(scenario.value, "normal")

    def test_all_four_views_render_from_stable_deep_links(self) -> None:
        expected_headings = {
            "close": "How the day closed",
            "exceptions": "Exception queue",
            "trace": "Payment trace",
            "catalog": "Metric and model catalog",
        }
        for view, heading in expected_headings.items():
            scenario = "normal" if view in {"close", "catalog"} else "delayed_travel_gbp"
            with self.subTest(view=view):
                app = new_app(view=view, scenario=scenario)
                self.assert_clean_run(app)
                self.assertEqual(app.radio[0].value, view)
                markdown = "\n".join(str(item.value) for item in app.markdown)
                self.assertIn(heading, markdown)

    def test_scenario_selector_updates_the_deep_link(self) -> None:
        app = new_app(view="close", scenario="normal")
        by_label(app.selectbox, "Synthetic scenario").select(
            "delayed_travel_gbp"
        ).run(timeout=120)
        self.assert_clean_run(app)
        self.assertEqual(location(app, "scenario"), "delayed_travel_gbp")
        self.assertIn("GBP purchases", "\n".join(str(item.value) for item in app.markdown))
        self.assertEqual(by_label(app.date_input, "As-of date").value, date(2024, 10, 14))

        app.query_params["scenario"] = "missing_retail_cad"
        app.run(timeout=120)
        self.assert_clean_run(app)
        self.assertEqual(
            by_label(app.selectbox, "Synthetic scenario").value,
            "missing_retail_cad",
        )
        self.assertIn("CAD purchases", "\n".join(str(item.value) for item in app.markdown))

    def test_an_early_read_is_never_shown_as_clean(self) -> None:
        app = new_app(view="close", scenario="stale_electronics_eur_fee")
        by_label(app.date_input, "As-of date").set_value(date(2024, 11, 12)).run(timeout=120)
        self.assert_clean_run(app)
        page = "\n".join(str(item.value) for item in app.markdown)
        self.assertIn("Too early to call", page)
        self.assertNotIn("This close is clean", page)

        app.query_params.update(view="trace", payment_id="536087")
        app.run(timeout=120)
        self.assert_clean_run(app)
        page = "\n".join(str(item.value) for item in app.markdown)
        self.assertIn("536087: Not due yet", page)
        self.assertIn("Not checked yet", page)
        self.assertNotIn("The halves close", page)

    def test_exception_filter_empty_state_and_csv_export(self) -> None:
        app = new_app(view="exceptions", scenario="delayed_travel_gbp")
        self.assert_clean_run(app)
        downloads = app.get("download_button")
        export = next(
            item for item in downloads if item.proto.label == "Export filtered evidence"
        )
        self.assertTrue(export.proto.url.endswith(".csv"))

        by_label(app.text_input, "Merchant or payment").input(
            "__no_matching_payment__"
        ).run(timeout=120)
        self.assert_clean_run(app)
        self.assertIn(
            "Nothing matches those filters. Clear them to see the queue again.",
            [item.value for item in app.info],
        )

    def test_filters_and_dates_survive_a_look_at_another_view(self) -> None:
        app = new_app(view="exceptions", scenario="delayed_travel_gbp")
        by_label(app.text_input, "Merchant or payment").input("travel").run(timeout=120)
        by_label(app.date_input, "As-of date").set_value(date(2024, 10, 20)).run(timeout=120)
        shown = next(item.value for item in app.caption if item.value.startswith("Showing"))
        for view in ("trace", "catalog", "exceptions"):
            app.radio[0].set_value(view).run(timeout=120)
            self.assert_clean_run(app)
        self.assertEqual(by_label(app.text_input, "Merchant or payment").value, "travel")
        self.assertEqual(by_label(app.date_input, "As-of date").value, date(2024, 10, 20))
        self.assertIn(shown, [item.value for item in app.caption])

    def test_an_ordinary_day_is_not_reported_as_an_incident(self) -> None:
        for scenario, line, tone in (
            ("normal", "That&#x27;s normal for a day this size.", "attention"),
            ("stale_electronics_eur_fee", "That&#x27;s more than an ordinary day should have.", "broken"),
        ):
            with self.subTest(scenario=scenario):
                app = new_app(view="close", scenario=scenario)
                self.assert_clean_run(app)
                banner = next(str(item.value) for item in app.markdown if "wb-state" in str(item.value) and "need work" in str(item.value))
                self.assertIn(line, banner)
                self.assertIn(f'data-tone="{tone}"', banner)

    def test_invalid_trace_payment_falls_back_to_a_valid_payment(self) -> None:
        app = new_app(
            view="trace",
            scenario="delayed_travel_gbp",
            payment_id="not-an-id",
        )
        self.assert_clean_run(app)
        payment_id = location(app, "payment_id")
        self.assertTrue(payment_id.isdigit())
        self.assertIn(
            f"Payment `not-an-id` isn't part of this scenario. Showing `{payment_id}` instead.",
            [item.value for item in app.warning],
        )

    def test_review_notes_and_resolution_status_are_session_only_and_resettable(self) -> None:
        app = new_app(view="trace", scenario="delayed_travel_gbp")
        self.assert_clean_run(app)
        payment_id = location(app, "payment_id")

        by_label(app.selectbox, "Session review status").select("Investigating")
        by_label(app.text_area, "Session note").input("Checked settlement evidence")
        by_label(app.button, "Save session note").click().run(timeout=120)
        self.assert_clean_run(app)
        self.assertEqual(
            app.session_state["settlement_review_state"][payment_id],
            {
                "status": "Investigating",
                "notes": "Checked settlement evidence",
            },
        )
        self.assertIn("Saved for this session only.", [item.value for item in app.success])

        by_label(app.button, "Reset session-only reviews").click().run(timeout=120)
        self.assert_clean_run(app)
        self.assertEqual(app.session_state["settlement_review_state"], {})
        self.assertIn(
            "Session review state cleared.", [item.value for item in app.success]
        )

    def test_a_new_release_replaces_the_old_modules_and_engine(self) -> None:
        for sha in ("a" * 40, "b" * 40):
            with mock.patch.dict("os.environ", {"BUILD_SHA": sha}):
                app = new_app(view="close", scenario="normal").run()
            self.assert_clean_run(app)
            self.assertIn(f"Build {sha[:8]}<", " ".join(str(item.value) for item in app.markdown))
            # What Streamlit Cloud leaves behind: a module without what the new page needs.
            del sys.modules["scripts.analytics_engine"].AnalyticsEngine

    def test_catalog_discloses_snapshot_build_runtime_and_hibernation(self) -> None:
        app = new_app(view="catalog", scenario="normal")
        self.assert_clean_run(app)
        page_text = "\n".join(
            str(item.value)
            for collection in (app.markdown, app.info, app.caption)
            for item in collection
        )
        for marker in (
            "Synthetic demo snapshot",
            "Streamlit Community Cloud may ask you to wake",
        ):
            self.assertIn(marker, page_text)
        build_table = app.dataframe[0].value
        self.assertEqual(
            build_table["Field"].tolist(),
            [
                "Dataset version",
                "As-of date",
                "Commit SHA",
                "Runtime mode",
                "Snapshot",
            ],
        )


if __name__ == "__main__":
    unittest.main()
