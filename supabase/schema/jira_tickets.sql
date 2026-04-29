-- Optional reference — align columns with mapRowToJiraTicket in src/data/jiraTicketsApi.js

create table if not exists public.jira_tickets (
  id uuid primary key default gen_random_uuid(),
  jira_key text,
  title text,
  summary text,
  status text,
  priority text,
  created_at timestamptz default now(),
  component text,
  type text
);

create index if not exists jira_tickets_created_at_idx on public.jira_tickets (created_at asc);

alter table public.jira_tickets enable row level security;

create policy "Allow public read jira_tickets"
  on public.jira_tickets
  for select
  to anon, authenticated
  using (true);
