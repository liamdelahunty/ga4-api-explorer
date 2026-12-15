import unittest
from unittest import mock
from reports import all_properties_ai_traffic_report
from reports.ai_traffic_acquisition_report import AI_REGEX, AI_MEDIUM

class TestAllPropertiesAiTrafficReport(unittest.TestCase):

    @mock.patch("reports.all_properties_ai_traffic_report.get_properties")
    @mock.patch("reports.all_properties_ai_traffic_report.run_single_ai_report")
    def test_run_report_collation_with_medium_and_regex(self, mock_run_single, mock_get_properties):
        """
        Test that all_properties_ai_traffic_report collates across properties,
        labels agents correctly from source/medium, and includes the expected explanation footer.
        """
        mock_get_properties.return_value = [
            {"property_id": "prop1", "display_name": "Alpha Site"},
            {"property_id": "prop2", "display_name": "Beta Site"},
            {"property_id": "prop3", "display_name": "Gamma Site"}
        ]

        # Prop 1: ChatGPT (ai-assistant) and Claude (referral)
        mock_run_single.side_effect = [
            {
                "rows": [
                    ["chatgpt.com", "ai-assistant", "100", "80", "120", "60", "50%", "10"],
                    ["claude.ai", "referral", "50", "30", "60", "20", "33%", "5"]
                ]
            },
            # Prop 2: Direct source with ai-assistant medium (should fall back to ai-assistant label)
            {
                "rows": [
                    ["(direct)", "ai-assistant", "40", "25", "50", "20", "40%", "2"]
                ]
            },
            # Prop 3: No rows
            {
                "rows": []
            }
        ]

        mock_data_client = mock.Mock()
        report_data = all_properties_ai_traffic_report.run_report(
            "ignored", mock_data_client, "2026-05-01", "2026-05-31"
        )

        self.assertIsNotNone(report_data)
        self.assertEqual(report_data["title"], "All Properties AI Traffic Collation")
        self.assertEqual(report_data["special_type"], "all_properties_ai_traffic_report")

        # Agents should be sorted: 'ai-assistant', 'chatgpt.com', 'claude.ai'
        expected_headers = ["Property", "ai-assistant", "chatgpt.com", "claude.ai", "Total"]
        self.assertEqual(report_data["headers"], expected_headers)

        # 2 properties with data: Alpha Site, Beta Site (alphabetical)
        self.assertEqual(len(report_data["rows"]), 2)

        # Alpha Site: 0 ai-assistant, 80 chatgpt, 30 claude -> Total 110
        self.assertEqual(report_data["rows"][0], ["Alpha Site", 0, 80, 30, 110])

        # Beta Site: 25 ai-assistant, 0 chatgpt, 0 claude -> Total 25
        self.assertEqual(report_data["rows"][1], ["Beta Site", 25, 0, 0, 25])

        # Verify footer / explanation
        explanation = report_data["explanation"]
        self.assertIn(
            "This report collates AI traffic (Active Users) across all GA4 properties. "
            "It displays a grid comparing properties with the AI discovery tools driving traffic to them.",
            explanation
        )
        self.assertIn("ai-assistant", explanation)
        self.assertIn(AI_REGEX, explanation)

    @mock.patch("reports.all_properties_ai_traffic_report.get_properties")
    @mock.patch("reports.all_properties_ai_traffic_report.run_single_ai_report")
    def test_run_report_no_ai_traffic(self, mock_run_single, mock_get_properties):
        """Test explanation when no AI traffic is found across properties."""
        mock_get_properties.return_value = [
            {"property_id": "prop1", "display_name": "Alpha Site"}
        ]
        mock_run_single.return_value = {"rows": []}

        mock_data_client = mock.Mock()
        report_data = all_properties_ai_traffic_report.run_report(
            "ignored", mock_data_client, "2026-05-01", "2026-05-31"
        )

        self.assertIsNotNone(report_data)
        self.assertEqual(report_data["rows"], [])
        self.assertIn("No AI traffic detected", report_data["explanation"])
        self.assertIn("ai-assistant", report_data["explanation"])
        self.assertIn(AI_REGEX, report_data["explanation"])

    @mock.patch("reports.all_properties_ai_traffic_report.get_properties")
    def test_run_report_no_properties(self, mock_get_properties):
        """Test report when no properties are available."""
        mock_get_properties.return_value = []
        mock_data_client = mock.Mock()

        report_data = all_properties_ai_traffic_report.run_report(
            "ignored", mock_data_client, "2026-05-01", "2026-05-31"
        )
        self.assertIsNone(report_data)

if __name__ == '__main__':
    unittest.main()
