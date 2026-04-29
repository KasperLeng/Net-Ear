"""
Map kasper + netgear export posts to public.comments rows; upsert with service role.
"""

from __future__ import annotations

import json
import os
import re
import sys
from typing import Any

try:
    from supabase import Client, create_client
except ImportError:  # pragma: no cover
    Client = None
    create_client = None

try:
    import httpx
except ImportError:  # pragma: no cover
    httpx = None  # type: ignore

try:
    from dateutil import parser as dateparse
except ImportError:
    dateparse = None  # type: ignore


def to_pg_date(value: Any) -> str | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        from datetime import datetime, timezone

        return datetime.fromtimestamp(value, tz=timezone.utc).date().isoformat()
    s = str(value).strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
        return s
    if re.match(r"^\d{4}-\d{2}-\d{2} ", s):
        return s[:10]
    if dateparse is not None:
        try:
            return dateparse.parse(s, fuzzy=False).date().isoformat()
        except (TypeError, ValueError, OSError, OverflowError):
            pass
    if "T" in s or re.search(r"\+\d{2}:\d{2}$|Z$", s, re.I):
        raw = s.replace("Z", "+00:00") if s.endswith("Z") else s
        try:
            from datetime import datetime

            dt = datetime.fromisoformat(raw)
            if dt.tzinfo is not None:
                from datetime import timezone

                dt = dt.astimezone(timezone.utc)
            return dt.date().isoformat()
        except (ValueError, OSError):
            pass
    return None


def issues_to_text(raw: Any) -> str | None:
    if raw is None:
        return None
    if isinstance(raw, str):
        t = raw.strip()
        if not t:
            return None
        try:
            j = json.loads(t)
            if isinstance(j, list):
                return json.dumps(
                    [str(x) for x in j if x is not None], ensure_ascii=False
                )
        except json.JSONDecodeError:
            return t
        return t
    if isinstance(raw, list):
        if not raw:
            return None
        return json.dumps(
            [str(x) for x in raw if x is not None], ensure_ascii=False
        )
    return None


def _title_key(p: dict[str, Any], url: str) -> str:
    base = (p.get("title") or p.get("product_name") or "").strip()
    if not base:
        body = (p.get("body") or p.get("preview") or "").strip()
        base = (body[:200] + "…") if len(body) > 200 else (body or "untitled")
    tail = url.rstrip("/").rsplit("/", 1)[-1]
    tail = re.sub(r"[^a-z0-9_-]", "", tail, flags=re.I)[:36]
    if len(tail) < 2:
        import hashlib

        tail = hashlib.sha256(url.encode()).hexdigest()[:12]
    key = f"{base[:500]} · {tail}"
    return key[:2000]


def post_dict_to_row(p: dict[str, Any], index: int) -> dict[str, Any] | None:
    url = (p.get("url") or p.get("link") or "").strip()
    if not url:
        return None
    t = _title_key(p, url)
    b = p.get("body")
    if isinstance(b, str) and b.strip() == "":
        b = None
    pr = p.get("preview")
    if isinstance(pr, str) and pr.strip() == "":
        pr = None
    return {
        "title": t,
        "url": url[:4000] if len(url) > 4000 else url,
        "author": p.get("author") or p.get("author_name") or None,
        "date": to_pg_date(p.get("date") or p.get("posted_at")),
        "views": _num(p.get("views")),
        "likes": _num(p.get("likes")),
        "comments": _num(p.get("comment_count", p.get("comments"))),
        "solved": p.get("solved", p.get("is_solved")),
        "preview": pr,
        "body": b,
        "issues": issues_to_text(p.get("issues", p.get("issue_tags"))),
        "tag": p.get("tag") or p.get("model_tag") or None,
        "product_model": p.get("product_model") or None,
        "sentiment": p.get("sentiment") or None,
        "Category_confidence": p.get("Category_confidence")
        or p.get("category_confidence")
        or None,
    }


def _num(v: Any) -> int | float | None:
    if v is None or v == "":
        return None
    try:
        f = float(v)
        if f == int(f):
            return int(f)
        return f
    except (TypeError, ValueError):
        return None


