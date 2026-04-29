"""
mAIchael - Jira Ticket Analyzer
================================
Reads jira_tickets.json and produces ticket_analysis.json with:
  - Severity breakdown (P0–P4) by status and open/closed
  - Age buckets (how long since created)
  - Stale open tickets ranked by age
  - Issue clusters (similar bugs grouped by keyword)
  - Duplicate ticket groups

Usage:
    python analyze_tickets.py
    python analyze_tickets.py --input jira_tickets.json --output ticket_analysis.json
"""

import json
import re
import argparse
from collections import defaultdict, Counter
from datetime import datetime, timezone


# ── issue cluster definitions ─────────────────────────────────────────────────
# Each cluster has a name and a list of keywords to match against ticket summaries.
# Keywords are matched case-insensitively; first match wins.

CLUSTERS = [
    ("WiFi / hotspot",          ["wifi", "wi-fi", "ssid", "hotspot", "wlan", "2.4g", "5ghz", "6ghz", "wireless client"]),
    ("5G / LTE connectivity",   ["5g", "lte", "nr", "endc", "nsa", "5gnr", "mmwave", "sub6", "rat icon", "band", "carrier aggregation", "nbo"]),
    ("Firmware / FOTA",         ["firmware", "fota", "ota", "update", "upgrade", "ntgx", "build", "image", "flash"]),
    ("Boot / reboot / crash",   ["boot", "reboot", "warm reboot", "brick", "stuck", "logo", "crash", "sigsegv", "segfault", "freeze", "hang", "restart"]),
    ("Ethernet / passthrough",  ["ethernet", "eth", "passthrough", "ip passthrough", "bridge mode", "wan", "ipt", "rj45"]),
    ("Battery / power",         ["battery", "charging", "charger", "power", "fast charge", "sleep mode", "nbo", "overheating", "thermal", "overheat", "heat"]),
    ("Cradle / dongle",         ["cradle", "dongle", "docked", "accessory", "pa/md"]),
    ("Mobile app / UI",         ["app", "mobile app", "android", "ios", "iphone", "web ui", "web interface", "ui", "gui", "lcd", "touch", "screen", "insight"]),
    ("APN / SIM / carrier",     ["apn", "sim", "esim", "carrier", "imsi", "plmn", "att", "t-mobile", "verizon", "telstra", "optus", "activation"]),
    ("VPN / security",          ["vpn", "ipsec", "openvpn", "wireguard", "tls", "ssl", "certificate", "firewall", "security"]),
    ("Throughput / speed",      ["throughput", "speed", "slow", "latency", "packet loss", "mtu", "performance", "bandwidth", "iperf"]),
    ("Stability / disconnection", ["disconnect", "unstable", "drop", "stall", "reconnect", "data stall", "connection lost"]),
    ("IPv6 / networking",       ["ipv6", "ipv4", "dhcp", "dns", "routing", "gateway", "mac address", "arp", "nat"]),
    ("Other",                   []),  # catch-all
]


def cluster_ticket(summary: str, description: str) -> str:
    text = (summary + " " + (description or "")).lower()
    for name, keywords in CLUSTERS:
        if not keywords:
            continue
        if any(kw in text for kw in keywords):
            return name
    return "Other"


# ── priority normalization ────────────────────────────────────────────────────

PRIORITY_ORDER = ["Showstopper (P0)", "Blocker (P1)", "Critical (P2)", "Major (P3)", "Minor (P4)"]
PRIORITY_SHORT = {
    "Showstopper (P0)": "P0",
    "Blocker (P1)":     "P1",
    "Critical (P2)":    "P2",
    "Major (P3)":       "P3",
    "Minor (P4)":       "P4",
}

# ── age bucket helpers ────────────────────────────────────────────────────────

AGE_BUCKETS = [
    (7,   "0–7 days"),
    (30,  "8–30 days"),
    (90,  "31–90 days"),
    (180, "91–180 days"),
    (365, "181–365 days"),
    (None,"365+ days"),
]

def age_bucket(days: int) -> str:
    if days is None:
        return "unknown"
    for limit, label in AGE_BUCKETS:
        if limit is None or days <= limit:
            return label
    return "365+ days"


# ── main analysis ─────────────────────────────────────────────────────────────

