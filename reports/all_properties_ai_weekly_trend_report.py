import datetime
import json
import os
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

DEFAULT_WEEKS = 12


def get_default_weekly_trend_dates(weeks=DEFAULT_WEEKS, ref_date=None):
    """
    Returns (start_date, end_date) spanning `weeks` complete ISO weeks (Monday-Sunday)
    ending on the Sunday of the most recently completed ISO week prior to `ref_date`.

    For example, when run on Monday 2026-12-14 with weeks=12:
      - Last complete Sunday: 2026-12-13 (2026-W50)
      - First Monday (12 weeks): 2026-09-21 (2026-W39)
    """
    if weeks is None or int(weeks) < 1:
        raise ValueError("weeks must be a positive integer")
    weeks = int(weeks)

    if ref_date is None:
        ref_date = datetime.date.today()

    # weekday(): Monday=0 .. Sunday=6; subtracting (weekday() + 1) days always lands on the prior Sunday
    last_complete_sunday = ref_date - datetime.timedelta(days=ref_date.weekday() + 1)
    first_monday = last_complete_sunday - datetime.timedelta(days=(weeks * 7) - 1)
    return first_monday.strftime("%Y-%m-%d"), last_complete_sunday.strftime("%Y-%m-%d")


def generate_iso_week_list(start_date_str, end_date_str):
    """Generates a sorted list of ISO week strings (YYYY-Www) spanning start_date to end_date."""
    start_dt = datetime.datetime.strptime(start_date_str, "%Y-%m-%d").date()
    end_dt = datetime.datetime.strptime(end_date_str, "%Y-%m-%d").date()

    weeks = []
    seen = set()
    curr = start_dt
    while curr <= end_dt:
        iso_year, iso_week, _ = curr.isocalendar()
        week_str = f"{iso_year}-W{iso_week:02d}"
        if week_str not in seen:
            seen.add(week_str)
            weeks.append(week_str)
        curr += datetime.timedelta(days=1)
    return weeks


def get_iso_week_metadata(weeks):
    """
    Returns a dict mapping each 'YYYY-Www' string to its Monday start and Sunday end dates.
    """
    meta = {}
    for week_str in weeks:
        try:
            year_part, week_part = week_str.split("-W")
            iso_year = int(year_part)
            iso_week = int(week_part)
            mon = datetime.date.fromisocalendar(iso_year, iso_week, 1)
            sun = datetime.date.fromisocalendar(iso_year, iso_week, 7)
            meta[week_str] = {
                "start": mon.strftime("%Y-%m-%d"),
                "end": sun.strftime("%Y-%m-%d"),
            }
        except (ValueError, AttributeError):
            meta[week_str] = {"start": "", "end": ""}
    return meta


def normalize_iso_week(raw_value):
    """Converts GA4 isoYearIsoWeek ('YYYYWW') into 'YYYY-Www'."""
    if not raw_value:
        return None
    val = str(raw_value).strip()
    if len(val) == 6 and val.isdigit():
        return f"{val[:4]}-W{val[4:]}"
    if "-W" in val:
        return val
    return None


def calculate_wow(current_val, previous_val):
    """
    Computes Week-on-Week (WoW) delta and percentage change.
    Returns dict with keys: current, previous, diff, pct, display, direction.
    """
    current_val = int(current_val or 0)
    previous_val = int(previous_val or 0)
    diff = current_val - previous_val

    if previous_val > 0:
        pct = round((diff / previous_val) * 100, 1)
        sign = "+" if pct > 0 else ""
        display = f"{sign}{pct:.1f}%"
        direction = "up" if diff > 0 else ("down" if diff < 0 else "flat")
    elif current_val > 0:
        pct = None
        display = "New"
        direction = "up"
    else:
        pct = 0.0
        display = "0.0%"
        direction = "flat"

    return {
        "current": current_val,
        "previous": previous_val,
        "diff": diff,
        "pct": pct,
        "display": display,
        "direction": direction,
    }


def get_properties():
    """Fetches GA4 properties, preferring cache if present."""
    cache_filepath = os.path.join("cache", "properties_cache.json")
    if os.path.exists(cache_filepath):
        try:
            with open(cache_filepath, "r", encoding="utf-8") as f:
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
                    "property_id": prop.name.split("/")[-1],
                })

        os.makedirs("cache", exist_ok=True)
        try:
            with open(cache_filepath, "w", encoding="utf-8") as f:
                json.dump(properties, f)
        except Exception:
            pass

        return properties
    except Exception as e:
        print(f"Error fetching properties from GA4 Admin API: {e}")
        return []


