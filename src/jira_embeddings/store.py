import re
from typing import Optional

import numpy as np
from pgvector.psycopg2 import register_vector
from psycopg2.extras import RealDictCursor

from .models import JiraTicket, SimilarTicket
from .vectorizer import embed_ticket, embed_text, ticket_to_text

_STOP_WORDS = frozenset(
    {
        "a",
        "an",
        "the",
        "and",
        "or",
        "but",
        "in",
        "on",
        "at",
        "to",
        "for",
        "of",
        "with",
        "by",
        "from",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "have",
        "has",
        "had",
        "do",
        "does",
        "did",
        "will",
        "would",
        "could",
        "should",
        "may",
        "might",
        "can",
        "this",
        "that",
        "these",
        "those",
        "i",
        "me",
        "my",
        "we",
        "our",
        "you",
        "your",
        "it",
        "its",
        "they",
        "them",
        "their",
        "what",
        "which",
        "who",
        "how",
        "when",
        "where",
        "why",
        "all",
        "any",
        "some",
        "no",
        "not",
        "so",
        "as",
        "if",
        "about",
        "into",
        "than",
        "then",
        "there",
        "also",
        "just",
        "up",
        "out",
        "get",
    }
)


def extract_keywords(sentence: str) -> list[str]:
    tokens = re.findall(r"[a-zA-Z0-9]+", sentence.lower())
    return [t for t in tokens if t not in _STOP_WORDS and len(t) > 1]


def _register(conn) -> None:
    register_vector(conn)


def upsert_ticket(
    ticket: JiraTicket,
    conn,
    embedding: Optional[list[float]] = None,
) -> None:
    _register(conn)
    raw_text = ticket_to_text(ticket)
    if embedding is None:
        embedding = embed_ticket(ticket)
    vec = np.array(embedding, dtype=np.float32)
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO jira_tickets
                (ticket_key, project, summary, description, issue_type, priority, status,
                 labels, components, reporter, assignee,
                 created_at, updated_at, embedding, raw_text, cluster_id)
            VALUES
                (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (ticket_key) DO UPDATE SET
                project     = EXCLUDED.project,
                summary     = EXCLUDED.summary,
                description = EXCLUDED.description,
                issue_type  = EXCLUDED.issue_type,
                priority    = EXCLUDED.priority,
                status      = EXCLUDED.status,
                labels      = EXCLUDED.labels,
                components  = EXCLUDED.components,
                reporter    = EXCLUDED.reporter,
                assignee    = EXCLUDED.assignee,
                created_at  = EXCLUDED.created_at,
                updated_at  = EXCLUDED.updated_at,
                embedding   = EXCLUDED.embedding,
                raw_text    = EXCLUDED.raw_text,
                cluster_id  = EXCLUDED.cluster_id
            """,
            (
                ticket.ticket_key,
                ticket.project,
                ticket.summary,
                ticket.description,
                ticket.issue_type,
                ticket.priority,
                ticket.status,
                ticket.labels or [],
                ticket.components or [],
                ticket.reporter,
                ticket.assignee,
                ticket.created_at,
                ticket.updated_at,
                vec,
                raw_text,
                ticket.cluster_id,
            ),
        )
    conn.commit()


def upsert_tickets(tickets: list[JiraTicket], conn) -> None:
    for ticket in tickets:
        upsert_ticket(ticket, conn)


def find_similar_to_ticket_from_key(
    ticket_key: str, n: int, conn
) -> list[SimilarTicket]:
    """Return the n most similar tickets to an existing ticket, ordered by cosine similarity."""
    _register(conn)
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            SELECT  t.ticket_key,
                    t.summary,
                    t.project,
                    t.status,
                    t.issue_type,
                    t.priority,
                    1 - (t.embedding <=> ref.embedding) AS similarity
            FROM    jira_tickets t,
                    (SELECT embedding FROM jira_tickets WHERE ticket_key = %s) ref
            WHERE   t.ticket_key != %s
            ORDER BY t.embedding <=> ref.embedding
            LIMIT %s
            """,
            (ticket_key, ticket_key, n),
        )
        rows = cur.fetchall()
    return [SimilarTicket(**row) for row in rows]


def find_similar_to_text(query: str, n: int, conn) -> list[SimilarTicket]:
    """Return the n most similar tickets to a free-text query, ordered by cosine similarity."""
    _register(conn)
    vec = np.array(embed_text(query), dtype=np.float32)
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            SELECT  ticket_key,
                    summary,
                    project,
                    status,
                    issue_type,
                    priority,
                    1 - (embedding <=> %s) AS similarity
            FROM    jira_tickets
            ORDER BY embedding <=> %s
            LIMIT %s
            """,
            (vec, vec, n),
        )
        rows = cur.fetchall()
    return [SimilarTicket(**row) for row in rows]


def find_similar_to_ticket_from_keyword(
    sentence: str, n: int, conn
) -> list[SimilarTicket]:
    """Extract keywords from a sentence and return the n most similar tickets."""
    keywords = extract_keywords(sentence)
    if not keywords:
        return []
    return find_similar_to_text(" ".join(keywords), n, conn)
