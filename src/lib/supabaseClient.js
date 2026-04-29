import { createClient } from '@supabase/supabase-js';

/** Trim and remove accidental wrapping quotes from .env values. */
function sanitizeEnv(value) {
  if (value == null) return '';
  let s = String(value).trim();
  if (
    (s.startsWith('"') && s.endsWith('"')) ||
    (s.startsWith("'") && s.endsWith("'"))
  ) {
    s = s.slice(1, -1).trim();
  }
  return s;
}

function normalizeProjectUrl(value) {
  const s = sanitizeEnv(value);
  if (!s) return '';
  return s.replace(/\/+$/, '');
}

function getSupabaseUrl() {
  return normalizeProjectUrl(import.meta.env.VITE_SUPABASE_URL);
}

function getSupabaseAnonKey() {
  return sanitizeEnv(
    import.meta.env.VITE_SUPABASE_ANON_KEY ??
      import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY
  );
}

/**
 * Secret keys are blocked in browsers and return 401. Only publishable or legacy anon JWT.
 * @returns {string|null} Error message, or null if the key shape is OK for a browser client.
 */
export function getBrowserKeyValidationError() {
  const key = getSupabaseAnonKey();
  if (!key) return null;
  if (key.startsWith('sb_secret_')) {
    return (
      'You are using a SECRET key (sb_secret_...) in the browser. That always returns 401. ' +
      'Use the PUBLISHABLE key (sb_publishable_...) or legacy anon JWT from Supabase → Settings → API.'
    );
  }
  return null;
}

/** True if key looks like a client-safe Supabase key (publishable or legacy anon JWT). */
function isLikelyPublicClientKey(key) {
  if (!key) return false;
  if (key.startsWith('sb_publishable_')) return true;
  if (key.startsWith('eyJ')) return true;
  return false;
}

let client;

export function isSupabaseConfigured() {
  return Boolean(getSupabaseUrl() && getSupabaseAnonKey());
}

/** Singleton browser client (anon / publishable key only). */
export function getSupabase() {
  const keyErr = getBrowserKeyValidationError();
  if (keyErr) return null;

  if (!isSupabaseConfigured()) return null;
  if (!client) {
    const url = getSupabaseUrl();
    const key = getSupabaseAnonKey();
    client = createClient(url, key);
    if (import.meta.env.DEV && key.length > 0 && !isLikelyPublicClientKey(key)) {
      // eslint-disable-next-line no-console
      console.warn(
        '[Supabase] Key should be publishable (sb_publishable_...) or legacy anon (JWT starting with eyJ). See Settings → API.'
      );
    }
  }
  return client;
}

if (import.meta.env.DEV) {
  const url = getSupabaseUrl();
  const key = getSupabaseAnonKey();
  const rawUrl = import.meta.env.VITE_SUPABASE_URL;
  const rawKey =
    import.meta.env.VITE_SUPABASE_ANON_KEY ??
    import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY;
  const secretMistake = key.startsWith('sb_secret_');
  // eslint-disable-next-line no-console
  console.info('[Supabase env]', {
    'VITE_SUPABASE_URL defined': rawUrl !== undefined && String(rawUrl).trim() !== '',
    urlPreview: url ? `${url.slice(0, 28)}…` : '(empty)',
    'VITE_SUPABASE_ANON_KEY or VITE_SUPABASE_PUBLISHABLE_KEY defined':
      rawKey !== undefined && String(rawKey).trim() !== '',
    keyLength: key.length,
    keyKind: secretMistake
      ? 'SECRET (wrong for browser — use publishable or anon)'
      : key.startsWith('sb_publishable_')
        ? 'publishable'
        : key.startsWith('eyJ')
          ? 'legacy anon (JWT)'
          : 'unknown format',
  });
}