def query_property_ai_weekly_trends(property_id, data_client, start_date, end_date):
    """
    Executes a single GA4 Data API request for a property returning ISO-weekly AI metrics.
    Dimensions: isoYearIsoWeek, sessionSource, sessionMedium
    Metrics: activeUsers, sessions
    Filter: sessionMedium == 'ai-assistant' OR sessionSource matches AI_REGEX
    """
    request = RunReportRequest(
        property=f"properties/{property_id}",
        dimensions=[
            Dimension(name="isoYearIsoWeek"),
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
                                value=AI_MEDIUM,
                            ),
                        )
                    ),
                    FilterExpression(
                        filter=Filter(
                            field_name="sessionSource",
                            string_filter=Filter.StringFilter(
                                match_type=Filter.StringFilter.MatchType.PARTIAL_REGEXP,
                                value=AI_REGEX,
                            ),
                        )
                    ),
                ]
            )
        ),
        date_ranges=[DateRange(start_date=start_date, end_date=end_date)],
        order_bys=[
            OrderBy(
                dimension=OrderBy.DimensionOrderBy(dimension_name="isoYearIsoWeek"),
                desc=False,
            )
        ],
    )

    try:
        return data_client.run_report(request)
    except Exception as e:
        print(f"Error querying weekly AI trends for property {property_id}: {e}")
        return None


