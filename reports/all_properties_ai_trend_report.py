import datetime
import json
import os
from dateutil.relativedelta import relativedelta
from google.analytics.admin_v1alpha.types import ListPropertiesRequest
from google.analytics.data_v1beta.types import (
    RunReportRequest,
    DateRange,
    Dimension,
    Metric,
    FilterExpression,
    Filter,
    FilterExpressionList,
    OrderBy,
)
import ga4_client
from reports.ai_traffic_acquisition_report import AI_REGEX, AI_MEDIUM

def get_default_trend_dates(ref_date=None):
    """
    Returns (start_date, end_date) for 13 complete calendar months.
    When run on 2026-10-05, returns ('2025-08-01', '2026-09-30').
    """
    if ref_date is None:
        ref_date = datetime.date.today()
    # First day of the current month
    first_day_curr = ref_date.replace(day=1)
    # Last day of the previous complete calendar month
    last_day_prev = first_day_curr - datetime.timedelta(days=1)
    # 13 complete months prior
    first_day_start = last_day_prev.replace(day=1) - relativedelta(months=13)
    return first_day_start.strftime('%Y-%m-%d'), last_day_prev.strftime('%Y-%m-%d')

def generate_month_list(start_date_str, end_date_str):
    """Generates a sorted list of YYYY-MM strings spanning start_date to end_date."""
    s_dt = datetime.datetime.strptime(start_date_str, "%Y-%m-%d").date().replace(day=1)
    e_dt = datetime.datetime.strptime(end_date_str, "%Y-%m-%d").date().replace(day=1)
    months = []
    curr = s_dt
    while curr <= e_dt:
        months.append(curr.strftime("%Y-%m"))
        curr += relativedelta(months=1)
    return months

def get_properties():
    """Fetches GA4 properties, preferring cache if present."""
    cache_filepath = os.path.join("cache", "properties_cache.json")
    if os.path.exists(cache_filepath):
        try:
            with open(cache_filepath, 'r', encoding='utf-8') as f:
                cached = json.load(f)
                if cached:
                    return cached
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
                    "property_id": prop.name.split('/')[-1]
                })

        # Save to cache
        os.makedirs("cache", exist_ok=True)
        try:
            with open(cache_filepath, 'w', encoding='utf-8') as f:
                json.dump(properties, f)
        except Exception:
            pass

        return properties
    except Exception as e:
        print(f"Error fetching properties from GA4 Admin API: {e}")
        return []

def query_property_ai_trends(property_id, data_client, start_date, end_date):
    """
    Executes a single GA4 Data API request for a property returning monthly AI metrics.
    Dimensions: yearMonth, sessionSource, sessionMedium
    Metrics: activeUsers, sessions
    Filter: sessionMedium == 'ai-assistant' OR sessionSource matches AI_REGEX
    """
    request = RunReportRequest(
        property=f"properties/{property_id}",
        dimensions=[
            Dimension(name="yearMonth"),
            Dimension(name="sessionSource"),
            Dimension(name="sessionMedium"),
        ],
        metrics=[
            Metric(name="activeUsers"),
            Metric(name="sessions"),
        ],
        dimension_filter=FilterExpression(
            or_group=FilterExpressionList(
                expressions=[
                    FilterExpression(
                        filter=Filter(
                            field_name="sessionMedium",
                            string_filter=Filter.StringFilter(
                                match_type=Filter.StringFilter.MatchType.EXACT,
                                value=AI_MEDIUM
                            )
                        )
                    ),
                    FilterExpression(
                        filter=Filter(
                            field_name="sessionSource",
                            string_filter=Filter.StringFilter(
                                match_type=Filter.StringFilter.MatchType.PARTIAL_REGEXP,
                                value=AI_REGEX
                            )
                        )
                    )
                ]
            )
        ),
        date_ranges=[DateRange(start_date=start_date, end_date=end_date)],
        order_bys=[OrderBy(dimension=OrderBy.DimensionOrderBy(dimension_name="yearMonth"))]
    )

    try:
        return data_client.run_report(request)
    except Exception as e:
        print(f"Error querying AI trends for property {property_id}: {e}")
        return None

