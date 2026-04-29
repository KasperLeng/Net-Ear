"""
mAIchael - Jira Ticket Scraper
==============================
Scrapes all tickets from M6-related Jira projects:
  - M6  : M6/M3 FW & HDATA
  - MH  : Mobile Hotspot
  - MH7 : MH7-Beta (optional)

For each ticket collects:
  - key, summary, description, status, priority, issue type
  - assignee, reporter, created date, updated date
  - days since created (for ticket age tracking)
  - existing issue links (for duplicate detection)
  - labels and components

Output: jira_tickets.json (same structure as netgear_m6_posts.json)

Requirements:
    pip install requests python-dateutil

Usage:
    python jira_scraper.py
    python jira_scraper.py --projects M6 MH       # specific projects
    python jira_scraper.py --max 500               # limit tickets per project
"""

import json
import argparse
import sys
import time
from datetime import datetime, timezone

# ── dependency check ──────────────────────────────────────────────────────────
try:
    import requests
    from dateutil import parser as dateparser
except ImportError as e:
    print("=" * 60)
    print("MISSING DEPENDENCIES — run this first:")
    print()
    print("    pip install requests python-dateutil")
    print()
    print(f"Missing: {e}")
    print("=" * 60)
    sys.exit(1)

# ── config ────────────────────────────────────────────────────────────────────

JIRA_BASE_URL  = "https://netgearcloud.atlassian.net"
API_BASE       = f"{JIRA_BASE_URL}/rest/api/3"

# Projects to scrape — add/remove as needed
TARGET_PROJECTS = {
    "M6":  "M6/M3 FW & HDATA",
}

OUTPUT_FILE     = "jira_tickets.json"
PAGE_SIZE       = 100   # max Jira allows per page
REQUEST_DELAY   = 0.3   # seconds between requests (be polite)

# Fields to fetch per issue
ISSUE_FIELDS = [
    "summary",
    "description",
    "status",
    "priority",
    "issuetype",
    "assignee",
    "reporter",
    "created",
    "updated",
    "labels",
    "components",
    "issuelinks",
    "comment",
    "resolution",
    "resolutiondate",
    "fixVersions",
    "versions",
]


# ── authentication ────────────────────────────────────────────────────────────
# The scraper uses the Atlassian API token from your environment.
# Set your credentials in one of two ways:
#
# Option A (recommended): environment variables
#   Windows:  set JIRA_EMAIL=your@email.com && set JIRA_TOKEN=your_api_token
#   Mac/Linux: export JIRA_EMAIL=your@email.com && export JIRA_TOKEN=your_api_token
#
# Option B: fill in directly below (not recommended for shared code)
#   JIRA_EMAIL = "your@email.com"
#   JIRA_TOKEN = "your_api_token"
#
# To get an API token:
#   1. Go to https://id.atlassian.com/manage-profile/security/api-tokens
#   2. Click "Create API token"
#   3. Copy the token

import os
JIRA_EMAIL = os.environ.get("JIRA_EMAIL", "lucia.song@netgear.com")
JIRA_TOKEN = os.environ.get("JIRA_TOKEN", "")

def get_auth():
    if not JIRA_EMAIL or not JIRA_TOKEN:
        print("=" * 60)
        print("AUTHENTICATION REQUIRED")
        print()
        print("Set your Jira credentials as environment variables:")
        print()
        print("  Windows:")
        print("    set JIRA_EMAIL=your@netgear.com")
        print("    set JIRA_TOKEN=your_api_token")
        print()
        print("  Mac/Linux:")
        print("    export JIRA_EMAIL=your@netgear.com")
        print("    export JIRA_TOKEN=your_api_token")
        print()
        print("Get your API token at:")
        print("  https://id.atlassian.com/manage-profile/security/api-tokens")
        print("=" * 60)
        sys.exit(1)
    return (JIRA_EMAIL, JIRA_TOKEN)


# ── helpers ───────────────────────────────────────────────────────────────────

def jira_get(endpoint, params=None, auth=None):
    """Make a GET request to the Jira API."""
    url = f"{API_BASE}/{endpoint}"
    headers = {"Accept": "application/json"}
    resp = requests.get(url, headers=headers, auth=auth, params=params, timeout=30, verify=False)
    resp.raise_for_status()
    time.sleep(REQUEST_DELAY)
    return resp.json()


def jira_post(endpoint, body=None, auth=None):
    """Make a POST request to the Jira API."""
    url = f"{API_BASE}/{endpoint}"
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    resp = requests.post(url, headers=headers, auth=auth, json=body, timeout=30, verify=False)
    resp.raise_for_status()
    time.sleep(REQUEST_DELAY)
    return resp.json()


