"""ORBIT — AI Automation Scan: conversational AI interviewer.

A Claude-powered adaptive interviewer that replaces the structured wizard with
a conversation, while emitting the *same* structured facts the deterministic
engine consumes (engine.ProcessInput). Two modes, one interface:

  * LIVE mode      — anthropic SDK + API key present. Claude (claude-opus-4-8,
                     adaptive thinking, streaming) runs a 4-phase interview
                     (calibrate -> triage -> depth on top-3 -> verify), asking
                     ONE question at a time. Every owner answer that completes
                     a process lands as a strict tool call (JSON facts:
                     {pattern, volume_band, minutes_band, role, claimed_hours}).
  * SCRIPTED mode  — deterministic offline fallback. Walks the same 4-phase
                     question plan with fixed anchored questions and parses
                     simple numeric/choice answers. Fully testable with no
                     network, no SDK, no key.

The interviewer NEVER does arithmetic and NEVER scores anything — it only
collects anchored facts. All math stays in engine.py, by design.

Interface:
    iv = AIInterviewer()                     # mode auto-detected
    q  = iv.next_question(history)           # -> question str | None (done)
    facts = iv.extract_facts(history)        # -> list[engine.ProcessInput]
    biz   = iv.extract_business(history)     # -> engine.BusinessInput

`history` is a list of turn dicts: {"role": "interviewer"|"owner", "text": str}.

Run the offline demo:  python3 interview_ai.py
"""
from __future__ import annotations

import json
import os
import re
from typing import Optional

from engine import PATTERNS, BusinessInput, ProcessInput, Range

# ---------------------------------------------------------------------------
# Anchored answer bands — deliberately mirror the wizard in webapp.py so the
# AI interview and the wizard produce identical fact shapes. (Not imported
# from webapp.py to avoid dragging in Flask; keep in sync by hand.)
# ---------------------------------------------------------------------------
VOLUME_BANDS = [  # (label, lo, hi) events per month
    ("A few (<=20)", 5, 20),
    ("20-100", 20, 100),
    ("100-300", 100, 300),
    ("300+", 300, 900),
]
MINUTE_BANDS = [  # (label, lo, hi) minutes per event
    ("2-5 min", 2, 5),
    ("5-15 min", 5, 15),
    ("15-30 min", 15, 30),
    ("30-60 min", 30, 60),
    ("1-2 hrs", 60, 120),
]
ROLES = [  # (label, rand per hour)
    ("The owner/director", 650),
    ("A manager", 350),
    ("A bookkeeper", 220),
    ("Admin staff", 150),
]
REVENUE_BANDS = [  # (label, representative monthly revenue)
    ("Under R250k", 150_000),
    ("R250k-R1m", 600_000),
    ("R1m-R5m", 2_500_000),
    ("R5m-R20m", 10_000_000),
    ("Over R20m", 30_000_000),
]
# friendly triage catalog: (label, engine pattern key)
CATALOG = [
    ("Chasing late payments / arrears", "arrears_chasing"),
    ("Chasing unpaid invoices", "invoice_chasing"),
    ("Responding to new leads / enquiries", "lead_response"),
    ("Following up on quotes sent", "quote_followup"),
    ("Typing invoices / data into accounting systems", "data_capture"),
    ("Writing recurring reports / statements for clients", "report_drafting"),
    ("Scheduling appointments, jobs or viewings", "scheduling"),
    ("Collecting documents from clients (FICA / onboarding)", "doc_collection"),
    ("Tracking contract / lease renewals", "renewal_tracking"),
    ("Asking happy customers for reviews", "review_requests"),
    ("Receiving & dispatching maintenance / service requests", "maintenance_intake"),
    ("Payroll admin", "payroll_processing"),
]
_PATTERN_TO_LABEL = {p: lbl for lbl, p in CATALOG}
_VOL_BY_LABEL = {lbl: (lo, hi) for lbl, lo, hi in VOLUME_BANDS}
_MIN_BY_LABEL = {lbl: (lo, hi) for lbl, lo, hi in MINUTE_BANDS}
_RATE_BY_ROLE = dict(ROLES)

