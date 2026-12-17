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
and `npm start` to serve it. Account and portal navigation targets `/signin`,
`/register` and `/signin?role=doctor`; their route implementations are separate
from the landing page.