def extract_text_from_adf(adf):
    """
    Recursively extract plain text from Atlassian Document Format (ADF).
    Jira descriptions are stored as ADF JSON objects.
    """
    if not adf:
        return ""
    if isinstance(adf, str):
        return adf

    text_parts = []
    if isinstance(adf, dict):
        node_type = adf.get("type", "")
        if node_type == "text":
            return adf.get("text", "")
        for child in adf.get("content", []):
            part = extract_text_from_adf(child)
            if part:
                text_parts.append(part)
        # Add newline after block-level elements
        if node_type in ("paragraph", "heading", "bulletList", "orderedList", "listItem", "blockquote"):
            text_parts.append("\n")
    elif isinstance(adf, list):
        for item in adf:
            part = extract_text_from_adf(item)
            if part:
                text_parts.append(part)

    return "".join(text_parts).strip()


def days_since(date_str):
    """Return number of days since a given ISO date string."""
    if not date_str:
        return None
    try:
        dt = dateparser.parse(date_str)
        now = datetime.now(timezone.utc)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return (now - dt).days
    except Exception:
        return None


def parse_issue(issue):
    """Parse a raw Jira issue into a clean dict."""
    fields = issue.get("fields", {})
    key    = issue.get("key", "")

    # description (ADF → plain text)
    description_raw = fields.get("description")
    description_text = extract_text_from_adf(description_raw)

    # comments
    comments = []
    comment_data = fields.get("comment", {})
    for c in comment_data.get("comments", []):
        body_text = extract_text_from_adf(c.get("body"))
        comments.append({
            "author":  (c.get("author") or {}).get("displayName", "unknown"),
            "date":    c.get("created", ""),
            "text":    body_text,
        })

    # issue links (duplicates, relates to, blocks, etc.)
    links = []
    for link in fields.get("issuelinks", []):
        link_type = (link.get("type") or {}).get("name", "unknown")
        if "inwardIssue" in link:
            linked = link["inwardIssue"]
            direction = "inward"
        elif "outwardIssue" in link:
            linked = link["outwardIssue"]
            direction = "outward"
        else:
            continue
        links.append({
            "type":        link_type,
            "direction":   direction,
            "linked_key":  linked.get("key", ""),
            "linked_summary": (linked.get("fields") or {}).get("summary", ""),
            "linked_status":  ((linked.get("fields") or {}).get("status") or {}).get("name", ""),
        })

    created   = fields.get("created", "")
    updated   = fields.get("updated", "")
    days_open = days_since(created)
    days_stale = days_since(updated)

    # staleness flag: open ticket not updated in >30 days
    status_name = (fields.get("status") or {}).get("name", "")
    is_open     = status_name.lower() not in ("done", "closed", "resolved", "won't fix", "duplicate")
    is_stale    = is_open and days_stale is not None and days_stale > 30

    return {
        "key":          key,
        "url":          f"{JIRA_BASE_URL}/browse/{key}",
        "summary":      fields.get("summary", ""),
        "description":  description_text,
        "status":       status_name,
        "resolution":   (fields.get("resolution") or {}).get("name", None),
        "priority":     (fields.get("priority") or {}).get("name", ""),
        "issue_type":   (fields.get("issuetype") or {}).get("name", ""),
        "assignee":     (fields.get("assignee") or {}).get("displayName", "Unassigned"),
        "reporter":     (fields.get("reporter") or {}).get("displayName", "unknown"),
        "created":      created,
        "updated":      updated,
        "days_since_created":  days_open,
        "days_since_updated":  days_stale,
        "is_open":      is_open,
        "is_stale":     is_stale,
        "labels":       fields.get("labels", []),
        "components":   [c.get("name") for c in (fields.get("components") or [])],
        "fix_versions": [v.get("name") for v in (fields.get("fixVersions") or [])],
        "links":        links,
        "comments":     comments,
        "scraped_at":   datetime.utcnow().isoformat() + "Z",
    }


# ── main scraper ──────────────────────────────────────────────────────────────

