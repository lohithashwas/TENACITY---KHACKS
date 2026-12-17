# PHCC Clinical Intelligence Engine (prototype)
Python 3.9+, no packages needed. `python demo.py` writes three reports to `output/`; `python test_engine.py` runs the tests.

Flow: model JSON + consultation + SQLite history -> engine.py (case record) -> reports.py.

Assumptions: scores 0-100; history rows have optional date and status; FLOOR=50 is a placeholder.
Knowledge: 4 topics from US health agencies, NOT yet clinician-approved. Other labels show "no sourced medical knowledge yet".
Not included yet: online retrieval, language model, image quality check, login/encryption, API.
Live data: copy .env.example to .env and fill it in, then python run.py case.json --supabase. See PROJECT.md for status and the full guide. Do not use with real patients.
