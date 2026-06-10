"""AI Automation Scan — deterministic scoring engine.
Extracts nothing by magic: takes structured interview facts in, produces gated,
range-based, evidence-linked automation recommendations out. All math is code.
"""
from dataclasses import dataclass, field
from typing import Optional

# ---- gates -----------------------------------------------------------------
FREE, SIGNOFF, ASSIST, NEVER = "AUTOMATE_FREELY", "HUMAN_SIGNOFF", "ASSIST_ONLY", "DO_NOT_AUTOMATE"

# ---- pattern library (curated, versioned) -----------------------------------
# automatable_fraction: how much of the manual time automation realistically removes
# oversight_frac: human time that REMAINS per automated hour (never zero)
# leakage_pct: % of monthly revenue recoverable (only patterns with a coded model)
PATTERNS = {
    "maintenance_intake":   dict(af=0.75, oversight=0.10, gate=FREE,    leakage=0.0,   feas=80),
    "arrears_chasing":      dict(af=0.70, oversight=0.15, gate=SIGNOFF, leakage=0.0018, feas=85),
    "invoice_chasing":      dict(af=0.70, oversight=0.10, gate=FREE,    leakage=0.0010, feas=85),
    "lead_response":        dict(af=0.65, oversight=0.15, gate=FREE,    leakage=0.0012, feas=75),
    "quote_followup":       dict(af=0.65, oversight=0.10, gate=FREE,    leakage=0.0008, feas=75),
    "report_drafting":      dict(af=0.60, oversight=0.25, gate=SIGNOFF, leakage=0.0,   feas=70),
    "data_capture":         dict(af=0.80, oversight=0.10, gate=FREE,    leakage=0.0,   feas=85),
    "scheduling":           dict(af=0.70, oversight=0.10, gate=FREE,    leakage=0.0,   feas=80),
    "doc_collection":       dict(af=0.70, oversight=0.10, gate=FREE,    leakage=0.0,   feas=75),
    "renewal_tracking":     dict(af=0.75, oversight=0.10, gate=FREE,    leakage=0.0006, feas=80),
    "review_requests":      dict(af=0.80, oversight=0.05, gate=FREE,    leakage=0.0004, feas=80),
    "payroll_processing":   dict(af=0.50, oversight=0.30, gate=ASSIST,  leakage=0.0,   feas=60),
    # --- operations & stock -------------------------------------------------
    "stock_counting":       dict(af=0.65, oversight=0.15, gate=SIGNOFF, leakage=0.0008, feas=70),
    "debtor_recon":         dict(af=0.70, oversight=0.20, gate=SIGNOFF, leakage=0.0006, feas=75),
    "route_planning":       dict(af=0.60, oversight=0.15, gate=FREE,    leakage=0.0,   feas=70),
    # --- people & comms -----------------------------------------------------
    "cv_screening":         dict(af=0.60, oversight=0.25, gate=SIGNOFF, leakage=0.0,   feas=70),  # employment equity risk
    "appointment_reminders":dict(af=0.85, oversight=0.05, gate=FREE,    leakage=0.0008, feas=90),
    "social_posting":       dict(af=0.75, oversight=0.10, gate=FREE,    leakage=0.0003, feas=85),
    "email_triage":         dict(af=0.70, oversight=0.10, gate=FREE,    leakage=0.0,   feas=80),
    "meeting_minutes":      dict(af=0.80, oversight=0.10, gate=FREE,    leakage=0.0,   feas=85),
    "onboarding_comms":     dict(af=0.75, oversight=0.10, gate=FREE,    leakage=0.0005, feas=80),
    # --- documents & claims -------------------------------------------------
    "tender_assembly":      dict(af=0.55, oversight=0.25, gate=SIGNOFF, leakage=0.0006, feas=65),
    "claims_fnol":          dict(af=0.65, oversight=0.20, gate=SIGNOFF, leakage=0.0,   feas=70),
    # --- compliance: assist-only by design ----------------------------------
    "popia_dsr":            dict(af=0.45, oversight=0.35, gate=ASSIST,  leakage=0.0,   feas=55),
    "bbbee_evidence":       dict(af=0.50, oversight=0.30, gate=ASSIST,  leakage=0.0,   feas=55),
    # --- regulated: never ---------------------------------------------------
    "statutory_filing":     dict(af=0.0,  oversight=0.0,  gate=NEVER,   leakage=0.0,   feas=0),
    "trust_payments":       dict(af=0.0,  oversight=0.0,  gate=NEVER,   leakage=0.0,   feas=0),
    "tenant_selection":     dict(af=0.0,  oversight=0.0,  gate=NEVER,   leakage=0.0,   feas=0),
    "legal_escalation":     dict(af=0.0,  oversight=0.0,  gate=NEVER,   leakage=0.0,   feas=0),
    "dispute_handling":     dict(af=0.0,  oversight=0.0,  gate=NEVER,   leakage=0.0,   feas=0),
    "ccma_disciplinary":    dict(af=0.0,  oversight=0.0,  gate=NEVER,   leakage=0.0,   feas=0),
    "credit_granting":      dict(af=0.0,  oversight=0.0,  gate=NEVER,   leakage=0.0,   feas=0),
}