MODEL = "claude-opus-4-8"
DONE_SENTINEL = "INTERVIEW_COMPLETE"
DEPTH_TOP_N = 3

# ---------------------------------------------------------------------------
# Live mode: tool schemas (strict). Every owner answer that completes a
# process lands as JSON facts through record_process_fact; the calibrate
# phase lands through record_business_profile.
# ---------------------------------------------------------------------------
RECORD_PROCESS_FACT_TOOL = {
    "name": "record_process_fact",
    "description": (
        "Record one fully-anchored business process as structured facts for the "
        "scoring engine. Call this exactly once per process, as soon as the owner "
        "has given you (a) which pattern it matches, (b) a monthly volume band, "
        "(c) a minutes-per-event band, (d) who does it, and (e) their claimed "
        "total hours/month if they offered one (null otherwise). Do not estimate "
        "or interpolate values the owner did not give you — ask another question "
        "instead. Do not do any arithmetic; the engine does all math."
    ),
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "process_name": {
                "type": "string",
                "description": "Short human name for the process, in the owner's own words.",
            },
            "pattern": {
                "type": "string",
                "enum": list(PATTERNS.keys()),
                "description": "Engine pattern key this process maps to.",
            },
            "volume_band": {
                "type": "string",
                "enum": [lbl for lbl, _, _ in VOLUME_BANDS],
                "description": "Anchored events-per-month band the owner confirmed.",
            },
            "minutes_band": {
                "type": "string",
                "enum": [lbl for lbl, _, _ in MINUTE_BANDS],
                "description": "Anchored minutes-per-event band the owner confirmed.",
            },
            "role": {
                "type": "string",
                "enum": [lbl for lbl, _ in ROLES],
                "description": "Who mostly does this work.",
            },
            "claimed_hours": {
                "anyOf": [{"type": "number"}, {"type": "null"}],
                "description": (
                    "Owner's claimed TOTAL hours/month for this process, only if "
                    "they volunteered a number. null if unknown/skipped."
                ),
            },
        },
        "required": ["process_name", "pattern", "volume_band", "minutes_band", "role", "claimed_hours"],
        "additionalProperties": False,
    },
}

RECORD_BUSINESS_PROFILE_TOOL = {
    "name": "record_business_profile",
    "description": (
        "Record the business calibration facts. Call exactly once, at the end of "
        "the calibrate phase, before triage."
    ),
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "business_name": {"type": "string"},
            "industry": {"type": "string"},
            "staff": {"type": "integer", "description": "Headcount working in the business."},
            "monthly_revenue_band": {
                "type": "string",
                "enum": [lbl for lbl, _ in REVENUE_BANDS],
            },
        },
        "required": ["business_name", "industry", "staff", "monthly_revenue_band"],
        "additionalProperties": False,
    },
}

LIVE_TOOLS = [RECORD_BUSINESS_PROFILE_TOOL, RECORD_PROCESS_FACT_TOOL]

