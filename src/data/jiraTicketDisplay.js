/**
 * Order and labels for jira_tickets display (matches mapRowToJiraDetail; excludes embedding, raw_text, etc.).
 */
export const JIRA_DETAIL_FIELD_ORDER = [
  'id',
  'ticket_key',
  'summary',
  'description',
  'issue_type',
  'priority',
  'status',
  'labels',
  'components',
  'reporter',
  'assignee',
  'created_at',
  'updated_at',
  'project',
];

export function formatJiraFieldLabel(key) {
  if (!key) return '';
  return String(key)
    .split('_')
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ');
}

const TIME_KEYS = new Set(['created_at', 'updated_at']);

function tryFormatDate(v) {
  if (v == null || v === '') return null;
  if (v instanceof Date) return v.toLocaleString();
  if (typeof v === 'string') {
    const t = Date.parse(v);
    if (!Number.isNaN(t)) return new Date(t).toLocaleString();
  }
  return null;
}

export function formatJiraFieldValue(value, key) {
  if (value === undefined || value === null || value === '') return '—';
  if (Array.isArray(value)) {
    return value.length ? value.join(', ') : '—';
  }
  if (key === 'description' && typeof value === 'string') {
    return value.trim() || '—';
  }
  if (TIME_KEYS.has(key) || (typeof value === 'string' && /^\d{4}-\d{2}-\d{2}/.test(value))) {
    const d = tryFormatDate(value);
    if (d != null) return d;
  }
  return String(value);
}

/**
 * Search across list fields and detail row (all displayed columns) for the header search box.
 */
export function filterJiraTicketsBySearch(tickets, search) {
  const list = Array.isArray(tickets) ? tickets : [];
  const q = (search && String(search).trim().toLowerCase()) || '';
  if (!q) return list;

  return list.filter((t) => {
    const parts = [
      t.id,
      t.title,
      t.type,
      t.status,
      t.priority,
      t.component,
    ]
      .filter((x) => x != null && x !== '')
      .map((x) => String(x).toLowerCase());
    if (t.detail) {
      for (const k of JIRA_DETAIL_FIELD_ORDER) {
        const v = t.detail[k];
        if (v == null || v === '') continue;
        if (Array.isArray(v)) parts.push(...v.map((x) => String(x).toLowerCase()));
        else parts.push(String(v).toLowerCase());
      }
    }
    const blob = parts.join(' ');
    return blob.includes(q);
  });
}
