"""AI Automation Scan — web app.
Companies complete a guided AI-usage audit; the hardened engine scores it and
returns their report (on-screen + PDF). Run: python3 webapp.py  → port 8000.
"""
import os, uuid, html as _html
from flask import Flask, request, jsonify, send_file, Response
from engine import BusinessInput, ProcessInput, Range, score_business
from report import render_html, render_pdf

app = Flask(__name__)
SCANS = {}
OUT = "/tmp/scans"
os.makedirs(OUT, exist_ok=True)

# friendly audit catalog: (key, label, pattern)
CATALOG = [
    ("arrears",   "Chasing late payments / arrears", "arrears_chasing"),
    ("invoices",  "Chasing unpaid invoices", "invoice_chasing"),
    ("leads",     "Responding to new leads / enquiries", "lead_response"),
    ("quotes",    "Following up on quotes sent", "quote_followup"),
    ("capture",   "Typing invoices / data into accounting or systems", "data_capture"),
    ("reports",   "Writing recurring reports / statements for clients", "report_drafting"),
    ("schedule",  "Scheduling appointments, jobs or viewings", "scheduling"),
    ("docs",      "Collecting documents from clients (FICA / onboarding)", "doc_collection"),
    ("renewals",  "Tracking contract / lease renewals", "renewal_tracking"),
    ("reviews",   "Asking happy customers for reviews", "review_requests"),
    ("maint",     "Receiving & dispatching maintenance / service requests", "maintenance_intake"),
    ("payroll",   "Payroll admin", "payroll_processing"),
]
REGULATED = [
    ("trust_payments",   "We release payments from a trust account"),
    ("tenant_selection", "We make final tenant / applicant selections"),
    ("legal_escalation", "We escalate debtors to legal (letters of demand)"),
    ("statutory_filing", "We do SARS / statutory submissions in-house"),
    ("dispute_handling", "We handle client / tenant disputes"),
]
VOL_BANDS = [("A few (≤20)", 5, 20), ("20–100", 20, 100), ("100–300", 100, 300), ("300+", 300, 900)]
MIN_BANDS = [("2–5 min", 2, 5), ("5–15 min", 5, 15), ("15–30 min", 15, 30), ("30–60 min", 30, 60), ("1–2 hrs", 60, 120)]
ROLES = [("The owner/director", 650), ("A manager", 350), ("A bookkeeper", 220), ("Admin staff", 150)]
REV_BANDS = [("Under R250k", 150_000), ("R250k–R1m", 600_000), ("R1m–R5m", 2_500_000),
             ("R5m–R20m", 10_000_000), ("Over R20m", 30_000_000)]

PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>The AI Automation Scan — free business AI audit</title><style>
:root{--g:#0b3d2e;--a:#c47b27;--bg:#f7f5f0}
*{box-sizing:border-box}body{font-family:Helvetica,Arial,sans-serif;margin:0;background:var(--bg);color:#1a1a1a}
.wrap{max-width:760px;margin:0 auto;padding:24px 16px}
h1{color:var(--g);font-size:clamp(24px,5vw,36px);margin:.2em 0}
.kicker{letter-spacing:2px;text-transform:uppercase;color:var(--a);font-weight:bold;font-size:12px}
.card{background:#fff;border:1px solid #e2dccd;border-radius:12px;padding:20px;margin:14px 0;box-shadow:0 1px 4px rgba(0,0,0,.05)}
button{cursor:pointer;font-size:15px;border-radius:8px;border:1px solid #cbbfa6;background:#fff;padding:10px 14px;margin:4px}
button.primary{background:var(--g);color:#fff;border:none;padding:14px 26px;font-weight:bold;font-size:17px}
button.sel{background:var(--g);color:#fff;border-color:var(--g)}
.pill{display:inline-block;margin:4px;padding:10px 14px;border:1px solid #cbbfa6;border-radius:24px;background:#fff;cursor:pointer;user-select:none}
.pill.sel{background:var(--g);color:#fff;border-color:var(--g)}
input,select{font-size:16px;padding:10px;border:1px solid #cbbfa6;border-radius:8px;width:100%;margin:6px 0}
.small{color:#666;font-size:13px}.money{color:#0b6b3a;font-weight:bold}
.q{font-weight:bold;margin:14px 0 4px}
#bar{height:6px;background:#e2dccd;border-radius:3px;margin:10px 0}#fill{height:6px;background:var(--a);border-radius:3px;width:5%}
.hide{display:none}
.big{font-size:34px;font-weight:bold;color:var(--g)}
table{border-collapse:collapse;width:100%;font-size:14px}th{background:var(--g);color:#fff;text-align:left;padding:8px}
td{border-bottom:1px solid #ddd;padding:8px;vertical-align:top}
a.btn{display:inline-block;background:var(--a);color:#fff;font-weight:bold;padding:14px 26px;border-radius:8px;text-decoration:none;margin-top:10px}
</style></head><body><div class="wrap">
<div class="kicker">The AI Automation Scan</div>
<h1>Find out exactly where AI should work in your business</h1>
<p class="small">A 10-minute audit. You get a report: what to automate, what it's worth in rands, the tools to use — and what NOT to automate. Every figure shows its arithmetic.</p>
<div id="bar"><div id="fill"></div></div>
<div id="app"></div>
</div><script>
const CATALOG=__CATALOG__,REG=__REG__,VOL=__VOL__,MIN=__MIN__,ROLES=__ROLES__,REVS=__REVS__;
let S={name:"",industry:"",staff:10,revenue:REVS[2][1],selected:[],answers:{},regulated:[]};
const app=document.getElementById("app"),fill=document.getElementById("fill");
function esc(s){return s.replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
function step0(){fill.style.width="10%";app.innerHTML=`<div class="card">
 <div class="q">Your business name</div><input id="bn" placeholder="e.g. Bayside Property Group" value="${esc(S.name)}">
 <div class="q">Industry</div><input id="ind" placeholder="e.g. property management" value="${esc(S.industry)}">
 <div class="q">How many people work in the business?</div><input id="st" type="number" min="1" max="5000" value="${S.staff}">
 <div class="q">Monthly revenue (rough band)</div><div id="rev"></div>
 <br><button class="primary" onclick="next0()">Start the audit →</button></div>`;
 const rev=document.getElementById("rev");
 REVS.forEach(([lbl,val])=>{const b=document.createElement("span");b.className="pill"+(S.revenue===val?" sel":"");b.textContent=lbl;
   b.onclick=()=>{S.revenue=val;[...rev.children].forEach(c=>c.classList.remove("sel"));b.classList.add("sel")};rev.appendChild(b)});}
function next0(){S.name=document.getElementById("bn").value||"Your Business";S.industry=document.getElementById("ind").value||"general";
 S.staff=Math.max(1,parseInt(document.getElementById("st").value)||10);step1();}
function step1(){fill.style.width="25%";app.innerHTML=`<div class="card"><div class="q">Which of these eat time in your business? (tap all that apply)</div><div id="cat"></div>
 <div class="q" style="margin-top:18px">And do any of these apply? <span class="small">(we check what should NOT be automated)</span></div><div id="reg"></div>
 <br><button class="primary" onclick="step2(0)">Continue →</button></div>`;
 const cat=document.getElementById("cat");CATALOG.forEach(([k,lbl])=>{const b=document.createElement("span");
  b.className="pill"+(S.selected.includes(k)?" sel":"");b.textContent=lbl;
  b.onclick=()=>{S.selected.includes(k)?S.selected=S.selected.filter(x=>x!==k):S.selected.push(k);b.classList.toggle("sel")};cat.appendChild(b)});
 const reg=document.getElementById("reg");REG.forEach(([k,lbl])=>{const b=document.createElement("span");
  b.className="pill"+(S.regulated.includes(k)?" sel":"");b.textContent=lbl;
  b.onclick=()=>{S.regulated.includes(k)?S.regulated=S.regulated.filter(x=>x!==k):S.regulated.push(k);b.classList.toggle("sel")};reg.appendChild(b)});}
function step2(i){if(i>=S.selected.length)return review();
 const key=S.selected[i],item=CATALOG.find(c=>c[0]===key),a=S.answers[key]||{};
 fill.style.width=(25+60*(i+1)/Math.max(1,S.selected.length))+"%";
 app.innerHTML=`<div class="card"><div class="kicker">${i+1} of ${S.selected.length}</div><h3>${esc(item[1])}</h3>
 <div class="q">How many times a month?</div><div id="v"></div>
 <div class="q">Minutes each, roughly?</div><div id="m"></div>
 <div class="q">Who mostly does it?</div><div id="r"></div>
 <div class="q">Total hours/month it consumes — only if you know <span class="small">(skip if unsure; we'll calculate)</span></div>
 <input id="cl" type="number" min="0" placeholder="leave blank to skip" value="${a.claimed??""}">
 <br><button onclick="step2(${i-1>=0?i-1:0})">← Back</button>
 <button class="primary" onclick="save('${key}',${i})">Next →</button></div>`;
 pills("v",VOL,a.v,x=>a.v=x);pills("m",MIN,a.m,x=>a.m=x);pills("r",ROLES,a.r,x=>a.r=x);S.answers[key]=a;}
function pills(id,opts,cur,set){const el=document.getElementById(id);opts.forEach((o,idx)=>{const b=document.createElement("span");
 b.className="pill"+(cur===idx?" sel":"");b.textContent=o[0];
 b.onclick=()=>{set(idx);[...el.children].forEach(c=>c.classList.remove("sel"));b.classList.add("sel")};el.appendChild(b)});}
function save(key,i){const a=S.answers[key];a.v=a.v??1;a.m=a.m??1;a.r=a.r??3;
 const cl=document.getElementById("cl").value;a.claimed=cl===""?null:parseFloat(cl);step2(i+1);}
function review(){fill.style.width="90%";app.innerHTML=`<div class="card"><h3>Ready.</h3>
 <p>${S.selected.length} processes audited for <b>${esc(S.name)}</b>. The engine will score each one, apply the
 regulatory gates, and price the tools.</p><button class="primary" onclick="run()">Run my scan →</button></div>`;}
async function run(){app.innerHTML=`<div class="card"><h3>Scanning…</h3><p class="small">scoring processes · applying POPIA/legal gates · pricing tool routes · generating your report</p></div>`;
 const procs=S.selected.map(k=>{const c=CATALOG.find(x=>x[0]===k),a=S.answers[k];
  return {name:c[1],pattern:c[2],vlo:VOL[a.v][1],vhi:VOL[a.v][2],tlo:MIN[a.m][1],thi:MIN[a.m][2],rate:ROLES[a.r][1],claimed:a.claimed}});
 const r=await fetch("/api/scan",{method:"POST",headers:{"Content-Type":"application/json"},
  body:JSON.stringify({name:S.name,industry:S.industry,staff:S.staff,revenue:S.revenue,processes:procs,regulated:S.regulated})});
 const d=await r.json();fill.style.width="100%";
 if(d.variant==="NOT_YET"){app.innerHTML=`<div class="card"><h3>Our honest answer: not yet.</h3>
  <p>Nothing you told us clears our bar of R500/month net after tool costs. We don't pad thin reports —
  your PDF explains what we checked and when to come back.</p><a class="btn" href="/report/${d.id}.pdf">Download the report (PDF)</a></div>`;return;}
 let rows=d.items.map((o,i)=>`<tr><td>${i+1}</td><td>${esc(o.name)}${o.gate?` <span class="small">· ${esc(o.gate)}</span>`:""}</td>
  <td class="money">R${o.net.toLocaleString()}/m</td><td>${esc(o.tool)}${o.ours?' <span class="small">(ours — alternatives in report)</span>':''}</td><td>${o.conf}</td></tr>`).join("");
 app.innerHTML=`<div class="card"><div class="kicker">Your scorecard</div>
  <div class="big">R${d.expected.toLocaleString()}/month</div>
  <p>on the table (conservative: <b>R${d.conservative.toLocaleString()}/m</b>) · tools to run it all: R${d.toolcost.toLocaleString()}/m</p>
  <table><tr><th>#</th><th>Automation</th><th>Net value</th><th>Recommended route</th><th>Conf.</th></tr>${rows}</table>
  ${d.blocked.length?`<div class="q">We are telling you NOT to automate:</div><ul>${d.blocked.map(b=>`<li><b>${esc(b[0])}</b> — ${esc(b[1])}</li>`).join("")}</ul>`:""}
  <a class="btn" href="/report/${d.id}.pdf">Download the full report (PDF)</a>
  <p class="small">Every figure traces to your answers. Flagged inconsistencies are shown in the PDF, not hidden.</p></div>`;}
step0();
</script></body></html>"""


@app.route("/")
def index():
    import json
    here = os.path.dirname(os.path.abspath(__file__))
    cosmic = os.path.join(here, "page.html")
    page = open(cosmic, encoding="utf-8").read() if os.path.exists(cosmic) else PAGE
    for token, data in [("__CATALOG__", CATALOG), ("__REG__", REGULATED), ("__VOL__", VOL_BANDS),
                        ("__MIN__", MIN_BANDS), ("__ROLES__", ROLES), ("__REVS__", REV_BANDS)]:
        page = page.replace(token, json.dumps(data))
    return Response(page, mimetype="text/html")


def _num(v, lo=0.0, hi=10_000_000.0):
    """Coerce to a sane, finite, clamped float; raise ValueError otherwise."""
    x = float(v)
    if x != x or x in (float("inf"), float("-inf")):
        raise ValueError("non-finite number")
    return min(hi, max(lo, x))


@app.route("/api/scan", methods=["POST"])
def api_scan():
    d = request.get_json(force=True, silent=True)
    if not isinstance(d, dict):
        return jsonify(error="body must be a JSON object"), 400
    plist = d.get("processes", [])
    if not isinstance(plist, list):
        return jsonify(error="processes must be a list"), 400
    procs = []
    try:
        for p in plist:
            if not isinstance(p, dict):
                return jsonify(error="each process must be an object"), 400
            for k in ("name", "pattern", "vlo", "vhi", "tlo", "thi", "rate"):
                if k not in p:
                    return jsonify(error=f"process missing field '{k}'"), 400
            claimed = p.get("claimed")
            claimed = None if claimed in (None, "") else _num(claimed, 0, 100_000)
            procs.append(ProcessInput(
                name=str(p["name"])[:80], pattern=str(p["pattern"])[:40],
                volume_pm=Range(_num(p["vlo"]), _num(p["vhi"])),
                unit_time_min=Range(_num(p["tlo"], 0, 100_000), _num(p["thi"], 0, 100_000)),
                role_rate_ph=_num(p["rate"], 0, 100_000),
                evidence_count=2 if claimed is not None else 1,
                claimed_total_hpm=claimed))
    except (ValueError, TypeError) as e:
        return jsonify(error=f"invalid numeric value: {e}"), 400
    reg_labels = dict((k, lbl) for k, lbl in REGULATED)
    for k in d.get("regulated", []):
        if k in reg_labels:
            procs.append(ProcessInput(name=reg_labels[k], pattern=k,
                                      volume_pm=Range(10, 50), unit_time_min=Range(10, 30),
                                      role_rate_ph=350, evidence_count=2))
    try:
        staff = int(_num(d.get("staff", 10), 1, 100_000))
        revenue = _num(d.get("revenue", 0), 0, 10_000_000_000.0)
    except (ValueError, TypeError) as e:
        return jsonify(error=f"invalid staff/revenue: {e}"), 400
    biz = BusinessInput(name=str(d.get("name", "Your Business"))[:80],
                        industry=str(d.get("industry", "general"))[:60],
                        staff=staff, monthly_revenue=revenue,
                        processes=procs)
    res = score_business(biz)
    sid = uuid.uuid4().hex[:12]
    pdf_path = os.path.join(OUT, f"{sid}.pdf")
    render_pdf(res, pdf_path)
    SCANS[sid] = pdf_path
    return jsonify(dict(
        id=sid, variant=res.report_variant,
        expected=round(res.expected_total), conservative=round(res.conservative_total),
        toolcost=round(res.tool_cost_total),
        items=[dict(name=o.process.name, net=round(o.net_r.mid), tool=o.tool_name,
                    ours=o.tool_ours, conf=o.confidence, gate=o.gate_note) for o in res.recommended],
        blocked=[(p.name, reason) for p, reason in res.excluded]))


@app.route("/report/<sid>.pdf")
def report_pdf(sid):
    # disk fallback so any gunicorn worker can serve any scan's PDF
    if not (sid.isalnum() and len(sid) <= 32):
        return "Invalid report id.", 404
    path = SCANS.get(sid) or os.path.join(OUT, f"{sid}.pdf")
    if not os.path.exists(path):
        return "Report expired — run the scan again.", 404
    return send_file(path, mimetype="application/pdf",
                     download_name="AI-Automation-Scan-Report.pdf")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