def run_report(property_id, data_client, start_date=None, end_date=None):
    """
    Runs an AI Traffic Trends report across all properties over 13 complete months.
    Top-level graph displays individual agents across all properties.
    Individual properties can be separated out in the interactive view.
    """
    if not start_date or not end_date:
        start_date, end_date = get_default_trend_dates()

    months = generate_month_list(start_date, end_date)
    properties = get_properties()

    if not properties:
        print("No properties found to run the AI trend report on.")
        return None

    all_agents = set()
    all_agents_matrix = {} # agent -> { month: { users, sessions } }
    properties_data = {}   # prop_id -> { display_name, agents: { agent -> { month: { users, sessions } } }, total_users, total_sessions }

    for prop in properties:
        p_id = prop["property_id"]
        p_name = prop["display_name"]

        print(f"Querying AI trends for property: {p_name} ({p_id})...")
        response = query_property_ai_trends(p_id, data_client, start_date, end_date)

        if not response or not response.rows:
            continue

        prop_has_data = False
        prop_agents = {}
        prop_total_users = 0
        prop_total_sessions = 0

        for row in response.rows:
            ym = row.dimension_values[0].value
            source = row.dimension_values[1].value
            medium = row.dimension_values[2].value if len(row.dimension_values) > 2 else ""

            month_str = f"{ym[:4]}-{ym[4:]}"
            if month_str not in months:
                continue

            try:
                active_users = int(float(row.metric_values[0].value))
            except (ValueError, TypeError):
                active_users = 0

            try:
                sessions = int(float(row.metric_values[1].value))
            except (ValueError, TypeError):
                sessions = 0

            # Determine agent name
            if (not source or source in ("(direct)", "(not set)")) and medium == AI_MEDIUM:
                agent_name = AI_MEDIUM
            else:
                agent_name = source or AI_MEDIUM

            agent_name = agent_name.strip()
            all_agents.add(agent_name)
            prop_has_data = True

            # Property-level aggregation
            if agent_name not in prop_agents:
                prop_agents[agent_name] = {}
            if month_str not in prop_agents[agent_name]:
                prop_agents[agent_name][month_str] = {"users": 0, "sessions": 0}

            prop_agents[agent_name][month_str]["users"] += active_users
            prop_agents[agent_name][month_str]["sessions"] += sessions
            prop_total_users += active_users
            prop_total_sessions += sessions

            # Aggregate (All Properties) level
            if agent_name not in all_agents_matrix:
                all_agents_matrix[agent_name] = {}
            if month_str not in all_agents_matrix[agent_name]:
                all_agents_matrix[agent_name][month_str] = {"users": 0, "sessions": 0}

            all_agents_matrix[agent_name][month_str]["users"] += active_users
            all_agents_matrix[agent_name][month_str]["sessions"] += sessions

        if prop_has_data:
            # Determine top agent for this property
            top_prop_agent = "-"
            top_prop_agent_users = -1
            for ag, ag_months in prop_agents.items():
                ag_sum = sum(m_data["users"] for m_data in ag_months.values())
                if ag_sum > top_prop_agent_users:
                    top_prop_agent_users = ag_sum
                    top_prop_agent = ag

            properties_data[p_id] = {
                "property_id": p_id,
                "display_name": p_name,
                "agents": prop_agents,
                "total_users": prop_total_users,
                "total_sessions": prop_total_sessions,
                "top_agent": top_prop_agent,
                "top_agent_users": max(0, top_prop_agent_users)
            }

    sorted_agents = sorted(list(all_agents))
    sorted_properties = sorted(properties_data.values(), key=lambda p: p["display_name"].lower())

    # Calculate overall KPIs
    overall_users = 0
    overall_sessions = 0
    top_agent_name = "-"
    top_agent_users = 0
    top_property_name = "-"
    top_property_users = 0

    for ag, m_dict in all_agents_matrix.items():
        ag_total_users = sum(m_data["users"] for m_data in m_dict.values())
        ag_total_sessions = sum(m_data["sessions"] for m_data in m_dict.values())
        overall_users += ag_total_users
        overall_sessions += ag_total_sessions
        if ag_total_users > top_agent_users:
            top_agent_users = ag_total_users
            top_agent_name = ag

    for p_info in sorted_properties:
        if p_info["total_users"] > top_property_users:
            top_property_users = p_info["total_users"]
            top_property_name = p_info["display_name"]

    # Flat rows for CSV / console export fallback
    flat_rows = []
    # 1. All properties aggregate rows
    for ag in sorted_agents:
        for m in months:
            m_data = all_agents_matrix.get(ag, {}).get(m, {"users": 0, "sessions": 0})
            if m_data["users"] > 0 or m_data["sessions"] > 0:
                flat_rows.append(["All Properties", ag, m, str(m_data["users"]), str(m_data["sessions"])])

    # 2. Individual property rows
    for p_info in sorted_properties:
        p_name = p_info["display_name"]
        for ag, m_dict in p_info["agents"].items():
            for m in months:
                m_data = m_dict.get(m, {"users": 0, "sessions": 0})
                if m_data["users"] > 0 or m_data["sessions"] > 0:
                    flat_rows.append([p_name, ag, m, str(m_data["users"]), str(m_data["sessions"])])

    report_data = {
        "title": "All Properties AI Traffic Trends",
        "special_type": "all_properties_ai_trend_report",
        "date_range": f"{start_date} to {end_date}",
        "start_date": start_date,
        "end_date": end_date,
        "months": months,
        "all_agents": sorted_agents,
        "properties_list": sorted_properties,
        "summary": {
            "total_users": f"{overall_users:,}",
            "total_sessions": f"{overall_sessions:,}",
            "total_properties": len(sorted_properties),
            "total_ai_agents": len(sorted_agents),
            "top_agent_name": top_agent_name,
            "top_agent_users": f"{top_agent_users:,}",
            "top_property_name": top_property_name,
            "top_property_users": f"{top_property_users:,}"
        },
        "json_data": {
            "all": all_agents_matrix,
            "properties": {p["property_id"]: p for p in sorted_properties},
            "months": months,
            "agents": sorted_agents
        },
        "headers": ["Property", "AI Agent", "Month", "Active Users", "Sessions"],
        "rows": flat_rows,
        "explanation": (
            "This report tracks longitudinal AI traffic trends (Active Users and Sessions) across all GA4 properties for the last 13 complete months. "
            "The top-level graph shows individual AI agents across all properties, with the ability to separate out individual properties over time. "
            f"AI data is gathered by filtering for sessions with the '{AI_MEDIUM}' medium "
            f"or matching session sources against the regular expression: {AI_REGEX}."
        )
    }

    return report_data
