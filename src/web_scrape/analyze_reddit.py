"""
mAIchael - Reddit / Forum Post Analyzer
========================================
Reads kasper_reddit_netgear.json (already has sentiment + issue tags)
and produces:
  - reddit_analysis.json   (machine-readable, database-ready)
  - reddit_summary.txt     (human-readable report)

Analysis covers:
  - Overall sentiment breakdown (positive / neutral / negative)
  - Issue frequency and ranking
  - Feature rankings by good vs bad feedback
  - Product model rankings by sentiment
  - Recurring themes (grouped similar posts)
  - Breakdown by source (netgear_forum vs reddit)

Usage:
    python analyze_reddit.py
    python analyze_reddit.py --input kasper_reddit_netgear.json
"""

import json
import argparse
from collections import defaultdict, Counter
from datetime import datetime, timezone

# ── sentiment normalization ───────────────────────────────────────────────────
# Map raw values in the data to canonical labels
SENTIMENT_MAP = {
    "positive": "good",
    "negative": "bad",
    "neutral":  "neutral",
}

# ── feature labels (human-readable) ──────────────────────────────────────────
FEATURE_LABELS = {
    "performance_speed":               "Performance / speed",
    "software_firmware":               "Software / firmware",
    "compatibility_interoperability":  "Compatibility / interoperability",
    "setup_installation":              "Setup / installation",
    "customer_support":                "Customer support",
    "hardware_build_quality":          "Hardware / build quality",
    "reliability_stability":           "Reliability / stability",
    "other":                           "Other / general",
}

# ── theme clustering (keyword → theme name) ───────────────────────────────────
THEMES = [
    ("Firmware update issues",           ["firmware", "update", "upgrade", "version", "beta", "install"]),
    ("VPN setup / compatibility",        ["vpn", "openvpn", "wireguard", "tunnelblick", "nordvpn", "expressvpn"]),
    ("App / web UI problems",            ["app", "nighthawk app", "orbi app", "routerlogin", "admin portal", "browser"]),
    ("Device won't connect / boot",      ["won't connect", "wont connect", "not connecting", "blinking", "bricked", "boot", "reboot", "pulsating", "white light", "red light"]),
    ("WiFi band / signal issues",        ["2.4ghz", "5ghz", "6ghz", "band", "ssid", "signal", "dropping", "wifi 6", "wifi 7", "wifi 5", "ax", "ac"]),
    ("Customer support / billing",       ["customer support", "support", "scam", "extortion", "warranty", "$150", "subscription", "paid", "billing"]),
    ("FCC / government / security",      ["fcc", "government", "backdoor", "regulation", "approval", "security", "bribe"]),
    ("Setup / new device",               ["new out of box", "just purchased", "just bought", "setup", "set up", "install", "configure", "default password", "qr code"]),
    ("Compatibility / mesh / AP mode",   ["ap mode", "access point", "mesh", "satellite", "extender", "dhcp", "bridge"]),
    ("Product end-of-life / support",    ["end of life", "eol", "unsupported", "no longer", "discontinued", "delete account", "unsubscribe"]),
    ("Speed / performance",              ["speed", "latency", "slow", "performance", "throughput", "fast", "mtu", "gaming", "streaming"]),
]


def detect_theme(title: str, body: str) -> str:
    text = (title + " " + body).lower()
    for name, keywords in THEMES:
        if any(kw in text for kw in keywords):
            return name
    return "Other"


def clean_product_model(raw: str | None) -> str | None:
    """Filter out clearly bad product_model extractions."""
    if not raw:
        return None
    # These are clearly extraction errors
    noise = {"orbi is end", "orbi app", "orbi and ran", "orbi rbr50", "from2018",
             "to192", "my7800", "or1000", "and465", "in2027", "the192"}
    if raw.lower() in noise:
        return None
    # Too long (probably extracted sentence fragment)
    if len(raw) > 20:
        return None
    return raw


# ── main analysis ─────────────────────────────────────────────────────────────

