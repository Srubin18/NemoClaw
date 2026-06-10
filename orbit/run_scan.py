"""Run one real scan through the engine and emit the report PDF."""
from engine import BusinessInput, ProcessInput, Range, score_business
from report import render_pdf

# Demo input: a realistic SA property management business (fictional, illustrative)
biz = BusinessInput(
    name="DEMO — Bayside Property Group (Pty) Ltd",
    industry="Property management — Durban North",
    staff=28,
    monthly_revenue=8_900_000.0,
    processes=[
        ProcessInput("Maintenance request intake & dispatch", "maintenance_intake",
                     Range(200, 280), Range(8, 12), 150, evidence_count=2, claimed_total_hpm=40),
        ProcessInput("Rent arrears chasing", "arrears_chasing",
                     Range(140, 180), Range(15, 25), 150, evidence_count=2, claimed_total_hpm=55),
        ProcessInput("Owner statement narratives", "report_drafting",
                     Range(380, 420), Range(3, 5), 350, evidence_count=2, claimed_total_hpm=26),
        ProcessInput("New-lead response & qualification", "lead_response",
                     Range(70, 110), Range(10, 20), 220, evidence_count=1),
        ProcessInput("Supplier invoice capture into Xero", "data_capture",
                     Range(380, 460), Range(3, 6), 150, evidence_count=2, claimed_total_hpm=30),
        ProcessInput("Lease renewal tracking", "renewal_tracking",
                     Range(45, 60), Range(10, 15), 220, evidence_count=1),
        ProcessInput("Inspection report assembly", "report_drafting",
                     Range(60, 80), Range(60, 100), 220, evidence_count=1, claimed_total_hpm=400),  # owner over-claims
        ProcessInput("FICA document chasing", "doc_collection",
                     Range(25, 40), Range(15, 25), 150, evidence_count=1),
        ProcessInput("Trust account payment releases", "trust_payments",
                     Range(400, 500), Range(2, 4), 350, evidence_count=2),
        ProcessInput("Final tenant selection", "tenant_selection",
                     Range(60, 90), Range(20, 40), 350, evidence_count=2),
        ProcessInput("Legal arrears escalation (day 8+)", "legal_escalation",
                     Range(15, 25), Range(30, 60), 350, evidence_count=1),
        ProcessInput("Google review requests", "review_requests",
                     Range(8, 15), Range(5, 10), 150, evidence_count=1),
    ],
)

res = score_business(biz)
print(f"Variant: {res.report_variant}")
print(f"Recommended: {len(res.recommended)} | Parked: {len(res.parked)} | Blocked: {len(res.excluded)}")
print(f"Expected R{res.expected_total:,.0f}/m | Conservative R{res.conservative_total:,.0f}/m")
for o in res.recommended:
    flag = " ⚑" + o.flags[0][:40] if o.flags else ""
    print(f"  - {o.process.name}: R{o.net_r.mid:,.0f}/m net [conf {o.confidence}] via {o.tool_name}{flag}")
path = render_pdf(res, "Bayside-DEMO-engine-generated-report.pdf")
print("PDF written:", path)
