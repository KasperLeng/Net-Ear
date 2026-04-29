/** User-facing hint for failed Supabase loads (no secrets). */
export function formatSupabaseFetchError(err) {
  const msg = err?.message || String(err);
  const code = err?.code;
  const lower = msg.toLowerCase();

  if (
    code === '401' ||
    lower.includes('401') ||
    lower.includes('invalid api key') ||
    lower.includes('jwt')
  ) {
    return (
      `${msg} — Use the PUBLISHABLE key (sb_publishable_…) or legacy ANON JWT (starts with eyJ), not the SECRET key (sb_secret_…). ` +
      'Secret keys are blocked in browsers (401). URL + key must be from the same project. Restart dev server after .env changes.'
    );
  }

  if (
    code === 'PGRST301' ||
    lower.includes('permission denied') ||
    lower.includes('rls') ||
    lower.includes('policy') ||
    code === '42501'
  ) {
    return `${msg} — Add a Row Level Security policy allowing SELECT for the anon role on your posts table (or use the Table Editor → RLS policies).`;
  }

  if (
    lower.includes('could not find the table') ||
    lower.includes('schema cache') ||
    lower.includes('does not exist') ||
    code === 'PGRST205' ||
    code === '42P01'
  ) {
    return (
      `${msg} — Create the table or set VITE_SUPABASE_POSTS_TABLE (default: comments) / ` +
      'VITE_SUPABASE_JIRA_TABLE (default: jira_tickets) in mAIchael/.env, then restart npm run dev.'
    );
  }

  return msg;
}
