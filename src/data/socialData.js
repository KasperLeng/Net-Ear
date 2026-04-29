/**
 * Social posts payload shape (forum + Reddit), aligned with netgear_m6_posts.json.
 * With Supabase, summary is derived from loaded posts via deriveSummaryFromPosts().
 */
import raw from '../web_scrape/netgear_m6_posts.json';

export function inferSourceFromUrl(url) {
  if (!url || typeof url !== 'string') return 'unknown';
  const u = url.toLowerCase();
  if (u.includes('reddit.com')) return 'reddit';
  if (u.includes('community.netgear.com')) return 'netgear_forum';
  return 'other';
}

function normalizeSource(p) {
  if (p.source && typeof p.source === 'string') return p.source;
  return inferSourceFromUrl(p.url);
}

export function normalizePostsPayload(payload) {
  const posts = (payload.posts || []).map((p, i) => ({
    ...p,
    id:
      p.id != null
        ? String(p.id)
        : p.url
          ? `${p.url}#${i}`
          : `post-${i}`,
    source: normalizeSource(p),
  }));
  return {
    summary: payload.summary || {},
    posts,
  };
}

/** Offline fallback when env has no Supabase credentials. */
export function getStaticSocialData() {
  return normalizePostsPayload(raw);
}

/**
 * Best-effort full post text for display: prefers `body`, then `preview` from scrape/Supabase.
 */
export function getPostFullText(post) {
  if (!post) return '';
  if (post.body != null) {
    const s = String(post.body).trim();
    if (s) return s;
  }
  if (post.preview != null) {
    const s = String(post.preview).trim();
    if (s) return s;
  }
  return '';
}

/** Build issue_frequency + top_issues from post.issue[] lists (Supabase or JSON). */
export function deriveSummaryFromPosts(postsList) {
  const issue_frequency = {};
  for (const p of postsList) {
    for (const issue of p.issues || []) {
      if (!issue) continue;
      issue_frequency[issue] = (issue_frequency[issue] || 0) + 1;
    }
  }
  const top_issues = Object.entries(issue_frequency)
    .map(([issue, count]) => ({ issue, count }))
    .sort((a, b) => b.count - a.count);

  return {
    issue_frequency,
    top_issues,
    total_posts_scraped: postsList.length,
    scraped_at: new Date().toISOString(),
  };
}

const PIE_COLORS = ['#4a6f8f', '#5aa3f5', '#f5a623', '#7ed44e', '#a78bfa', '#34d399', '#a08070'];

export function buildFilterGroups(postsList, summaryObj) {
  const tags = [...new Set(postsList.map(p => p.tag).filter(Boolean))].sort();
  const sources = [...new Set(postsList.map(p => p.source).filter(Boolean))].sort();
  const issueKeys = Object.keys(summaryObj.issue_frequency || {}).sort(
    (a, b) =>
      (summaryObj.issue_frequency[b] || 0) - (summaryObj.issue_frequency[a] || 0)
  );
  return {
    tag: ['All', ...tags],
    issue: ['All', ...issueKeys],
    source: ['All', ...sources],
    status: ['All', 'Open', 'Solved'],
  };
}

/** All / NETGEAR forum / Reddit only — used by the main post filter. */
export function getSourceFilterGroups() {
  return { source: ['All', 'netgear_forum', 'reddit'] };
}

export function volumeBarData(postsList) {
  const tags = [...new Set(postsList.map(p => p.tag).filter(Boolean))].sort();
  return tags.map(tag => ({
    name: String(tag).replace(/^mr/i, 'MR'),
    nameRaw: tag,
    posts: postsList.filter(p => p.tag === tag).length,
  }));
}

