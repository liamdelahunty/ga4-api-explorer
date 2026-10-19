# reports/events_report.py

from google.analytics.data_v1beta.types import (
    RunReportRequest,
    DateRange,
    Dimension,
    Metric,
    OrderBy
)

def run_report(property_id, data_client, start_date, end_date):
    """
    Runs an Events Breakdown report for the given property and date range.
    Queries all tracked GA4 event names along with their total event counts
    and distinct active users, sorted by event count descending.
    """
    request = RunReportRequest(
        property=f"properties/{property_id}",
        dimensions=[
            Dimension(name="eventName")
        ],
        metrics=[
            Metric(name="eventCount"),
            Metric(name="totalUsers")
        ],
        date_ranges=[
            DateRange(start_date=start_date, end_date=end_date)
        ],
        order_bys=[
            OrderBy(
                metric=OrderBy.MetricOrderBy(metric_name="eventCount"),
                desc=True
            )
        ],
        limit=250
    )

    try:
        response = data_client.run_report(request)
    except Exception as e:
        print(f"Error running Events Breakdown Report: {e}")
        return None

    report_data = {
        "title": "Events Breakdown Report",
        "headers": [
            "Event Name",
            "Event Count",
            "Total Users"
        ],
        "rows": [],
        "explanation": (
            "This report lists all GA4 event names captured on the property during the specified "
            "date range, sorted by total volume. Use this report to audit interaction tracking, "
            "form completions, and identify audience triggers for remarketing and paywall conversion."
        )
    }

    if not response.rows:
        return report_data

    for row in response.rows:
        event_name = row.dimension_values[0].value
        event_count = row.metric_values[0].value
        total_users = row.metric_values[1].value

        report_data["rows"].append([
            event_name,
            str(event_count),
            str(total_users)
        ])

    return report_data
