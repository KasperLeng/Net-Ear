import pytest
from psycopg2.extras import RealDictCursor
from src.jira_embeddings.store import find_similar_to_ticket_from_key, find_similar_to_ticket_from_keyword, extract_keywords


def test_find_similar_to_ticket_from_key(db_conn, ticket_key, n):
    if not ticket_key:
        pytest.skip("Pass a ticket key with --ticket-key <key>")

    with db_conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute("SELECT COUNT(*) AS total FROM jira_tickets")
        total = cur.fetchone()["total"]
        print(f"\n[diag] total rows in jira_tickets: {total}")

        cur.execute(
            "SELECT ticket_key, embedding IS NOT NULL AS has_embedding FROM jira_tickets WHERE ticket_key = %s",
            (ticket_key,),
        )
        row = cur.fetchone()
        if row is None:
            pytest.fail(
                f"Ticket '{ticket_key}' not found in jira_tickets — ingest it first"
            )
        print(
            f"[diag] ticket found: {row['ticket_key']}  has_embedding={row['has_embedding']}"
        )
        if not row["has_embedding"]:
            pytest.fail(
                f"Ticket '{ticket_key}' exists but has a NULL embedding — re-ingest to generate it"
            )

    results = find_similar_to_ticket_from_key(ticket_key, n, db_conn)

    assert isinstance(results, list), "Result should be a list"
    assert len(results) <= n, f"Should return at most {n} results"

    print(f"\nSimilar tickets to {ticket_key} (top {n}):\n")
    print(
        f"{'Rank':<6} {'Ticket Key':<16} {'Similarity':<12} {'Status':<14} {'Priority':<12} Summary"
    )
    print("-" * 90)
    for rank, ticket in enumerate(results, start=1):
        summary = (ticket.summary or "")[:50]
        print(
            f"{rank:<6} {ticket.ticket_key:<16} {ticket.similarity:<12.4f} "
            f"{(ticket.status or ''):<14} {(ticket.priority or ''):<12} {summary}"
        )

    for ticket in results:
        assert (
            ticket.ticket_key != ticket_key
        ), "Results should not include the reference ticket"
        assert (
            0.0 <= ticket.similarity <= 1.0
        ), f"Similarity out of range: {ticket.similarity}"


def test_find_similar_to_ticket_from_keyword(db_conn, keywords, n):
    if not keywords:
        pytest.skip("Pass a sentence with --keywords \"<sentence>\"")

    extracted = extract_keywords(keywords)
    print(f"\n[diag] input: '{keywords}'")
    print(f"[diag] extracted keywords: {extracted}")
    assert extracted, f"No keywords extracted from '{keywords}' — try a more descriptive sentence"

    results = find_similar_to_ticket_from_keyword(keywords, n, db_conn)

    assert isinstance(results, list), "Result should be a list"
    assert len(results) <= n, f"Should return at most {n} results"
    assert len(results) > 0, "Expected at least one result"

    print(f"\nTickets matching keywords {extracted} (top {n}):\n")
    print(
        f"{'Rank':<6} {'Ticket Key':<16} {'Similarity':<12} {'Status':<14} {'Priority':<12} Summary"
    )
    print("-" * 90)
    for rank, ticket in enumerate(results, start=1):
        summary = (ticket.summary or "")[:50]
        print(
            f"{rank:<6} {ticket.ticket_key:<16} {ticket.similarity:<12.4f} "
            f"{(ticket.status or ''):<14} {(ticket.priority or ''):<12} {summary}"
        )

    for ticket in results:
        assert (
            0.0 <= ticket.similarity <= 1.0
        ), f"Similarity out of range: {ticket.similarity}"
