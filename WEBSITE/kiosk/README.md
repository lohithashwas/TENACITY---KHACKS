# MEDIKET kiosk website

Frontend workspace for the MEDIKET healthcare kiosk, built with Next.js and React.
Browser mapping, speech synthesis and PDF exports use Leaflet, eSpeak NG and jsPDF.

`package.json` defines the frontend dependencies and standard Next.js development,
build and preview commands. `next.config.mjs` allows a separate build directory
through `NEXT_DIST_DIR`.

The medication follow-up frontend remains in the parent `WEBSITE` directory.
Backend services are maintained separately. Keep API credentials and local
environment files out of this frontend workspace.
