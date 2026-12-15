import datetime
import unittest
from unittest import mock
from google.analytics.data_v1beta.types import Filter
from reports import all_properties_ai_trend_report
from reports.ai_traffic_acquisition_report import AI_REGEX, AI_MEDIUM

class TestAllPropertiesAiTrendReport(unittest.TestCase):

    def test_get_default_trend_dates(self):
        """
        Verify that running today (2026-10-05) produces the exact 13-month date range
        from 2025-08-01 through to 2026-09-30.
        """
        test_date = datetime.date(2026, 10, 5)
        start_date, end_date = all_properties_ai_trend_report.get_default_trend_dates(ref_date=test_date)
        self.assertEqual(start_date, "2025-08-01")
        self.assertEqual(end_date, "2026-09-30")

    def test_generate_month_list(self):
        """Verify month list generation spanning start to end date."""
        months = all_properties_ai_trend_report.generate_month_list("2025-08-01", "2026-09-30")
        self.assertEqual(months[0], "2025-08")
        self.assertEqual(months[-1], "2026-09")
        self.assertIn("2025-12", months)
        self.assertIn("2026-01", months)
        self.assertEqual(len(months), 14)

    def test_query_property_ai_trends_request_structure(self):
        """Verify request dimensions, metrics, and or_group filter."""
        mock_data_client = mock.Mock()
        mock_data_client.run_report.return_value = mock.Mock(rows=[])

        all_properties_ai_trend_report.query_property_ai_trends(
            "12345", mock_data_client, "2025-08-01", "2026-09-30"
        )

        self.assertTrue(mock_data_client.run_report.called)
        req = mock_data_client.run_report.call_args[0][0]
        self.assertEqual(req.property, "properties/12345")

        dim_names = [d.name for d in req.dimensions]
        self.assertEqual(dim_names, ["yearMonth", "sessionSource", "sessionMedium"])

        metric_names = [m.name for m in req.metrics]
        self.assertEqual(metric_names, ["activeUsers", "sessions"])

        # Check filter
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

    @mock.patch("reports.all_properties_ai_trend_report.get_properties")
    @mock.patch("reports.all_properties_ai_trend_report.query_property_ai_trends")
    def test_run_report_aggregation_and_property_separation(self, mock_query, mock_get_properties):
        """
        Verify that run_report collates trends across all properties,
        allows separating individual properties in the data structure,
        and computes accurate summaries.
        """
        mock_get_properties.return_value = [
            {"property_id": "prop1", "display_name": "Site Alpha"},
            {"property_id": "prop2", "display_name": "Site Beta"},
            {"property_id": "prop3", "display_name": "Site Gamma"}
        ]

        # Prop 1: ChatGPT in 2025-08 and 2026-09; Claude in 2026-09
        r1_row1 = mock.Mock()
        r1_row1.dimension_values = [mock.Mock(value="202508"), mock.Mock(value="chatgpt.com"), mock.Mock(value="referral")]
        r1_row1.metric_values = [mock.Mock(value="10"), mock.Mock(value="15")]

        r1_row2 = mock.Mock()
        r1_row2.dimension_values = [mock.Mock(value="202609"), mock.Mock(value="chatgpt.com"), mock.Mock(value="ai-assistant")]
        r1_row2.metric_values = [mock.Mock(value="20"), mock.Mock(value="25")]

        r1_row3 = mock.Mock()
        r1_row3.dimension_values = [mock.Mock(value="202609"), mock.Mock(value="claude.ai"), mock.Mock(value="referral")]
        r1_row3.metric_values = [mock.Mock(value="5"), mock.Mock(value="6")]

        # Prop 2: Gemini with generic direct source but ai-assistant medium in 2026-09
        r2_row1 = mock.Mock()
        r2_row1.dimension_values = [mock.Mock(value="202609"), mock.Mock(value="(direct)"), mock.Mock(value="ai-assistant")]
        r2_row1.metric_values = [mock.Mock(value="12"), mock.Mock(value="14")]

        mock_query.side_effect = [
            mock.Mock(rows=[r1_row1, r1_row2, r1_row3]),
            mock.Mock(rows=[r2_row1]),
            mock.Mock(rows=[]) # Prop 3 has no AI traffic
        ]

        mock_data_client = mock.Mock()
        report_data = all_properties_ai_trend_report.run_report(
            "all", mock_data_client, "2025-08-01", "2026-09-30"
        )

        self.assertIsNotNone(report_data)
        self.assertEqual(report_data["title"], "All Properties AI Traffic Trends")
        self.assertEqual(report_data["special_type"], "all_properties_ai_trend_report")

        # 1. Check all-properties aggregate data in json_data["all"]
        all_data = report_data["json_data"]["all"]
        self.assertIn("chatgpt.com", all_data)
        self.assertIn("claude.ai", all_data)
        self.assertIn("ai-assistant", all_data)

        # ChatGPT aggregate users: 10 in 2025-08, 20 in 2026-09
        self.assertEqual(all_data["chatgpt.com"]["2025-08"]["users"], 10)
        self.assertEqual(all_data["chatgpt.com"]["2026-09"]["users"], 20)

        # 2. Check individual property separation in json_data["properties"]
        prop_data = report_data["json_data"]["properties"]
        self.assertIn("prop1", prop_data)
        self.assertIn("prop2", prop_data)
        self.assertNotIn("prop3", prop_data) # Prop 3 had no traffic

        # Check Site Alpha specific trends
        alpha_agents = prop_data["prop1"]["agents"]
        self.assertEqual(alpha_agents["chatgpt.com"]["2025-08"]["users"], 10)
        self.assertEqual(alpha_agents["claude.ai"]["2026-09"]["users"], 5)
        self.assertEqual(prop_data["prop1"]["total_users"], 35)

        # Check Site Beta specific trends
        beta_agents = prop_data["prop2"]["agents"]
        self.assertEqual(beta_agents["ai-assistant"]["2026-09"]["users"], 12)
        self.assertEqual(prop_data["prop2"]["total_users"], 12)

        # 3. Check summary stats
        summary = report_data["summary"]
        self.assertEqual(summary["total_users"], "47") # 35 + 12
        self.assertEqual(summary["total_sessions"], "60") # 46 + 14
        self.assertEqual(summary["top_agent_name"], "chatgpt.com")
        self.assertEqual(summary["top_property_name"], "Site Alpha")

        # 4. Check explanation mentions methodology and regex
        explanation = report_data["explanation"]
        self.assertIn(AI_MEDIUM, explanation)
        self.assertIn(AI_REGEX, explanation)
        self.assertIn("13 complete months", explanation)

    @mock.patch("reports.all_properties_ai_trend_report.get_properties")
    def test_run_report_no_properties(self, mock_get_properties):
        """Test report when property list is empty."""
        mock_get_properties.return_value = []
        mock_data_client = mock.Mock()

        report_data = all_properties_ai_trend_report.run_report(
            "all", mock_data_client, "2025-08-01", "2026-09-30"
        )
        self.assertIsNone(report_data)

    def test_output_manager_html_generation(self):
        """Verify that output_manager renders the specialized HTML report file without error."""
        import output_manager
        import os

        dummy_report_data = {
            "title": "All Properties AI Traffic Trends",
            "special_type": "all_properties_ai_trend_report",
            "date_range": "2025-08-01 to 2026-09-30",
            "start_date": "2025-08-01",
            "end_date": "2026-09-30",
            "months": ["2025-08", "2026-09"],
            "all_agents": ["chatgpt.com"],
            "properties_list": [
                {
                    "property_id": "test_prop",
                    "display_name": "Test Site",
                    "total_users": 10,
                    "total_sessions": 12,
                    "top_agent": "chatgpt.com",
                    "top_agent_users": 10
                }
            ],
            "summary": {
                "total_users": "10",
                "total_sessions": "12",
                "total_properties": 1,
                "total_ai_agents": 1,
                "top_agent_name": "chatgpt.com",
                "top_agent_users": "10",
                "top_property_name": "Test Site",
                "top_property_users": "10"
            },
            "json_data": {
                "all": {"chatgpt.com": {"2025-08": {"users": 5, "sessions": 6}, "2026-09": {"users": 5, "sessions": 6}}},
                "properties": {"test_prop": {"display_name": "Test Site", "agents": {}}},
                "months": ["2025-08", "2026-09"],
                "agents": ["chatgpt.com"]
            },
            "explanation": "Test explanation"
        }

        output_manager.save_to_html(dummy_report_data, {"display_name": "All Properties", "property_id": "all"}, "2025-08-01", "2026-09-30")
        expected_path = os.path.join("output", "account", "all-properties-ai-trend-report-2025-08-01-to-2026-09-30.html")
        self.assertTrue(os.path.exists(expected_path))

        with open(expected_path, "r", encoding="utf-8") as f:
            content = f.read()
            self.assertIn("All Properties AI Traffic Trends", content)
            self.assertIn("chatgpt.com", content)
            self.assertIn("Test Site", content)

if __name__ == '__main__':
    unittest.main()
