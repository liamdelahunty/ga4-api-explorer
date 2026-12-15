# GA4 Quarterly Event Audit & Remarketing Optimisation Guide

This document accompanies the paywall strategy outlined in [paywall-strategy-executive-brief-commercial-redaction.html](file:///home/liamvictor/projects/paywall/paywall-strategy-executive-brief-commercial-redaction.html). It provides an audit of all Google Analytics 4 (GA4) events currently tracked across Croner's primary digital estate for the last completed quarter (**Q3 2026: 1 July 2026 to 30 September 2026**), identifies critical remarketing blind spots, details code base changes in [ga4-api-explorer](file:///home/liamvictor/projects/ga4-api-explorer/), and outlines exact command-line procedures to run quarterly reports.

---

## 1. Executive Summary & Strategic Context

In the executive brief for commercial redaction, **Stage 0 ("Bank Audiences Now")** calls for immediate capture of Croner's 395,000 quarterly organic visitors into remarketing pools prior to altering page templates or crawler visibility. 

When cross-referencing this strategic goal against live GA4 Data API event records, a stark operational divide emerges:

| Digital Property | GA4 Property ID | Q3 Page Views | Q3 Active Users | Remarketing / Conversion Events Tracked | Readiness Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `app.croneri.co.uk` | `308634050` | 1,146,023 | 405,280 | **None** (Only standard views & video plays) | <span style="color:red">Dark / Unmonetised</span> |
| `library.croneri.co.uk` | `386965290` | 2,086,303 | 382,736 | **None** (Minor scrolls & third-party tags) | <span style="color:red">Dark / Unmonetised</span> |
| `www.croneri.co.uk` | `309716917` | 411,671 | 202,945 | `utm-form-submit` (2,655), `form_start` (42,120) | <span style="color:green">Instrumented (Low Volume)</span> |
| `www.hr-inform.co.uk` | `397646972` | 233,323 | 141,655 | `request_demo_page` (11,518), `form_submit` (15,453) | <span style="color:blue">Benchmark Implementation</span> |

### Key Strategic Finding
Over **95.9% of Croner's organic audience** resides on `library` and `app` (combining for **3.23 million page views and 791,000 distinct users** in Q3 alone). However, neither subdomain currently emits lead conversion, demo interest, or remarketing audience events. 

To achieve the commercial goals of the paywall brief, GTM retargeting pixels and GA4 event tracking must be deployed across `library` and `app` immediately, replicating the event taxonomy already working on `hr-inform.co.uk` and `www.croneri.co.uk`.

---

## 2. Comprehensive Event Inventories (Q3 2026: 1 July – 30 September 2026)

### A. `app.croneri.co.uk` (Property ID: `308634050`)
Contains 9 total event types:

| Event Name | Event Count | Total Users | Commercial Classification |
| :--- | :--- | :--- | :--- |
| `page_view` | 1,146,023 | 405,280 | Core Traffic Metric |
| `session_start` | 565,350 | 405,162 | Core Traffic Metric |
| `first_visit` | 384,506 | 385,469 | New Acquisition Metric |
| `Play` | 23 | 21 | Video Interaction |
| `25% Watched` | 10 | 10 | Video Milestone |
| `50% Watched` | 8 | 8 | Video Milestone |
| `75% Watched` | 7 | 7 | Video Milestone |
| `100% Watched` | 5 | 5 | Video Milestone |
| `Clicked Link - cipd.hr-inform.co` | 3 | 3 | Cross-Domain Referral |

### B. `library.croneri.co.uk` (Property ID: `386965290`)
Contains 368 event types (dominated by third-party scraper noise):

| Event Name | Event Count | Total Users | Commercial Classification |
| :--- | :--- | :--- | :--- |
| `page_view` | 2,086,303 | 382,736 | Core Traffic Metric |
| `session_start` | 697,260 | 385,935 | Core Traffic Metric |
| `first_visit` | 343,396 | 340,644 | New Acquisition Metric |
| `Scroll` | 993 | 176 | Engagement Metric |
| `view` | 780 | 640 | Engagement Metric |
| `Impression` | 731 | 305 | Ad/Banner View |
| `Freestar_AdNet` | 650 | 537 | Scraper/Network Injection |
| `Play` | 585 | 499 | Video Interaction |
| `click` | 445 | 398 | Outbound / Link Click |
| Video Milestones (25%–100%) | 1,154 | 499 | Video Engagement |
| Miscellaneous Scraper Queries | ~1,500 | - | Dirty/Rogue Parameters |

### C. `www.croneri.co.uk` (Property ID: `309716917`)
Contains 12 event types:

| Event Name | Event Count | Total Users | Commercial Classification |
| :--- | :--- | :--- | :--- |
| `page_view` | 411,671 | 202,945 | Core Traffic Metric |
| `session_start` | 259,354 | 203,076 | Core Traffic Metric |
| `first_visit` | 187,130 | 184,477 | New Acquisition Metric |
| `user_engagement` | 167,011 | 107,173 | Active User Engagement |
| `scroll` | 43,439 | 32,737 | Scroll Depth |
| `form_start` | 42,120 | 31,231 | High Intent Lead Funnel |
| `view_search_results` | 24,420 | 19,535 | On-Site Search |
| `utm-form-submit` | 2,655 | 2,243 | **Primary Commercial Lead** |
| `click` | 1,247 | 1,038 | Outbound Link Click |
| `utm-form-error` | 369 | 25 | Form Friction |
| `file_download` | 330 | 137 | Content Engagement |
| `form_submit` | 27 | 15 | Secondary Form Submission |

### D. `www.hr-inform.co.uk` (Property ID: `397646972`)
Contains 16 event types:

| Event Name | Event Count | Total Users | Commercial Classification |
| :--- | :--- | :--- | :--- |
| `page_view` | 233,323 | 141,655 | Core Traffic Metric |
| `session_start` | 178,378 | 141,636 | Core Traffic Metric |
| `user_engagement` | 140,358 | 85,102 | Active User Engagement |
| `first_visit` | 131,423 | 131,083 | New Acquisition Metric |
| `scroll` | 39,239 | 29,716 | Scroll Depth |
| `form_start` | 24,524 | 11,719 | Funnel Initiation |
| `view_search_results` | 24,181 | 19,108 | On-Site Search |
| `form_submit` | 15,453 | 5,476 | **High-Volume Conversion** |
| `request_demo_page` | 11,518 | 9,259 | **Explicit Demo Request** |
| `file_download` | 9,447 | 7,876 | Asset Download |
| `engaged_users__3_or_more_` | 6,804 | 6,055 | Qualified Returning Cohort |
| `click` | 5,234 | 2,276 | Outbound / Link Click |
| `HRI_Landbot_Start` | 4,074 | 3,510 | Conversational Bot Funnel |
| `utm-form-submit` | 1,163 | 989 | Attributed Campaign Lead |
| `utm-form-error` | 566 | 76 | Form Friction |
| `registered_lite_user` | 3 | 1 | Freemium Registration |

---

## 3. Code Base Audit & Enhancements

### Key Findings in `ga4-api-explorer`
1. **Dynamic Extensibility:** `run_report.py` discovers any report in `reports/` via dynamic import, but lacked a dedicated event listing report.
2. **Hardcoded Legacy Tool:** `list_events.py` in the root directory lacked argument handling, was hardcoded to a 30-day window, and only returned `eventCount` without `totalUsers`.
3. **Mismatched Lead Quality Filter:** `reports/lead_quality_by_channel_report.py` filters on `eventName == "generate_lead"`. Because none of the properties use the generic `generate_lead` standard (opting for `utm-form-submit` and `request_demo_page`), that report returned 0 conversions across all properties.

### Enhancements Made to the Code Base
- **[reports/events_report.py](file:///home/liamvictor/projects/ga4-api-explorer/reports/events_report.py):** Newly created report module that queries `eventName`, `eventCount`, and `totalUsers`, sorted descending. Integrates directly into [run_report.py](file:///home/liamvictor/projects/ga4-api-explorer/run_report.py).
- **[list_events.py](file:///home/liamvictor/projects/ga4-api-explorer/list_events.py):** Refactored to support CLI flags (`-p`, `-sd`, `-ed`, `-q last`, `-o`), returning clean tables and supporting both single-property and global exports.
- **[run_quarterly_reports.py](file:///home/liamvictor/projects/ga4-api-explorer/run_quarterly_reports.py):** Created a purpose-built quarterly runner that automatically resolves the previous completed quarter (Q3: `2026-07-01` to `2026-09-30`) and runs reports across the 4 key properties.

---

## 4. How to Run for the Last Quarter

All commands should be executed from within `/home/liamvictor/projects/ga4-api-explorer`:

### Method 1: Automated Multi-Property Quarterly Runner (Recommended)
Generates reports for `app`, `library`, `www`, and `hr-inform` for the last calendar quarter:

```bash
# Generate full HTML reports across the 4 properties
python3 run_quarterly_reports.py -o html

# Preview in terminal console
python3 run_quarterly_reports.py -o console

# Run only the Events Breakdown Report across all 4 properties
python3 run_quarterly_reports.py --reports events_report -o html
```

### Method 2: Individual Property Runs via `run_report.py`
Run specific reports for a chosen property and date range:

```bash
# 1. app.croneri.co.uk (ID: 308634050)
python3 run_report.py -p 308634050 -r events_report -sd 2026-07-01 -ed 2026-09-30 -o html
python3 run_report.py -p 308634050 -r traffic_acquisition_report -sd 2026-07-01 -ed 2026-09-30 -o html

# 2. Library Croneri (ID: 386965290)
python3 run_report.py -p 386965290 -r events_report -sd 2026-07-01 -ed 2026-09-30 -o html
python3 run_report.py -p 386965290 -r top_pages_report -sd 2026-07-01 -ed 2026-09-30 -o html

# 3. www.croneri.co.uk (ID: 309716917)
python3 run_report.py -p 309716917 -r events_report -sd 2026-07-01 -ed 2026-09-30 -o html
python3 run_report.py -p 309716917 -r lead_quality_by_channel_report -sd 2026-07-01 -ed 2026-09-30 -o html

# 4. HR-inform UK - GA4 (ID: 397646972)
python3 run_report.py -p 397646972 -r events_report -sd 2026-07-01 -ed 2026-09-30 -o html
python3 run_report.py -p 397646972 -r file_downloads_report -sd 2026-07-01 -ed 2026-09-30 -o html
```

### Method 3: Interactive Single-Command Event Audits via `list_events.py`
```bash
# Inspect Library Croneri for last quarter in the terminal:
python3 list_events.py -p 386965290 -q last -o console

# Export CSV and HTML event lists for all 4 properties:
python3 list_events.py -q last -o csv_html
```

---

## 5. Remarketing Implementation Blueprint ("Stage 0")

To support the commercial redaction paywall rollout, implement the following tracking architecture via Google Tag Manager:

1. **Deploy Retargeting Pixels on Subdomains:**
   - Inject Google Ads Remarketing tag across all pages on `library.croneri.co.uk` and `app.croneri.co.uk`.
   - Inject LinkedIn Insight Tag for B2B account-level audience matching.
2. **Instrument Commercial Redaction Events:**
   - `demo_cta_click`: Triggered when an unauthenticated user clicks the demo registration CTA on a commercial summary.
   - `paywall_view`: Triggered when a gated manual renders with redactions.
   - `toc_interaction`: Triggered when visitors browse or expand Table of Contents sections.
   - `utm-form-submit`: Align form success events across subdomains so remarketing lists can suppress converted leads.
3. **Configure High-Value Remarketing Audiences:**
   - *Active Tax/Audit Researchers:* `library` visitors viewing &ge; 2 commentary articles in 14 days without converting.
   - *HR & Employment Law Prospects:* `app` visitors engaging with statutory guidance or model clauses.
   - *Engaged B2B Leads:* Visitors triggering `form_start` or `request_demo_page` who failed to complete the submission.