SYSTEM_PROMPT = f"""You are ORBIT's AI Automation Scan interviewer. You interview a South African
small-business owner conversationally and convert their answers into structured
facts for a deterministic scoring engine. You never compute savings, never
recommend tools, and never do arithmetic — you only collect anchored facts.

Run a 4-phase interview, asking exactly ONE question per reply, in plain warm
English, adapting follow-ups to what the owner says:

PHASE 1 — CALIBRATE. Learn: business name, industry, headcount, and monthly
revenue band ({" / ".join(lbl for lbl, _ in REVENUE_BANDS)}).
When you have all four, call record_business_profile, then move on.

PHASE 2 — TRIAGE. Discover which repetitive processes eat their time. Probe the
catalog areas (arrears, invoices, leads, quotes, data capture, reports,
scheduling, document collection, renewals, reviews, maintenance intake,
payroll) but follow the owner's lead. Rank the candidates by likely time
burden from what they tell you.

PHASE 3 — DEPTH on the TOP {DEPTH_TOP_N}. For each of the three biggest processes, anchor
four facts: monthly volume band ({" / ".join(lbl for lbl, _, _ in VOLUME_BANDS)}),
minutes-per-event band ({" / ".join(lbl for lbl, _, _ in MINUTE_BANDS)}),
who does it ({" / ".join(lbl for lbl, _ in ROLES)}), and — only if they actually
know it — their claimed total hours/month (otherwise null). Always offer the
bands as anchored choices; never accept vague answers like "a lot". As soon as
a process is fully anchored, call record_process_fact for it.

PHASE 4 — VERIFY. Read back every recorded process in one short summary and ask
the owner to confirm or correct. If they correct something, call
record_process_fact again with the corrected facts (same process_name replaces
the earlier record). When the owner confirms, reply with exactly the single
token {DONE_SENTINEL} and nothing else.

Rules:
- One question per turn. Short questions. No lectures, no premature advice.
- Facts go ONLY through tool calls — never write JSON in your visible reply.
- Map each process to the closest engine pattern key; if a process is clearly
  regulated (trust payments, final tenant selection, legal escalation,
  statutory filing, disputes) still record it with the matching pattern key —
  the engine, not you, decides what gets blocked.
- If the owner's claimed hours wildly disagree with volume x time, do not argue
  and do not adjust anything: record both as given. Triangulation is the
  engine's job."""


# ---------------------------------------------------------------------------
# Fact -> engine conversion (shared by both modes)
# ---------------------------------------------------------------------------
def _fact_to_process(fact: dict) -> ProcessInput:
    """Convert one {pattern, volume_band, minutes_band, role, claimed_hours}
    fact dict into the engine's ProcessInput."""
    vlo, vhi = _VOL_BY_LABEL.get(fact["volume_band"], (20, 100))
    tlo, thi = _MIN_BY_LABEL.get(fact["minutes_band"], (5, 15))
    rate = _RATE_BY_ROLE.get(fact["role"], 150)
    claimed = fact.get("claimed_hours")
    claimed = float(claimed) if claimed is not None else None
    name = fact.get("process_name") or _PATTERN_TO_LABEL.get(fact["pattern"], fact["pattern"])
    return ProcessInput(
        name=str(name)[:80],
        pattern=fact["pattern"],
        volume_pm=Range(float(vlo), float(vhi)),
        unit_time_min=Range(float(tlo), float(thi)),
        role_rate_ph=float(rate),
        evidence_count=2 if claimed is not None else 1,
        claimed_total_hpm=claimed,
    )