def run_report(property_id, data_client, start_date=None, end_date=None, weeks=DEFAULT_WEEKS):
    """
    Runs a weekly AI Traffic Trends report across all properties using GA4 isoYearIsoWeek.
    Defaults to 12 complete ISO weeks (supports 26 / 52 via --weeks or custom start/end dates).
    Includes Week-on-Week (WoW) comparisons between the latest and previous ISO weeks.
    """
    if not start_date or not end_date:
        start_date, end_date = get_default_weekly_trend_dates(weeks=weeks)

    week_list = generate_iso_week_list(start_date, end_date)
    week_meta = get_iso_week_metadata(week_list)
    properties = get_properties()

    if not properties:
        print("No properties found to run the weekly AI trend report on.")
        return None

    latest_week = week_list[-1] if len(week_list) >= 1 else None
    prev_week = week_list[-2] if len(week_list) >= 2 else None

    all_agents = set()
    all_agents_matrix = {}  # agent -> { week_str: { users, sessions } }
    properties_data = {}    # prop_id -> { display_name, agents, totals, wow, ... }

    for prop in properties:
        p_id = prop["property_id"]
        p_name = prop["display_name"]

        print(f"Querying weekly AI trends for property: {p_name} ({p_id})...")
        response = query_property_ai_weekly_trends(p_id, data_client, start_date, end_date)

        if not response or not response.rows:
            continue

        prop_has_data = False
        prop_agents = {}
        prop_total_users = 0
        prop_total_sessions = 0
        prop_latest_users = 0
        prop_prev_users = 0
        prop_latest_sessions = 0
        prop_prev_sessions = 0

        for row in response.rows:
            raw_week = row.dimension_values[0].value
            source = row.dimension_values[1].value
            medium = row.dimension_values[2].value if len(row.dimension_values) > 2 else ""

            week_str = normalize_iso_week(raw_week)
            if not week_str or week_str not in week_list:
                continue

            try:
                active_users = int(float(row.metric_values[0].value))
            except (ValueError, TypeError):
                active_users = 0

            try:
                sessions = int(float(row.metric_values[1].value))
            except (ValueError, TypeError):
                sessions = 0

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
            if week_str not in prop_agents[agent_name]:
                prop_agents[agent_name][week_str] = {"users": 0, "sessions": 0}

            prop_agents[agent_name][week_str]["users"] += active_users
            prop_agents[agent_name][week_str]["sessions"] += sessions
            prop_total_users += active_users
            prop_total_sessions += sessions

            if week_str == latest_week:
                prop_latest_users += active_users
                prop_latest_sessions += sessions
            elif week_str == prev_week:
                prop_prev_users += active_users
                prop_prev_sessions += sessions

            # Aggregate (All Properties) level
            if agent_name not in all_agents_matrix:
                all_agents_matrix[agent_name] = {}
            if week_str not in all_agents_matrix[agent_name]:
                all_agents_matrix[agent_name][week_str] = {"users": 0, "sessions": 0}

            all_agents_matrix[agent_name][week_str]["users"] += active_users
            all_agents_matrix[agent_name][week_str]["sessions"] += sessions

        if prop_has_data:
            top_prop_agent = "-"
            top_prop_agent_users = -1
            for ag, ag_weeks in prop_agents.items():
                ag_sum = sum(w_data["users"] for w_data in ag_weeks.values())
                if ag_sum > top_prop_agent_users:
                    top_prop_agent_users = ag_sum
                    top_prop_agent = ag

            properties_data[p_id] = {
                "property_id": p_id,
                "display_name": p_name,
                "agents": prop_agents,
                "total_users": prop_total_users,
                "total_sessions": prop_total_sessions,
                "latest_week_users": prop_latest_users,
                "prev_week_users": prop_prev_users,
                "wow_users": calculate_wow(prop_latest_users, prop_prev_users),
                "latest_week_sessions": prop_latest_sessions,
                "prev_week_sessions": prop_prev_sessions,
                "wow_sessions": calculate_wow(prop_latest_sessions, prop_prev_sessions),
                "top_agent": top_prop_agent,
                "top_agent_users": max(0, top_prop_agent_users),
            }

    sorted_agents = sorted(list(all_agents))
    sorted_properties = sorted(properties_data.values(), key=lambda p: p["display_name"].lower())

    # Calculate overall KPIs and WoW
    overall_users = 0
    overall_sessions = 0
    overall_latest_users = 0
    overall_prev_users = 0
    overall_latest_sessions = 0
    overall_prev_sessions = 0
    top_agent_name = "-"
    top_agent_users = 0
    top_property_name = "-"
    top_property_users = 0

    for ag, w_dict in all_agents_matrix.items():
        ag_total_users = sum(w_data["users"] for w_data in w_dict.values())
        ag_total_sessions = sum(w_data["sessions"] for w_data in w_dict.values())
        overall_users += ag_total_users
        overall_sessions += ag_total_sessions

        if latest_week and latest_week in w_dict:
            overall_latest_users += w_dict[latest_week]["users"]
            overall_latest_sessions += w_dict[latest_week]["sessions"]
        if prev_week and prev_week in w_dict:
            overall_prev_users += w_dict[prev_week]["users"]
            overall_prev_sessions += w_dict[prev_week]["sessions"]

        if ag_total_users > top_agent_users:
            top_agent_users = ag_total_users
            top_agent_name = ag

    for p_info in sorted_properties:
        if p_info["total_users"] > top_property_users:
            top_property_users = p_info["total_users"]
            top_property_name = p_info["display_name"]

    overall_wow_users = calculate_wow(overall_latest_users, overall_prev_users)
    overall_wow_sessions = calculate_wow(overall_latest_sessions, overall_prev_sessions)

    # Flat rows for CSV / console export
    flat_rows = []
    for ag in sorted_agents:
        for w in week_list:
            w_data = all_agents_matrix.get(ag, {}).get(w, {"users": 0, "sessions": 0})
            if w_data["users"] > 0 or w_data["sessions"] > 0:
                meta = week_meta.get(w, {"start": "", "end": ""})
                flat_rows.append([
                    "All Properties",
                    ag,
                    w,
                    meta["start"],
                    meta["end"],
                    str(w_data["users"]),
                    str(w_data["sessions"]),
                ])

    for p_info in sorted_properties:
        p_name = p_info["display_name"]
        for ag, w_dict in p_info["agents"].items():
            for w in week_list:
                w_data = w_dict.get(w, {"users": 0, "sessions": 0})
                if w_data["users"] > 0 or w_data["sessions"] > 0:
                    meta = week_meta.get(w, {"start": "", "end": ""})
                    flat_rows.append([
                        p_name,
                        ag,
                        w,
                        meta["start"],
                        meta["end"],
                        str(w_data["users"]),
                        str(w_data["sessions"]),
                    ])

    num_weeks = len(week_list)
    week_word = "Week" if num_weeks == 1 else "Weeks"

    report_data = {
        "title": "All Properties AI Traffic Weekly Trends",
        "special_type": "all_properties_ai_weekly_trend_report",
        "date_range": f"{start_date} to {end_date}",
        "start_date": start_date,
        "end_date": end_date,
        "weeks": week_list,
        "week_count": num_weeks,
        "week_meta": week_meta,
        "latest_week": latest_week,
        "prev_week": prev_week,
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
            "top_property_users": f"{top_property_users:,}",
            "latest_week": latest_week or "-",
            "prev_week": prev_week or "-",
            "latest_week_users": f"{overall_latest_users:,}",
            "prev_week_users": f"{overall_prev_users:,}",
            "wow_users": overall_wow_users,
            "latest_week_sessions": f"{overall_latest_sessions:,}",
            "prev_week_sessions": f"{overall_prev_sessions:,}",
            "wow_sessions": overall_wow_sessions,
        },
        "json_data": {
            "all": all_agents_matrix,
            "properties": {p["property_id"]: p for p in sorted_properties},
            "weeks": week_list,
            "week_meta": week_meta,
            "latest_week": latest_week,
            "prev_week": prev_week,
            "agents": sorted_agents,
        },
        "headers": ["Property", "AI Agent", "ISO Week", "Week Start", "Week End", "Active Users", "Sessions"],
        "rows": flat_rows,
        "explanation": (
            f"This report tracks weekly AI traffic trends (Active Users and Sessions) across all GA4 properties "
            f"over {num_weeks} ISO {week_word.lower()} ({start_date} to {end_date}) using the GA4 isoYearIsoWeek dimension (Monday–Sunday). "
            f"Week-on-Week (WoW) comparisons compare the latest ISO week ({latest_week or 'N/A'}) against the previous ISO week ({prev_week or 'N/A'}). "
            f"AI data is gathered by filtering for sessions with the '{AI_MEDIUM}' medium "
            f"or matching session sources against the regular expression: {AI_REGEX}."
        ),
    }

    return report_data
