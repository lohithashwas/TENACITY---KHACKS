# Medikit medication follow-up website

Frontend for Kavya's manual medication follow-up calls. It displays patient plans,
starts a selected patient's call, and shows patient-reported medicine answers,
other issues, callback requests, summaries, and transcripts. Results can be
downloaded as JSON. Scheduled calling is disabled.

This is the first project increment: the website frontend only. The backend,
voice-agent configuration, and sample patient data will be added separately.
Opening the frontend alone shows the page; calls and patient results require the
API listed below. No API credentials, personal phone numbers, or call logs are
included in this folder.

## Files

- `index.html`: page structure and account form.
- `styles.css`: responsive dashboard styles.
- `app.js`: patient cards, manual calls, status polling, and results display.

## Preview the frontend

From this folder:

```sh
python -m http.server 4185 --bind 127.0.0.1
```

Open `http://localhost:4185`. Until the backend is connected, the connection error
is expected. For a working application, serve this folder from the same origin
as the API. `index.html` and the API must be served through HTTP.

## Backend contract for the next increment

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/patients` | Returns `{ patients: [...] }` with normalized `id`, `name`, `name_tamil`, `phone`, and `medicines` fields. |
| GET | `/api/bolna/status` | Connection, agent, busy state, and cooldown. |
| POST | `/api/bolna/verify` | Verifies the server-held credential. |
| POST | `/api/bolna/settings` | Configures `key`, `agentId`, and optional `from`. |
| POST | `/api/bolna/summary` | Enables future call summaries. |
| GET | `/api/followups` | Returns `{ followups: [...] }` with named call results. |
| POST | `/api/followups/call` | Starts one call with `patient_id` and `medicine_id` (`all` or a medicine ID). |
| POST | `/api/followups/reconcile` | Links an unresolved follow-up `id` to its `execution_id`. |

Requests that change data use JSON and the `X-Local-App: vobiz-test` header.
API errors must return `{ error: "Readable explanation" }` with a non-success HTTP
status. The backend must validate requests, keep credentials private, and prevent
duplicate calls; disabling a button in the browser alone is insufficient.

Medicine results use `taken`, `not_taken`, or `not_confirmed`. Unanswered or
uncertain questions must not be displayed as confirmed medicine adherence.
Patient-reported answers need review. Synthetic medicine schedules are test data,
not prescriptions; production calls need verified patient and prescription data.