GATE_REASONS = {
    "statutory_filing": "SARS/statutory submissions: filing errors carry penalties — AI may prepare, never submit.",
    "trust_payments":   "Trust-account releases: PPRA audit exposure — a named human releases payments. Always.",
    "tenant_selection": "Final applicant selection: discrimination risk — AI assembles the file, a human decides.",
    "legal_escalation": "Letters of demand / PIE territory: templates yes, automated triggering never.",
    "dispute_handling": "Disputes mix emotion, politics and law — a bot here destroys relationships.",
    "ccma_disciplinary": "CCMA / disciplinary processes: procedural fairness under the LRA is judged on human conduct — AI may organise the bundle, never chair a hearing or issue a warning.",
    "credit_granting":  "Credit granting: NCA affordability assessments carry reckless-lending liability and the decision must be explainable — a human decides credit, every time.",
}

# ---- tool catalog (closed; ours labeled; prices dated) -----------------------
# (name, ours, rent_pm, setup_once, setup_hours)
TOOLS = {
    "maintenance_intake": [("Property Pack intake module", True, 950, 3000, 10),
                           ("Make.com + WhatsApp API (DIY)", False, 390, 0, 10)],
    "arrears_chasing":    [("Debt-Chaser agent", True, 1450, 4500, 4),
                           ("Make.com + Twilio (DIY)", False, 970, 0, 8)],
    "invoice_chasing":    [("Invoice-Chaser", True, 950, 2500, 3),
                           ("Xero reminders + Make (DIY)", False, 390, 0, 6)],
    "lead_response":      [("Lead-Responder", True, 1250, 3500, 6),
                           ("Respond.io", False, 1600, 0, 10)],
    "quote_followup":     [("Quote-Follower", True, 850, 2500, 4),
                           ("Make.com recipe (DIY)", False, 390, 0, 6)],
    "report_drafting":    [("Report-Writer module", True, 1150, 3000, 5),
                           ("Drafting template + LLM API (DIY)", False, 420, 0, 6)],
    "data_capture":       [("Capture Pack", True, 750, 2200, 4),
                           ("Dext + Xero (DIY)", False, 390, 0, 6)],
    "scheduling":         [("Booking Agent", True, 1250, 3500, 5),
                           ("Calendly + WhatsApp (DIY)", False, 320, 0, 4)],
    "doc_collection":     [("Intake Pack", True, 850, 3000, 6),
                           ("Make.com recipe (DIY)", False, 390, 0, 8)],
    "renewal_tracking":   [("Renewal Radar", True, 750, 2000, 3),
                           ("Make.com radar (DIY)", False, 390, 0, 4)],
    "review_requests":    [("Review-Getter", True, 650, 1800, 3),
                           ("Make.com recipe (DIY)", False, 390, 0, 4)],
    "payroll_processing": [("Timesheet collector (assist only)", False, 390, 0, 6),
                           ("SimplePay import + Make.com (DIY, assist only)", False, 450, 0, 5)],
    "stock_counting":     [("Stock-Count Scanner", True, 1150, 3500, 8),
                           ("Zoho Inventory + scanner app (DIY)", False, 650, 0, 12)],
    "debtor_recon":       [("Recon Agent", True, 1250, 3500, 6),
                           ("Xero bank rules + Make.com (DIY)", False, 390, 0, 8)],
    "route_planning":     [("Route Optimiser", True, 1450, 4000, 8),
                           ("OptimoRoute (DIY)", False, 1100, 0, 6),
                           ("Google Maps + Make.com sequencer (DIY)", False, 390, 0, 8)],
    "cv_screening":       [("CV-Screener (signoff built in)", True, 1150, 3000, 6),
                           ("Zapier + LLM rubric (DIY)", False, 420, 0, 8)],
    "appointment_reminders": [("Reminder Agent", True, 750, 2000, 3),
                           ("WhatsApp Business API + Make.com (DIY)", False, 350, 0, 4)],
    "social_posting":     [("Content Agent", True, 850, 2200, 4),
                           ("Buffer scheduler (DIY)", False, 350, 0, 3)],
    "email_triage":       [("Inbox Triage Agent", True, 850, 2500, 5),
                           ("Gmail filters + Zapier + LLM (DIY)", False, 380, 0, 6)],
    "meeting_minutes":    [("Minute-Taker", True, 650, 1500, 2),
                           ("Fireflies recorder (DIY)", False, 340, 0, 2)],
    "onboarding_comms":   [("Onboarding Pack", True, 950, 2800, 6),
                           ("Make.com + WhatsApp templates (DIY)", False, 390, 0, 7)],
    "tender_assembly":    [("Tender Pack assembler", True, 1450, 4500, 10),
                           ("Drive templates + LLM API (DIY)", False, 450, 0, 12)],
    "claims_fnol":        [("FNOL intake agent", True, 1250, 4000, 8),
                           ("Jotform + Make.com + WhatsApp (DIY)", False, 520, 0, 9)],
    "popia_dsr":          [("POPIA Pack (assist only)", True, 650, 1800, 4),
                           ("DSR register + Make.com tracker (DIY, assist only)", False, 390, 0, 6)],
    "bbbee_evidence":     [("B-BBEE Evidence Pack (assist only)", True, 750, 2200, 6),
                           ("Evidence vault + checklist (DIY, assist only)", False, 390, 0, 8)],
}