def analyze(tickets: list) -> dict:
    now = datetime.now(timezone.utc).isoformat()

    # ── per-priority breakdown ────────────────────────────────────────────────
    severity_breakdown = {}
    for p in PRIORITY_ORDER:
        group = [t for t in tickets if t.get("priority") == p]
        short = PRIORITY_SHORT[p]
        open_tickets   = [t for t in group if t.get("is_open")]
        closed_tickets = [t for t in group if not t.get("is_open")]
        stale_tickets  = [t for t in group if t.get("is_stale")]
        severity_breakdown[short] = {
            "priority_label": p,
            "total":  len(group),
            "open":   len(open_tickets),
            "closed": len(closed_tickets),
            "stale":  len(stale_tickets),
            "status_breakdown": dict(Counter(t["status"] for t in group).most_common()),
        }

    # ── age distribution (open tickets only) ─────────────────────────────────
    open_tickets = [t for t in tickets if t.get("is_open")]
    age_distribution = Counter(age_bucket(t.get("days_since_created")) for t in open_tickets)
    age_by_severity = {}
    for p in PRIORITY_ORDER:
        short = PRIORITY_SHORT[p]
        grp = [t for t in open_tickets if t.get("priority") == p]
        age_by_severity[short] = dict(Counter(age_bucket(t.get("days_since_created")) for t in grp).most_common())

    # ── stale open tickets ────────────────────────────────────────────────────
    stale = [t for t in tickets if t.get("is_stale") and t.get("is_open")]
    stale.sort(key=lambda t: t.get("days_since_updated") or 0, reverse=True)
    stale_list = [
        {
            "key":               t["key"],
            "url":               t["url"],
            "summary":           t["summary"],
            "priority":          PRIORITY_SHORT.get(t.get("priority", ""), t.get("priority", "")),
            "status":            t.get("status", ""),
            "assignee":          t.get("assignee", "Unassigned"),
            "created":           t.get("created"),
            "updated":           t.get("updated"),
            "days_since_created": t.get("days_since_created"),
            "days_since_updated": t.get("days_since_updated"),
            "cluster":           cluster_ticket(t.get("summary", ""), t.get("description", "")),
        }
        for t in stale[:100]
    ]

    # ── oldest open tickets (by creation date, not update date) ──────────────
    oldest_open = sorted(open_tickets, key=lambda t: t.get("days_since_created") or 0, reverse=True)
    oldest_open_list = [
        {
            "key":               t["key"],
            "url":               t["url"],
            "summary":           t["summary"],
            "priority":          PRIORITY_SHORT.get(t.get("priority", ""), t.get("priority", "")),
            "status":            t.get("status", ""),
            "assignee":          t.get("assignee", "Unassigned"),
            "created":           t.get("created"),
            "updated":           t.get("updated"),
            "days_since_created": t.get("days_since_created"),
            "days_since_updated": t.get("days_since_updated"),
            "cluster":           cluster_ticket(t.get("summary", ""), t.get("description", "")),
        }
        for t in oldest_open[:50]
    ]

    # ── issue clusters ────────────────────────────────────────────────────────
    cluster_map = defaultdict(list)
    for t in tickets:
        c = cluster_ticket(t.get("summary", ""), t.get("description", ""))
        cluster_map[c].append(t)

    clusters_summary = []
    for cluster_name, _ in CLUSTERS:
        group = cluster_map.get(cluster_name, [])
        if not group:
            continue
        open_c   = [t for t in group if t.get("is_open")]
        stale_c  = [t for t in group if t.get("is_stale")]
        p_counts = Counter(PRIORITY_SHORT.get(t.get("priority", ""), "?") for t in group)
        clusters_summary.append({
            "cluster":        cluster_name,
            "total":          len(group),
            "open":           len(open_c),
            "stale":          len(stale_c),
            "by_priority":    dict(p_counts.most_common()),
            "top_open_tickets": [
                {
                    "key":      t["key"],
                    "url":      t["url"],
                    "summary":  t["summary"],
                    "priority": PRIORITY_SHORT.get(t.get("priority", ""), ""),
                    "status":   t.get("status", ""),
                    "created":  t.get("created"),
                    "updated":  t.get("updated"),
                    "days_since_created": t.get("days_since_created"),
                    "is_stale": t.get("is_stale", False),
                }
                for t in sorted(open_c, key=lambda x: PRIORITY_ORDER.index(x.get("priority", "Minor (P4)")) if x.get("priority") in PRIORITY_ORDER else 99)[:10]
            ],
        })
    clusters_summary.sort(key=lambda x: x["total"], reverse=True)

    # ── duplicate groups ──────────────────────────────────────────────────────
    # Build a de-duplicated set of duplicate pairs from the summary
    seen_pairs = set()
    dup_groups = defaultdict(set)
    for t in tickets:
        for link in t.get("links", []):
            if "duplicate" in link.get("type", "").lower():
                a, b = t["key"], link.get("linked_key", "")
                pair = tuple(sorted([a, b]))
                if pair not in seen_pairs:
                    seen_pairs.add(pair)
                    dup_groups[a].add(b)
                    dup_groups[b].add(a)

    # Collect into clusters using union-find style grouping
    visited = set()
    dup_cluster_list = []
    key_to_ticket = {t["key"]: t for t in tickets}

    def collect_group(start):
        group_keys = set()
        stack = [start]
        while stack:
            k = stack.pop()
            if k in group_keys:
                continue
            group_keys.add(k)
            for neighbor in dup_groups.get(k, []):
                if neighbor not in group_keys:
                    stack.append(neighbor)
        return group_keys

    for key in dup_groups:
        if key in visited:
            continue
        group_keys = collect_group(key)
        visited.update(group_keys)
        members = []
        for k in sorted(group_keys):
            t = key_to_ticket.get(k)
            if t:
                members.append({
                    "key":      k,
                    "url":      t["url"],
                    "summary":  t["summary"],
                    "priority": PRIORITY_SHORT.get(t.get("priority", ""), ""),
                    "status":   t.get("status", ""),
                    "is_open":  t.get("is_open", False),
                })
            else:
                members.append({"key": k, "url": "", "summary": "(ticket from another project)", "priority": "", "status": "", "is_open": False})
        dup_cluster_list.append({
            "size":    len(members),
            "members": members,
        })

    dup_cluster_list.sort(key=lambda x: x["size"], reverse=True)

    return {
        "meta": {
            "total_tickets": len(tickets),
            "analyzed_at":   now,
        },
        "severity_breakdown":  severity_breakdown,
        "age_distribution": {
            "open_tickets_by_age":       dict(age_distribution.most_common()),
            "open_tickets_by_age_and_priority": age_by_severity,
        },
        "stale_open_tickets":  stale_list,
        "oldest_open_tickets": oldest_open_list,
        "issue_clusters":      clusters_summary,
        "duplicate_groups":    dup_cluster_list[:50],
    }


