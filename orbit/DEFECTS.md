# DEFECTS — QA Adversary Report (ORBIT / AI Automation Scan)

Date: 2026-06-10 · Suite: `tests_webapp.py` (plain python, `python3 tests_webapp.py`)
Result: **20 tests · 15 PASS · 5 FAIL** (stable across two runs against the current tree).
All failures are app defects, not test bugs. Do NOT fix in tests — fix in app code.

Note: engine.py / report.py were edited by other agents during this session; line
numbers below were re-verified against the tree as of this report.

---

## D1 — HIGH · Stored XSS: report HTML does not escape user-controlled strings

- **Severity:** High (user input flows verbatim into generated HTML/PDF; the same
  render_html output is the PDF source and any future on-screen report view).
- **Repro:** `python3 tests_webapp.py` → `test_e12_xss_escaped_in_report_html`.
  Or: `score_business` with business/process name `<script>alert('xss')</script>Evil Corp`,
  then `report.render_html(res)` → output contains raw `<script>`.
- **Suspected file/line:** `report.py:185` (`<h1>{b.name}</h1>`), `report.py:160`,
  `report.py:298`, `report.py:322` (`{o.process.name}` in tables/headings); industry
  and parked/excluded names likewise unescaped. `webapp.py` truncates name to 80
  chars but never escapes; the front-end `esc()` only protects the SPA, not the report.
- **Suggested fix:** in `report.py`, pass every user-originated string
  (`b.name`, `b.industry`, `proc.name`) through `html.escape()` at render time
  (e.g. a small `E = html.escape` helper used at each interpolation site).
  Engine-authored strings (gate notes, reasons) are trusted and may stay raw.

## D2 — MEDIUM · /api/scan returns 500 on missing process fields

- **Severity:** Medium (unhandled KeyError → HTML 500 page instead of JSON 400;
  any client typo crashes the request and dumps a traceback to logs).
- **Repro:** `test_e1_missing_fields_rejected_cleanly`; POST
  `{"processes":[{"name":"mystery"}], ...}` → HTTP 500 (`KeyError: 'pattern'`).
- **Suspected file/line:** `webapp.py:155-162` (`p["pattern"]`, `p["vlo"]`, etc.
  direct subscripting with no validation).
- **Suggested fix:** validate each process dict (required keys: name, pattern,
  vlo, vhi, tlo, thi, rate) and return `jsonify(error=...), 400` on failure;
  or wrap the parse block in try/except (KeyError, TypeError, ValueError) → 400.

## D3 — MEDIUM · /api/scan returns 500 on non-numeric strings in numeric fields

- **Severity:** Medium.
- **Repro:** `test_e6_garbage_strings_rejected_cleanly`; process with
  `"vlo":"ten","vhi":"lots"` → HTTP 500 (`ValueError: could not convert string
  to float: 'ten'` at `webapp.py:158`). Same class of failure for `staff`/
  `revenue` garbage at `webapp.py:171-172` region.
- **Suspected file/line:** `webapp.py:158-160` (`float(p["vlo"])` etc.).
- **Suggested fix:** same try/except → 400 as D2. (Numeric strings like `"100"`
  are accepted today — `test_e5` passes — keep that behavior.)

## D4 — MEDIUM · `claimed` passed to engine unvalidated; string crashes scoring

- **Severity:** Medium (crash is in the engine, triggered by raw API input).
- **Repro:** `test_e7_garbage_claimed_rejected_cleanly`; process with
  `"claimed":"a lot of hours"` → HTTP 500
  (`TypeError: unsupported operand type(s) for /: 'str' and 'float'` at
  `engine.py:226`, `ratio = p.claimed_total_hpm / hours.mid`).
- **Suspected file/line:** `webapp.py:162` (`claimed_total_hpm=p.get("claimed")`
  — only field not coerced).
- **Suggested fix:** in webapp, coerce `claimed` with
  `float(c) if c is not None else None` inside the same validation block (→ 400
  on failure). Defense-in-depth option: engine could also ignore non-numeric
  `claimed_total_hpm`.

## D5 — MEDIUM · /api/scan returns 500 when `processes` is not a list

- **Severity:** Medium.
- **Repro:** `test_e10_processes_wrong_type`; POST `"processes":{"oops":"a dict"}`
  → HTTP 500 (iterating the dict yields string keys; `p["name"]` → TypeError).
- **Suspected file/line:** `webapp.py:155` (`for p in d.get("processes", [])` —
  no shape check on body, `processes`, or `regulated`).
- **Suggested fix:** `if not isinstance(procs, list): return 400`; same for
  `regulated` (must be list of strings) and the top-level body (must be object).

---

## Observations (no test failure; for integrator awareness)

- **O1 — LOW · Range clamps negative lows to 0, inflating net mids.**
  `engine.py:130` (`Range.__post_init__`) floors `lo` at 0. Net is built as
  `Range(gross.lo - cost_pm, gross.hi - cost_pm)`, so a true conservative-case
  *loss* is silently rendered as 0 and `net.mid` is computed as `(0+hi)/2`
  rather than `(neg+hi)/2`. The viability bar (`net.mid >= R500`) can therefore
  admit items whose honest low bound is negative — at odds with the "every
  figure shows its arithmetic" positioning. Deterministic, so loop.py never
  catches it. Suggested: let net ranges carry negative lows (clamp only volumes/
  times) or display "loss possible in low case".
- **O2 — LOW · JSON `NaN` accepted by `/api/scan`.** `request.get_json(force=True)`
  uses Python `json.loads`, which accepts `NaN`/`Infinity`. Verified:
  `"revenue":NaN` → 200 (clamped to 0 only by the lucky argument order of
  `max(0.0, x)` — `max(nan, 0.0)` would return `nan`). Suggest explicit
  `math.isfinite` checks in the validation block. `Infinity` for vlo/rate was
  not exercised but would flow into arithmetic.
- **O3 — INFO · `SCANS` is in-memory and `/tmp/scans` PDFs are never pruned.**
  Report links die on restart (handled with a 404 message — fine), but PDFs
  accumulate unboundedly on disk under sustained load.
- **O4 — INFO · `webapp.py:144` opens `page.html` without closing the handle**
  (per-request `open(...).read()`); cosmetic, use a `with` block.
- **O5 — PASS-worthy hardening confirmed:** PDF route is dict-keyed (no path
  traversal — `test_f2` passes), unknown regulated keys are ignored
  (`test_c2`), unknown patterns are surfaced in `blocked` not guessed
  (`test_e8`), negative/huge numbers (staff=10**9, revenue=10**15) do not
  crash or emit NaN (`test_e3`/`test_e4`), 25 sequential scans give 25 unique
  ids (`test_g1`).

---

## loop.py 1000-iteration harness result (run once, this session)

```
CLEAN RUN: 1000/1000 iterations passed all 12 invariants in 0.5s
  full reports: 933 | honest 'Not Yet' reports: 67
  lying-owner flags raised: 774 | regulated processes blocked: 1683
```
