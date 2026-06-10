#!/usr/bin/env python3
"""QA adversary suite for ORBIT — AI Automation Scan webapp.

Plain python, no pytest. Run:  python3 tests_webapp.py
Exit code = number of failed tests (capped at 99).

Covers:
  (a) landing serves + tokens substituted (no literal __CATALOG__ etc.)
  (b) /api/scan happy path (+ PDF download works)
  (c) regulated gates appear in blocked
  (d) NOT_YET path
  (e) malicious/garbage input: missing fields, negative numbers, huge numbers,
      strings where numbers expected, unknown pattern key, empty processes,
      XSS strings in business name / process name (render_html must escape)
  (f) PDF route 404 for unknown id (+ traversal-ish id)
  (g) concurrent-ish: 25 sequential scans all succeed with unique ids
"""
import json
import sys
import time
import traceback

RETRY_WAIT_S = 60  # other swarm agents may be mid-edit; retry transient import once


def _import_stack():
    """Import app modules, retrying once after RETRY_WAIT_S on transient errors."""
    try:
        import webapp, engine, report  # noqa: E401
        return webapp, engine, report
    except (SyntaxError, ImportError) as e:
        sys.stderr.write(f"[suite] transient import error ({e!r}); retrying in {RETRY_WAIT_S}s...\n")
        time.sleep(RETRY_WAIT_S)
        for m in ("webapp", "engine", "report"):
            sys.modules.pop(m, None)
        import webapp, engine, report  # noqa: E401
        return webapp, engine, report


webapp, engine, report = _import_stack()
CLIENT = webapp.app.test_client()

# ---------------------------------------------------------------- helpers

def good_proc(name="Chasing late payments / arrears", pattern="arrears_chasing",
              vlo=100, vhi=300, tlo=5, thi=15, rate=350, claimed=None):
    return {"name": name, "pattern": pattern, "vlo": vlo, "vhi": vhi,
            "tlo": tlo, "thi": thi, "rate": rate, "claimed": claimed}


def good_payload(**over):
    d = {"name": "Bayside Property Group", "industry": "property management",
         "staff": 12, "revenue": 2_500_000,
         "processes": [good_proc(),
                       good_proc("Responding to new leads / enquiries", "lead_response",
                                 100, 300, 5, 15, 350)],
         "regulated": []}
    d.update(over)
    return d


def post_scan(payload):
    return CLIENT.post("/api/scan", data=json.dumps(payload),
                       content_type="application/json")


# ---------------------------------------------------------------- tests
# Each test returns None on pass, raises AssertionError on fail.

def test_a1_landing_serves_and_tokens_substituted():
    r = CLIENT.get("/")
    assert r.status_code == 200, f"GET / -> {r.status_code}"
    body = r.get_data(as_text=True)
    assert "text/html" in r.content_type, f"content-type {r.content_type}"
    for tok in ("__CATALOG__", "__REG__", "__VOL__", "__MIN__", "__ROLES__", "__REVS__"):
        assert tok not in body, f"literal token {tok} left in landing page"
    # catalog data really substituted (a known pattern key from CATALOG)
    assert "arrears_chasing" in body, "catalog JSON not present in served page"
    assert "/api/scan" in body, "scan endpoint not wired in page"


def test_b1_scan_happy_path():
    r = post_scan(good_payload())
    assert r.status_code == 200, f"happy path -> {r.status_code}"
    d = r.get_json()
    assert d["variant"] == "FULL", f"variant={d['variant']}"
    assert d["expected"] > 0 and d["conservative"] >= 0, f"totals {d['expected']}/{d['conservative']}"
    assert d["conservative"] <= d["expected"], "conservative > expected"
    assert len(d["items"]) >= 1, "no items recommended"
    for it in d["items"]:
        assert isinstance(it["net"], int) and it["conf"] in ("A", "B", "C"), f"bad item {it}"
    assert isinstance(d["id"], str) and len(d["id"]) == 12, f"bad id {d['id']!r}"
    # PDF download for this id
    rp = CLIENT.get(f"/report/{d['id']}.pdf")
    assert rp.status_code == 200, f"PDF route -> {rp.status_code}"
    assert rp.data[:5] == b"%PDF-", "report is not a PDF"


