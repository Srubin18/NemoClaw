"""The 1000-iteration hardening loop.
Each iteration generates a business (including hostile cases: lying owners,
tiny businesses, regulated-only businesses, zero volumes, absurd scale),
runs the full engine + report pipeline, and checks 12 hard invariants.
Any failure is a defect: fix the engine, re-run the loop from iteration 1.
The product ships only on a clean 1000/1000.
"""
import random, sys, json, time
from engine import (score_business, BusinessInput, ProcessInput, Range,
                    PATTERNS, NEVER, ASSIST, MIN_NET_R, MIN_HOURS, MAX_RECOMMENDED,
                    HOURS_PER_STAFF_PM)
from report import render_html, numeral_lint

INDUSTRIES = ["property management", "plumbing & trades", "accounting practice",
              "medical practice", "logistics", "retail", "legal practice",
              "hospitality", "security services", "cleaning services"]
NAMES = ["Acacia", "Baobab", "Cycad", "Dune", "Erica", "Fynbos", "Gariep",
         "Highveld", "Indaba", "Jacaranda", "Karoo", "Loerie"]


def synth_business(rng: random.Random, i: int) -> BusinessInput:
    mode = rng.random()
    staff = rng.randint(1, 3) if mode < 0.08 else rng.randint(4, 250)
    revenue = staff * rng.uniform(15_000, 220_000)
    pool = list(PATTERNS.keys())
    if mode < 0.08:                      # tiny business
        n, vol_hi = rng.randint(1, 3), 8
    elif mode < 0.15:                    # regulated-heavy business
        pool = [k for k, v in PATTERNS.items() if v["gate"] in (NEVER, ASSIST)]
        n, vol_hi = rng.randint(2, len(pool)), 400
    else:
        n, vol_hi = rng.randint(3, 12), 900
    procs = []
    for j in range(n):
        pat = rng.choice(pool)
        vlo = rng.uniform(0, vol_hi)
        vhi = vlo * rng.uniform(1.0, 3.0)
        tlo = rng.uniform(0.5, 45)
        thi = tlo * rng.uniform(1.0, 3.0)
        claimed = None
        computed_mid = ((vlo + vhi) / 2) * ((tlo + thi) / 2) / 60
        r = rng.random()
        if r < 0.10:   # lying/over-claiming owner
            claimed = computed_mid * rng.uniform(3.0, 8.0)
        elif r < 0.15: # under-claiming owner
            claimed = computed_mid * rng.uniform(0.05, 0.4)
        elif r < 0.20: # zero-volume edge
            vlo = vhi = 0.0
        procs.append(ProcessInput(
            name=f"{pat.replace('_', ' ')} #{j+1}", pattern=pat,
            volume_pm=Range(vlo, vhi), unit_time_min=Range(tlo, thi),
            role_rate_ph=rng.choice([90, 120, 150, 220, 350, 650]),
            evidence_count=rng.randint(1, 3), claimed_total_hpm=claimed))
    return BusinessInput(name=f"{rng.choice(NAMES)} {INDUSTRIES[i % len(INDUSTRIES)].title()} (Pty) Ltd",
                         industry=INDUSTRIES[i % len(INDUSTRIES)], staff=staff,
                         monthly_revenue=revenue, processes=procs)


