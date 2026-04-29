import argparse
import logging
from urllib.parse import urlparse

try:
    from .connection import get_connection
    from .jira_client import fetch_tickets, fetch_ticket_by_key
    from .store import upsert_ticket, upsert_tickets, find_similar_to_text
except ImportError:
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))
    from jira_embeddings.connection import get_connection
    from jira_embeddings.jira_client import fetch_tickets, fetch_ticket_by_key
    from jira_embeddings.store import upsert_ticket, upsert_tickets, find_similar_to_text

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


def _ticket_key_from_url(url: str) -> str:
    key = urlparse(url).path.rstrip("/").split("/")[-1].upper()
    if not key or "/" in key:
        raise ValueError(f"Could not extract a ticket key from URL: {url}")
    return key


def ingest_project(project_key: str, max_results: int = 500):
    log.info("Connecting to database...")
    conn = get_connection()
    log.info("Connected")

    jql = f"project = {project_key} ORDER BY created DESC"
    log.info(
        "Retrieving tickets from JIRA  [project=%s  max=%s]", project_key, max_results
    )
    tickets = fetch_tickets(jql, max_results=max_results)
    log.info("Retrieved %d tickets", len(tickets))

    log.info("Ingesting data (embedding + storing)...")
    upsert_tickets(tickets, conn)
    conn.close()
    log.info("Ingest complete — %d tickets stored", len(tickets))


def ingest_url(url: str):
    ticket_key = _ticket_key_from_url(url)

    log.info("Connecting to database...")
    conn = get_connection()
    log.info("Connected")

    log.info("Retrieving ticket from JIRA  [key=%s]", ticket_key)
    ticket = fetch_ticket_by_key(ticket_key)
    if not ticket:
        log.warning("No ticket found for key '%s'", ticket_key)
        conn.close()
        return
    log.info("Retrieved ticket: %s — %s", ticket_key, ticket.summary)

    log.info("Ingesting data (embedding + storing)...")
    upsert_ticket(ticket, conn)
    conn.close()
    log.info("Ingest complete — '%s' stored", ticket_key)


def test_jira():
    try:
        from .jira_client import _get_client
    except ImportError:
        from jira_embeddings.jira_client import _get_client
    from jira.exceptions import JIRAError

    log.info("Testing JIRA connection...")
    try:
        client = _get_client()
        me = client.myself()
        log.info("Authenticated as: %s (%s)", me["displayName"], me["emailAddress"])
    except JIRAError as e:
        log.error("Authentication failed: status=%s  %s", e.status_code, e.text)
        return

    log.info("Fetching accessible projects...")
    projects = client.projects()
    keys = [p.key for p in projects]
    log.info("Accessible projects (%d): %s", len(keys), ", ".join(keys[:20]))

    if "NS300" not in keys:
        log.warning(
            "NS300 is NOT in your accessible projects — the token lacks permission for this project"
        )
    else:
        log.info("NS300 is accessible — trying to fetch NS300-169 directly...")
        try:
            issue = client.issue("NS300-169")
            log.info("Success: %s — %s", issue.key, issue.fields.summary)
        except JIRAError as e:
            log.error("Failed to fetch NS300-169: status=%s  %s", e.status_code, e.text)


def search(query: str, n: int = 5):
    log.info("Connecting to database...")
    conn = get_connection()
    log.info("Connected")

    log.info("Searching for top %d tickets similar to: '%s'", n, query)
    results = find_similar_to_text(query, n=n, conn=conn)
    conn.close()

    print(f"\nTop {n} tickets similar to: '{query}'\n")
    for i, t in enumerate(results, 1):
        print(f"  {i}. [{t.ticket_key}] {t.summary}")
        print(
            f"     similarity={t.similarity:.3f}  project={t.project}  status={t.status}  priority={t.priority}\n"
        )


def main():
    parser = argparse.ArgumentParser(
        description="Ingest JIRA tickets into the vector database"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_project = subparsers.add_parser(
        "project", help="Ingest all tickets from a project"
    )
    p_project.add_argument("key", help="JIRA project key, e.g. MYPROJ")
    p_project.add_argument(
        "--max", type=int, default=500, help="Max tickets to fetch (default: 500)"
    )

    p_url = subparsers.add_parser("url", help="Ingest a single ticket by URL")
    p_url.add_argument(
        "url",
        help="URL to a JIRA ticket, e.g. https://org.atlassian.net/browse/PROJ-123",
    )

    subparsers.add_parser(
        "test-jira", help="Test JIRA connection and list accessible projects"
    )

    p_search = subparsers.add_parser("search", help="Search for similar tickets")
    p_search.add_argument("query", nargs="+", help="Search query text")
    p_search.add_argument(
        "--n", type=int, default=5, help="Number of results (default: 5)"
    )

    args = parser.parse_args()

    if args.command == "test-jira":
        test_jira()
    elif args.command == "project":
        ingest_project(args.key, max_results=args.max)
    elif args.command == "url":
        ingest_url(args.url)
    elif args.command == "search":
        search(" ".join(args.query), n=args.n)


if __name__ == "__main__":
    main()
