-- Run in Supabase → SQL Editor if you want the default table name `social_posts`.
-- Or skip this and set VITE_SUPABASE_POSTS_TABLE in .env to your existing table.

create table if not exists public.social_posts (
  id uuid primary key default gen_random_uuid(),
  title text,
  url text,
  author text,
  date text,
  views integer default 0,
  likes integer default 0,
  comments integer default 0,
  solved boolean default false,
  preview text,
  body text,
  tag text,
  issues text[] default '{}',
  scraped_at timestamptz default now(),
  source text,
  replies jsonb default '[]'::jsonb
);

-- Helpful for ordering (matches app query)
create index if not exists social_posts_scraped_at_idx on public.social_posts (scraped_at desc);

alter table public.social_posts enable row level security;

-- Allow anonymous reads from the browser (anon key)
create policy "Allow public read for social_posts"
  on public.social_posts
  for select
  to anon, authenticated
  using (true);