def check_invariants(b, res, html, ledger):
    errs = []
    rec = res.recommended
    # 1. no NEVER pattern ever recommended
    if any(PATTERNS[o.process.pattern]["gate"] == NEVER for o in rec):
        errs.append("I1: regulated DO_NOT_AUTOMATE pattern was recommended")
    # 2. range sanity
    for o in rec:
        if not (o.net_r.lo <= o.net_r.mid <= o.net_r.hi) or o.hours_pm.lo < 0:
            errs.append(f"I2: broken range on {o.process.name}")
    # 3. conservative <= expected
    if res.conservative_total > res.expected_total + 1e-6:
        errs.append("I3: conservative total exceeds expected total")
    # 4. payback finite & positive where net positive
    for o in rec:
        if o.payback_weeks is not None and (o.payback_weeks <= 0 or o.payback_weeks != o.payback_weeks):
            errs.append(f"I4: bad payback on {o.process.name}")
    # 5. viability bar respected
    for o in rec:
        if o.net_r.mid < MIN_NET_R or o.hours_pm.mid < MIN_HOURS:
            errs.append(f"I5: sub-viable recommendation {o.process.name}")
    # 6. conservation: every input process lands in exactly one bucket
    n_out = len(rec) + len(res.parked) + len(res.excluded)
    if n_out != len(b.processes):
        errs.append(f"I6: process conservation broken ({n_out} != {len(b.processes)})")
    if len(rec) > MAX_RECOMMENDED:
        errs.append("I6b: more than 7 recommendations")
    # 7. flagged (triangulation/cap) can never carry grade A
    for o in rec:
        if o.flags and o.confidence == "A":
            errs.append(f"I7: flagged opportunity {o.process.name} graded A")
    # 8. totals arithmetic
    if abs(res.expected_total - sum(o.net_r.mid for o in rec)) > 1e-6:
        errs.append("I8: expected total != sum of parts")
    # 9. NOT_YET honesty
    if not rec and res.report_variant != "NOT_YET":
        errs.append("I9: empty recommendations but not flagged NOT_YET")
    if rec and res.report_variant == "NOT_YET":
        errs.append("I9b: NOT_YET variant with recommendations")
    # 10. capacity cap
    if sum(o.hours_pm.mid for o in rec) > b.staff * HOURS_PER_STAFF_PM * 1.001:
        errs.append("I10: recommended hours exceed staff capacity")
    # 11. report integrity: renders, names present, no 'None', numerals from ledger
    if rec:
        for o in rec:
            if o.process.name not in html:
                errs.append(f"I11: {o.process.name} missing from report")
    import re as _re
    if ">None<" in html or _re.search(r"\bnan\b", html):  # word-boundary: 'maintenance' is fine
        errs.append("I11b: null/nan leaked into report")
    bad = numeral_lint(html, ledger)
    if bad:
        errs.append(f"I11c: numeral lint — unledgered figures {bad[:3]}")
    # 12. determinism
    res2 = score_business(b)
    if (round(res2.expected_total, 6) != round(res.expected_total, 6)
            or len(res2.recommended) != len(rec)):
        errs.append("I12: non-deterministic output")
    return errs


def run(n=1000, seed=42):
    rng = random.Random(seed)
    t0, failures, stats = time.time(), [], {"FULL": 0, "NOT_YET": 0, "flagged": 0, "excluded": 0}
    for i in range(1, n + 1):
        b = synth_business(rng, i)
        try:
            res = score_business(b)
            html, ledger = render_html(res)
            errs = check_invariants(b, res, html, ledger)
        except Exception as e:
            errs = [f"CRASH: {type(e).__name__}: {e}"]
        if errs:
            failures.append((i, b.name, errs))
            if len(failures) >= 25:
                break
        else:
            stats[res.report_variant] += 1
            stats["flagged"] += sum(1 for o in res.recommended if o.flags)
            stats["excluded"] += len(res.excluded)
        if i % 100 == 0:
            print(f"  iteration {i}/{n}  ({time.time()-t0:.1f}s, {len(failures)} defects)")
    print()
    if failures:
        print(f"DEFECTS FOUND: {len(failures)} (showing first 5)")
        for i, name, errs in failures[:5]:
            print(f"  iter {i} [{name}]: {errs}")
        return 1
    print(f"CLEAN RUN: {n}/{n} iterations passed all 12 invariants in {time.time()-t0:.1f}s")
    print(f"  full reports: {stats['FULL']} | honest 'Not Yet' reports: {stats['NOT_YET']}")
    print(f"  lying-owner flags raised: {stats['flagged']} | regulated processes blocked: {stats['excluded']}")
    return 0


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    sys.exit(run(n))
