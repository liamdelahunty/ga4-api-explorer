import unittest
from unittest import mock
from google.analytics.data_v1beta.types import Filter
from reports import ai_traffic_acquisition_report

class TestAiTrafficAcquisitionReport(unittest.TestCase):

    def test_run_report_request_filter_and_data(self):
        """
        Test that run_report configures the request with the ai-assistant medium
        and AI source regex in an or_group filter, and formats returned rows correctly.
        """
        mock_data_client = mock.Mock()
        mock_response = mock.Mock()

        # Mock rows of data:
        # Row 1: ChatGPT with ai-assistant medium
        row1 = mock.Mock()
        row1.dimension_values = [mock.Mock(value="chatgpt.com"), mock.Mock(value="ai-assistant")]
        row1.metric_values = [
            mock.Mock(value="120"),   # totalUsers
            mock.Mock(value="100"),   # activeUsers
            mock.Mock(value="150"),   # sessions
            mock.Mock(value="90"),    # engagedSessions
            mock.Mock(value="0.60"),  # engagementRate
            mock.Mock(value="15")     # conversions
        ]

        # Row 2: Perplexity with referral medium (historical or unclassified medium)
        row2 = mock.Mock()
        row2.dimension_values = [mock.Mock(value="perplexity.ai"), mock.Mock(value="referral")]
        row2.metric_values = [
            mock.Mock(value="50"),
            mock.Mock(value="40"),
            mock.Mock(value="60"),
            mock.Mock(value="30"),
            mock.Mock(value="0.50"),
            mock.Mock(value="5")
        ]

        mock_response.rows = [row1, row2]
        mock_data_client.run_report.return_value = mock_response

        property_id = "123456"
        start_date = "2026-05-01"
        end_date = "2026-05-31"

        report_data = ai_traffic_acquisition_report.run_report(
            property_id, mock_data_client, start_date, end_date
        )

        # 1. Verify API request structure
        self.assertTrue(mock_data_client.run_report.called)
        call_args = mock_data_client.run_report.call_args[0][0]
        self.assertEqual(call_args.property, "properties/123456")

        # Verify dimension filter has or_group with both medium and source filters
        filter_expr = call_args.dimension_filter
        self.assertIsNotNone(filter_expr.or_group)
        self.assertEqual(len(filter_expr.or_group.expressions), 2)

        expr1 = filter_expr.or_group.expressions[0].filter
        self.assertEqual(expr1.field_name, "sessionMedium")
        self.assertEqual(expr1.string_filter.value, "ai-assistant")
        self.assertEqual(expr1.string_filter.match_type, Filter.StringFilter.MatchType.EXACT)

        expr2 = filter_expr.or_group.expressions[1].filter
        self.assertEqual(expr2.field_name, "sessionSource")
        self.assertEqual(expr2.string_filter.value, ai_traffic_acquisition_report.AI_REGEX)
        self.assertEqual(expr2.string_filter.match_type, Filter.StringFilter.MatchType.PARTIAL_REGEXP)

        # 2. Verify returned report structure and rows
        self.assertIsNotNone(report_data)
        self.assertEqual(report_data["title"], "AI Traffic Acquisition Report")
        self.assertEqual(report_data["special_type"], "ai_traffic_acquisition_report")
        self.assertEqual(len(report_data["rows"]), 2)

        self.assertEqual(report_data["rows"][0], [
            "chatgpt.com", "ai-assistant", "120", "100", "150", "90", "60.00%", "15"
        ])
        self.assertEqual(report_data["rows"][1], [
            "perplexity.ai", "referral", "50", "40", "60", "30", "50.00%", "5"
        ])

        # 3. Verify explanation text mentions how data is gathered and regex
        self.assertIn("ai-assistant", report_data["explanation"])
        self.assertIn(ai_traffic_acquisition_report.AI_REGEX, report_data["explanation"])

    def test_run_report_empty_data(self):
        """Test report when response has no rows."""
        mock_data_client = mock.Mock()
        mock_response = mock.Mock()
        mock_response.rows = []
        mock_data_client.run_report.return_value = mock_response

        report_data = ai_traffic_acquisition_report.run_report(
            "123456", mock_data_client, "2026-05-01", "2026-05-31"
        )
        self.assertIsNotNone(report_data)
        self.assertEqual(report_data["rows"], [])
        self.assertIn("ai-assistant", report_data["explanation"])

    def test_run_report_exception_handling(self):
        """Test that API exceptions return None gracefully."""
        mock_data_client = mock.Mock()
        mock_data_client.run_report.side_effect = Exception("API Connection Failed")

        report_data = ai_traffic_acquisition_report.run_report(
            "123456", mock_data_client, "2026-05-01", "2026-05-31"
        )
        self.assertIsNone(report_data)

if __name__ == '__main__':
    unittest.main()
