create table if not exists public.quadris_sync_state (
  sync_id text primary key,
  sessions_json jsonb not null default '[]'::jsonb,
  memory_facts_json jsonb not null default '[]'::jsonb,
  routines_json jsonb not null default '[]'::jsonb,
  reminders_json jsonb not null default '[]'::jsonb,
  updated_at timestamptz not null default now()
);

alter table public.quadris_sync_state enable row level security;

drop policy if exists "Quadris sync read write" on public.quadris_sync_state;
create policy "Quadris sync read write"
  on public.quadris_sync_state
  for all
  using (true)
  with check (true);
