# main.py
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from jira_client import get_tickets, create_ticket, update_priority, search_existing, close_ticket

app = FastAPI(title="mAIchael API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request models ───────────────────────────────────────────────────────────

class CreateTicketRequest(BaseModel):
    summary: str
    description: str
    priority: str = "Critical (P2)"  # Showstopper (P0) | Blocker (P1) | Critical (P2) | Major (P3) | Minor (P4)
    confirmed: bool = False          # must be true to write to Jira

class UpdatePriorityRequest(BaseModel):
    ticket_key: str   
    new_priority: str # Showstopper (P0) | Blocker (P1) | Critical (P2) | Major (P3) | Minor (P4)
    confirmed: bool = False

class CloseTicketRequest(BaseModel):
    ticket_key: str
    confirmed: bool = False

class TriageRequest(BaseModel):
    issues: list[dict]  # AI pipeline output from Dev 3/4


# ── Helpers ──────────────────────────────────────────────────────────────────

def _fmt(issue: dict) -> dict:
    """Flatten a raw Jira issue into a UI-friendly shape."""
    f = issue.get("fields", {})
    desc = f.get("description")
    if isinstance(desc, dict):
        try:
            desc = desc["content"][0]["content"][0]["text"]
        except (KeyError, IndexError):
            desc = ""
    return {
        "id":          issue.get("id"),
        "key":         issue.get("key"),
        "summary":     f.get("summary"),
        "description": desc or "",
        "priority":    (f.get("priority") or {}).get("name"),
        "status":      (f.get("status")   or {}).get("name"),
        "source":      "jira",
    }


# ── Endpoints ────────────────────────────────────────────────────────────────

@app.get("/issues")
def get_issues(max_results: int = 50, priority: str = None):
    """Return Jira tickets for the dashboard.
    ?priority=Critical (P2)  — filter by priority
    """
    try:
        raw = get_tickets(max_results=max_results, priority_filter=priority)
        return {"source": "jira", "issues": [_fmt(i) for i in raw]}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/sentiment")
def get_sentiment(use_mock: bool = False):
    """Sentiment summary per product model — populated by AI/ML pipeline (Dev 3/4).
    ?use_mock=true — offline demo fallback.
    """
    # Placeholder until AI/ML team wires in real sentiment data
    return {
        "source": "live",
        "sentiment": {
            "M6":     {"positive": 0, "neutral": 0, "negative": 0, "score": 0.0},
            "M7":     {"positive": 0, "neutral": 0, "negative": 0, "score": 0.0},
            "M7 Pro": {"positive": 0, "neutral": 0, "negative": 0, "score": 0.0},
        },
    }


@app.post("/create-ticket", status_code=201)
def post_create_ticket(body: CreateTicketRequest):
    """Create a Jira bug ticket.
    Send confirmed=false first to preview; confirmed=true to actually create.
    """
    if not body.confirmed:
        return {
            "preview": True,
            "message": f"Will create a '{body.priority}' task: {body.summary}",
            "action": "Set confirmed=true to create this ticket in Jira",
        }
    try:
        result = create_ticket(
            summary=body.summary,
            description=body.description,
            priority=body.priority,
        )
        return {"created": True, "ticket": result}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.put("/update-priority")
def put_update_priority(body: UpdatePriorityRequest):
    """Escalate or change priority on an existing ticket.
    Send confirmed=false first to preview; confirmed=true to apply.
    """
    if not body.confirmed:
        return {
            "preview": True,
            "message": f"Will change {body.ticket_key} priority to '{body.new_priority}'",
            "action": "Set confirmed=true to apply this change in Jira",
        }
    try:
        return update_priority(body.ticket_key, body.new_priority)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/search")
def search_tickets(keyword: str):
    """Keyword search across Jira """
    try:
        raw = search_existing(keyword)
        return {"issues": [_fmt(i) for i in raw]}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.post("/close-ticket")
def post_close_ticket(body: CloseTicketRequest):
    """Close (transition to Done) an existing ticket.
    Send confirmed=false first to preview; confirmed=true to close.
    """
    if not body.confirmed:
        return {
            "preview": True,
            "message": f"Will close ticket {body.ticket_key}",
            "action": "Set confirmed=true to close this ticket in Jira",
        }
    try:
        return close_ticket(body.ticket_key)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


# @app.post("/triage")
# def post_triage(body: TriageRequest):
#     """
#     Main AI triage endpoint. Accepts severity-scored, dedup-checked issues
#     from the AI pipeline (Dev 3/4) and returns Claude's suggestions:
#       - escalations:  existing tickets whose priority should increase
#       - new_tickets:  severe issues with no existing ticket — ready to log
#       - closures:     tickets that appear resolved or stale

#     No Jira writes happen here. User confirms each action via:
#       PUT /update-priority, POST /create-ticket, POST /close-ticket
#     """
#     try:
#         return get_triage_suggestions(body.issues)
#     except Exception as exc:
#         raise HTTPException(status_code=502, detail=str(exc))


# @app.get("/outstanding")
# def get_outstanding():
#     """
#     Pull all open Jira tickets, calculate age, and return Claude's analysis:
#       - tickets:       full list with days_open
#       - overdue:       tickets past their expected resolution time
#       - suggest_close: tickets that look stale or resolved
#     """
#     try:
#         return get_outstanding_report()
#     except Exception as exc:
#         raise HTTPException(status_code=502, detail=str(exc))
