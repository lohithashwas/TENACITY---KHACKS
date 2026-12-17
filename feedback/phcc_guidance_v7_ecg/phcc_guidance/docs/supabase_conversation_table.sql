-- Run this once in the Supabase SQL Editor of your conversation project
-- (https://tiulswybnactdclgpfof.supabase.co) to store patient Q&A turns.

CREATE TABLE IF NOT EXISTS public.conversation_messages (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    interview_id text NOT NULL,
    patient_id text,
    language text,
    turn_index integer NOT NULL,
    question_id text,
    category text,
    question_en text,
    question_ta text,
    question_shown text,
    patient_reply text NOT NULL DEFAULT '',
    choice_id text,
    source text,
    detected_language text,
    matched_categories jsonb NOT NULL DEFAULT '[]'::jsonb,
    recommended_exams jsonb NOT NULL DEFAULT '[]'::jsonb,
    emergency_escalated boolean NOT NULL DEFAULT false,
    answered_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_conversation_messages_interview_id
    ON public.conversation_messages (interview_id, turn_index);
