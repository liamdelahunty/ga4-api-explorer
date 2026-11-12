import json
import os
import datetime
from google.analytics.data_v1beta.types import RunReportRequest, DateRange, Metric
import ga4_client
from google.analytics.admin_v1alpha.types import ListPropertiesRequest

def get_properties():
    """
    Retrieves the list of properties to query.
    Prioritises config/properties.json, then cache/properties_cache.json, then Admin API.
    """
    config_path = os.path.join("config", "properties.json")
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                props = data.get("properties", [])
                if props:
                    return [{"display_name": p.get("name"), "property_id": p.get("property_id")} for p in props]
        except Exception:
            pass

    cache_filepath = os.path.join("cache", "properties_cache.json")
    if os.path.exists(cache_filepath):
        try:
            with open(cache_filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass

    admin_client = ga4_client.get_admin_client()
    if not admin_client:
        return []
    try:
        all_accounts = list(admin_client.list_accounts())
        properties = []
        for account in all_accounts:
            request = ListPropertiesRequest(filter=f"ancestor:{account.name}")
            account_properties = list(admin_client.list_properties(request=request))
            for prop in account_properties:
                properties.append({
                    "display_name": prop.display_name,
                    "property_id": prop.name.split("/")[-1]
                })
        return properties
    except Exception as e:
        print(f"Error fetching properties from GA4 API: {e}")
        return []

def get_last_calendar_month_dates():
    """Calculates first and last date of the previous calendar month."""
    today = datetime.date.today()
    first_day_current = today.replace(day=1)
    last_day_prev = first_day_current - datetime.timedelta(days=1)
    first_day_prev = last_day_prev.replace(day=1)
    return first_day_prev.strftime('%Y-%m-%d'), last_day_prev.strftime('%Y-%m-%d')

def run_report(property_id, data_client, start_date=None, end_date=None):
    """
    Runs a cross-property traffic summary report returning New Users, Total Users,
    Sessions, and Engagement Rate for every configured property in a single report.
    """
    if not start_date or not end_date:
        start_date, end_date = get_last_calendar_month_dates()

    properties = get_properties()
    if not properties:
        print("No properties found to run the cross-property traffic summary report.")
        return None

    report_data = {
        "title": "All Properties Traffic Summary",
        "headers": [
            "Property Name",
            "Property ID",
            "New Users",
            "Total Users",
            "Sessions",
            "Engagement Rate"
        ],
        "rows": [],
        "explanation": "Summary of total traffic across all properties for the selected period, showing New Users, Total Users, Sessions, and Engagement Rate."
    }

    total_new_users = 0
    total_users_sum = 0
    total_sessions = 0
    total_engaged_sessions = 0

    for prop in properties:
        p_name = prop.get("display_name")
        p_id = prop.get("property_id")

        print(f"Fetching traffic summary for {p_name} ({p_id})...")

        request = RunReportRequest(
            property=f"properties/{p_id}",
            metrics=[
                Metric(name="newUsers"),
                Metric(name="totalUsers"),
                Metric(name="sessions"),
                Metric(name="engagedSessions"),
                Metric(name="engagementRate")
            ],
            date_ranges=[DateRange(start_date=start_date, end_date=end_date)]
        )

        try:
            response = data_client.run_report(request)
            if response.rows:
                vals = response.rows[0].metric_values
                new_users = int(float(vals[0].value or 0))
                total_users = int(float(vals[1].value or 0))
                sessions = int(float(vals[2].value or 0))
                engaged_sessions = int(float(vals[3].value or 0))

                try:
                    engagement_rate = f"{float(vals[4].value) * 100:.2f}%"
                except (ValueError, TypeError):
                    engagement_rate = vals[4].value

                report_data["rows"].append([
                    p_name,
                    p_id,
                    new_users,
                    total_users,
                    sessions,
                    engagement_rate
                ])

                total_new_users += new_users
                total_users_sum += total_users
                total_sessions += sessions
                total_engaged_sessions += engaged_sessions
            else:
                report_data["rows"].append([
                    p_name,
                    p_id,
                    0,
                    0,
                    0,
                    "0.00%"
                ])
        except Exception as e:
            print(f"Warning: Could not fetch data for {p_name} ({p_id}): {e}")
            report_data["rows"].append([
                p_name,
                p_id,
                0,
                0,
                0,
                "N/A"
            ])

    # Append overall portfolio summary row if multiple properties exist
    if len(report_data["rows"]) > 1 and total_sessions > 0:
        overall_eng_rate = f"{(total_engaged_sessions / total_sessions) * 100:.2f}%"
        report_data["rows"].append([
            "Total (All Properties)",
            "All",
            total_new_users,
            total_users_sum,
            total_sessions,
            overall_eng_rate
        ])

    return report_data
