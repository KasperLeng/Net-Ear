import os
from datetime import datetime
from jira import JIRA
from dotenv import load_dotenv
from .models import JiraTicket

load_dotenv()

_client: JIRA | None = None


def _get_client() -> JIRA:
    global _client
    if _client is None:
        _client = JIRA(
            server=os.environ["JIRA_BASE_URL"],
            basic_auth=(os.environ["JIRA_EMAIL"], os.environ["JIRA_API_TOKEN"]),
        )
    return _client


def _parse_description(desc) -> str:
    """Handle both plain text (Server) and ADF dict (Cloud) descriptions."""
    if desc is None:
        return ""
    if isinstance(desc, str):
        return desc
    if isinstance(desc, dict):
        return _extract_adf_text(desc)
    return str(desc)


def _extract_adf_text(node: dict) -> str:
    """Recursively extract plain text from an Atlassian Document Format node."""
    text = ""
    if node.get("type") == "text":
        text += node.get("text", "")
    for child in node.get("content", []):
        child_text = _extract_adf_text(child)
        text += child_text
        if child.get("type") in ("paragraph", "heading", "listItem"):
            text += "\n"
    return text.strip()


def _parse_datetime(dt_str: str | None) -> datetime | None:
    if not dt_str:
        return None
    try:
        return datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
    except ValueError:
        return None


def issue_to_ticket(issue) -> JiraTicket:
    f = issue.fields
    return JiraTicket(
        ticket_key=issue.key,
        project=f.project.key if f.project else None,
        summary=f.summary or "",
        description=_parse_description(f.description),
        issue_type=f.issuetype.name if f.issuetype else None,
        priority=f.priority.name if f.priority else None,
        status=f.status.name if f.status else None,
        labels=list(f.labels) if f.labels else [],
        components=[c.name for c in f.components] if f.components else [],
        reporter=f.reporter.displayName if f.reporter else None,
        assignee=f.assignee.displayName if f.assignee else None,
        created_at=_parse_datetime(f.created),
        updated_at=_parse_datetime(f.updated),
    )


def fetch_ticket_by_key(ticket_key: str) -> JiraTicket | None:
    """Fetch a single ticket directly by its key (e.g. NS300-169)."""
    import logging
    from jira.exceptions import JIRAError
    log = logging.getLogger(__name__)
    try:
        issue = _get_client().issue(ticket_key)
        return issue_to_ticket(issue)
    except JIRAError as e:
        if e.status_code == 404:
            log.error("Ticket '%s' not found (404) — check the key is correct", ticket_key)
        elif e.status_code == 403:
            log.error("Access denied (403) for '%s' — the API token may lack permissions for this project", ticket_key)
        else:
            log.error("JIRA error fetching '%s': status=%s  text=%s", ticket_key, e.status_code, e.text)
        return None


def fetch_tickets(jql: str, max_results: int = 100) -> list[JiraTicket]:
    """Fetch tickets matching a JQL query and return as JiraTicket objects."""
    issues = _get_client().search_issues(jql, maxResults=max_results)
    return [issue_to_ticket(issue) for issue in issues]