export function formatIssueLabel(key) {
  if (!key) return '';
  return String(key)
    .split('_')
    .map(w => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ');
}

export function topIssuesPieData(summaryObj, topN = 6) {
  const list = summaryObj.top_issues || [];
  return list.slice(0, topN).map((row, i) => ({
    name: formatIssueLabel(row.issue),
    value: row.count,
    color: PIE_COLORS[i % PIE_COLORS.length],
  }));
}

export function issueFrequencyBars(summaryObj, topN = 8) {
  const freq = summaryObj.issue_frequency || {};
  const entries = Object.entries(freq).sort((a, b) => b[1] - a[1]).slice(0, topN);
  return entries.map(([issue, count]) => {
    const fullName = formatIssueLabel(issue);
    const name = fullName.length > 18 ? `${fullName.slice(0, 17)}…` : fullName;
    return { name, fullName, count, issueKey: String(issue) };
  });
}

/** Same shape as `issueFrequencyBars`, from a post list (e.g. one source, search-scoped). */
export function issueFrequencyFromPosts(postsList, topN = 8) {
  const list = Array.isArray(postsList) ? postsList : [];
  if (!list.length) return [];
  return issueFrequencyBars(deriveSummaryFromPosts(list), topN);
}

export function computeStats(postsList) {
  const total = postsList.length;
  const solved = postsList.filter(p => p.solved).length;
  const withReplies = postsList.filter(p => (p.comments || 0) > 0).length;
  const commentSum = postsList.reduce((s, p) => s + (Number(p.comments) || 0), 0);
  const avgComments = total ? Math.round((commentSum / total) * 10) / 10 : 0;
  return {
    total,
    solved,
    withReplies,
    avgComments,
    commentSum,
  };
}

export function formatSourceLabel(source) {
  if (source === 'netgear_forum') return 'NETGEAR Forum';
  if (source === 'reddit') return 'Reddit';
  if (source === 'other') return 'Other';
  return source || 'Unknown';
}

/** Shared search matching `filterPosts` (title, preview, body, …). */
export function getPostsAfterSearch(postsList, search) {
  const list = Array.isArray(postsList) ? postsList : [];
  const q = (search && String(search).trim().toLowerCase()) || '';
  if (!q) {
    return [...list];
  }
  return list.filter(p => {
    const blob = [
      p.title,
      p.preview,
      p.body,
      p.author,
      p.tag,
      p.sentiment,
      p.categoryConfidence,
      (p.issues || []).join(' '),
      p.url,
    ]
      .filter(Boolean)
      .join(' ')
      .toLowerCase();
    return blob.includes(q);
  });
}

/**
 * For All / Forum / Reddit chips: how many posts match the search in each pool.
 * `other` source only contributes to the All count.
 */
export function getSourceFilterCounts(postsList, search) {
  const list = getPostsAfterSearch(postsList, search);
  return {
    All: list.length,
    netgear_forum: list.filter(p => p.source === 'netgear_forum').length,
    reddit: list.filter(p => p.source === 'reddit').length,
  };
}

/** For ordering: known view counts (0+); missing/invalid views sort last. */
function viewsForSort(p) {
  const v = p?.views;
  if (v == null || v === '') return -1;
  const n = Number(v);
  return Number.isFinite(n) ? n : -1;
}

function scrapedTime(p) {
  return new Date(p.scraped_at || 0).getTime();
}

export function filterPosts(postsList, { search, filterGroup, activeFilter }) {
  let list = getPostsAfterSearch(postsList, search);

  if (activeFilter !== 'All') {
    list = list.filter(p => {
      if (filterGroup === 'tag') return p.tag === activeFilter;
      if (filterGroup === 'issue') return (p.issues || []).includes(activeFilter);
      if (filterGroup === 'source') return p.source === activeFilter;
      if (filterGroup === 'status') {
        if (activeFilter === 'Open') return !p.solved;
        if (activeFilter === 'Solved') return !!p.solved;
      }
      return true;
    });
  }

  return list.sort((a, b) => {
    const vDiff = viewsForSort(b) - viewsForSort(a);
    if (vDiff !== 0) return vDiff;
    return scrapedTime(b) - scrapedTime(a);
  });
}
