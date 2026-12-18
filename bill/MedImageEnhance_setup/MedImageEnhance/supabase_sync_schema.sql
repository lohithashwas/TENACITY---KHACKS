-- MedImageEnhance AI: cloud copy of local metadata records.
-- Run once in Supabase Dashboard -> SQL Editor.
create table if not exists public.medimage_sync (
  id text primary key,
  source_file text,
  captured_at timestamptz,
  synced_at timestamptz not null default now(),
  unreliable_for_diagnosis boolean,
  record jsonb not null
);

-- Row Level Security on with no policies: the public/anon key can read nothing.
-- Only the server-side service_role key used by this app can read or write.
alter table public.medimage_sync enable row level security;
