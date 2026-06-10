"""ORBIT — AI Automation Scan: Tier-1 benchmark layer.

Citable, public-source benchmark facts that report.py can attach to opportunity
blocks. HARD RULES:
  * Every entry is a genuine published statistic with a named source, URL and year.
  * No invented cohort data. Nothing here describes "businesses like yours" —
    these are public benchmarks, and rendered claims must say so.
  * scope='ZA' marks South Africa–specific data; scope='global' marks
    international data used where no SA equivalent is published.

Pure stdlib. Importable. Run `python3 benchmarks.py` for a self-test that
prints every claim grouped by pattern.
"""

# Pattern keys mirror engine.PATTERNS (kept as plain strings so this module
# stays import-free and usable standalone).
KNOWN_PATTERNS = [
    "maintenance_intake", "arrears_chasing", "invoice_chasing",
    "lead_response", "quote_followup", "report_drafting", "data_capture",
    "scheduling", "doc_collection", "renewal_tracking", "review_requests",
    "payroll_processing",
]

BENCHMARKS = [
    # ---- South Africa: late payments / chasing money -------------------------
    dict(
        metric="SA SMEs owed money at any given time",
        value="91% (average ~R99,000 outstanding per business)",
        unit="% of SMEs surveyed",
        source="Xero, State of Late Payments — South Africa",
        url="https://www.pymnts.com/news/b2b-payments/2019/xero-highlights-south-africas-late-payments-surge/",
        year=2019,
        patterns=["invoice_chasing", "arrears_chasing", "quote_followup"],
        scope="ZA",
    ),
    dict(
        metric="Time SA SMEs spend chasing late payments",
        value="46% spend one to two months per year chasing late payments",
        unit="% of SMEs surveyed",
        source="Xero, State of Late Payments — South Africa",
        url="https://www.pymnts.com/news/b2b-payments/2019/xero-highlights-south-africas-late-payments-surge/",
        year=2019,
        patterns=["invoice_chasing", "arrears_chasing"],
        scope="ZA",
    ),
    dict(
        metric="SA SMEs reporting cash-flow problems caused by late payments",
        value="32%",
        unit="% of SMEs surveyed",
        source="Xero research, via Intelligent Fin.tech",
        url="https://www.intelligentfin.tech/2025/02/20/the-true-cost-of-late-payments-cash-flow-hindering-small-businesses-in-south-africa/",
        year=2025,
        patterns=["invoice_chasing"],
        scope="ZA",
    ),
    # ---- South Africa: rental arrears (property patterns) --------------------
    dict(
        metric="SA residential tenants in good standing on rent",
        value="83.9% nationally (i.e. ~16% of tenants behind or partial); KZN lowest at 76.6%",
        unit="% of formal rental population, Q2 2025",
        source="TPN Credit Bureau, Residential Rental Monitor Q2 2025",
        url="https://mrisoftware.tpn.co.za/resources/tpn-residential-rental-monitor-report-q2-2025/",
        year=2025,
        patterns=["arrears_chasing", "renewal_tracking", "maintenance_intake"],
        scope="ZA",
    ),
    # ---- South Africa: admin burden ------------------------------------------
    dict(
        metric="Days per year SA businesses spend on admin tasks",
        value="202 days",
        unit="working days/year",
        source="Sage, 'Sweating the Small Stuff' productivity survey (SA edition)",
        url="https://www.sage.com/en-za/blog/small-business-admin/",
        year=2017,
        patterns=["data_capture", "doc_collection", "report_drafting", "scheduling"],
        scope="ZA",
    ),
    dict(
        metric="Global SMB admin burden",
        value="120 working days/year on admin on average; micro firms (<10 staff) spend ~17% of total manpower on admin",
        unit="working days/year",
        source="Sage, 'Sweating the Small Stuff: The Impact of the Bureaucracy Burden' (3,000+ firms)",
        url="https://www.globenewswire.com/news-release/2017/09/12/1157999/0/en/Sage-Survey-Shows-that-Unleashing-Business-Builders-from-Burdensome-Administrative-Tasks-Could-Unlock-up-to-600-Billion-in-Lost-Productivity.html",
        year=2017,
        patterns=["data_capture", "doc_collection", "payroll_processing"],
        scope="global",
    ),
    # ---- Lead response / quote follow-up --------------------------------------
    dict(
        metric="Effect of responding to a web lead within 5 minutes",
        value="100x more likely to make contact and 21x more likely to qualify the lead vs waiting 30 minutes",
        unit="odds multiplier (study of 2,241 US firms, 100k+ leads)",
        source="Oldroyd, McElheran & Elkington, Harvard Business Review, 'The Short Life of Online Sales Leads'",
        url="https://hbr.org/2011/03/the-short-life-of-online-sales-leads",
        year=2011,
        patterns=["lead_response", "quote_followup"],
        scope="global",
    ),
    dict(
        metric="Average company response time to a new web lead",
        value="42 hours on average; only 37% of firms respond within an hour",
        unit="hours / % of firms",
        source="Oldroyd, McElheran & Elkington, Harvard Business Review, 'The Short Life of Online Sales Leads'",
        url="https://hbr.org/2011/03/the-short-life-of-online-sales-leads",
        year=2011,
        patterns=["lead_response", "quote_followup"],
        scope="global",
    ),
    # ---- WhatsApp / channel reach (SA) ----------------------------------------
    dict(
        metric="WhatsApp adoption among SA internet users",
        value="~94% of SA internet users use WhatsApp — the country's most-used platform",
        unit="% of internet users aged 16+",
        source="DataReportal / We Are Social, Digital 2025: South Africa",
        url="https://datareportal.com/reports/digital-2025-south-africa",
        year=2025,
        patterns=["maintenance_intake", "lead_response", "scheduling",
                  "doc_collection", "review_requests"],
        scope="ZA",
    ),
    dict(
        metric="SA internet penetration",
        value="50.8 million internet users; 78.9% of the population online",
        unit="users / % penetration, Jan 2025",
        source="DataReportal / We Are Social, Digital 2025: South Africa",
        url="https://datareportal.com/reports/digital-2025-south-africa",
        year=2025,
        patterns=["lead_response", "maintenance_intake"],
        scope="ZA",
    ),
    dict(
        metric="Daily business messaging volume on Meta platforms",
        value="600 million chats between people and businesses every day across WhatsApp, Messenger and Instagram",
        unit="conversations/day",
        source="Meta, reported by TechCrunch",
        url="https://techcrunch.com/2023/10/26/meta-says-users-and-businesses-have-600-million-chats-on-its-platforms-every-day/",
        year=2023,
        patterns=["maintenance_intake", "lead_response"],
        scope="global",
    ),
    # ---- Scheduling / no-shows -------------------------------------------------
    dict(
        metric="Effect of appointment reminders on no-shows",
        value="34% weighted mean relative reduction in non-attendance (SMS/phone reminders, systematic review)",
        unit="% relative reduction",
        source="Hasvold & Wootton, Journal of Telemedicine and Telecare (systematic review, 29 studies)",
        url="https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3188816/",
        year=2011,
        patterns=["scheduling"],
        scope="global",
    ),
    dict(
        metric="A/B-tested reminder message wording vs no-show rate",
        value="best-performing reminder cut no-shows to 14.2% vs 21.1% control",
        unit="% no-show rate",
        source="Systematic A/B testing of digital messaging, NPJ Digital Medicine (via PubMed Central)",
        url="https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7310733/",
        year=2020,
        patterns=["scheduling"],
        scope="global",
    ),
    # ---- Data capture / report drafting -----------------------------------------
    dict(
        metric="Spreadsheet / manual-cell error rates",
        value="cell error rates of ~1-2% are typical in human data work, and human checkers miss roughly half of seeded errors",
        unit="% of cells / % of errors caught",
        source="Panko, 'Thinking is Bad: Implications of Human Error Research for Spreadsheet Research and Practice'",
        url="https://arxiv.org/pdf/0801.3114",
        year=2008,
        patterns=["data_capture", "report_drafting"],
        scope="global",
    ),
    # ---- Payroll ------------------------------------------------------------------
    dict(
        metric="Payroll error frequency and cost (US firms)",
        value="~1 in 5 payroll runs contains errors; average cost ~$291 per error; ~15 corrections per pay period",
        unit="error rate / USD per error",
        source="Ernst & Young, 'Cost and Risks Due to Payroll Errors' study",
        url="https://eyquest.com/files/Cost_and_Risks_Due_to_Payroll_Errors_2022_Final.pdf",
        year=2022,
        patterns=["payroll_processing"],
        scope="global",
    ),
    # ---- Reviews --------------------------------------------------------------------
    dict(
        metric="Consumers who act when asked for a review",
        value="78% of consumers were asked for a review in the past year, and 83% of those asked went on to leave one",
        unit="% of consumers surveyed",
        source="BrightLocal, Local Consumer Review Survey",
        url="https://www.brightlocal.com/research/local-consumer-review-survey/",
        year=2026,
        patterns=["review_requests"],
        scope="global",
    ),
    dict(
        metric="Consumers who read online reviews for local businesses",
        value="only 4% of consumers say they 'never' read online business reviews",
        unit="% of consumers surveyed",
        source="BrightLocal, Local Consumer Review Survey",
        url="https://www.brightlocal.com/research/local-consumer-review-survey/",
        year=2026,
        patterns=["review_requests"],
        scope="global",
    ),
    # ---- Context (no specific pattern) ------------------------------------------------
    dict(
        metric="SME contribution to South African GDP",
        value="~40%",
        unit="% of GDP",
        source="UNDP South Africa, 'Unlocking SME Finance in South Africa' policy brief",
        url="https://www.undp.org/sites/g/files/zskgke326/files/2024-05/policy_brief_3-_2024_-_unlocking_small_and_medium_enterprises_smes_finance_in_south_africa_-_final.pdf",
        year=2024,
        patterns=[],  # general framing fact, not tied to one opportunity
        scope="ZA",
    ),
]

