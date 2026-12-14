import datetime
import os
import unittest
from unittest import mock
from google.analytics.data_v1beta.types import Filter
from reports import all_properties_ai_weekly_trend_report
from reports.ai_traffic_acquisition_report import AI_REGEX, AI_MEDIUM
import run_report as cli_runner


class TestAllPropertiesAiWeeklyTrendReport(unittest.TestCase):

    def test_get_default_weekly_trend_dates_12_26_52(self):
        """Verify 12, 26, and 52 complete ISO week ranges from a Monday reference date."""
        ref_monday = datetime.date(2026, 12, 14)  # Monday of 2026-W51

        # 12 complete ISO weeks ending Sunday 2026-12-13 (2026-W50)
        s12, e12 = all_properties_ai_weekly_trend_report.get_default_weekly_trend_dates(12, ref_date=ref_monday)
        self.assertEqual(s12, "2026-09-21")
        self.assertEqual(e12, "2026-12-13")
        self.assertEqual(len(all_properties_ai_weekly_trend_report.generate_iso_week_list(s12, e12)), 12)

        # 26 complete ISO weeks
        s26, e26 = all_properties_ai_weekly_trend_report.get_default_weekly_trend_dates(26, ref_date=ref_monday)
        self.assertEqual(e26, "2026-12-13")
        self.assertEqual(datetime.date.fromisoformat(s26).weekday(), 0)  # Monday
        self.assertEqual(len(all_properties_ai_weekly_trend_report.generate_iso_week_list(s26, e26)), 26)

        # 52 complete ISO weeks (spans across ISO year boundary into 2025)
        s52, e52 = all_properties_ai_weekly_trend_report.get_default_weekly_trend_dates(52, ref_date=ref_monday)
        self.assertEqual(e52, "2026-12-13")
        self.assertEqual(datetime.date.fromisoformat(s52).weekday(), 0)  # Monday
        self.assertEqual(len(all_properties_ai_weekly_trend_report.generate_iso_week_list(s52, e52)), 52)

    def test_get_default_weekly_trend_dates_sunday_excludes_in_progress_week(self):
        """Running on a Sunday should end on the previous Sunday (complete ISO week)."""
        ref_sunday = datetime.date(2026, 12, 13)
        start_date, end_date = all_properties_ai_weekly_trend_report.get_default_weekly_trend_dates(12, ref_date=ref_sunday)
        self.assertEqual(end_date, "2026-12-06")
        self.assertEqual(datetime.date.fromisoformat(start_date).weekday(), 0)
        self.assertEqual(len(all_properties_ai_weekly_trend_report.generate_iso_week_list(start_date, end_date)), 12)

    def test_iso_week_list_and_metadata_across_year_boundary(self):
        """Verify ISO week generation and Mon-Sun metadata across 2025->2026 year boundary."""
        # 2025-12-22 is Monday of 2025-W52; 2025-12-29 is Monday of 2026-W01
        weeks = all_properties_ai_weekly_trend_report.generate_iso_week_list("2025-12-22", "2026-01-11")
        self.assertEqual(weeks, ["2025-W52", "2026-W01", "2026-W02"])

        meta = all_properties_ai_weekly_trend_report.get_iso_week_metadata(weeks)
        self.assertEqual(meta["2025-W52"], {"start": "2025-12-22", "end": "2025-12-28"})
        self.assertEqual(meta["2026-W01"], {"start": "2025-12-29", "end": "2026-01-04"})
        self.assertEqual(meta["2026-W02"], {"start": "2026-01-05", "end": "2026-01-11"})

    def test_normalize_iso_week(self):
        self.assertEqual(all_properties_ai_weekly_trend_report.normalize_iso_week("202650"), "2026-W50")
        self.assertEqual(all_properties_ai_weekly_trend_report.normalize_iso_week("2026-W50"), "2026-W50")
        self.assertIsNone(all_properties_ai_weekly_trend_report.normalize_iso_week(""))
        self.assertIsNone(all_properties_ai_weekly_trend_report.normalize_iso_week("invalid"))

    def test_calculate_wow(self):
        up = all_properties_ai_weekly_trend_report.calculate_wow(150, 100)
        self.assertEqual(up["diff"], 50)
        self.assertEqual(up["pct"], 50.0)
        self.assertEqual(up["display"], "+50.0%")
        self.assertEqual(up["direction"], "up")

        down = all_properties_ai_weekly_trend_report.calculate_wow(80, 100)
        self.assertEqual(down["diff"], -20)
        self.assertEqual(down["pct"], -20.0)
        self.assertEqual(down["display"], "-20.0%")
        self.assertEqual(down["direction"], "down")

        flat = all_properties_ai_weekly_trend_report.calculate_wow(50, 50)
        self.assertEqual(flat["diff"], 0)
        self.assertEqual(flat["pct"], 0.0)
        self.assertEqual(flat["display"], "0.0%")
        self.assertEqual(flat["direction"], "flat")

        new_traffic = all_properties_ai_weekly_trend_report.calculate_wow(12, 0)
        self.assertEqual(new_traffic["diff"], 12)
        self.assertIsNone(new_traffic["pct"])
        self.assertEqual(new_traffic["display"], "New")
        self.assertEqual(new_traffic["direction"], "up")

        both_zero = all_properties_ai_weekly_trend_report.calculate_wow(0, 0)
        self.assertEqual(both_zero["diff"], 0)
        self.assertEqual(both_zero["pct"], 0.0)
        self.assertEqual(both_zero["display"], "0.0%")
        self.assertEqual(both_zero["direction"], "flat")

    def test_query_property_ai_weekly_trends_request_structure(self):
        """Verify GA4 Data API request uses isoYearIsoWeek, expected metrics, and AI filter."""
        mock_data_client = mock.Mock()
        mock_data_client.run_report.return_value = mock.Mock(rows=[])

        all_properties_ai_weekly_trend_report.query_property_ai_weekly_trends(
            "12345", mock_data_client, "2026-09-21", "2026-12-13"
        )

        self.assertTrue(mock_data_client.run_report.called)
        req = mock_data_client.run_report.call_args[0][0]
        self.assertEqual(req.property, "properties/12345")

        dim_names = [d.name for d in req.dimensions]
        self.assertEqual(dim_names, ["isoYearIsoWeek", "sessionSource", "sessionMedium"])

        metric_names = [m.name for m in req.metrics]
        self.assertEqual(metric_names, ["activeUsers", "sessions"])

        filter_expr = req.dimension_filter
        self.assertIsNotNone(filter_expr.or_group)
        self.assertEqual(len(filter_expr.or_group.expressions), 2)

        expr1 = filter_expr.or_group.expressions[0].filter
        self.assertEqual(expr1.field_name, "sessionMedium")
        self.assertEqual(expr1.string_filter.value, AI_MEDIUM)
        self.assertEqual(expr1.string_filter.match_type, Filter.StringFilter.MatchType.EXACT)

        expr2 = filter_expr.or_group.expressions[1].filter
        self.assertEqual(expr2.field_name, "sessionSource")
        self.assertEqual(expr2.string_filter.value, AI_REGEX)
        self.assertEqual(expr2.string_filter.match_type, Filter.StringFilter.MatchType.PARTIAL_REGEXP)

    @mock.patch("reports.all_properties_ai_weekly_trend_report.get_properties")
    @mock.patch("reports.all_properties_ai_weekly_trend_report.query_property_ai_weekly_trends")
    def test_run_report_aggregation_and_wow(self, mock_query, mock_get_properties):
        """Verify weekly collation across properties, per-property separation, and WoW stats."""
        mock_get_properties.return_value = [
            {"property_id": "prop1", "display_name": "Site Alpha"},
            {"property_id": "prop2", "display_name": "Site Beta"},
            {"property_id": "prop3", "display_name": "Site Gamma"},
        ]

        # Range: 2026-11-23 to 2026-12-13 -> 3 ISO weeks: 2026-W48, 2026-W49, 2026-W50
        # Prop 1: ChatGPT 10 (W49) -> 20 (W50); Claude 5 (W50)
        r1_row1 = mock.Mock()
        r1_row1.dimension_values = [mock.Mock(value="202649"), mock.Mock(value="chatgpt.com"), mock.Mock(value="referral")]
        r1_row1.metric_values = [mock.Mock(value="10"), mock.Mock(value="12")]

        r1_row2 = mock.Mock()
        r1_row2.dimension_values = [mock.Mock(value="202650"), mock.Mock(value="chatgpt.com"), mock.Mock(value="ai-assistant")]
        r1_row2.metric_values = [mock.Mock(value="20"), mock.Mock(value="24")]

        r1_row3 = mock.Mock()
        r1_row3.dimension_values = [mock.Mock(value="202650"), mock.Mock(value="claude.ai"), mock.Mock(value="referral")]
        r1_row3.metric_values = [mock.Mock(value="5"), mock.Mock(value="6")]

        # Prop 2: direct + ai-assistant 10 (W49) -> 5 (W50)
        r2_row1 = mock.Mock()
        r2_row1.dimension_values = [mock.Mock(value="202649"), mock.Mock(value="(direct)"), mock.Mock(value="ai-assistant")]
        r2_row1.metric_values = [mock.Mock(value="10"), mock.Mock(value="10")]

        r2_row2 = mock.Mock()
        r2_row2.dimension_values = [mock.Mock(value="202650"), mock.Mock(value="(direct)"), mock.Mock(value="ai-assistant")]
        r2_row2.metric_values = [mock.Mock(value="5"), mock.Mock(value="6")]

        mock_query.side_effect = [
            mock.Mock(rows=[r1_row1, r1_row2, r1_row3]),
            mock.Mock(rows=[r2_row1, r2_row2]),
            mock.Mock(rows=[]),
        ]

        mock_data_client = mock.Mock()
        report_data = all_properties_ai_weekly_trend_report.run_report(
            "all", mock_data_client, "2026-11-23", "2026-12-13"
        )

        self.assertIsNotNone(report_data)
        self.assertEqual(report_data["special_type"], "all_properties_ai_weekly_trend_report")
        self.assertEqual(report_data["weeks"], ["2026-W48", "2026-W49", "2026-W50"])
        self.assertEqual(report_data["latest_week"], "2026-W50")
        self.assertEqual(report_data["prev_week"], "2026-W49")

        # Overall WoW: prev=20 users, latest=30 users => +50.0%
        summary = report_data["summary"]
        self.assertEqual(summary["total_users"], "50")
        self.assertEqual(summary["total_sessions"], "58")
        self.assertEqual(summary["latest_week_users"], "30")
        self.assertEqual(summary["prev_week_users"], "20")
        self.assertEqual(summary["wow_users"]["display"], "+50.0%")
        self.assertEqual(summary["wow_users"]["direction"], "up")

        # Overall sessions WoW: prev=22, latest=36 => +14 (+63.6%)
        self.assertEqual(summary["latest_week_sessions"], "36")
        self.assertEqual(summary["prev_week_sessions"], "22")
        self.assertEqual(summary["wow_sessions"]["display"], "+63.6%")

        # Property-level WoW
        props = report_data["json_data"]["properties"]
        self.assertIn("prop1", props)
        self.assertIn("prop2", props)
        self.assertNotIn("prop3", props)

        # Site Alpha: prev=10, latest=25 => +150.0%
        self.assertEqual(props["prop1"]["wow_users"]["display"], "+150.0%")
        self.assertEqual(props["prop1"]["wow_users"]["diff"], 15)

        # Site Beta: prev=10, latest=5 => -50.0%
        self.assertEqual(props["prop2"]["wow_users"]["display"], "-50.0%")
        self.assertEqual(props["prop2"]["wow_users"]["diff"], -5)

        # Explanation mentions isoYearIsoWeek and regex
        self.assertIn("isoYearIsoWeek", report_data["explanation"])
        self.assertIn(AI_REGEX, report_data["explanation"])

    @mock.patch("reports.all_properties_ai_weekly_trend_report.get_properties")
    def test_run_report_no_properties(self, mock_get_properties):
        mock_get_properties.return_value = []
        report_data = all_properties_ai_weekly_trend_report.run_report(
            "all", mock.Mock(), "2026-09-21", "2026-12-13"
        )
        self.assertIsNone(report_data)

    def test_cli_weekly_date_range_helper(self):
        """Verify run_report.get_selected_weekly_date_range supports default 12, 26, and 52 weeks."""
        s12, e12, label12, _ = cli_runner.get_selected_weekly_date_range(non_interactive=True)
        self.assertEqual(label12, "Last 12 Complete ISO Weeks")
        self.assertEqual(len(all_properties_ai_weekly_trend_report.generate_iso_week_list(s12, e12)), 12)

        s26, e26, label26, _ = cli_runner.get_selected_weekly_date_range(cli_weeks=26, non_interactive=True)
        self.assertEqual(label26, "Last 26 Complete ISO Weeks")
        self.assertEqual(len(all_properties_ai_weekly_trend_report.generate_iso_week_list(s26, e26)), 26)

        s52, e52, label52, _ = cli_runner.get_selected_weekly_date_range(cli_weeks=52, non_interactive=True)
        self.assertEqual(label52, "Last 52 Complete ISO Weeks")
        self.assertEqual(len(all_properties_ai_weekly_trend_report.generate_iso_week_list(s52, e52)), 52)

    def test_output_manager_html_generation(self):
        """Verify output_manager renders the specialised weekly AI trend HTML template cleanly."""
        import output_manager

        dummy_report_data = {
            "title": "All Properties AI Traffic Weekly Trends",
            "special_type": "all_properties_ai_weekly_trend_report",
            "date_range": "2026-11-30 to 2026-12-13",
            "start_date": "2026-11-30",
            "end_date": "2026-12-13",
            "weeks": ["2026-W49", "2026-W50"],
            "week_count": 2,
            "week_meta": {
                "2026-W49": {"start": "2026-11-30", "end": "2026-12-06"},
                "2026-W50": {"start": "2026-12-07", "end": "2026-12-13"},
            },
            "latest_week": "2026-W50",
            "prev_week": "2026-W49",
            "all_agents": ["chatgpt.com"],
            "properties_list": [
                {
                    "property_id": "test_prop",
                    "display_name": "Test Site",
                    "total_users": 30,
                    "total_sessions": 36,
                    "latest_week_users": 20,
                    "prev_week_users": 10,
                    "wow_users": {"current": 20, "previous": 10, "diff": 10, "pct": 100.0, "display": "+100.0%", "direction": "up"},
                    "latest_week_sessions": 24,
                    "prev_week_sessions": 12,
                    "wow_sessions": {"current": 24, "previous": 12, "diff": 12, "pct": 100.0, "display": "+100.0%", "direction": "up"},
                    "top_agent": "chatgpt.com",
                    "top_agent_users": 30,
                }
            ],
            "summary": {
                "total_users": "30",
                "total_sessions": "36",
                "total_properties": 1,
                "total_ai_agents": 1,
                "top_agent_name": "chatgpt.com",
                "top_agent_users": "30",
                "top_property_name": "Test Site",
                "top_property_users": "30",
                "latest_week": "2026-W50",
                "prev_week": "2026-W49",
                "latest_week_users": "20",
                "prev_week_users": "10",
                "wow_users": {"current": 20, "previous": 10, "diff": 10, "pct": 100.0, "display": "+100.0%", "direction": "up"},
                "latest_week_sessions": "24",
                "prev_week_sessions": "12",
                "wow_sessions": {"current": 24, "previous": 12, "diff": 12, "pct": 100.0, "display": "+100.0%", "direction": "up"},
            },
            "json_data": {
                "all": {"chatgpt.com": {"2026-W49": {"users": 10, "sessions": 12}, "2026-W50": {"users": 20, "sessions": 24}}},
                "properties": {"test_prop": {"display_name": "Test Site", "agents": {}}},
                "weeks": ["2026-W49", "2026-W50"],
                "week_meta": {
                    "2026-W49": {"start": "2026-11-30", "end": "2026-12-06"},
                    "2026-W50": {"start": "2026-12-07", "end": "2026-12-13"},
                },
                "latest_week": "2026-W50",
                "prev_week": "2026-W49",
                "agents": ["chatgpt.com"],
            },
            "explanation": "Test weekly explanation",
        }

        expected_path = os.path.join("output", "account", "all-properties-ai-weekly-trend-report-2026-11-30-to-2026-12-13.html")
        try:
            output_manager.save_to_html(
                dummy_report_data,
                {"display_name": "All Properties", "property_id": "all"},
                "2026-11-30",
                "2026-12-13",
            )
            self.assertTrue(os.path.exists(expected_path))

            with open(expected_path, "r", encoding="utf-8") as f:
                content = f.read()
                self.assertIn("All Properties AI Traffic Weekly Trends", content)
                self.assertIn("2026-W50", content)
                self.assertIn("+100.0%", content)
                self.assertIn("chatgpt.com", content)
                self.assertIn("Test Site", content)
        finally:
            if os.path.exists(expected_path):
                os.remove(expected_path)


if __name__ == "__main__":
    unittest.main()