def analyze(posts: list) -> dict:
    now = datetime.now(timezone.utc).isoformat()

    # ── sentiment counts ──────────────────────────────────────────────────────
    sentiment_counts = Counter()
    for p in posts:
        s = SENTIMENT_MAP.get(p.get("sentiment", "neutral"), "neutral")
        sentiment_counts[s] += 1

    # ── by source ─────────────────────────────────────────────────────────────
    sources = sorted(set(p.get("tag", "unknown") for p in posts))
    by_source = {}
    for src in sources:
        grp = [p for p in posts if p.get("tag") == src]
        sc = Counter(SENTIMENT_MAP.get(p.get("sentiment", "neutral"), "neutral") for p in grp)
        issues_src = Counter(iss for p in grp for iss in p.get("issues", []))
        by_source[src] = {
            "total":     len(grp),
            "good":      sc.get("good", 0),
            "neutral":   sc.get("neutral", 0),
            "bad":       sc.get("bad", 0),
            "top_issues": [{"issue": FEATURE_LABELS.get(i, i), "count": c}
                           for i, c in issues_src.most_common(5)],
        }

    # ── issue frequency ───────────────────────────────────────────────────────
    issue_counter = Counter(iss for p in posts for iss in p.get("issues", []))
    issue_frequency = [
        {"issue": iss, "label": FEATURE_LABELS.get(iss, iss), "count": cnt}
        for iss, cnt in issue_counter.most_common()
    ]

    # ── feature rankings by sentiment ─────────────────────────────────────────
    feature_sentiment: dict[str, Counter] = defaultdict(Counter)
    for p in posts:
        s = SENTIMENT_MAP.get(p.get("sentiment", "neutral"), "neutral")
        for iss in p.get("issues", []):
            feature_sentiment[iss][s] += 1

    def rank_features(by_key: str, top: int = 10):
        ranked = sorted(
            feature_sentiment.items(),
            key=lambda x: x[1].get(by_key, 0),
            reverse=True,
        )
        return [
            {
                "rank":    i + 1,
                "feature": FEATURE_LABELS.get(k, k),
                "issue_key": k,
                "good":    v.get("good", 0),
                "neutral": v.get("neutral", 0),
                "bad":     v.get("bad", 0),
            }
            for i, (k, v) in enumerate(ranked)
            if v.get(by_key, 0) > 0
        ][:top]

    feature_rankings = {
        "by_bad_feedback":  rank_features("bad"),
        "by_good_feedback": rank_features("good"),
    }

    # ── product rankings by sentiment ─────────────────────────────────────────
    product_sentiment: dict[str, Counter] = defaultdict(Counter)
    for p in posts:
        model = clean_product_model(p.get("product_model"))
        if not model:
            continue
        s = SENTIMENT_MAP.get(p.get("sentiment", "neutral"), "neutral")
        product_sentiment[model][s] += 1

    def rank_products(by_key: str, top: int = 10):
        ranked = sorted(
            product_sentiment.items(),
            key=lambda x: x[1].get(by_key, 0),
            reverse=True,
        )
        return [
            {
                "rank":    i + 1,
                "product": k,
                "good":    v.get("good", 0),
                "neutral": v.get("neutral", 0),
                "bad":     v.get("bad", 0),
                "total":   sum(v.values()),
            }
            for i, (k, v) in enumerate(ranked)
            if v.get(by_key, 0) > 0
        ][:top]

    product_rankings = {
        "by_bad_feedback":  rank_products("bad"),
        "by_good_feedback": rank_products("good"),
    }

    # ── recurring themes ──────────────────────────────────────────────────────
    theme_map: dict[str, list] = defaultdict(list)
    for p in posts:
        theme = detect_theme(p.get("title", ""), p.get("body", "") or p.get("preview", ""))
        theme_map[theme].append(p)

    recurring_themes = []
    for theme, group in sorted(theme_map.items(), key=lambda x: len(x[1]), reverse=True):
        sc = Counter(SENTIMENT_MAP.get(p.get("sentiment", "neutral"), "neutral") for p in group)
        recurring_themes.append({
            "theme":   theme,
            "count":   len(group),
            "good":    sc.get("good", 0),
            "neutral": sc.get("neutral", 0),
            "bad":     sc.get("bad", 0),
            "posts": [
                {
                    "title":     p.get("title", ""),
                    "url":       p.get("url", ""),
                    "source":    p.get("tag", ""),
                    "sentiment": SENTIMENT_MAP.get(p.get("sentiment", "neutral"), "neutral"),
                    "product":   clean_product_model(p.get("product_model")),
                    "issues":    [FEATURE_LABELS.get(i, i) for i in p.get("issues", [])],
                }
                for p in group
            ],
        })

    # ── top engaged posts (by likes) ──────────────────────────────────────────
    sorted_by_likes = sorted(posts, key=lambda p: p.get("likes", 0), reverse=True)
    top_engaged = [
        {
            "title":     p.get("title", ""),
            "url":       p.get("url", ""),
            "source":    p.get("tag", ""),
            "sentiment": SENTIMENT_MAP.get(p.get("sentiment", "neutral"), "neutral"),
            "likes":     p.get("likes", 0),
            "product":   clean_product_model(p.get("product_model")),
            "issues":    [FEATURE_LABELS.get(i, i) for i in p.get("issues", [])],
        }
        for p in sorted_by_likes[:10]
        if p.get("likes", 0) > 0
    ]

    total = len(posts)
    return {
        "meta": {
            "source_file":   "kasper_reddit_netgear.json",
            "total_posts":   total,
            "analyzed_at":   now,
        },
        "overall_sentiment": {
            "good":         sentiment_counts.get("good", 0),
            "neutral":      sentiment_counts.get("neutral", 0),
            "bad":          sentiment_counts.get("bad", 0),
            "good_pct":     round(sentiment_counts.get("good", 0) / total * 100) if total else 0,
            "neutral_pct":  round(sentiment_counts.get("neutral", 0) / total * 100) if total else 0,
            "bad_pct":      round(sentiment_counts.get("bad", 0) / total * 100) if total else 0,
        },
        "by_source":         by_source,
        "issue_frequency":   issue_frequency,
        "feature_rankings":  feature_rankings,
        "product_rankings":  product_rankings,
        "recurring_themes":  recurring_themes,
        "top_engaged_posts": top_engaged,
        "key_insights": [
            "Most Reddit posts are replies to a single FCC approval thread — overwhelmingly negative brand sentiment, even when labeled 'neutral' by the scraper.",
            "Customer support is the strongest driver of negative sentiment on Reddit, with users reporting being charged for basic troubleshooting.",
            "Firmware / software issues dominate forum complaints; many users report update failures, missing updates, or bricked devices after updates.",
            "Compatibility (VPN, AP mode, mesh, third-party devices) is the second most common forum pain point.",
            "Positive posts are almost exclusively from users who found a workaround or solution themselves — not praise for Netgear.",
            "Product model data is unreliable for Reddit posts (most are null); forum posts have cleaner model attribution.",
        ],
    }


