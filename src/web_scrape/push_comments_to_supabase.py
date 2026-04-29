"""
Load local post exports (kasper + netgear) and upsert into public.comments.

  pip install -r requirements.txt

  # mAIchael/.env:
  #   SUPABASE_URL=https://xxxx.supabase.co
  #   SUPABASE_SERVICE_ROLE_KEY=sb_secret_...   (not anon, not VITE_*)

  py push_comments_to_supabase.py
  py push_comments_to_supabase.py -i netgear_m6_posts.json
  py push_comments_to_supabase.py -i kasper_reddit_netgear.json -i netgear_m6_posts.json
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None


def _root() -> Path:
    return Path(__file__).resolve().parent.parent.parent


DEFAULT_KASPER = _DIR / "kasper_reddit_netgear.json"
DEFAULT_NETGEAR = _DIR / "netgear_m6_posts.json"


def main() -> int:
    if load_dotenv:
        r = _root()
        for name in (".env", ".env.local"):
            p = r / name
            if p.is_file():
                load_dotenv(p, override=(name == ".env.local"))

    p = argparse.ArgumentParser(
        description="Push kasper + netgear JSON into Supabase public.comments"
    )
    p.add_argument(
        "-i",
        "--input",
        action="append",
        dest="inputs",
        metavar="FILE",
        help="Path to a JSON with { posts: [...] } (can repeat; default: both local files)",
    )
    args = p.parse_args()

    if args.inputs:
        files = [Path(f) for f in args.inputs]
    else:
        files = [f for f in (DEFAULT_KASPER, DEFAULT_NETGEAR) if f.is_file()]
        if not files:
            print(
                "No default JSON in src/web_scrape: expected "
                "kasper_reddit_netgear.json and/or netgear_m6_posts.json, or use -i FILE",
                file=sys.stderr,
            )
            return 1

    from supabase_comments import (
        get_env_table,
        get_supabase,
        load_posts_list_from_json,
        merge_rows_by_title,
        rows_from_posts,
        supabase_ssl_troubleshoot_hint,
        upsert_comment_rows,
    )

    all_rows: list[dict] = []
    for f in files:
        if not f.is_file():
            print(f"Not found: {f}", file=sys.stderr)
            return 1
        posts = load_posts_list_from_json(str(f))
        if not posts:
            print(f"No posts in {f.name}", file=sys.stderr)
        else:
            r = rows_from_posts(posts)
            print(f"{f.name}: {len(r)} row(s) (from {len(posts)} post(s))")
            all_rows.extend(r)

    merged = merge_rows_by_title(all_rows)
    if not merged:
        print("No rows to upsert.", file=sys.stderr)
        return 1
    if len(merged) < len(all_rows):
        print(
            f"Deduped to {len(merged)} unique title(s) (overlapping PK).",
        )

    try:
        sb = get_supabase()
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return 1

    table = get_env_table()
    try:
        n = upsert_comment_rows(sb, merged, table=table)
    except Exception as e:
        err = str(e)
        if "SSL" in err or "CERTIFICATE" in err.upper() or "certificate" in err:
            print(supabase_ssl_troubleshoot_hint(), file=sys.stderr)
        print(f"Supabase error: {e}", file=sys.stderr)
        return 1
    print(f"Supabase: upserted {n} row(s) into {table!r}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