# ── text report formatter ─────────────────────────────────────────────────────

def format_report(result: dict) -> str:
    lines = []
    w = lines.append
    meta = result["meta"]

    w("=" * 68)
    w("  mAIchael — Jira M6 Ticket Analysis")
    w(f"  {meta['total_tickets']} tickets   analyzed {meta['analyzed_at'][:10]}")
    w("=" * 68)

    # ── severity breakdown ────────────────────────────────────────────────────
    w("\nSEVERITY BREAKDOWN")
    w("─" * 68)
    w(f"  {'Priority':<22} {'Total':>6}  {'Open':>6}  {'Closed':>6}  {'Stale':>6}")
    w(f"  {'────────':<22} {'─────':>6}  {'────':>6}  {'──────':>6}  {'─────':>6}")
    for p, info in result["severity_breakdown"].items():
        label = f"{p} — {info['priority_label'].split('(')[0].strip()}"
        w(f"  {label:<22} {info['total']:>6}  {info['open']:>6}  {info['closed']:>6}  {info['stale']:>6}")

    # ── status breakdown per severity ─────────────────────────────────────────
    w("\nSTATUS BREAKDOWN PER SEVERITY")
    w("─" * 68)
    for p, info in result["severity_breakdown"].items():
        w(f"  {p}:")
        for status, count in info["status_breakdown"].items():
            w(f"    {count:>4}  {status}")

    # ── age distribution ──────────────────────────────────────────────────────
    w("\nOPEN TICKETS BY AGE")
    w("─" * 68)
    age_data = result["age_distribution"]["open_tickets_by_age"]
    total_open = sum(age_data.values())
    for bucket, count in sorted(age_data.items(), key=lambda x: ["0–7 days","8–30 days","31–90 days","91–180 days","181–365 days","365+ days","unknown"].index(x[0]) if x[0] in ["0–7 days","8–30 days","31–90 days","91–180 days","181–365 days","365+ days","unknown"] else 99):
        pct = count / total_open * 100 if total_open else 0
        w(f"  {bucket:<15}  {count:>4}  ({pct:.0f}%)")

    w("\nOPEN TICKETS BY AGE AND PRIORITY")
    w("─" * 68)
    buckets_order = ["0–7 days", "8–30 days", "31–90 days", "91–180 days", "181–365 days", "365+ days"]
    age_by_sev = result["age_distribution"]["open_tickets_by_age_and_priority"]
    header = f"  {'Bucket':<16}" + "".join(f"  {p:>5}" for p in age_by_sev)
    w(header)
    w("  " + "─" * (len(header) - 2))
    for bucket in buckets_order:
        row = f"  {bucket:<16}"
        for p, buckets in age_by_sev.items():
            row += f"  {buckets.get(bucket, 0):>5}"
        w(row)

    # ── issue clusters ────────────────────────────────────────────────────────
    w("\nISSUE CLUSTERS (similar bugs grouped by topic)")
    w("─" * 68)
    w(f"  {'Cluster':<35} {'Total':>6}  {'Open':>5}  {'Stale':>5}  {'P0-P2':>6}")
    w(f"  {'───────':<35} {'─────':>6}  {'────':>5}  {'─────':>5}  {'─────':>6}")
    for c in result["issue_clusters"]:
        high_p = sum(c["by_priority"].get(p, 0) for p in ["P0", "P1", "P2"])
        w(f"  {c['cluster']:<35} {c['total']:>6}  {c['open']:>5}  {c['stale']:>5}  {high_p:>6}")

    # ── top open tickets per cluster ──────────────────────────────────────────
    w("\nTOP OPEN TICKETS PER CLUSTER")
    w("─" * 68)
    for c in result["issue_clusters"]:
        if not c["top_open_tickets"]:
            continue
        w(f"\n  [{c['cluster']}]")
        for t in c["top_open_tickets"]:
            stale_flag = " *STALE*" if t["is_stale"] else ""
            created = t.get("created", "")[:10] if t.get("created") else "unknown"
            w(f"    {t['key']:<12} [{t['priority']}] {t['status']:<16} created {created}  {t['days_since_created']}d ago{stale_flag}")
            w(f"    {'':12}  {t['summary'][:60]}")

    # ── stale open tickets ────────────────────────────────────────────────────
    w("\nSTALE OPEN TICKETS (no update in 30+ days, worst 50)")
    w("─" * 68)
    w(f"  {'Key':<12} {'P':>2}  {'Status':<16}  {'Created':<10}  {'Days Open':>9}  {'Days Stale':>10}")
    w(f"  {'───':<12} {'─':>2}  {'──────':<16}  {'───────':<10}  {'─────────':>9}  {'──────────':>10}")
    for t in result["stale_open_tickets"][:50]:
        created = (t.get("created") or "")[:10]
        w(f"  {t['key']:<12} {t['priority']:>2}  {t['status']:<16}  {created:<10}  {str(t['days_since_created'] or '?'):>9}  {str(t['days_since_updated'] or '?'):>10}")
        w(f"  {'':12}     {t['summary'][:62]}")

    # ── oldest open tickets ───────────────────────────────────────────────────
    w("\nOLDEST OPEN TICKETS (top 25 by creation date)")
    w("─" * 68)
    w(f"  {'Key':<12} {'P':>2}  {'Created':<10}  {'Days Open':>9}  Summary")
    w(f"  {'───':<12} {'─':>2}  {'───────':<10}  {'─────────':>9}  ───────")
    for t in result["oldest_open_tickets"][:25]:
        created = (t.get("created") or "")[:10]
        w(f"  {t['key']:<12} {t['priority']:>2}  {created:<10}  {str(t['days_since_created'] or '?'):>9}  {t['summary'][:48]}")

    # ── duplicate groups ──────────────────────────────────────────────────────
    w("\nLARGEST DUPLICATE GROUPS (top 15)")
    w("─" * 68)
    for i, grp in enumerate(result["duplicate_groups"][:15], 1):
        open_count = sum(1 for m in grp["members"] if m["is_open"])
        w(f"\n  Group {i} — {grp['size']} tickets ({open_count} open)")
        for m in grp["members"]:
            flag = " [OPEN]" if m["is_open"] else ""
            w(f"    {m['key']:<12} [{m['priority']}] {m['status']:<14}{flag}")
            w(f"    {'':12}  {m['summary'][:60]}")

    w("\n" + "=" * 68)
    return "\n".join(lines)


