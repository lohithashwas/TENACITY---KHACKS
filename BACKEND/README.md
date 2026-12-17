# Medikit backend

Local Node.js API serving the sibling WEBSITE dashboard. Uses Bolna for voice
calls and stores follow-up results against patient and execution IDs.

## Start

Requires Node.js 20.19 or later. No npm dependencies, Docker, or n8n are needed.
From BACKEND, copy `.env.example` to `.env` and set your Bolna API key and agent ID.
Copy `data/patients.example.json` to `data/patients.json` and enter your own test
phone number. The example intentionally contains no contact numbers and cannot
place calls until configured. Keep local data and credentials out of version control.

```sh
npm run start:env
```

Open http://localhost:4185. Alternatively, set the environment variables in your
shell and run `npm start`. Use another PORT when 4185 is already occupied.
The API and frontend are served from the same origin. HTTP access is restricted
to loopback; POST requests require the local application header and an allowed origin.

## Follow-up workflow

Patient plans are normalized from JSON and snapshotted when starting a manual call.
Call variables include the patient name, medicine names, meal timing, and dose.
The existing Bolna agent must already reference these variables in its prompts.
Calls are serialized, uncertain submissions are not blindly retried, and known
opt-outs prevent further calls to that profile. Scheduled calling is disabled.

Status polling retrieves transcripts, summaries, and the Medikit Medication
Follow-up extraction category. Its fields are patient_confirmed,
medicine_1_status, medicine_1_answer, medicine_2_status, medicine_2_answer,
issues_reported, issues_description, callback_requested, and opt_out_requested.
Up to two medicines are supported per call. Extractions must be configured on
the Bolna agent before structured results appear. Agent configuration will be
documented alongside the voice-agent resources.

Results use taken, not_taken, or not_confirmed. Unknown, unanswered, low-confidence,
and unconfirmed-identity answers are never promoted to confirmed adherence.
The application stores patient-reported information; it does not diagnose,
notify clinicians, call emergency contacts, or verify booth locations.
Sample medicine assignments and schedules are synthetic, not prescriptions.

## Checks

```sh
npm test
```

Tests use mocked requests and a synthetic extraction fixture. They place no real
calls and require no API key. The frontend API contract is in WEBSITE/README.md.
