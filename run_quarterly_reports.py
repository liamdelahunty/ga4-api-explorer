#!/usr/bin/env python3
"""
Runs key reports for the previous calendar quarter across the primary web properties:
- app.croneri.co.uk
- library.croneri.co.uk
- www.croneri.co.uk
- HR-inform UK (www.hr-inform.co.uk)
"""
import argparse
import datetime
import json
import os
import sys

# Add root folder to sys.path to ensure local imports work
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

import ga4_client
from run_report import run_dynamic_report, get_selected_output_format

DEFAULT_QUARTERLY_PROPERTIES = [
    {"name": "app.croneri.co.uk", "property_id": "308634050"},
    {"name": "Library Croneri", "property_id": "386965290"},
    {"name": "www.croneri.co.uk", "property_id": "309716917"},
    {"name": "HR-inform UK - GA4", "property_id": "397646972"}
]

DEFAULT_QUARTERLY_REPORTS = [
    "events_report",
    "traffic_acquisition_report",
    "top_pages_report",
    "device_type_report",
    "file_downloads_report",
    "outbound_clicks_report"
]

def load_properties_from_config(config_path="config/properties.json"):
    """Loads all configured properties from properties.json."""
    if not os.path.exists(config_path):
        return []
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("properties", [])
    except Exception as e:
        print(f"Error loading properties config: {e}")
        return []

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
    
    if prev_quarter == 4:
        next_quarter_start = datetime.date(prev_quarter_year + 1, 1, 1)
    else:
        next_quarter_start = datetime.date(prev_quarter_year, start_month + 3, 1)
        
    end_date = next_quarter_start - datetime.timedelta(days=1)
    label = f"Q{prev_quarter} {prev_quarter_year}"
    return start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'), label

def main():
    parser = argparse.ArgumentParser(description="Run quarterly reports across target GA4 properties.")
    parser.add_argument("-p", "--property-id", help="Filter and run for a single GA4 property ID.")
    parser.add_argument("-sd", "--start-date", help="Custom start date (YYYY-MM-DD).")
    parser.add_argument("-ed", "--end-date", help="Custom end date (YYYY-MM-DD).")
    parser.add_argument("-o", "--output-format", default="html", choices=["console", "txt", "csv", "html", "csv_html"],
                        help="Output format (default: html).")
    parser.add_argument("--all-properties", action="store_true", help="Run across all properties in properties.json instead of target 4.")
    parser.add_argument("--reports", help="Comma-separated list of report module names to run instead of the default list.")
    parser.add_argument("--no-cache", action="store_true", help="Bypass response caching.")
    
    args = parser.parse_args()

    # Determine date range
    if args.start_date and args.end_date:
        start_date = args.start_date
        end_date = args.end_date
        period_label = f"{start_date} to {end_date}"
    else:
        start_date, end_date, q_label = get_last_calendar_quarter_dates()
        period_label = f"{start_date} to {end_date} ({q_label})"

    print(f"======================================================================")
    print(f"GA4 Quarterly Reporting Pipeline")
    print(f"Reporting Period: {period_label}")
    print(f"======================================================================")

    # Resolve properties
    if args.property_id:
        all_props = load_properties_from_config()
        matching = [p for p in all_props if p.get("property_id") == args.property_id]
        if matching:
            target_properties = matching
        else:
            target_properties = [{"name": f"Property {args.property_id}", "property_id": args.property_id}]
    elif args.all_properties:
        target_properties = load_properties_from_config()
    else:
        target_properties = DEFAULT_QUARTERLY_PROPERTIES

    # Resolve report modules
    if args.reports:
        report_modules = [r.strip() for r in args.reports.split(",")]
    else:
        report_modules = DEFAULT_QUARTERLY_REPORTS

    print(f"Selected {len(target_properties)} property/properties and {len(report_modules)} report modules.")

    google_auth = ga4_client.get_google_auth()
    if not google_auth:
        print("Error: Could not authenticate with Google GA4 API. Check client_secret.json.")
        return

    ran_successfully = 0

    for prop in target_properties:
        p_name = prop.get("name")
        p_id = prop.get("property_id")
        
        prop_info = {
            "display_name": p_name,
            "property_id": p_id
        }

        print(f"\n----------------------------------------------------------------------")
        print(f"Processing: {p_name} (ID: {p_id})")
        print(f"----------------------------------------------------------------------")

        for module_name in report_modules:
            try:
                output_function, _ = get_selected_output_format(args.output_format, module_name)
                report_data = run_dynamic_report(
                    module_name,
                    p_id,
                    start_date,
                    end_date,
                    google_auth,
                    no_cache=args.no_cache
                )
                if report_data:
                    report_data['date_range'] = period_label
                    output_function(report_data, prop_info, start_date, end_date)
                    ran_successfully += 1
                else:
                    print(f"  [-] Failed to retrieve data for {module_name}")
            except Exception as e:
                print(f"  [-] Error executing {module_name} for {p_name}: {e}")

    print(f"\nQuarterly reporting complete! Successfully generated {ran_successfully} reports.")
    print("Files are available under the 'output/' directory.")

if __name__ == "__main__":
    main()
