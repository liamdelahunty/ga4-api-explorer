import argparse
import datetime
from google.analytics.data_v1beta.types import RunReportRequest, DateRange, Dimension, Metric, OrderBy
import ga4_client
import run_report
import output_manager

def get_last_calendar_quarter_dates(today=None):
    """Calculates the start and end dates of the previous completed calendar quarter."""
    if today is None:
        today = datetime.date.today()
    
    current_quarter = (today.month - 1) // 3 + 1
    if current_quarter == 1:
        prev_quarter_year = today.year - 1
        prev_quarter = 4
    else:
        prev_quarter_year = today.year
        prev_quarter = current_quarter - 1
        
    quarter_start_months = {1: 1, 2: 4, 3: 7, 4: 10}
    start_month = quarter_start_months[prev_quarter]
    start_date = datetime.date(prev_quarter_year, start_month, 1)
    
    # End date: day before next quarter start
    if prev_quarter == 4:
        next_quarter_start = datetime.date(prev_quarter_year + 1, 1, 1)
    else:
        next_quarter_start = datetime.date(prev_quarter_year, start_month + 3, 1)
        
    end_date = next_quarter_start - datetime.timedelta(days=1)
    label = f"Q{prev_quarter} {prev_quarter_year}"
    return start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'), label

def get_event_list(property_id, data_client, start_date, end_date, limit=250):
    """Fetches the list of events, event counts, and distinct active users for a property."""
    request = RunReportRequest(
        property=f"properties/{property_id}",
        dimensions=[Dimension(name="eventName")],
        metrics=[Metric(name="eventCount"), Metric(name="totalUsers")],
        date_ranges=[DateRange(start_date=start_date, end_date=end_date)],
        order_bys=[OrderBy(metric=OrderBy.MetricOrderBy(metric_name="eventCount"), desc=True)],
        limit=limit
    )
    
    try:
        response = data_client.run_report(request)
        
        report_data = {
            "title": "All Tracked Events",
            "headers": ["Event Name", "Event Count", "Total Users"],
            "rows": [],
            "explanation": (
                "This report inventories all GA4 event names captured during the specified period. "
                "Review these events to check audience coverage, lead and conversion definitions, "
                "and remarketing readiness before introducing paywall or template modifications."
            )
        }
        
        if not response.rows:
            return report_data
            
        for row in response.rows:
            event_name = row.dimension_values[0].value
            event_count = row.metric_values[0].value
            total_users = row.metric_values[1].value
            report_data["rows"].append([event_name, str(event_count), str(total_users)])
            
        return report_data
    except Exception as e:
        print(f"Error fetching events for property {property_id}: {e}")
        return None

def main():
    parser = argparse.ArgumentParser(description="Extract tracked GA4 events and user engagement counts across properties.")
    parser.add_argument("-p", "--property-id", help="Target GA4 property ID (e.g. 308634050). If omitted, processes all properties.")
    parser.add_argument("-sd", "--start-date", help="Start date in YYYY-MM-DD format.")
    parser.add_argument("-ed", "--end-date", help="End date in YYYY-MM-DD format.")
    parser.add_argument("-q", "--quarter", choices=["last", "q1", "q2", "q3", "q4"],
                        help="Select a calendar quarter preset (e.g. 'last' for previous complete quarter).")
    parser.add_argument("-o", "--output-format", default="csv_html",
                        choices=["console", "txt", "csv", "html", "csv_html"],
                        help="Output format (default: csv_html).")
    parser.add_argument("--limit", type=int, default=250, help="Maximum number of event rows to return per property.")
    args = parser.parse_args()

    # Determine date range
    if args.quarter == "last":
        start_date, end_date, q_label = get_last_calendar_quarter_dates()
        period_description = f"{start_date} to {end_date} ({q_label})"
    elif args.start_date and args.end_date:
        start_date = args.start_date
        end_date = args.end_date
        period_description = f"{start_date} to {end_date}"
    else:
        # Default fallback: last 30 days
        end_date = datetime.date.today().strftime('%Y-%m-%d')
        start_date = (datetime.date.today() - datetime.timedelta(days=30)).strftime('%Y-%m-%d')
        period_description = f"{start_date} to {end_date} (Last 30 Days)"

    print(f"Reporting Period: {period_description}")
    
    # Authenticate
    google_auth = ga4_client.get_google_auth()
    if not google_auth:
        print("Failed to authenticate with GA4 API. Check client_secret.json.")
        return
        
    data_client = ga4_client.get_data_client()
    if not data_client:
        print("Failed to get data client.")
        return
        
    # Get properties
    if args.property_id:
        prop_info = run_report.get_property_info_by_id(args.property_id)
        if not prop_info:
            print(f"Could not resolve property ID: {args.property_id}")
            return
        properties = [prop_info]
    else:
        properties = run_report.get_all_properties()
        if not properties:
            print("No properties found.")
            return

    print(f"Processing {len(properties)} property/properties...")

    output_function, _ = run_report.get_selected_output_format(args.output_format)

    for prop_info in properties:
        display_name = prop_info.get('display_name', 'Unknown')
        property_id = prop_info.get('property_id')
        
        print(f"\n--- Processing: {display_name} (ID: {property_id}) ---")
        report_data = get_event_list(property_id, data_client, start_date, end_date, limit=args.limit)
        
        if report_data:
            report_data['date_range'] = period_description
            output_function(report_data, prop_info, start_date, end_date)
        else:
            print(f"Skipping {display_name} due to error or no data.")

    print("\nEvent listing extraction complete. Check the 'output' directory for exported files.")

if __name__ == "__main__":
    main()