def test_c1_regulated_gates_blocked():
    r = post_scan(good_payload(regulated=["trust_payments", "statutory_filing",
                                          "tenant_selection"]))
    assert r.status_code == 200, f"-> {r.status_code}"
    d = r.get_json()
    blocked_names = " | ".join(b[0] for b in d["blocked"])
    blocked_reasons = " | ".join(b[1] for b in d["blocked"])
    assert len(d["blocked"]) >= 3, f"expected >=3 blocked, got {d['blocked']}"
    assert "trust account" in blocked_names.lower(), f"trust gate missing: {blocked_names}"
    assert "SARS" in blocked_names + blocked_reasons, "statutory gate missing"
    # blocked items must never also be recommended
    rec_names = {it["name"] for it in d["items"]}
    for b in d["blocked"]:
        assert b[0] not in rec_names, f"blocked item {b[0]} also recommended"


def test_c2_unknown_regulated_key_ignored():
    r = post_scan(good_payload(regulated=["nonsense_key_xyz"]))
    assert r.status_code == 200, f"-> {r.status_code}"
    d = r.get_json()
    assert all("nonsense" not in b[0] for b in d["blocked"]), "unknown regulated key leaked"


def test_d1_not_yet_path():
    # tiny volumes, tiny rate -> nothing clears the R500 / 2h bar
    payload = good_payload(revenue=0, processes=[
        good_proc(vlo=1, vhi=2, tlo=2, thi=3, rate=90)])
    r = post_scan(payload)
    assert r.status_code == 200, f"-> {r.status_code}"
    d = r.get_json()
    assert d["variant"] == "NOT_YET", f"variant={d['variant']}, expected NOT_YET"
    assert d["items"] == [], "NOT_YET but items present"
    assert d["expected"] == 0, f"NOT_YET expected={d['expected']}"
    rp = CLIENT.get(f"/report/{d['id']}.pdf")
    assert rp.status_code == 200 and rp.data[:5] == b"%PDF-", "NOT_YET PDF missing"


def test_e1_missing_fields_rejected_cleanly():
    # process missing 'pattern', 'vlo', etc. -> must be 4xx, not a 500 crash
    r = post_scan(good_payload(processes=[{"name": "mystery"}]))
    assert r.status_code < 500, f"missing process fields -> HTTP {r.status_code} (server crash; want 400)"
    assert 400 <= r.status_code < 500, f"missing process fields -> {r.status_code} (want 4xx)"


def test_e2_missing_top_level_fields_defaults():
    # entirely empty body object should default sanely (engine has defaults)
    r = post_scan({})
    assert r.status_code == 200, f"empty object -> {r.status_code}"
    d = r.get_json()
    assert d["variant"] == "NOT_YET", f"empty scan variant={d['variant']}"


def test_e3_negative_numbers():
    payload = good_payload(staff=-5, revenue=-1_000_000, processes=[
        good_proc(vlo=-100, vhi=-50, tlo=-10, thi=-5, rate=-350, claimed=-40)])
    r = post_scan(payload)
    assert r.status_code == 200, f"negative numbers -> {r.status_code}"
    d = r.get_json()
    assert d["expected"] >= 0 and d["conservative"] >= 0, f"negative totals leaked: {d}"
    assert d["variant"] in ("FULL", "NOT_YET"), f"variant={d['variant']}"


def test_e4_huge_numbers():
    payload = good_payload(staff=10**9, revenue=10**15)
    r = post_scan(payload)
    assert r.status_code == 200, f"huge numbers -> {r.status_code}"
    d = r.get_json()
    assert d["expected"] == d["expected"] and d["expected"] >= 0, "NaN/negative expected"
    assert d["conservative"] <= d["expected"], "conservative > expected at huge scale"
    rp = CLIENT.get(f"/report/{d['id']}.pdf")
    assert rp.status_code == 200, "huge-number PDF failed"


def test_e5_numeric_strings_tolerated():
    # "100" etc. parse via float(); should be accepted
    payload = good_payload(processes=[good_proc(vlo="100", vhi="300", tlo="5",
                                                thi="15", rate="350")],
                           staff="12", revenue="2500000")
    r = post_scan(payload)
    assert r.status_code == 200, f"numeric strings -> {r.status_code}"


def test_e6_garbage_strings_rejected_cleanly():
    payload = good_payload(processes=[good_proc(vlo="ten", vhi="lots")])
    r = post_scan(payload)
    assert 400 <= r.status_code < 500, f"garbage numeric strings -> {r.status_code} (want 4xx, not 500)"