_SCOPE_LABEL = {"ZA": "SA benchmark", "global": "Global benchmark"}


def _format_claim(b):
    """One rendered claim line: scope label, fact, then source + year + URL.

    Phrasing rule: claims describe published benchmarks, never the customer's
    own cohort — the scope label makes that explicit.
    """
    return "[{label}] {metric}: {value} — {source}, {year}. {url}".format(
        label=_SCOPE_LABEL.get(b["scope"], b["scope"]),
        metric=b["metric"],
        value=b["value"],
        source=b["source"],
        year=b["year"],
        url=b["url"],
    )


def get_claims(pattern_key):
    """Return formatted, source-attributed claim strings for a pattern key.

    SA-scoped facts are listed first. Unknown/NEVER-gated keys return [].
    """
    hits = [b for b in BENCHMARKS if pattern_key in b["patterns"]]
    hits.sort(key=lambda b: (b["scope"] != "ZA", -b["year"]))
    return [_format_claim(b) for b in hits]


def get_context_claims():
    """Benchmarks not tied to a pattern (general report framing)."""
    return [_format_claim(b) for b in BENCHMARKS if not b["patterns"]]


def coverage():
    """Summary dict: per-pattern claim counts, scope mix, uncovered patterns."""
    per_pattern = {k: len(get_claims(k)) for k in KNOWN_PATTERNS}
    return dict(
        total_facts=len(BENCHMARKS),
        za_facts=sum(1 for b in BENCHMARKS if b["scope"] == "ZA"),
        global_facts=sum(1 for b in BENCHMARKS if b["scope"] == "global"),
        context_facts=sum(1 for b in BENCHMARKS if not b["patterns"]),
        per_pattern=per_pattern,
        uncovered=[k for k, n in per_pattern.items() if n == 0],
        year_range=(min(b["year"] for b in BENCHMARKS),
                    max(b["year"] for b in BENCHMARKS)),
    )


