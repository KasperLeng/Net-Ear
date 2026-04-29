"""
mAIchael - Post Sentiment & Issue Analyzer
==========================================
Reads netgear_m6_posts.json, classifies each post's sentiment
(good / neutral / bad) and feature area via Claude API, then
produces ranked summaries.

Output: analysis_results.json  (machine-readable)
        analysis_summary.txt   (human-readable report)

Usage:
    pip install anthropic
    python analyze_posts.py
    python analyze_posts.py --input netgear_m6_posts.json
"""

import json
import argparse
import os
import sys
import time
from collections import defaultdict, Counter

try:
    import anthropic
except ImportError:
    print("Missing dependency — run:  pip install anthropic")
    sys.exit(1)


# ── config ────────────────────────────────────────────────────────────────────

INPUT_FILE      = "netgear_m6_posts.json"
OUTPUT_JSON     = "analysis_results.json"
OUTPUT_TXT      = "analysis_summary.txt"

FEATURE_LABELS = [
    "5G connectivity",
    "WiFi / hotspot",
    "battery / power",
    "firmware / software update",
    "ethernet port",
    "band selection / band lock",
    "overheating / thermal",
    "carrier / SIM / eSIM",
    "network searching / signal",
    "IP passthrough / routing",
    "app / web UI",
    "speed / performance",
    "factory reset / recovery",
    "boot failure / bricked",
    "other / general",
]

PRODUCT_LABELS = {
    "mr6110": "Nighthawk M6 (MR6110)",
    "mr6500": "Nighthawk M6 Pro (MR6500)",
    "mr6150": "Nighthawk M6 (MR6150)",
}

# ── Claude classifier ─────────────────────────────────────────────────────────

SYSTEM_PROMPT = """\
You are a product feedback analyst for Netgear Nighthawk M6 mobile routers.
Classify each community forum post into:

1. sentiment — one of: good | neutral | bad
   • good    = user is happy, praising a feature, or reporting a positive outcome
   • neutral = question, informational, or mixed feelings with no strong tone
   • bad     = complaint, bug report, frustration, or unresolved problem

2. feature — the primary product area discussed, chosen from this list:
   5G connectivity | WiFi / hotspot | battery / power |
   firmware / software update | ethernet port | band selection / band lock |
   overheating / thermal | carrier / SIM / eSIM | network searching / signal |
   IP passthrough / routing | app / web UI | speed / performance |
   factory reset / recovery | boot failure / bricked | other / general

3. theme — a concise 3-7 word phrase capturing the specific issue or praise
   (e.g. "5G drops after firmware update", "great range and speed")

Respond ONLY with valid JSON, no commentary:
{"sentiment": "bad", "feature": "5G connectivity", "theme": "5G drops after firmware update"}
"""


