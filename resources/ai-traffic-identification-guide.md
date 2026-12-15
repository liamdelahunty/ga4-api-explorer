# GA4 AI Traffic Identification & Collation Guide

This guide details how artificial intelligence (AI) agents, chatbots, and generative search discovery tools are identified, queried, and collated within the GA4 API Explorer project.

---

## 1. Overview & Architecture

Tracking referral traffic from generative artificial intelligence tools (such as ChatGPT, Perplexity, and Google Gemini) is a core part of Generative Engine Optimisation (GEO).

In this repository, AI traffic analysis is delivered via four complementary modules:

1. **[`reports/ai_traffic_acquisition_report.py`](file:///home/liamvictor/projects/ga4-api-explorer/reports/ai_traffic_acquisition_report.py)**: The single-property extraction engine that queries the GA4 Data API using a regular expression filter on `sessionSource` and `ai-assistant` medium.
2. **[`reports/all_properties_ai_traffic_report.py`](file:///home/liamvictor/projects/ga4-api-explorer/reports/all_properties_ai_traffic_report.py)**: The cross-property collation engine that executes the single-property report across all accessible GA4 properties and aggregates the data into a side-by-side comparison matrix.
3. **[`reports/all_properties_ai_trend_report.py`](file:///home/liamvictor/projects/ga4-api-explorer/reports/all_properties_ai_trend_report.py)**: The longitudinal 13-month trend engine that tracks AI agent traffic over time across all properties, featuring an interactive chart that allows switching between aggregate cross-property view and individual property views.
4. **[`reports/all_properties_ai_weekly_trend_report.py`](file:///home/liamvictor/projects/ga4-api-explorer/reports/all_properties_ai_weekly_trend_report.py)**: The weekly cross-property trend engine using GA4's `isoYearIsoWeek` dimension (Monday–Sunday). Defaults to 12 complete ISO weeks (supporting 26 or 52 weeks via `-w`/`--weeks`, or custom `-sd`/`-ed` dates) and provides Week-on-Week (WoW) comparisons alongside interactive charts and tables.

---

## 2. Identification Process

### Dimension and Filter Configuration

AI traffic is identified at the query layer via the Google Analytics Data API (`RunReportRequest`) using a combined `or_group` filter:

* **Target Dimensions**:
  * `sessionMedium`: GA4's native AI Assistant medium (`ai-assistant`).
  * `sessionSource`: The source from which the session originated (typically extracted from the HTTP `Referer` header).
* **Match Mechanism**:
  * `sessionMedium`: `Filter.StringFilter.MatchType.EXACT` matching `ai-assistant`.
  * `sessionSource`: `Filter.StringFilter.MatchType.PARTIAL_REGEXP` matching against `AI_REGEX`.
  * The two criteria are joined in a `FilterExpression(or_group=...)`, ensuring sessions are captured if GA4 classifies them under the `ai-assistant` medium or if their source matches known AI tools.

### Detection Regular Expression

The identification pattern is defined in [`reports/ai_traffic_acquisition_report.py`](file:///home/liamvictor/projects/ga4-api-explorer/reports/ai_traffic_acquisition_report.py#L12):

```regex
chatgpt|openai|perplexity|gemini\.google|anthropic|claude|copilot|bard\.google
```

### Covered AI Discovery Tools & Agents

| Regex Token | Targeted Tool / Platform | Typical Matching GA4 Session Sources |
| :--- | :--- | :--- |
| `chatgpt` | OpenAI ChatGPT | `chatgpt.com`, `android-app://com.openai.chatgpt` |
| `openai` | OpenAI Platform & services | `openai.com`, `chat.openai.com` |
| `perplexity` | Perplexity AI search engine | `perplexity.ai`, `labs.perplexity.ai` |
| `gemini\.google` | Google Gemini | `gemini.google.com` |
| `anthropic` | Anthropic corporate / research domains | `anthropic.com` |
| `claude` | Anthropic Claude chatbot | `claude.ai` |
| `copilot` | Microsoft Copilot / Bing AI | `copilot.microsoft.com` |
| `bard\.google` | Google Bard (legacy referrer for Gemini) | `bard.google.com` |

---

## 3. Metrics Evaluated

### Single Property Report (`ai_traffic_acquisition_report.py`)

When queried for an individual property, the report retrieves:
* `totalUsers`
* `activeUsers`
* `sessions`
* `engagedSessions`
* `engagementRate`
* `conversions`

### All Properties Collation Report (`all_properties_ai_traffic_report.py`)

When collating across all properties, the collation isolates:
* **Metric**: `activeUsers` (extracted from column index 3 of each property's results).
* **Dimensions**: `sessionSource` (column index 0) and `sessionMedium` (column index 1, used as a fallback if the source is generic or unset).

### All Properties Weekly Trend Report (`all_properties_ai_weekly_trend_report.py`)

When analysing weekly trends across all properties, the report queries:
* **Dimensions**: `isoYearIsoWeek` (normalised from `YYYYWW` to `YYYY-Www`), `sessionSource`, and `sessionMedium`.
* **Metrics**: `activeUsers` and `sessions`.
* **Default Window**: Last 12 complete ISO weeks (Monday–Sunday), ending on the Sunday of the most recently completed ISO week. Configurable to 26 or 52 complete ISO weeks via `-w`/`--weeks`, or any custom period via `-sd`/`-ed`.
* **Week-on-Week (WoW) Comparisons**: Compares the latest complete ISO week against the immediately preceding ISO week across KPI summary cards, a live filterable WoW summary strip, chart tooltips, the per-agent breakdown matrix (`WoW Δ` and `WoW %`), and the per-property summary table.
* **Presentation & Output**: Rendered with [`templates/all-properties-ai-weekly-trend-report-template.html`](file:///home/liamvictor/projects/ga4-api-explorer/templates/all-properties-ai-weekly-trend-report-template.html) and saved to `output/account/all-properties-ai-weekly-trend-report-<start_date>-to-<end_date>.html`. CSV exports provide flat rows with `Property`, `AI Agent`, `ISO Week`, `Week Start`, `Week End`, `Active Users`, and `Sessions`.

```bash
# Default 12 complete ISO weeks
python3 run_report.py -r all_properties_ai_weekly_trend_report -o html

# 26 or 52 complete ISO weeks
python3 run_report.py -r all_properties_ai_weekly_trend_report -w 26 -o html
python3 run_report.py -r all_properties_ai_weekly_trend_report --weeks 52 -o csv_html
```

---

## 4. Cross-Property Collation Logic

The collation process executed by [`reports/all_properties_ai_traffic_report.py`](file:///home/liamvictor/projects/ga4-api-explorer/reports/all_properties_ai_traffic_report.py) follows these sequential steps:

1. **Property Discovery**:
   - Calls `get_properties()`, which checks `cache/properties_cache.json`.
   - If the cache is absent or invalid, it falls back to the GA4 Admin API via `ga4_client.get_admin_client().list_properties()`.
2. **Sequential Querying**:
   - Iterates through each property ID and invokes `run_single_ai_report(p_id, data_client, start_date, end_date)`.
3. **Dynamic Source Aggregation**:
   - For every row returned by a property, the script reads `agent_source = row[0]`, `medium = row[1]`, and `active_users = row[3]`.
   - Determines the agent label (using `agent_source`, or defaulting to `ai-assistant` if the source is generic `(direct)` / `(not set)` with an `ai-assistant` medium).
   - It stores the active user count in a nested dictionary: `property_data[p_id]["agents"][agent_name]`.
   - It records the agent in a set: `ai_agents.add(agent_name)`. This ensures that any AI agent present in at least one property dynamically becomes a column in the final report.
4. **Matrix Construction**:
   - Properties are sorted alphabetically by display name.
   - Discovered AI agents are sorted alphabetically.
   - Column headers are constructed as: `["Property"] + sorted_agents + ["Total"]`.
   - Rows are populated with the active user counts for each discovered agent (filling with `0` if a property received no traffic from that agent), followed by the row total for that property.
5. **Presentation & Rendering**:
   - Passed to [`output_manager.py`](file:///home/liamvictor/projects/ga4-api-explorer/output_manager.py) and rendered with [`templates/all-properties-ai-traffic-report-template.html`](file:///home/liamvictor/projects/ga4-api-explorer/templates/all-properties-ai-traffic-report-template.html).
   - Generates summary KPI cards (Properties analysed, AI Agents detected, Total Active Users, Top AI Agent, Top Property) and an AI Source Summary table.

---

## 5. Limitations & Future Considerations

* **Referrer Stripping**: GA4 attribution relies on HTTP referrer headers or tagged campaign parameters. When an AI tool does not transmit a referrer header or opens links within stripped mobile web views, traffic may be classified under `(direct) / (none)` rather than the AI agent.
* **Emerging AI Engines**: New generative search engines and chatbots continue to launch. The regex should be expanded as new referral patterns emerge. Potential future additions:
  - DeepSeek (`deepseek`)
  - Grok / xAI (`grok\.com`, `x\.ai`)
  - Meta AI (`meta\.ai`)
  - Mistral / Le Chat (`mistral\.ai`)
  - DuckDuckGo AI (`duckduckgo`)
* **Extending the Pattern**:
  To add a new AI source, update `AI_REGEX` in [`reports/ai_traffic_acquisition_report.py`](file:///home/liamvictor/projects/ga4-api-explorer/reports/ai_traffic_acquisition_report.py#L12). All four AI reports (single-property, all-properties collation, monthly trends, and weekly trends) automatically inherit and apply the updated pattern.
