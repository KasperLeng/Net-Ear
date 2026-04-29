# mAIchael — Netgear M6 Community Forum Scraper & Analyzer

Scrapes posts and full discussion bodies from the NETGEAR Communities forum for the M6 product line, identifies issue categories, classifies sentiment, and outputs structured JSON files for the AI/ML pipeline and database.

---

## Scripts

| Script | What it does | Output |
|--------|-------------|--------|
| `netgear_scraper.py` | Scrapes forum posts via headless Chrome | `netgear_m6_posts.json` |
| `jira_scraper.py` | Scrapes Jira tickets from M6 project | `jira_tickets.json` |
| `analyze_posts.py` | Classifies sentiment & themes via Claude API | `analysis_results.json` |
| `analyze_tickets.py` | Groups tickets by issue cluster, severity, and age | `ticket_analysis.json`, `jira_summary.txt` |
| `analyze_reddit.py` | Sentiment & issue analysis of Reddit/forum posts | `reddit_analysis.json`, `reddit_summary.txt` |
| `push_comments_to_supabase.py` | Reads `kasper_reddit_netgear.json` and `netgear_m6_posts.json` and upserts rows into `public.comments` (requires service role) | — |

`push_comments_to_supabase.py` expects the same `{"summary":{...}, "posts":[{...},...] }` format as the files above. Set `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` in `mAIchael/.env`. To choose files explicitly: `py push_comments_to_supabase.py -i kasper_reddit_netgear.json -i netgear_m6_posts.json`. Running with no flags uses whatever of the two default paths exist in this folder.

If the push fails with **SSL / certificate** errors, `pip install -U -r requirements.txt` (adds a custom `httpx` to Supabase, uses `truststore` on Python 3.10+). As a last resort, set `SUPABASE_SSL_INSECURE=1` in `.env` (see `.env.example`).

---

## What It Scrapes

| Tag | Model | Topics |
|-----|-------|--------|
| `mr6110` | Nighthawk M6 (AU) | ~9 |
| `mr6500` | Nighthawk M6 Pro | ~44 |
| `mr6150` | Nighthawk M6 (US) | ~27 |

For each post it collects: title, URL, author, date, view count, like count, comment count, full body text, all replies, and auto-detected issue categories.

---

## Setup

**Requirements:**
- Python 3.8+
- Google Chrome installed on your machine

**Install dependencies:**
```bash
pip install selenium webdriver-manager beautifulsoup4
```

> `webdriver-manager` automatically downloads the correct ChromeDriver for your version of Chrome — you do not need to install ChromeDriver manually.

---

## Usage

```bash
python netgear_scraper.py
```

The scraper will:
1. Open Chrome (headless by default)
2. Visit each tag page and click "Show More" until all topics are loaded
3. Visit every individual post URL to fetch the full body and replies
4. Tag each post with detected issue categories
5. Save everything to `netgear_m6_posts.json`

Expected runtime: **~5–10 minutes** depending on your internet speed (it waits 2 seconds between posts to avoid rate limiting).

---

## Output Format

`netgear_m6_posts.json`

```json
{
  "summary": {
    "total_posts_scraped": 80,
    "scraped_at": "2026-04-21T10:00:00Z",
    "issue_frequency": {
      "5g_connectivity": 22,
      "firmware_update": 18,
      "network_searching": 14
    },
    "top_issues": [
      { "issue": "5g_connectivity", "count": 22 },
      { "issue": "firmware_update", "count": 18 }
    ],
    "by_tag": {
      "mr6110": { "total_posts": 9, "issue_frequency": { ... } },
      "mr6500": { "total_posts": 44, "issue_frequency": { ... } },
      "mr6150": { "total_posts": 27, "issue_frequency": { ... } }
    }
  },
  "posts": [
    {
      "title": "MR6150 keeps searching for the network",
      "url": "https://community.netgear.com/discussions/aircard/...",
      "author": "Marian_P",
      "date": "2025-10-17",
      "views": 166,
      "likes": 0,
      "comments": 2,
      "solved": false,
      "preview": "...",
      "body": "Full post text here...",
      "replies": [
        { "author": "SomeUser", "date": "2025-10-18", "text": "..." }
      ],
      "issues": ["network_searching", "5g_connectivity"],
      "tag": "mr6150",
      "scraped_at": "2026-04-21T10:00:00Z"
    }
  ]
}
```

---

## Issue Categories

The scraper automatically tags each post with one or more of these categories:

| Category | What it detects |
|----------|----------------|
| `firmware_update` | Firmware bugs, failed updates, version mentions |
| `boot_loop_bricked` | Device stuck on logo, won't boot, bricked |
| `wifi_not_working` | WiFi/SSID disappears, hotspot not broadcasting |
| `5g_connectivity` | 5G not connecting, band issues, NSA/SA mode |
| `network_searching` | Device stuck searching, drops connection |
| `esim_issue` | eSIM installation failures, profile lost after reset |
| `sim_card_issue` | SIM not detected, crashes with SIM inserted |
| `ethernet_port` | Ethernet not working, passthrough issues |
| `battery_issue` | Battery swelling, charging problems, power adapter |
| `band_lock` | Cannot lock to specific bands, carrier aggregation |
| `app_not_working` | Nighthawk app not supported, app errors |
| `settings_greyed_out` | Settings disabled or unresponsive in UI |
| `slow_speed` | Poor speeds, packet loss, latency |
| `overheating` | Device running hot, thermal issues |
| `power_cycle` | Issues requiring reboot/restart to fix |
| `factory_reset` | Issues requiring factory reset |
| `carrier_issue` | Carrier-specific problems (AT&T, T-Mobile, Optus, etc.) |
| `ip_passthrough` | IP passthrough, static/public IP issues |
| `other` | Posts that don't match any above category |

A single post can have multiple categories.

---

## Configuration

At the top of `netgear_scraper.py` you can adjust:

```python
HEADLESS = True          # Set False to watch the browser (useful for debugging)
PAGE_LOAD_WAIT = 8       # Seconds to wait for each page to load
BETWEEN_POSTS_WAIT = 2   # Seconds between post requests (keep this to avoid blocks)
OUTPUT_FILE = "netgear_m6_posts.json"
```

---

## Troubleshooting

**Chrome not found:**
Make sure Google Chrome is installed. The scraper uses your system Chrome.

**Site blocks headless Chrome:**
Set `HEADLESS = False` at the top of the script to run with a visible browser window.

**"Show More" not loading all posts:**
Increase `PAGE_LOAD_WAIT` to `12` or `15` if your connection is slow.

**Missing dependencies error:**
Run `pip install selenium webdriver-manager beautifulsoup4` and try again.

---

## Analysis Output

Run `analyze_posts.py` to produce `analysis_results.json` — a database-ready summary of all posts.

**Requirements:**
```bash
pip install anthropic
set ANTHROPIC_API_KEY=your_key_here   # Windows
export ANTHROPIC_API_KEY=your_key_here  # Mac/Linux
python analyze_posts.py
```

`analysis_results.json` top-level keys:

| Key | Description |
|-----|-------------|
| `meta` | Source file, post count, timestamps |
| `overall_sentiment` | Good / neutral / bad counts and percentages |
| `issue_frequency` | Array of `{issue, count}` sorted by frequency |
| `feature_rankings.by_bad_feedback` | Features ranked by complaint volume |
| `feature_rankings.by_good_feedback` | Features ranked by positive mentions |
| `product_rankings.by_bad_feedback` | Device models ranked by complaints |
| `product_rankings.by_good_feedback` | Device models ranked by positive posts |
| `recurring_themes` | Grouped similar issues with post lists and related issue tags |
| `top_engaged_posts` | Top 5 posts by comment count, with sentiment and feature labels |
| `key_insights` | Plain-language takeaway strings |

Example query (Python):
```python
import json
with open("analysis_results.json") as f:
    data = json.load(f)

# top bad feature
print(data["feature_rankings"]["by_bad_feedback"][0])
# → {"rank": 1, "feature": "carrier / SIM / eSIM", "bad": 11, "neutral": 2, "good": 0}
```

### Key findings (79 posts, April 2026)

| Sentiment | Count | % |
|-----------|-------|---|
| Bad | 57 | 72% |
| Neutral | 19 | 24% |
| Good | 3 | 4% |

**Top features by bad feedback:** Carrier/SIM/eSIM (11) · WiFi/hotspot (8) · 5G connectivity (8)

**Top recurring issues:** firmware updates bricking devices (5×) · device stuck searching (4×) · SIM works in phone but not router (4×) · 5G band locking (4×)

---

## Reddit & Forum Post Analysis

Run `analyze_reddit.py` after scraping to produce `reddit_analysis.json` and `reddit_summary.txt`.

```bash
python analyze_reddit.py
# optional flags:
python analyze_reddit.py --input kasper_reddit_netgear.json --output reddit_analysis.json --output-txt reddit_summary.txt
```

No API key needed — uses the `sentiment` labels already in the scraped data.

`reddit_analysis.json` top-level keys:

| Key | Description |
|-----|-------------|
| `meta` | Source file, post count, analysis timestamp |
| `overall_sentiment` | Good / neutral / bad counts and percentages |
| `by_source` | Sentiment + top issues split by source (`netgear_forum` vs `reddit`) |
| `issue_frequency` | Array of `{issue, label, count}` sorted by frequency |
| `feature_rankings.by_bad_feedback` | Features ranked by bad post count |
| `feature_rankings.by_good_feedback` | Features ranked by good post count |
| `product_rankings.by_bad_feedback` | Product models ranked by bad posts |
| `product_rankings.by_good_feedback` | Product models ranked by good posts |
| `recurring_themes` | Grouped similar posts with per-theme sentiment counts and post list |
| `top_engaged_posts` | Posts ranked by like count with sentiment and issue labels |
| `key_insights` | Plain-language takeaway strings |

### Results snapshot (65 posts, April 2026)

| Sentiment | Count | % |
|-----------|-------|---|
| Good | 10 | 15% |
| Neutral | 53 | 82% |
| Bad | 2 | 3% |