# ── entry point ───────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="mAIchael Jira Ticket Analyzer")
    parser.add_argument("--input",      default="jira_tickets.json")
    parser.add_argument("--output",     default="ticket_analysis.json")
    parser.add_argument("--output-txt", default="jira_summary.txt")
    args = parser.parse_args()

    print(f"Loading {args.input}...")
    with open(args.input, encoding="utf-8") as f:
        data = json.load(f)

    tickets = data.get("tickets", [])
    print(f"Analyzing {len(tickets)} tickets...")

    result = analyze(tickets)

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"JSON saved  -> {args.output}")

    report = format_report(result)
    with open(args.output_txt, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"Report saved -> {args.output_txt}")

    print()
    print("SEVERITY BREAKDOWN:")
    for p, info in result["severity_breakdown"].items():
        print(f"  {p}  total={info['total']:>5}  open={info['open']:>4}  stale={info['stale']:>4}")

    print()
    print("ISSUE CLUSTERS (by ticket count):")
    for c in result["issue_clusters"]:
        print(f"  {c['total']:>5}  {c['cluster']}  (open={c['open']}, stale={c['stale']})")

    print()
    print("TOP 5 OLDEST OPEN TICKETS:")
    for t in result["oldest_open_tickets"][:5]:
        print(f"  {t['key']}  [{t['priority']}]  {t['days_since_created']}d  {t['summary'][:60]}")


if __name__ == "__main__":
    main()