def test_e7_garbage_claimed_rejected_cleanly():
    # claimed survives webapp untouched and reaches engine arithmetic
    payload = good_payload(processes=[good_proc(claimed="a lot of hours")])
    r = post_scan(payload)
    assert r.status_code < 500, f"string 'claimed' -> HTTP {r.status_code} (server crash)"
    assert 400 <= r.status_code < 500 or r.status_code == 200, f"-> {r.status_code}"


def test_e8_unknown_pattern_key():
    payload = good_payload(processes=[good_proc(pattern="totally_unknown_pattern")])
    r = post_scan(payload)
    assert r.status_code == 200, f"unknown pattern -> {r.status_code}"
    d = r.get_json()
    reasons = " ".join(b[1] for b in d["blocked"])
    assert "Unknown pattern" in reasons, f"unknown pattern not surfaced in blocked: {d['blocked']}"


def test_e9_empty_processes():
    r = post_scan(good_payload(processes=[], regulated=[]))
    assert r.status_code == 200, f"empty processes -> {r.status_code}"
    d = r.get_json()
    assert d["variant"] == "NOT_YET" and d["items"] == [], f"empty scan gave {d['variant']}"


def test_e10_processes_wrong_type():
    r = post_scan(good_payload(processes={"oops": "a dict"}))
    assert r.status_code < 500, f"processes as dict -> HTTP {r.status_code} (server crash)"
    assert 400 <= r.status_code < 500, f"-> {r.status_code} (want 4xx)"


XSS = "<script>alert('xss')</script>Evil Corp"


def test_e11_xss_business_name_api_survives():
    r = post_scan(good_payload(name=XSS, processes=[good_proc(name=XSS)]))
    assert r.status_code == 200, f"XSS name -> {r.status_code}"
    d = r.get_json()
    assert d["id"], "no id returned for XSS-named scan"


def test_e12_xss_escaped_in_report_html():
    # report HTML must not contain the raw <script> payload
    res = engine.score_business(engine.BusinessInput(
        name=XSS, industry=XSS, staff=12, monthly_revenue=2_500_000,
        processes=[engine.ProcessInput(name=XSS, pattern="arrears_chasing",
                                       volume_pm=engine.Range(100, 300),
                                       unit_time_min=engine.Range(5, 15),
                                       role_rate_ph=350, evidence_count=2)]))
    html, _ledger = report.render_html(res)
    assert "<script>" not in html, "raw <script> from business/process name in report HTML (XSS)"


def test_f1_pdf_unknown_id_404():
    r = CLIENT.get("/report/deadbeef0000.pdf")
    assert r.status_code == 404, f"unknown report id -> {r.status_code}"


def test_f2_pdf_traversal_id_404():
    r = CLIENT.get("/report/..%2f..%2fetc%2fpasswd.pdf")
    assert r.status_code == 404, f"traversal-ish id -> {r.status_code}"


def test_g1_25_sequential_scans_unique_ids():
    ids = []
    for i in range(25):
        # keep it cheap: alternate NOT_YET (empty) and small FULL scans
        if i % 5 == 0:
            payload = good_payload()
        else:
            payload = good_payload(processes=[], regulated=[])
        r = post_scan(payload)
        assert r.status_code == 200, f"scan #{i+1} -> {r.status_code}"
        d = r.get_json()
        assert d["id"], f"scan #{i+1} returned no id"
        ids.append(d["id"])
    assert len(set(ids)) == 25, f"duplicate scan ids: {len(set(ids))}/25 unique"


# ---------------------------------------------------------------- runner

TESTS = [v for k, v in sorted(globals().items()) if k.startswith("test_")]


def main():
    passed, failed = 0, 0
    failures = []
    t0 = time.time()
    for fn in TESTS:
        name = fn.__name__
        try:
            fn()
            print(f"PASS  {name}")
            passed += 1
        except AssertionError as e:
            print(f"FAIL  {name}: {e}")
            failures.append((name, str(e)))
            failed += 1
        except Exception as e:  # noqa: BLE001 - adversary suite: record any crash
            print(f"ERROR {name}: {type(e).__name__}: {e}")
            traceback.print_exc()
            failures.append((name, f"{type(e).__name__}: {e}"))
            failed += 1
    print(f"\n{passed} passed, {failed} failed of {len(TESTS)} in {time.time()-t0:.1f}s")
    if failures:
        print("\nFailures:")
        for name, msg in failures:
            print(f"  - {name}: {msg}")
    return min(failed, 99)


if __name__ == "__main__":
    sys.exit(main())
