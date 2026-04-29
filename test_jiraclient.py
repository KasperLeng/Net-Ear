from jira_client import get_tickets, update_priority, create_ticket

# ── 1. Get tickets ────────────────────────────────────────────────────────────
print("=== Get Tickets ===")
tickets = get_tickets(max_results=10)
print(f"Found {len(tickets)} tickets\n")
for t in tickets:
    f = t.get("fields", {})
    print(f"{t['key']} | {(f.get('priority') or {}).get('name')} | {f.get('summary')}")

# ── 2. Update priority ────────────────────────────────────────────────────────
print("\n=== Update Priority ===")
TICKET = "MYT-4"            # change to the ticket you want to test on
NEW_PRIORITY = "Critical (P2)" # Showstopper (P0) | Blocker (P1) | Critical (P2) | Major (P3) | Minor (P4)

result = update_priority(TICKET, NEW_PRIORITY)
print(result)

# ── 3. Create ticket ──────────────────────────────────────────────────────────
print("\n=== Create Ticket ===")
result = create_ticket(
    summary="Test ticket",
    description="Created by test_jiraclient.py to verify ticket creation works.",
    priority="Critical (P2)",
)
print(f"Created: {result.get('key')} — {result.get('self')}")