MIN_NET_R, MIN_HOURS = 500.0, 2.0
MAX_RECOMMENDED = 7
HOURS_PER_STAFF_PM = 160.0

@dataclass
class Range:
    lo: float
    hi: float
    def __post_init__(self):
        self.lo, self.hi = max(0.0, min(self.lo, self.hi)), max(0.0, self.lo, self.hi)
    @property
    def mid(self): return (self.lo + self.hi) / 2
    def scale(self, k): return Range(self.lo * k, self.hi * k)

@dataclass
class ProcessInput:
    name: str
    pattern: str
    volume_pm: Range            # events per month (anchored range)
    unit_time_min: Range        # minutes per event (anchored range)
    role_rate_ph: float         # rand/hour for the role doing it
    evidence_count: int = 1     # independent evidence sources
    claimed_total_hpm: Optional[float] = None  # owner's claimed total hours/month

@dataclass
class BusinessInput:
    name: str
    industry: str
    staff: int
    monthly_revenue: float
    processes: list

@dataclass
class Opportunity:
    process: ProcessInput
    gate: str
    gate_note: str
    hours_pm: Range
    gross_r: Range
    net_r: Range
    tool_name: str
    tool_ours: bool
    rent_pm: float
    setup_once: float
    setup_hours: float
    payback_weeks: Optional[float]
    impact: float
    feasibility: float
    score: float
    confidence: str
    flags: list

@dataclass
class ScanResult:
    business: BusinessInput
    recommended: list
    parked: list
    excluded: list   # (ProcessInput, reason)
    expected_total: float
    conservative_total: float
    tool_cost_total: float
    setup_hours_total: float
    report_variant: str  # FULL | NOT_YET
    flags: list


def _confidence(p: ProcessInput, width_ratio: float, flagged: bool) -> str:
    if flagged: return "C"
    if p.evidence_count >= 2 and width_ratio <= 2.5: return "A"
    if width_ratio <= 4.0: return "B"
    return "C"


def _pick_tool(pattern: str, gross_mid: float):
    options = TOOLS.get(pattern, [])
    if not options:
        return ("Category shortlist on request", False, 0.0, 0.0, 4.0)
    # affordable = rent under 35% of gross value; prefer cheapest affordable;
    # tie within 10% goes AGAINST our own tool (sell against yourself).
    ranked = sorted(options, key=lambda t: (t[2] + t[3] / 12.0))
    affordable = [t for t in ranked if t[2] <= 0.35 * gross_mid] or ranked[:1]
    best = affordable[0]
    for t in affordable[1:]:
        if not t[1] and best[1] and (t[2] + t[3] / 12.0) <= 1.10 * (best[2] + best[3] / 12.0):
            best = t
            break
    return best


