# The AI Automation Scan — webapp + engine

A web app where a company completes a guided AI-usage audit and receives a
report: what to automate, what it's worth (in rands, ranges, arithmetic shown),
which tools to use (ours-for-rent vs third-party vs DIY), and what NOT to
automate (POPIA/PPRA/legal gates enforced in code).

## Run it
    pip install flask weasyprint
    python3 webapp.py        # → http://localhost:8000

## Files
- webapp.py   — Flask app: audit wizard UI, /api/scan, PDF download
- engine.py   — deterministic scoring engine (patterns, gates, triangulation, tool catalog)
- report.py   — report generator + numeral lint (no unledgered figure can ship)
- loop.py     — 1000-iteration hardening harness (12 invariants): python3 loop.py 1000
- run_scan.py — CLI demo scan

## Status
Engine hardened: 1000/1000 synthetic businesses pass all invariants
(incl. lying-owner triangulation, regulated-process blocking, honest "Not Yet").
Next layer: conversational AI interview (plugs in via ANTHROPIC_API_KEY) and
WhatsApp channel.