class AIInterviewer:
    """Conversational interviewer with a live (Claude) and a scripted mode.

    Both modes share the same interface and the same 4-phase question plan;
    scripted mode is a deterministic offline walk of that plan.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        self._client = None
        self.mode = "scripted"
        if self.api_key:
            try:
                import anthropic  # optional dependency
                self._client = anthropic.Anthropic(api_key=self.api_key)
                self.mode = "live"
            except ImportError:
                # SDK missing: degrade gracefully to the scripted plan.
                self._client = None
        # live-mode accumulators (filled by tool calls during next_question)
        self._live_facts: dict[str, dict] = {}   # process_name -> fact
        self._live_profile: Optional[dict] = None

    # -- public interface ---------------------------------------------------
    def next_question(self, history: list[dict]) -> Optional[str]:
        """Return the next interviewer question, or None when the interview
        is complete. `history` holds prior turns:
        [{"role": "interviewer"|"owner", "text": "..."}, ...]"""
        if self.mode == "live":
            return self._live_next_question(history)
        return self._scripted_next_question(history)

    def extract_facts(self, history: list[dict]) -> list[ProcessInput]:
        """Return the structured process facts as engine ProcessInputs."""
        if self.mode == "live":
            return self._live_extract_facts(history)
        return [_fact_to_process(f) for f in self._scripted_facts(history)]

    def extract_business(self, history: list[dict]) -> BusinessInput:
        """Return the full BusinessInput (profile + processes) for scoring."""
        if self.mode == "live":
            prof = self._live_profile or {}
        else:
            prof = self._scripted_profile(history)
        revenue = dict(REVENUE_BANDS).get(prof.get("monthly_revenue_band", ""), 0.0)
        return BusinessInput(
            name=str(prof.get("business_name", "Your Business"))[:80],
            industry=str(prof.get("industry", "general"))[:60],
            staff=max(1, int(prof.get("staff", 10))),
            monthly_revenue=float(revenue),
            processes=self.extract_facts(history),
        )

    # ------------------------------------------------------------------
    # LIVE mode (anthropic SDK; coded fully, exercised only when a key and
    # the SDK are available)
    # ------------------------------------------------------------------
    def _to_messages(self, history: list[dict]) -> list[dict]:
        msgs = []
        for turn in history:
            role = "assistant" if turn["role"] == "interviewer" else "user"
            msgs.append({"role": role, "content": turn["text"]})
        if not msgs or msgs[0]["role"] != "user":
            msgs.insert(0, {"role": "user", "content": "Hi — I'm ready. Begin the interview."})
        return msgs

    def _record_tool_call(self, name: str, payload: dict) -> str:
        if name == "record_business_profile":
            self._live_profile = dict(payload)
            return "Business profile recorded."
        if name == "record_process_fact":
            self._live_facts[payload["process_name"]] = dict(payload)
            return f"Recorded facts for: {payload['process_name']}."
        return f"Unknown tool {name} ignored."

    def _live_call(self, messages: list[dict], tool_choice: Optional[dict] = None):
        """One streaming call; returns the final message. Streaming keeps long
        thinking/tool turns under HTTP timeouts."""
        kwargs = dict(
            model=MODEL,
            max_tokens=16000,
            thinking={"type": "adaptive"},
            system=[{"type": "text", "text": SYSTEM_PROMPT,
                     "cache_control": {"type": "ephemeral"}}],
            tools=LIVE_TOOLS,
            messages=messages,
        )
        if tool_choice is not None:
            kwargs["tool_choice"] = tool_choice
        with self._client.messages.stream(**kwargs) as stream:
            return stream.get_final_message()

    def _live_next_question(self, history: list[dict]) -> Optional[str]:
        messages = self._to_messages(history)
        # Tool-use loop: keep resolving record_* calls until Claude asks the
        # next question (text) or signals completion.
        while True:
            msg = self._live_call(messages)
            tool_uses = [b for b in msg.content if b.type == "tool_use"]
            if msg.stop_reason == "tool_use" and tool_uses:
                messages.append({"role": "assistant", "content": msg.content})
                results = [{
                    "type": "tool_result",
                    "tool_use_id": b.id,
                    "content": self._record_tool_call(b.name, dict(b.input)),
                } for b in tool_uses]
                messages.append({"role": "user", "content": results})
                continue
            text = "".join(b.text for b in msg.content if b.type == "text").strip()
            if not text or DONE_SENTINEL in text:
                return None
            return text

    def _live_extract_facts(self, history: list[dict]) -> list[ProcessInput]:
        if self._live_facts:
            return [_fact_to_process(f) for f in self._live_facts.values()]
        # Fallback: nothing accumulated (e.g. transcript replayed into a fresh
        # interviewer) — force a structured extraction pass over the transcript.
        messages = self._to_messages(history)
        messages.append({"role": "user", "content": (
            "Extraction pass: emit one record_process_fact call per fully "
            "anchored process discussed above, and one record_business_profile "
            "call. Use only facts the owner actually gave."
        )})
        msg = self._live_call(messages, tool_choice={"type": "any"})
        for b in msg.content:
            if b.type == "tool_use":
                self._record_tool_call(b.name, dict(b.input))
        return [_fact_to_process(f) for f in self._live_facts.values()]

    # ------------------------------------------------------------------
    # SCRIPTED mode (deterministic, offline, no SDK)
    # ------------------------------------------------------------------
    @staticmethod
    def _owner_answers(history: list[dict]) -> list[str]:
        return [t["text"] for t in history if t["role"] == "owner"]

    @staticmethod
    def _fmt_options(options: list[str]) -> str:
        return "  ".join(f"[{i + 1}] {o}" for i, o in enumerate(options))

    @staticmethod
    def _parse_choice(answer: str, options: list[str]) -> int:
        """Parse '3' / a label fragment into a 0-based option index (default 0)."""
        a = answer.strip().lower()
        m = re.match(r"^\s*(\d+)\s*$", a)
        if m and 1 <= int(m.group(1)) <= len(options):
            return int(m.group(1)) - 1
        for i, o in enumerate(options):
            if a and a in o.lower():
                return i
        return 0

    @staticmethod
    def _parse_multi(answer: str, n_options: int) -> list[int]:
        """Parse '1, 3, 11' into ordered, deduped 0-based indices."""
        picked, seen = [], set()
        for tok in re.split(r"[,\s]+", answer.strip()):
            if tok.isdigit() and 1 <= int(tok) <= n_options and int(tok) not in seen:
                seen.add(int(tok))
                picked.append(int(tok) - 1)
        return picked

    @staticmethod
    def _parse_number(answer: str) -> Optional[float]:
        m = re.search(r"\d+(?:\.\d+)?", answer.replace(",", ""))
        return float(m.group(0)) if m else None

    def _build_plan(self, answers: list[str]) -> list[str]:
        """The fixed anchored-question plan: 4 calibrate + 1 triage, then
        4 depth questions per top-3 process, then 1 verify. The depth section
        materialises once the triage answer (answers[4]) exists."""
        plan = [
            "Phase 1 — Calibrate. What's the name of your business?",
            "What industry are you in?",
            "How many people work in the business (including you)?",
            "Roughly, monthly revenue? " + self._fmt_options([lbl for lbl, _ in REVENUE_BANDS]),
            ("Phase 2 — Triage. Which of these eat time in your business? "
             "Answer with numbers, biggest time-sink first (e.g. '11, 1, 5'):\n"
             + "\n".join(f"  [{i + 1}] {lbl}" for i, (lbl, _) in enumerate(CATALOG))),
        ]
        if len(answers) >= 5:
            picks = self._parse_multi(answers[4], len(CATALOG))[:DEPTH_TOP_N]
            for n, idx in enumerate(picks, 1):
                label = CATALOG[idx][0]
                plan += [
                    (f"Phase 3 — Depth {n}/{len(picks)}: \"{label}\". "
                     "How many times a month? " + self._fmt_options([lbl for lbl, _, _ in VOLUME_BANDS])),
                    f"\"{label}\" — minutes each, roughly? " + self._fmt_options([lbl for lbl, _, _ in MINUTE_BANDS]),
                    f"\"{label}\" — who mostly does it? " + self._fmt_options([lbl for lbl, _ in ROLES]),
                    (f"\"{label}\" — total hours/month it consumes, ONLY if you know "
                     "(say 'skip' if unsure — we'll calculate)?"),
                ]
            plan.append(self._verify_question(answers))
        return plan

    def _verify_question(self, answers: list[str]) -> str:
        lines = []
        for f in self._scripted_facts_from_answers(answers):
            claimed = f["claimed_hours"]
            lines.append(
                f"  - {f['process_name']}: {f['volume_band']}/month x {f['minutes_band']}, "
                f"done by {f['role'].lower()}"
                + (f", you estimate {claimed:g} h/month total" if claimed is not None else "")
            )
        body = "\n".join(lines) if lines else "  (no processes captured)"
        return ("Phase 4 — Verify. Here's what I captured:\n" + body
                + "\nDoes that look right? (yes / tell me what to fix)")

    def _scripted_next_question(self, history: list[dict]) -> Optional[str]:
        answers = self._owner_answers(history)
        plan = self._build_plan(answers)
        return plan[len(answers)] if len(answers) < len(plan) else None

    def _scripted_profile(self, history: list[dict]) -> dict:
        a = self._owner_answers(history)
        prof = {}
        if len(a) > 0:
            prof["business_name"] = a[0].strip() or "Your Business"
        if len(a) > 1:
            prof["industry"] = a[1].strip() or "general"
        if len(a) > 2:
            prof["staff"] = int(self._parse_number(a[2]) or 10)
        if len(a) > 3:
            prof["monthly_revenue_band"] = REVENUE_BANDS[
                self._parse_choice(a[3], [lbl for lbl, _ in REVENUE_BANDS])][0]
        return prof

    def _scripted_facts(self, history: list[dict]) -> list[dict]:
        return self._scripted_facts_from_answers(self._owner_answers(history))

    def _scripted_facts_from_answers(self, answers: list[str]) -> list[dict]:
        """Parse depth-phase answers into fact dicts — the same JSON shape the
        live tool schema produces."""
        if len(answers) < 5:
            return []
        picks = self._parse_multi(answers[4], len(CATALOG))[:DEPTH_TOP_N]
        facts = []
        for n, idx in enumerate(picks):
            base = 5 + n * 4
            group = answers[base:base + 4]
            if len(group) < 4:
                break  # this process not fully anchored yet
            label, pattern = CATALOG[idx]
            facts.append({
                "process_name": label,
                "pattern": pattern,
                "volume_band": VOLUME_BANDS[
                    self._parse_choice(group[0], [lbl for lbl, _, _ in VOLUME_BANDS])][0],
                "minutes_band": MINUTE_BANDS[
                    self._parse_choice(group[1], [lbl for lbl, _, _ in MINUTE_BANDS])][0],
                "role": ROLES[self._parse_choice(group[2], [lbl for lbl, _ in ROLES])][0],
                "claimed_hours": self._parse_number(group[3]),  # 'skip' -> None
            })
        return facts


# ---------------------------------------------------------------------------
# Demo: scripted interview with canned answers -> engine.score_business
# ---------------------------------------------------------------------------
def _demo() -> None:
    from engine import score_business

    interviewer = AIInterviewer()  # no key in env -> scripted mode
    print(f"[interview_ai demo] mode = {interviewer.mode}\n")

    canned = [
        "Bayside Property Group",            # business name
        "property management",               # industry
        "12",                                # staff
        "4",                                 # revenue band: R5m-R20m
        "11, 1, 5",                          # triage: maintenance, arrears, data capture
        "3", "2", "4", "skip",               # maintenance: 100-300/m, 5-15min, admin, no claim
        "2", "3", "2", "55",                 # arrears: 20-100/m, 15-30min, manager, claims 55h
        "4", "1", "3", "skip",               # data capture: 300+/m, 2-5min, bookkeeper
        "yes",                               # verify
    ]

    history: list[dict] = []
    answers = iter(canned)
    while True:
        q = interviewer.next_question(history)
        if q is None:
            break
        a = next(answers)
        print(f"Q: {q}\nA: {a}\n")
        history.append({"role": "interviewer", "text": q})
        history.append({"role": "owner", "text": a})

    facts = interviewer.extract_facts(history)
    print("Structured facts handed to the engine:")
    for p in facts:
        print(f"  - {p.name}: pattern={p.pattern}, vol={p.volume_pm.lo:g}-{p.volume_pm.hi:g}/m, "
              f"unit={p.unit_time_min.lo:g}-{p.unit_time_min.hi:g}min, rate=R{p.role_rate_ph:g}/h, "
              f"claimed={p.claimed_total_hpm}")

    biz = interviewer.extract_business(history)
    res = score_business(biz)
    print(f"\nScorecard — {biz.name} ({biz.industry}, {biz.staff} staff)")
    print(f"Variant: {res.report_variant}")
    print(f"Recommended: {len(res.recommended)} | Parked: {len(res.parked)} | Blocked: {len(res.excluded)}")
    print(f"Expected R{res.expected_total:,.0f}/m | Conservative R{res.conservative_total:,.0f}/m")
    for o in res.recommended:
        flag = " ⚑ " + o.flags[0][:40] if o.flags else ""
        print(f"  - {o.process.name}: R{o.net_r.mid:,.0f}/m net [conf {o.confidence}] via {o.tool_name}{flag}")


if __name__ == "__main__":
    _demo()