def score_business(b: BusinessInput) -> ScanResult:
    recommended, parked, excluded, global_flags = [], [], [], []
    raw = []
    for p in b.processes:
        lib = PATTERNS.get(p.pattern)
        if lib is None:
            excluded.append((p, "Unknown pattern — flagged for human QA, never guessed."))
            continue
        if lib["gate"] == NEVER:
            excluded.append((p, GATE_REASONS.get(p.pattern, "Regulated process — human only.")))
            continue
        flags = []
        hours = Range(p.volume_pm.lo * p.unit_time_min.lo / 60.0,
                      p.volume_pm.hi * p.unit_time_min.hi / 60.0)
        # triangulation: claimed vs computed
        if p.claimed_total_hpm is not None and hours.mid > 0:
            ratio = p.claimed_total_hpm / hours.mid
            if ratio > 2.0 or ratio < 0.5:
                flags.append("triangulation: claimed total disagrees >2x with volume x unit-time; conservative bound used")
                hours = Range(min(hours.lo, p.claimed_total_hpm), max(hours.lo, min(hours.hi, p.claimed_total_hpm)))
        saved = hours.scale(lib["af"])
        oversight_h = saved.mid * lib["oversight"]
        gross = Range(saved.lo * p.role_rate_ph, saved.hi * p.role_rate_ph)
        if lib["leakage"] > 0 and b.monthly_revenue > 0:
            recov = lib["leakage"] * b.monthly_revenue * 0.6  # claim only 60% of modeled leakage
            gross = Range(gross.lo + recov * 0.5, gross.hi + recov)
        tool_name, ours, rent, setup, setup_h = _pick_tool(p.pattern, max(gross.mid, 1.0))
        cost_pm = rent + setup / 12.0 + oversight_h * p.role_rate_ph
        net = Range(gross.lo - cost_pm, gross.hi - cost_pm)
        raw.append((p, lib, flags, saved, gross, net, tool_name, ours, rent, setup, setup_h))

    # global plausibility cap: total mid hours cannot exceed staff capacity
    total_mid = sum(r[3].mid for r in raw)
    cap = b.staff * HOURS_PER_STAFF_PM
    if total_mid > cap and total_mid > 0:
        k = cap / total_mid
        raw = [(p, lib, fl + ["global-cap: claimed admin hours exceed staff capacity; scaled down"],
                s.scale(k), g.scale(k), Range(g.scale(k).lo - (g.lo - n.lo), g.scale(k).hi - (g.hi - n.hi)),
                tn, ou, re, se, sh) for (p, lib, fl, s, g, n, tn, ou, re, se, sh) in raw]
        global_flags.append("global capacity cap applied")

    for (p, lib, flags, saved, gross, net, tool_name, ours, rent, setup, setup_h) in raw:
        if net.mid < MIN_NET_R or saved.mid < MIN_HOURS:
            parked.append((p, f"Below viability bar (net R{net.mid:,.0f}/m, {saved.mid:.1f} h/m) — revisit when volumes grow."))
            continue
        width = (saved.hi / saved.lo) if saved.lo > 0 else 99.0
        conf = _confidence(p, width, bool(flags))
        impact = min(100.0, 100.0 * (net.mid / 50000.0) ** 0.5)
        feas = lib["feas"] + min(10, 5 * (p.evidence_count - 1))
        score = (impact * min(feas, 100)) ** 0.5
        if lib["gate"] == ASSIST:
            score = min(score, 40.0)
        payback = None
        if net.mid > 0 and (setup > 0 or setup_h > 0):
            invested = setup + setup_h * p.role_rate_ph
            payback = max(0.2, invested / (net.mid / 4.33)) if invested > 0 else 0.2
        gate_note = {SIGNOFF: "Human signs off every outbound action.",
                     ASSIST: "Assist-only: AI prepares, human executes — by design.",
                     FREE: ""}[lib["gate"]]
        recommended.append(Opportunity(p, lib["gate"], gate_note, saved, gross, net,
                                       tool_name, ours, rent, setup, setup_h, payback,
                                       impact, min(feas, 100), score, conf, flags))

    recommended.sort(key=lambda o: -o.score)
    overflow = recommended[MAX_RECOMMENDED:]
    recommended = recommended[:MAX_RECOMMENDED]
    parked += [(o.process, "Good opportunity — sequenced after the top 7.") for o in overflow]

    expected = sum(o.net_r.mid for o in recommended)
    conservative = sum(max(0.0, o.net_r.lo) for o in recommended)
    variant = "FULL" if recommended else "NOT_YET"
    return ScanResult(b, recommended, parked, excluded, expected, conservative,
                      sum(o.rent_pm for o in recommended),
                      sum(o.setup_hours for o in recommended), variant, global_flags)