> Note: Many Reddit comments in the FCC approval thread are clearly negative in tone but were labeled `neutral` by the scraper — the true negative rate is likely higher. See `key_insights` in the JSON.

**Top features by bad feedback:** Customer support · Performance / speed

**Top recurring themes:** App / web UI problems (23) · Firmware update issues (20) · WiFi band / signal issues (16)

---

## Jira Ticket Analysis

Run `analyze_tickets.py` after `jira_scraper.py` to produce `ticket_analysis.json`.

```bash
python analyze_tickets.py
# optional flags:
python analyze_tickets.py --input jira_tickets.json --output ticket_analysis.json --output-txt jira_summary.txt
```

No API key needed — runs entirely on the scraped data. Produces two files:
- **`ticket_analysis.json`** — machine-readable, database-ready
- **`jira_summary.txt`** — human-readable report for tracking and review

`ticket_analysis.json` top-level keys:

| Key | Description |
|-----|-------------|
| `meta` | Total ticket count and analysis timestamp |
| `severity_breakdown` | P0–P4 counts with open / closed / stale split and status breakdown |
| `age_distribution.open_tickets_by_age` | Open tickets bucketed by days since created (0–7, 8–30, 31–90, 91–180, 181–365, 365+) |
| `age_distribution.open_tickets_by_age_and_priority` | Same age buckets broken down per severity |
| `stale_open_tickets` | Up to 100 open tickets with no update in 30+ days, sorted by most stale |
| `oldest_open_tickets` | Top 50 open tickets sorted by creation date (oldest first) |
| `issue_clusters` | Tickets grouped by topic (WiFi, 5G/LTE, Firmware, Boot/crash, etc.) with open/stale counts and top open tickets per cluster |
| `duplicate_groups` | Sets of linked duplicate tickets, de-duplicated and union-found into groups |

`jira_summary.txt` sections:

| Section | Description |
|---------|-------------|
| Severity breakdown | Total / open / closed / stale per P0–P4 |
| Status breakdown per severity | How each priority splits across New / Triage / Open / etc. |
| Open tickets by age | Bucketed counts (0–7d, 8–30d, 31–90d, 91–180d, 181–365d, 365+d) |
| Open tickets by age and priority | Priority × age grid |
| Issue clusters | Topic groups with P0–P2 high-severity count and top open tickets per cluster (with created date) |
| Stale open tickets | Worst 50 by days since last update, with exact created/updated timestamps |
| Oldest open tickets | Top 25 by creation date |
| Largest duplicate groups | Top 15 duplicate sets with open/closed flags per member |

### Results snapshot (3002 tickets, April 2026)

**Severity breakdown:**

| Priority | Total | Open | Stale |
|----------|-------|------|-------|
| P0 Showstopper | 33 | 6 | 6 |
| P1 Blocker | 274 | 30 | 30 |
| P2 Critical | 732 | 122 | 120 |
| P3 Major | 937 | 219 | 219 |
| P4 Minor | 1026 | 102 | 102 |

**Issue clusters (by ticket count):**

| Cluster | Total | Open | Stale |
|---------|-------|------|-------|
| Firmware / FOTA | 845 | 109 | 109 |
| WiFi / hotspot | 780 | 115 | 114 |
| 5G / LTE connectivity | 674 | 104 | 103 |
| Boot / reboot / crash | 221 | 42 | 42 |
| Mobile app / UI | 111 | 36 | 36 |
| Ethernet / passthrough | 75 | 24 | 24 |
| APN / SIM / carrier | 74 | 6 | 6 |
| Battery / power | 54 | 11 | 11 |

> All 477 stale open tickets have not been updated in 30+ days. The oldest open ticket (M6-142) is 1582 days old.

---

## Jira Scraper

Scrapes all tickets from the M6 Jira project.

**Requirements:**
```bash
pip install requests python-dateutil
python jira_scraper.py
```

Credentials are read from the top of `jira_scraper.py`. To get an API token:
1. Go to `https://id.atlassian.com/manage-profile/security/api-tokens`
2. Click **Create API token** and copy it

---

## How the JSON feeds into mAIchael

```
netgear_m6_posts.json        jira_tickets.json
        │                           │
        ▼                           ▼
  analyze_posts.py          analyze_tickets.py
        │                           │
        ▼                           ▼
  analysis_results.json   reddit_analysis.json   ticket_analysis.json
          │                       │                       │
          └───────────────┬───────┴───────────────────────┘
                          ▼
                   AI/ML Pipeline
                            ├── Duplicate detection   (recurring_themes + Jira issue links)
                            ├── Severity scoring      (views + issue category + reply count)
                            ├── Sentiment analysis    (overall_sentiment + feature_rankings)
                            └── Auto Jira ticket      (triggered for high-severity, high-frequency issues)
```

The `issue_frequency` and `feature_rankings` fields are used by the dashboard to render the "most reported issues" chart and sentiment breakdown.

---

*Part of the mAIchael hackathon project — Team of 6*