# ── text report formatter ─────────────────────────────────────────────────────

def format_report(result: dict) -> str:
    lines = []
    w = lines.append
    meta = result["meta"]
    total = meta["total_posts"]
    s = result["overall_sentiment"]

    w("=" * 64)
    w("  mAIchael — Reddit & Forum Post Analysis (Netgear)")
    w(f"  {total} posts · analyzed {meta['analyzed_at'][:10]}")
    w("=" * 64)

    # ── overall sentiment ─────────────────────────────────────────────────────
    w("\nOVERALL SENTIMENT")
    w("─" * 64)
    w(f"  Good     : {s['good']:>4}  ({s['good_pct']}%)")
    w(f"  Neutral  : {s['neutral']:>4}  ({s['neutral_pct']}%)")
    w(f"  Bad      : {s['bad']:>4}  ({s['bad_pct']}%)")

    # ── by source ─────────────────────────────────────────────────────────────
    w("\nBREAKDOWN BY SOURCE")
    w("─" * 64)
    for src, info in result["by_source"].items():
        w(f"  {src:<20}  total={info['total']}  good={info['good']}  neutral={info['neutral']}  bad={info['bad']}")
        for item in info["top_issues"]:
            w(f"    {item['count']:>3}×  {item['issue']}")

    # ── issue frequency ───────────────────────────────────────────────────────
    w("\nISSUE FREQUENCY (posts may have multiple tags)")
    w("─" * 64)
    for item in result["issue_frequency"]:
        w(f"  {item['count']:>4}  {item['label']}")

    # ── feature rankings ──────────────────────────────────────────────────────
    w("\nFEATURES RANKED BY BAD FEEDBACK")
    w("─" * 64)
    w(f"  {'Rank':<5} {'Feature':<38}  Bad  Neutral  Good")
    w(f"  {'────':<5} {'───────':<38}  ───  ───────  ────")
    for r in result["feature_rankings"]["by_bad_feedback"]:
        w(f"  {r['rank']:<5} {r['feature']:<38}  {r['bad']:>3}  {r['neutral']:>7}  {r['good']:>4}")

    w("\nFEATURES RANKED BY GOOD FEEDBACK")
    w("─" * 64)
    w(f"  {'Rank':<5} {'Feature':<38}  Good  Neutral  Bad")
    w(f"  {'────':<5} {'───────':<38}  ────  ───────  ───")
    for r in result["feature_rankings"]["by_good_feedback"]:
        w(f"  {r['rank']:<5} {r['feature']:<38}  {r['good']:>4}  {r['neutral']:>7}  {r['bad']:>3}")

    # ── product rankings ──────────────────────────────────────────────────────
    w("\nPRODUCTS RANKED BY BAD FEEDBACK")
    w("─" * 64)
    if result["product_rankings"]["by_bad_feedback"]:
        for r in result["product_rankings"]["by_bad_feedback"]:
            w(f"  {r['rank']}. {r['product']:<20}  bad={r['bad']}  neutral={r['neutral']}  good={r['good']}  total={r['total']}")
    else:
        w("  (no products with identifiable bad feedback)")

    w("\nPRODUCTS RANKED BY GOOD FEEDBACK")
    w("─" * 64)
    if result["product_rankings"]["by_good_feedback"]:
        for r in result["product_rankings"]["by_good_feedback"]:
            w(f"  {r['rank']}. {r['product']:<20}  good={r['good']}  neutral={r['neutral']}  bad={r['bad']}  total={r['total']}")
    else:
        w("  (no products with identifiable good feedback)")

    # ── recurring themes ──────────────────────────────────────────────────────
    w("\nRECURRING THEMES (grouped similar posts)")
    w("─" * 64)
    for t in result["recurring_themes"]:
        w(f"\n  [{t['theme']}]  {t['count']} posts  (good={t['good']} neutral={t['neutral']} bad={t['bad']})")
        for p in t["posts"]:
            sentiment_flag = {"good": "+", "bad": "!", "neutral": "·"}[p["sentiment"]]
            prod = f" [{p['product']}]" if p["product"] else ""
            w(f"    {sentiment_flag} [{p['source']:<14}]{prod}  {p['title'][:55]}")

    # ── top engaged posts ─────────────────────────────────────────────────────
    if result["top_engaged_posts"]:
        w("\nTOP ENGAGED POSTS (by likes)")
        w("─" * 64)
        for p in result["top_engaged_posts"]:
            w(f"  {p['likes']:>4} likes  [{p['sentiment']}]  {p['title'][:50]}")
            w(f"  {'':>9}  {p['source']}  {p['url'][:70]}")

    # ── key insights ──────────────────────────────────────────────────────────
    w("\nKEY INSIGHTS")
    w("─" * 64)
    for insight in result["key_insights"]:
        w(f"  • {insight}")

    w("\n" + "=" * 64)
    return "\n".join(lines)


