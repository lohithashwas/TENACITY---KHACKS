# Kiosk frontend API connections

The kiosk contains browser interfaces and a Next.js proxy configuration, without
clinical API handlers or allocation services. Set `KIOSK_API_ORIGIN` in a local
environment file to connect an existing compatible MEDIKET backend. Browser
requests retain `/api/...` paths. Leave it blank to run a frontend-only preview.
Use a root HTTP(S) origin; embedded credentials and extra paths are rejected.
Restart the frontend after changing environment settings. Deploy behind HTTPS
and use a host that supports the allocation service's server-sent event stream.

The medication follow-up API in the repository's root `BACKEND` serves a
different application. It does not implement these clinical/kiosk contracts.

| Endpoint | Frontend consumer |
| --- | --- |
| `GET /api/vitals` | Patient details and normalized vital readings |
| `GET /api/blood-pressure` | Independent blood pressure reading and timestamp |
| `GET /api/temperature` | Independent temperature feed |
| `POST /api/bp-control` | Explicit blood-pressure device controls |
| `POST /api/temperature-control` | Explicit temperature device controls |
| `GET /api/sensor-health` | INA219 voltage/current/power telemetry |
| `GET /api/autocare` | Role-filtered operations snapshot |
| `GET /api/autocare?stream=1` | SSE snapshot frames in `data: <JSON>` format |
| `POST /api/autocare` | Validated consultation/allocation command envelope |
| `GET /api/ml-result` | Existing ML service result widget |
| `GET /api/blockchain` | Existing ledger/archive result widget |
| `/api/local-assistant/pcm-recorder.js`, `/pcm-worklet.js` | Optional local speech recorder assets |
| `POST /api/local-assistant/transcribe`, `/tts` | Optional intake transcription and speech synthesis |

The frontend source components define the detailed response and request fields.
Errors must use non-success HTTP status codes and readable JSON error messages.
Patient identities, permissions, consent, timestamps, clinical validations,
idempotency and device actions must be enforced by the backend. A browser-local
role is not proof of identity. The operations UI accepts the application's
verified Firebase token through `window.medikitAuth.getIdToken()` when supplied;
that adapter is independent of the local preview account screen.

Only a missing allocation endpoint (404/501) enables the read-only campus
snapshot. A real API's 401/403 responses are not replaced with sample data.
Sample state cannot submit consultations, notifications, referrals or rosters.
Real emergency response and video services must be configured separately.

Do not place API secrets, real patient files or production role mappings in
`public/`, client modules or `NEXT_PUBLIC_*` variables. The committed campus JSON
contains fictional data for frontend preview only. Prescription attachments and
history in the prototype stay in browser storage until the user clears them.