def scrape_project(project_key, project_name, auth, max_results=None):
    """Scrape all issues from a Jira project using pagination."""
    print(f"\n{'='*60}")
    print(f"Scraping project: {project_key} — {project_name}")
    print('='*60)

    issues = []
    next_page_token = None

    while True:
        body = {
            "jql":        f"project = {project_key} ORDER BY created DESC",
            "maxResults": PAGE_SIZE,
            "fields":     ISSUE_FIELDS,
        }
        if next_page_token:
            body["nextPageToken"] = next_page_token

        try:
            data = jira_post("search/jql", body=body, auth=auth)
        except requests.HTTPError as e:
            print(f"  [error] HTTP {e.response.status_code}: {e}")
            try:
                print(f"  [detail] {e.response.json()}")
            except Exception:
                print(f"  [detail] {e.response.text}")
            break

        batch = data.get("issues", [])

        for raw in batch:
            issues.append(parse_issue(raw))

        print(f"  Fetched {len(issues)} so far...")

        if max_results and len(issues) >= max_results:
            issues = issues[:max_results]
            break

        next_page_token = data.get("nextPageToken")
        if not next_page_token or not batch:
            break

    print(f"  Done — {len(issues)} tickets parsed")
    return issues


def summarize(all_tickets):
    """Build a summary across all projects."""
    from collections import Counter

    total = len(all_tickets)
    open_count   = sum(1 for t in all_tickets if t["is_open"])
    stale_count  = sum(1 for t in all_tickets if t["is_stale"])
    linked_count = sum(1 for t in all_tickets if t["links"])

    # Most common issue types
    type_counter = Counter(t["issue_type"] for t in all_tickets)

    # Most common statuses
    status_counter = Counter(t["status"] for t in all_tickets)

    # Duplicate links
    duplicate_pairs = []
    for ticket in all_tickets:
        for link in ticket["links"]:
            if "duplicate" in link["type"].lower():
                duplicate_pairs.append({
                    "ticket":  ticket["key"],
                    "summary": ticket["summary"],
                    "duplicate_of": link["linked_key"],
                    "duplicate_summary": link["linked_summary"],
                })

    # Stale tickets (open but not updated in 30+ days)
    stale_tickets = [
        {
            "key":     t["key"],
            "summary": t["summary"],
            "status":  t["status"],
            "days_since_updated": t["days_since_updated"],
            "days_since_created": t["days_since_created"],
            "url":     t["url"],
        }
        for t in all_tickets
        if t["is_stale"]
    ]
    stale_tickets.sort(key=lambda x: x["days_since_updated"] or 0, reverse=True)

    # By project
    by_project = {}
    for t in all_tickets:
        proj = t["key"].split("-")[0]
        if proj not in by_project:
            by_project[proj] = {"total": 0, "open": 0, "stale": 0}
        by_project[proj]["total"] += 1
        if t["is_open"]:
            by_project[proj]["open"] += 1
        if t["is_stale"]:
            by_project[proj]["stale"] += 1

    return {
        "total_tickets":        total,
        "open_tickets":         open_count,
        "stale_tickets":        stale_count,
        "tickets_with_links":   linked_count,
        "known_duplicate_pairs": len(duplicate_pairs),
        "scraped_at":           datetime.utcnow().isoformat() + "Z",
        "issue_type_frequency": dict(type_counter.most_common()),
        "status_frequency":     dict(status_counter.most_common()),
        "by_project":           by_project,
        "duplicate_pairs":      duplicate_pairs,
        "stale_ticket_list":    stale_tickets[:50],   # top 50 most stale
    }


def main():
    parser = argparse.ArgumentParser(description="mAIchael Jira Scraper")
    parser.add_argument("--projects", nargs="+", default=list(TARGET_PROJECTS.keys()),
                        help="Project keys to scrape (default: M6 MH MH7)")
    parser.add_argument("--max", type=int, default=None,
                        help="Max tickets per project (default: all)")
    parser.add_argument("--output", default=OUTPUT_FILE,
                        help=f"Output file (default: {OUTPUT_FILE})")
    args = parser.parse_args()

    auth = get_auth()

    print("mAIchael — Jira Ticket Scraper")
    print(f"Projects: {', '.join(args.projects)}")
    print(f"Output:   {args.output}")

    all_tickets = []
    for key in args.projects:
        name = TARGET_PROJECTS.get(key, key)
        tickets = scrape_project(key, name, auth, max_results=args.max)
        for t in tickets:
            t["project"] = key
            t["project_name"] = name
        all_tickets.extend(tickets)

    summary = summarize(all_tickets)

    output = {
        "summary": summary,
        "tickets": all_tickets,
    }

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print(f"\n{'='*60}")
    print(f"Done! Scraped {len(all_tickets)} tickets total.")
    print(f"Output: {args.output}")
    print()
    print(f"  Open tickets:      {summary['open_tickets']}")
    print(f"  Stale (>30 days):  {summary['stale_tickets']}")
    print(f"  Known duplicates:  {summary['known_duplicate_pairs']}")
    print()
    print("Status breakdown:")
    for status, count in summary["status_frequency"].items():
        print(f"  {count:>4}  {status}")
    print('='*60)


if __name__ == "__main__":
    main()