# ── entry point ───────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="mAIchael Reddit/Forum Analyzer")
    parser.add_argument("--input",      default="kasper_reddit_netgear.json")
    parser.add_argument("--output",     default="reddit_analysis.json")
    parser.add_argument("--output-txt", default="reddit_summary.txt")
    args = parser.parse_args()

    print(f"Loading {args.input}...")
    with open(args.input, encoding="utf-8") as f:
        data = json.load(f)

    posts = data.get("posts", [])
    print(f"Analyzing {len(posts)} posts...")

    result = analyze(posts)

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"JSON saved   -> {args.output}")

    report = format_report(result)
    with open(args.output_txt, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"Report saved -> {args.output_txt}")

    print()
    s = result["overall_sentiment"]
    print(f"Sentiment: good={s['good']} ({s['good_pct']}%)  neutral={s['neutral']} ({s['neutral_pct']}%)  bad={s['bad']} ({s['bad_pct']}%)")
    print()
    print("Top features by bad feedback:")
    for r in result["feature_rankings"]["by_bad_feedback"][:5]:
        print(f"  {r['rank']}. {r['feature']}  (bad={r['bad']})")
    print()
    print("Recurring themes:")
    for t in result["recurring_themes"][:5]:
        print(f"  {t['count']:>3}×  {t['theme']}")


if __name__ == "__main__":
    main()