def _self_test():
    required = ("metric", "value", "unit", "source", "url", "year", "patterns", "scope")
    for b in BENCHMARKS:
        for key in required:
            assert key in b, "missing %r in %r" % (key, b["metric"])
        assert b["scope"] in ("ZA", "global"), b["metric"]
        assert b["url"].startswith("https://"), b["metric"]
        assert isinstance(b["year"], int) and 2000 <= b["year"] <= 2026, b["metric"]
        for p in b["patterns"]:
            assert p in KNOWN_PATTERNS, "unknown pattern %r on %r" % (p, b["metric"])

    cov = coverage()
    assert not cov["uncovered"], "patterns without claims: %s" % cov["uncovered"]

    print("ORBIT benchmark layer — self-test")
    print("=" * 78)
    for key in KNOWN_PATTERNS:
        claims = get_claims(key)
        print("\n%s (%d claim%s)" % (key, len(claims), "" if len(claims) == 1 else "s"))
        for c in claims:
            print("  * " + c)
    ctx = get_context_claims()
    if ctx:
        print("\ngeneral context (%d)" % len(ctx))
        for c in ctx:
            print("  * " + c)
    print("\ncoverage:", {k: v for k, v in cov.items() if k != "per_pattern"})
    print("per-pattern:", cov["per_pattern"])
    print("\nOK — %d facts, all %d automatable patterns covered."
          % (cov["total_facts"], len(KNOWN_PATTERNS)))


if __name__ == "__main__":
    _self_test()
