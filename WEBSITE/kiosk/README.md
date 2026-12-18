# MEDIKET kiosk website

Frontend workspace for the MEDIKET healthcare kiosk, built with Next.js and React.
Browser mapping, speech synthesis and PDF exports use Leaflet, eSpeak NG and jsPDF.

`package.json` defines the frontend dependencies and standard Next.js development,
build and preview commands. `next.config.mjs` allows a separate build directory
through `NEXT_DIST_DIR`.

The medication follow-up frontend remains in the parent `WEBSITE` directory.
Backend services are maintained separately. Keep API credentials and local
environment files out of this frontend workspace.

## Landing page

The home route introduces the kiosk, explains the ABHA card entry point and
outlines patient check-ins and clinician access. Shared branding, icons and
responsive styles live under `app/`. Card-reader authentication requires a
connected reader; the welcome screen explicitly reports its pending state.

## Local development

```sh
npm ci
npm run dev
```

Open `http://localhost:3000`. Use `npm run build` to validate the production build
and `npm start` to serve it.

## Account access and workspace navigation

`/signin` provides patient, clinician and administrator preview accounts.
`/register` creates patient or clinician records in this browser. Sign-in opens
the matching `/portal`, `/doctor` or `/admin` workspace. The shared portal shell
provides role-specific navigation, mobile navigation, care shortcuts and sign-out.
The workspace entry pages display the current profile; feature links connect to
their respective patient, clinician and operations screens.

Preview account and session state use localStorage, including the original
prototype's browser-local registration passwords. Use sample credentials only.
These client-side role checks are navigation controls, not server authentication
or permission to access clinical data. Production identity, password handling and
API authorisation must be supplied by the backend. Password recovery is not
connected. Malformed or unavailable browser storage is treated as signed out.

Run `npm run test:session` to check preview session parsing, workspace routing,
malformed storage and supported registration roles.

## Patient dashboard and screening

`/portal` displays the patient overview, health-check progress, browser-local
medicine records and ABHA reference. `/screening` provides guided questionnaires
and saves completed summaries in this browser. Results support health awareness;
they are not diagnoses. The shared copy and speech helpers support the guided
questionnaire components.

Device widgets call same-origin `/api/vitals`, `/api/blood-pressure`,
`/api/temperature`, `/api/bp-control` and `/api/temperature-control`. This frontend
does not include those backend handlers or Firebase credentials. Without a
compatible API, readings and control state remain unavailable. The kiosk map's
sample stations are labelled as examples rather than verified care facilities.

## Device readings and history

`/portal/live-device` shows independent vital-sign, blood-pressure, temperature,
ML-result and ledger-result widgets. `/portal/health-history` shows saved check-in
summaries and recorded device snapshots. The account-scoped browser log retains
up to 1,000 snapshots, skips duplicates and supports PDF export for a selected
patient. No patient measurements or logs are committed to this repository.

The ML and ledger widgets expect `/api/ml-result` and `/api/blockchain`; those
services remain outside the frontend. Missing or mismatched measurements are
kept unavailable instead of being substituted with generated clinical values.
Run `npm run test:history` for snapshot retention, patient attribution, duplicate
handling and account-isolation checks with mocked readings.

## Appointments and clinician workspace

`/appointments` provides a browser-local appointment planner with booking and
cancellation controls. `/doctor`, `/doctor/patients` and `/doctor/appointments`
provide the clinician overview, sample patient directory and schedule. Patient
and clinician message screens share the same conversation component.

Appointment requests and composed messages in this frontend are local previews;
they do not confirm clinician availability, create video sessions or send
messages through the medication follow-up API in the repository's `BACKEND`.

## Languages and voice interaction

The kiosk supports English, Tamil, Hindi and Telugu copy, card-entry guidance,
spoken sections, guided forms, questionnaire answers and voice navigation.
Recognition requires supported browser APIs and microphone permission. Browser
speech services may require internet connectivity and may process audio through
the browser provider. Password fields and file uploads remain on-screen inputs.

`npm run dev` and `npm run build` prepare the pinned eSpeak NG browser files from
the installed package into `public/speech/espeak-0.3.5/`. Generated speech assets
are ignored by Git; the preparation step also copies their licence and README.
Bundled voices provide a fallback when a matching browser voice is unavailable.
No speech-service credential is included in the frontend. Optional translation
or assistant service calls require separately provided backend APIs.

Run `npm run test:voice` for mocked browser voice selection, answer parsing,
navigation intent, negation and ambiguous-choice checks.

## Operations dashboard

`/admin` brings together demand charts, a facility heatmap, clinician capacity,
patient queues, emergency coordination and device telemetry. `/doctor/autocare`
provides the clinician consultation interface. The dashboard expects the
allocation service's `/api/autocare` JSON/SSE contract and the independent
`/api/sensor-health` feed. No allocation engine, doctor registry, Firebase
credential, emergency dispatcher or API route handler is included here.

The map uses Leaflet with OpenStreetMap attribution. Geographic markers require
verified coordinates from the data source. API failures are reported as
unavailable; browser sign-in does not authorise production clinical actions.

### Campus map preview

When the allocation endpoint is not installed (HTTP 404 or 501), Admin loads
`public/data/campus-operations.json`: a labelled, read-only Anna University
campus sample with fictional patients, clinicians and care stations. The
geographic campus anchors and source links are retained. No operational medical
records, live credentials or server allocation logic are included in this data.

The sample cannot send commands or claim a healthy allocation worker. Identity
failures from a real API do not trigger this fallback. With a working API the
dashboard uses its SSE updates instead. Run `npm run test:campus` to check the
sample contract and reservation references.

## Intake and nearby care

`/portal/intake` supports structured patient-reported intake with review and
confirmation. Typed entry works independently of the optional local speech
service. Voice recording/transcription expects `/api/local-assistant/*`; no
speech server, model weights or API credentials are part of this frontend.
The resulting encounter is explicitly unvalidated for clinical use and does
not create diagnoses or test orders.

`/portal/care` provides medicine, scan and laboratory request forms, a reference
provider directory and browser-local prescription attachments. Requests are
saved on the device and require direct provider confirmation; the interface
does not make purchases, transmit prescriptions or confirm service availability.
Run `npm run test:care` for intake validation and care-intent parsing checks.

## Connecting and validating the frontend

Copy `.env.example` to `.env.local` and optionally set `KIOSK_API_ORIGIN` to the
existing MEDIKET API origin. See [API connections](./API.md) for endpoint
contracts, preview behaviour and the distinction from the medication follow-up
backend. Local environment files and generated speech assets are ignored by Git.

```sh
npm ci
npm test
npm run build
npm start
```

The frontend routes cover the kiosk home, account access, patient dashboard,
guided screening, intake, vital history, nearby care, appointments, messaging,
clinician workspaces and operations monitoring. Device feeds, verified identity,
clinical allocation, emergency dispatch and external communications require
their existing backend integrations. No backend deployment is performed by
building or publishing this folder.
