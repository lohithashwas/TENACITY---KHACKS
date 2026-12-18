-- Run once in the Image Supabase SQL Editor (sahaaya-vision-ai)
-- Adds person_id (the Aadhaar card number) to public.prediction_jobs

alter table public.prediction_jobs
  add column if not exists person_id text;

create index if not exists idx_prediction_jobs_person_id
  on public.prediction_jobs (person_id);