def load_posts_list_from_json(path: str) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if isinstance(data, dict) and isinstance(data.get("posts"), list):
        return [x for x in data["posts"] if isinstance(x, dict)]
    return []


def get_env_table() -> str:
    return (os.environ.get("SUPABASE_POSTS_TABLE") or "comments").strip() or "comments"


def supabase_ssl_troubleshoot_hint() -> str:
    return (
        "Supabase TLS failed. In mAIchael/.env try (pick one):\n"
        "  SUPABASE_SSL_INSECURE=1     (last resort; dev / corporates)\n"
        "  SUPABASE_CA_BUNDLE=...pem   (or SSL_CERT_FILE= corporate root)\n"
        "  Python 3.10+ + pip install truststore (OS certificate store)"
    )


def _ssl_insecure() -> bool:
    return os.environ.get("SUPABASE_SSL_INSECURE", "").strip().lower() in (
        "1",
        "true",
        "yes",
    )


def build_httpx_client_for_supabase() -> "httpx.Client":
    """
    Python + OpenSSL often fails on Windows behind corporate MITM: certifi lacks the
    issuing CA. Prefer truststore (3.10+), custom CA via SUPABASE_CA_BUNDLE, or
    last resort verify=False.
    """
    if httpx is None:
        raise RuntimeError("pip install httpx")
    timeout = httpx.Timeout(120.0, connect=45.0)
    common = {"timeout": timeout, "follow_redirects": True}

    if _ssl_insecure():
        # noqa: S501 — explicit opt-in for corporate MITM; user must set env
        return httpx.Client(verify=False, **common)

    ca = (
        os.environ.get("SUPABASE_CA_BUNDLE", "").strip()
        or os.environ.get("SSL_CERT_FILE", "").strip()
    )
    if ca and os.path.isfile(ca):
        return httpx.Client(verify=ca, **common)

    if sys.version_info >= (3, 10):
        try:
            import truststore  # type: ignore

            return httpx.Client(verify=truststore.SSLContext(), **common)
        except ImportError:
            pass

    try:
        import certifi  # type: ignore

        return httpx.Client(verify=certifi.where(), **common)
    except ImportError:  # pragma: no cover
        return httpx.Client(**common)


def _client_options_type():
    try:
        from supabase import ClientOptions  # type: ignore

        return ClientOptions
    except ImportError:  # pragma: no cover
        try:
            from supabase.lib.client_options import ClientOptions  # type: ignore

            return ClientOptions
        except ImportError:
            return None


def get_supabase() -> "Client":
    if create_client is None or httpx is None:
        raise RuntimeError("pip install supabase httpx")
    u = (os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
    k = (os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    if not u or not k:
        raise RuntimeError(
            "Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in mAIchael/.env (service role, not VITE_*)"
        )

    if _ssl_insecure():
        print(
            "supabase: SUPABASE_SSL_INSECURE=1 (HTTPS verify disabled to Supabase).",
            file=sys.stderr,
        )

    http = build_httpx_client_for_supabase()
    Co = _client_options_type()
    if Co is None:  # pragma: no cover
        return create_client(u, k)

    try:
        return create_client(u, k, options=Co(httpx_client=http))
    except TypeError as e:  # pragma: no cover
        raise RuntimeError(
            "Upgrade supabase: pip install -U 'supabase>=2.6' (needs ClientOptions(httpx_client=) for custom SSL)"
        ) from e


def rows_from_posts(
    posts: list[dict[str, Any]], *, start_index: int = 0
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for i, p in enumerate(posts):
        r = post_dict_to_row(p, start_index + i)
        if r:
            out.append(r)
    return out


def merge_rows_by_title(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by: dict[str, dict[str, Any]] = {}
    for r in rows:
        t = r.get("title", "")
        if t:
            by[str(t)] = r
    return list(by.values())


def upsert_comment_rows(
    supabase: Client, rows: list[dict[str, Any]], *, table: str
) -> int:
    if not rows:
        return 0
    n = 0
    for i in range(0, len(rows), 200):
        batch = rows[i : i + 200]
        res = supabase.table(table).upsert(batch, on_conflict="title").execute()
        data = getattr(res, "data", None) or []
        n += len(data) if isinstance(data, list) and data else len(batch)
    return n
