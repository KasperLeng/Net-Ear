/**
 * Loads rows from public.jira_tickets (override with VITE_SUPABASE_JIRA_TABLE).
 * Maps DB columns → TicketList shape: id, title, status, priority, created (days), component, type
 */
import { getSupabase, getBrowserKeyValidationError } from '../lib/supabaseClient';

const DEFAULT_TABLE = 'jira_tickets';

function daysSince(iso) {
  if (!iso) return 0;
  const t = new Date(iso).getTime();
  if (Number.isNaN(t)) return 0;
  return Math.max(0, Math.floor((Date.now() - t) / 86400000));
}

/** Map Jira-ish status strings to STATUSES keys in mockData / TicketList. */
export function normalizeJiraStatus(raw) {
  if (raw == null || raw === '') return 'open';
  const s = String(raw).toLowerCase().replace(/[\s_-]+/g, '');
  const map = {
    open: 'open',
    inprogress: 'inprogress',
    inreview: 'review',
    review: 'review',
    closed: 'closed',
    done: 'closed',
    resolved: 'closed',
    critical: 'critical',
  };
  return map[s] || 'open';
}

function normalizePriority(raw) {
  if (raw == null || raw === '') return 'medium';
  const p = String(raw).toLowerCase();
  if (['critical', 'high', 'medium', 'low'].includes(p)) return p;
  const map = {
    blocker: 'critical',
    major: 'high',
    minor: 'low',
    trivial: 'low',
  };
  return map[p] || 'medium';
}

const DETAIL_OMIT = new Set(['embedding', 'raw_text', 'cluster_id', 'ingested_at']);

/**
 * All public.jira_tickets fields useful for the UI, excluding vector/text blobs and internal ids.
 * Keys are stable for table display.
 */
export function mapRowToJiraDetail(row) {
  if (row == null) return null;
  const d = { ...row };
  for (const k of DETAIL_OMIT) {
    if (k in d) delete d[k];
  }
  return {
    id: d.id,
    ticket_key: d.ticket_key ?? d.key ?? d.jira_key ?? null,
    summary: d.summary ?? d.title ?? null,
    description: d.description ?? null,
    issue_type: d.issue_type ?? d.type ?? null,
    priority: d.priority ?? d.priority_name ?? null,
    status: d.status ?? d.status_name ?? d.state ?? null,
    labels: d.labels,
    components: d.components,
    reporter: d.reporter ?? null,
    assignee: d.assignee ?? null,
    created_at: d.created_at ?? d.created ?? null,
    updated_at: d.updated_at ?? null,
    project: d.project ?? null,
  };
}

function formatJiraId(row) {
  return String(row.jira_key ?? row.key ?? row.ticket_key ?? row.id ?? '');
}

export function mapRowToJiraTicket(row) {
  const createdAt = row.created_at ?? row.created ?? row.updated_at;
  const id = formatJiraId(row) || (row.id != null ? `id-${row.id}` : '');

  return {
    id,
    title: row.title ?? row.summary ?? '',
    status: normalizeJiraStatus(row.status ?? row.status_name ?? row.state),
    priority: normalizePriority(row.priority ?? row.priority_name),
    created: row.created_days != null ? Number(row.created_days) : daysSince(createdAt),
    component:
      row.component ??
      row.component_name ??
      (Array.isArray(row.components) && row.components.length ? row.components[0] : '') ??
      '',
    type: row.type ?? row.issue_type ?? 'Task',
    detail: mapRowToJiraDetail(row),
  };
}

export async function fetchJiraTicketsFromSupabase() {
  const keyErr = getBrowserKeyValidationError();
  if (keyErr) throw new Error(keyErr);

  const supabase = getSupabase();
  if (!supabase) {
    throw new Error('Supabase is not configured (missing VITE_SUPABASE_URL or key)');
  }

  const table = import.meta.env.VITE_SUPABASE_JIRA_TABLE || DEFAULT_TABLE;
  const orderCol = import.meta.env.VITE_SUPABASE_JIRA_ORDER_COLUMN || 'created_at';

  const { data, error } = await supabase
    .from(table)
    .select('*')
    .order(orderCol, { ascending: true });

  if (error) throw error;

  const tickets = (data || []).map((row, i) => {
    const t = mapRowToJiraTicket(row);
    return { ...t, id: t.id || (row.ticket_key ? String(row.ticket_key) : `jira-${i}`) };
  });
  // Oldest first: larger "days ago" = older → sort descending by created days
  return [...tickets].sort((a, b) => b.created - a.created);
}
