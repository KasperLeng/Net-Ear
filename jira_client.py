import os
import requests
from requests.auth import HTTPBasicAuth

BASE_URL = "https://netgearcloud.atlassian.net"
EMAIL    = "palak.sharma@netgear.com"
TOKEN    = os.environ.get("ATLASSIAN_API_TOKEN", "")
PROJECT  = "MYT"

AUTH    = HTTPBasicAuth(EMAIL, TOKEN)
HEADERS = {"Accept": "application/json", "Content-Type": "application/json"}

# ── Pull existing tickets ────────────────────────────────────────────────────

def get_tickets(max_results=50, priority_filter="Critical (P2)"):
    """Fetch tickets from project MYT. Optionally filter by priority."""
    jql = f'project = {PROJECT} ORDER BY created DESC'
    if priority_filter:
        jql = f'project = {PROJECT} AND priority = "{priority_filter}" ORDER BY created DESC'

    resp = requests.post(
        f"{BASE_URL}/rest/api/3/search/jql",
        headers=HEADERS,
        auth=AUTH,
        json={"jql": jql, "maxResults": max_results, "fields": ["summary", "description", "priority", "status"]},
    )
    resp.raise_for_status()
    return resp.json().get("issues", [])


# ── Create a new ticket ──────────────────────────────────────────────────────

ISSUE_FROM_FIELD = "Customer Post Launch"
ASSIGNEE_ACCOUNT_ID = "712020:8ef2e54b-5713-48d0-88d4-8083cf1c615a"  # find at: /rest/api/3/user/search?query=your@email.com

def create_ticket(summary: str, description: str, priority: str = "Critical (P2)", issue_from: str = "Customer Post Launch"):
    """
    Create a Jira bug ticket. Always assigned to ASSIGNEE_ACCOUNT_ID.
    priority options: "Showstopper (P0)","Blocker (P1)", "Critical (P2)", "Major (P3)", "Minor (P4)"
    """
    payload = {
        "fields": {
            "project":     {"key": PROJECT},
            "summary":     summary,
            "description": {
                "type":    "doc",
                "version": 1,
                "content": [{"type": "paragraph", "content": [{"type": "text", "text": description}]}]
            },
            "issuetype":      {"name": "Task"},
            "priority":       {"name": priority},
            "assignee":       {"accountId": ASSIGNEE_ACCOUNT_ID},
            # "reporter":       {"accountId": ASSIGNEE_ACCOUNT_ID},
            # ISSUE_FROM_FIELD: {"value": issue_from},  # uncomment once you have the real customfield_XXXXX ID
        }
    }
    resp = requests.post(
        f"{BASE_URL}/rest/api/3/issue",
        json=payload,
        headers=HEADERS,
        auth=AUTH
    )
    if not resp.ok:
        raise Exception(f"{resp.status_code} {resp.reason}: {resp.json()}")
    return resp.json()  


# ── Update ticket priority ───────────────────────────────────────────────────

def update_priority(ticket_key: str, new_priority: str):
    """
    Escalate or change priority on an existing ticket.
    ticket_key example: "NG-42"
    """
    payload = {"fields": {"priority": {"name": new_priority}}}
    resp = requests.put(
        f"{BASE_URL}/rest/api/3/issue/{ticket_key}",
        json=payload,
        headers=HEADERS,
        auth=AUTH
    )
    resp.raise_for_status()
    return {"updated": ticket_key, "new_priority": new_priority}


# ── Fetch open tickets with age data (for outstanding report) ───────────────

def get_open_tickets(max_results=100):
    """Fetch all open tickets from project MYT including created date for age calculations."""
    resp = requests.post(
        f"{BASE_URL}/rest/api/3/search/jql",
        headers=HEADERS,
        auth=AUTH,
        json={
            "jql":        f'project = {PROJECT} AND status != Done ORDER BY created ASC',
            "maxResults": max_results,
            "fields":     ["summary", "priority", "status", "created"],
        },
    )
    resp.raise_for_status()
    return resp.json().get("issues", [])


# ── Close a ticket ───────────────────────────────────────────────────────────

CLOSEABLE_STATUSES = {"to-do"}


def close_ticket(ticket_key: str):
    """Transition a ticket to Done.
    Only allowed if the ticket is currently in: To Do.
    """
    # Check current status
    issue_resp = requests.get(
        f"{BASE_URL}/rest/api/3/issue/{ticket_key}",
        headers=HEADERS,
        auth=AUTH,
        params={"fields": "status"},
    )
    issue_resp.raise_for_status()
    current_status = (
        issue_resp.json()
        .get("fields", {})
        .get("status", {})
        .get("name", "")
    )

    if current_status.lower() not in CLOSEABLE_STATUSES:
        raise ValueError(
            f"{ticket_key} cannot be closed from status '{current_status}'. "
            f"Ticket must be in: To-Do"
        )

    # Fetch available transitions and find the Done one
    trans_resp = requests.get(
        f"{BASE_URL}/rest/api/3/issue/{ticket_key}/transitions",
        headers=HEADERS,
        auth=AUTH,
    )
    trans_resp.raise_for_status()
    transitions = trans_resp.json().get("transitions", [])

    done_id = next(
        (t["id"] for t in transitions if t["name"].lower() == "done"),
        None,
    )
    if not done_id:
        raise ValueError(f"No valid close transition found for {ticket_key}")

    resp = requests.post(
        f"{BASE_URL}/rest/api/3/issue/{ticket_key}/transitions",
        json={"transition": {"id": done_id}},
        headers=HEADERS,
        auth=AUTH,
    )
    resp.raise_for_status()
    return {"closed": ticket_key, "previous_status": current_status}


# ── Check if a ticket already exists (for dedup handoff) ────────────────────

def search_existing(keyword: str):
    """Search board 317 tickets by keyword — used by AI dedup module."""
    resp = requests.post(
        f"{BASE_URL}/rest/api/3/search/jql",
        headers=HEADERS,
        auth=AUTH,
        json={
            "jql":        f'project = {PROJECT} AND text ~ "{keyword}" ORDER BY created DESC',
            "maxResults": 10,
            "fields":     ["summary", "priority", "status"],
        },
    )
    resp.raise_for_status()
    return resp.json().get("issues", [])