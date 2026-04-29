/**
 * Loads `public.comments` (override with VITE_SUPABASE_POSTS_TABLE).
 *
 * Matches schema such as:
 * - PK: title (text). Also: url, author, date, views, likes, comments (count), solved,
 *   preview, body, issues (text), tag, product_model, sentiment, "Category_confidence"
 * - source / scraped_at optional; source inferred from url when missing.
 *
 * Supabase order column only affects fetch order; the list is re-sorted by filterPosts (views, then date).
 */
import { getSupabase, getBrowserKeyValidationError } from '../lib/supabaseClient';
import { inferSourceFromUrl } from './socialData';

const DEFAULT_TABLE = 'comments';

function safeParseJson(value, fallback) {
  if (value == null) return fallback;
  if (typeof value === 'object') return value;
  if (typeof value !== 'string') return fallback;
  try {
    return JSON.parse(value);
  } catch {
    return fallback;
  }
}

/** Normalize date / timestamp for sorting (list order + filterPosts). */
function toSortableIso(value) {
  if (value == null) return new Date().toISOString();
  if (value instanceof Date) return value.toISOString();
  if (typeof value === 'string') {
    if (/^\d{4}-\d{2}-\d{2}$/.test(value)) return `${value}T12:00:00.000Z`;
    const t = Date.parse(value);
    return Number.isNaN(t) ? new Date().toISOString() : new Date(t).toISOString();
  }
  return new Date().toISOString();
}

/** `null` when the column is missing/empty so the UI can show "—" instead of a fake 0. */
function optionalInt(value) {
  if (value == null || value === '') return null;
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
}

/**
 * Map a Supabase row to the shape the UI expects.
 */
export function mapRowToPost(row, index) {
  const url = row.url ?? row.link ?? '';
  const issuesRaw = row.issues ?? row.issue_tags ?? [];
  let issues = [];
  if (Array.isArray(issuesRaw)) {
    issues = issuesRaw;
  } else if (typeof issuesRaw === 'string') {
    const parsed = safeParseJson(issuesRaw, null);
    issues = Array.isArray(parsed) ? parsed : issuesRaw.split(',').map(s => s.trim()).filter(Boolean);
  }

  const repliesRaw = row.replies ?? row.thread_replies ?? [];
  const replies = Array.isArray(repliesRaw)
    ? repliesRaw
    : safeParseJson(repliesRaw, []);

  const title = row.title ?? '';
  // PK is often `title`; keep stable React id (title unique per your constraint).
  const id =
    row.id != null
      ? String(row.id)
      : title
        ? String(title)
        : url
          ? `${url}#${index}`
          : `post-${index}`;

  const commentCount = row.comment_count ?? row.comments;
  const views = optionalInt(row.views);
  const likes = Number(row.likes ?? 0) || 0;
  const commentsNum = Number(commentCount ?? 0) || 0;

  const tag = row.tag ?? row.product_model ?? row.model_tag ?? '';

  const categoryConfidence =
    row.Category_confidence ?? row.category_confidence ?? null;

  return {
    id,
    title,
    url,
    author: row.author ?? row.author_name ?? '',
    date: row.date ?? row.posted_at ?? '',
    views,
    likes,
    comments: commentsNum,
    solved: Boolean(row.solved ?? row.is_solved),
    preview: row.preview ?? row.snippet ?? '',
    body: row.body ?? row.content ?? '',
    replies,
    tag,
    issues,
    scraped_at: toSortableIso(row.scraped_at ?? row.created_at ?? row.date),
    source: row.source ?? inferSourceFromUrl(url),
    sentiment: row.sentiment ?? null,
    categoryConfidence,
  };
}

export async function fetchPostsFromSupabase() {
  const keyErr = getBrowserKeyValidationError();
  if (keyErr) throw new Error(keyErr);

  const supabase = getSupabase();
  if (!supabase) {
    throw new Error('Supabase is not configured (missing VITE_SUPABASE_URL or key)');
  }

  const table = import.meta.env.VITE_SUPABASE_POSTS_TABLE || DEFAULT_TABLE;
  const orderColumn =
    import.meta.env.VITE_SUPABASE_COMMENTS_ORDER_COLUMN || 'date';
  const { data, error } = await supabase
    .from(table)
    .select('*')
    .order(orderColumn, { ascending: false });

  if (error) throw error;

  return (data || []).map((row, i) => mapRowToPost(row, i));
}