def classify_post(client, post):
    """Ask Claude to classify a single post. Returns dict."""
    text = f"Title: {post.get('title', '')}\n\n{post.get('preview', '')}".strip()

    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=120,
        system=[
            {
                "type": "text",
                "text": SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": text}],
    )

    raw = response.content[0].text.strip()
    # Strip markdown code fences if Claude adds them
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    return json.loads(raw)


# ── aggregation ───────────────────────────────────────────────────────────────

def aggregate(posts_with_labels):
    """Build summary dicts from classified posts."""

    sentiment_counts = Counter()
    feature_sentiment = defaultdict(lambda: Counter())   # feature → {good/neutral/bad: n}
    product_sentiment = defaultdict(lambda: Counter())   # product → {good/neutral/bad: n}
    theme_counter     = Counter()
    issue_counter     = Counter()   # original scraped issue tags

    for entry in posts_with_labels:
        post      = entry["post"]
        sentiment = entry["sentiment"]
        feature   = entry["feature"]
        theme     = entry["theme"]
        product   = post.get("tag", "unknown")

        sentiment_counts[sentiment] += 1
        feature_sentiment[feature][sentiment] += 1
        product_sentiment[product][sentiment] += 1
        theme_counter[theme] += 1

        for iss in post.get("issues", []):
            issue_counter[iss] += 1

    def rank_by(counter_dict, sentiment_key, top=10):
        """Return list of (name, count) sorted by a given sentiment."""
        return sorted(
            [(k, v[sentiment_key]) for k, v in counter_dict.items() if v[sentiment_key] > 0],
            key=lambda x: x[1],
            reverse=True,
        )[:top]

    return {
        "overall_sentiment": dict(sentiment_counts),
        "issue_frequency": dict(issue_counter.most_common()),
        "feature_breakdown": {
            feat: dict(cnts) for feat, cnts in feature_sentiment.items()
        },
        "product_breakdown": {
            prod: dict(cnts) for prod, cnts in product_sentiment.items()
        },
        "top_bad_features":  rank_by(feature_sentiment, "bad"),
        "top_good_features": rank_by(feature_sentiment, "good"),
        "top_bad_products":  rank_by(product_sentiment, "bad"),
        "top_good_products": rank_by(product_sentiment, "good"),
        "recurring_themes":  theme_counter.most_common(20),
    }


# ── report formatter ──────────────────────────────────────────────────────────

def format_report(summary, posts_with_labels):
    lines = []
    w = lines.append

    w("=" * 64)
    w("  mAIchael  —  Netgear M6 Community Post Analysis")
    w("=" * 64)

    total = sum(summary["overall_sentiment"].values())
    good    = summary["overall_sentiment"].get("good", 0)
    neutral = summary["overall_sentiment"].get("neutral", 0)
    bad     = summary["overall_sentiment"].get("bad", 0)

    w(f"\nTotal posts analysed: {total}")
    w(f"  Good     : {good:>4}  ({good/total*100:.0f}%)")
    w(f"  Neutral  : {neutral:>4}  ({neutral/total*100:.0f}%)")
    w(f"  Bad      : {bad:>4}  ({bad/total*100:.0f}%)")

    # ── issue frequency ───────────────────────────────────────────────────────
    w("\n" + "─" * 64)
    w("  ISSUE FREQUENCY  (scraped tags)")
    w("─" * 64)
    for iss, cnt in summary["issue_frequency"].items():
        w(f"  {cnt:>4}  {iss.replace('_', ' ')}")

    # ── recurring themes ──────────────────────────────────────────────────────
    w("\n" + "─" * 64)
    w("  RECURRING THEMES  (Claude-identified, top 20)")
    w("─" * 64)
    for theme, cnt in summary["recurring_themes"]:
        w(f"  {cnt:>4}×  {theme}")

    # ── feature rankings ──────────────────────────────────────────────────────
    w("\n" + "─" * 64)
    w("  FEATURES RANKED BY BAD FEEDBACK")
    w("─" * 64)
    for rank, (feat, cnt) in enumerate(summary["top_bad_features"], 1):
        detail = summary["feature_breakdown"].get(feat, {})
        g = detail.get("good", 0)
        n = detail.get("neutral", 0)
        b = detail.get("bad", 0)
        w(f"  {rank:>2}. {feat:<35}  bad={b}  neutral={n}  good={g}")

    w("\n" + "─" * 64)
    w("  FEATURES RANKED BY GOOD FEEDBACK")
    w("─" * 64)
    for rank, (feat, cnt) in enumerate(summary["top_good_features"], 1):
        detail = summary["feature_breakdown"].get(feat, {})
        g = detail.get("good", 0)
        n = detail.get("neutral", 0)
        b = detail.get("bad", 0)
        w(f"  {rank:>2}. {feat:<35}  good={g}  neutral={n}  bad={b}")

    # ── product rankings ──────────────────────────────────────────────────────
    w("\n" + "─" * 64)
    w("  PRODUCTS RANKED BY BAD FEEDBACK")
    w("─" * 64)
    for rank, (prod, cnt) in enumerate(summary["top_bad_products"], 1):
        label   = PRODUCT_LABELS.get(prod, prod)
        detail  = summary["product_breakdown"].get(prod, {})
        g = detail.get("good", 0)
        n = detail.get("neutral", 0)
        b = detail.get("bad", 0)
        w(f"  {rank}. {label:<35}  bad={b}  neutral={n}  good={g}")

    w("\n" + "─" * 64)
    w("  PRODUCTS RANKED BY GOOD FEEDBACK")
    w("─" * 64)
    for rank, (prod, cnt) in enumerate(summary["top_good_products"], 1):
        label   = PRODUCT_LABELS.get(prod, prod)
        detail  = summary["product_breakdown"].get(prod, {})
        g = detail.get("good", 0)
        n = detail.get("neutral", 0)
        b = detail.get("bad", 0)
        w(f"  {rank}. {label:<35}  good={g}  neutral={n}  bad={b}")

    w("\n" + "=" * 64)
    return "\n".join(lines)


# ── main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="mAIchael Post Analyzer")
    parser.add_argument("--input",  default=INPUT_FILE)
    parser.add_argument("--output-json", default=OUTPUT_JSON)
    parser.add_argument("--output-txt",  default=OUTPUT_TXT)
    args = parser.parse_args()

    with open(args.input, encoding="utf-8") as f:
        data = json.load(f)
    posts = data["posts"]
    print(f"Loaded {len(posts)} posts from {args.input}")

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("Set ANTHROPIC_API_KEY environment variable first.")
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)

    print("Classifying posts with Claude…")
    posts_with_labels = []
    errors = 0
    for i, post in enumerate(posts):
        try:
            label = classify_post(client, post)
            posts_with_labels.append({
                "post":      post,
                "sentiment": label.get("sentiment", "neutral"),
                "feature":   label.get("feature", "other / general"),
                "theme":     label.get("theme", ""),
            })
            print(f"  [{i+1}/{len(posts)}] {label['sentiment']:7}  {label['theme']}")
        except Exception as e:
            print(f"  [{i+1}/{len(posts)}] ERROR: {e}")
            posts_with_labels.append({
                "post":      post,
                "sentiment": "neutral",
                "feature":   "other / general",
                "theme":     "",
            })
            errors += 1
        # small delay to avoid rate limiting
        time.sleep(0.1)

    print(f"\nDone. {errors} errors.")

    summary = aggregate(posts_with_labels)
    report  = format_report(summary, posts_with_labels)

    print("\n" + report)

    with open(args.output_txt, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"\nReport saved → {args.output_txt}")

    output = {
        "summary":  summary,
        "posts":    posts_with_labels,
    }
    # strip raw post body to keep file small
    for entry in output["posts"]:
        entry.pop("post", None)

    with open(args.output_json, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"JSON saved  → {args.output_json}")


if __name__ == "__main__":
    main()
