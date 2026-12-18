-- Run this once in the Supabase SQL Editor of your patient/vitals project
-- (https://tiulswybnactdclgpfof.supabase.co) to store generated PHCC reports.

CREATE TABLE IF NOT EXISTS public.patient_reports (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id text NOT NULL,
    interview_id text,
    exam_date text,
    condition_level text NOT NULL CHECK (condition_level IN ('critical', 'non_critical')),
    critical_reasons jsonb NOT NULL DEFAULT '[]'::jsonb,
    non_critical_guidance jsonb,
    critical_conclusion jsonb,
    insights jsonb NOT NULL DEFAULT '[]'::jsonb,
    checks jsonb NOT NULL DEFAULT '[]'::jsonb,
    findings jsonb NOT NULL DEFAULT '[]'::jsonb,
    doctor_confirmed boolean,
    doctor_note text,
    patient_summary_report_html text,
    ai_insight_report_html text,
    ai_summary_worker_html text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_patient_reports_patient_id
    ON public.patient_reports (patient_id, created_at DESC);
