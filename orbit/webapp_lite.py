"""ORBIT webapp — LITE edition. Zero dependencies: pure Python standard library.
No pip, no flask, no weasyprint. Run:  python3 webapp_lite.py   (or on Windows:  py webapp_lite.py)
Then open  http://localhost:8000  in your browser.
The report opens as a print-ready page (use your browser's Print > Save as PDF).
"""
import json, os, uuid, webbrowser, threading
from http.server import HTTPServer, BaseHTTPRequestHandler

from engine import BusinessInput, ProcessInput, Range, score_business
from report import render_html
from webapp import CATALOG, REGULATED, VOL_BANDS, MIN_BANDS, ROLES, REV_BANDS

REPORTS = {}


def landing_page():
    here = os.path.dirname(os.path.abspath(__file__))
    page = open(os.path.join(here, "page.html"), encoding="utf-8").read()
    for token, data in [("__CATALOG__", CATALOG), ("__REG__", REGULATED), ("__VOL__", VOL_BANDS),
                        ("__MIN__", MIN_BANDS), ("__ROLES__", ROLES), ("__REVS__", REV_BANDS)]:
        page = page.replace(token, json.dumps(data))
    return page


def _num(v, lo=0.0, hi=10_000_000.0):
    x = float(v)
    if x != x or x in (float("inf"), float("-inf")):
        raise ValueError("non-finite")
    return min(hi, max(lo, x))


def do_scan(d):
    procs = []
    for p in d.get("processes", []):
        claimed = p.get("claimed")
        claimed = None if claimed in (None, "") else _num(claimed, 0, 100_000)
        procs.append(ProcessInput(
            name=str(p["name"])[:80], pattern=str(p["pattern"])[:40],
            volume_pm=Range(_num(p["vlo"]), _num(p["vhi"])),
            unit_time_min=Range(_num(p["tlo"], 0, 100_000), _num(p["thi"], 0, 100_000)),
            role_rate_ph=_num(p["rate"], 0, 100_000),
            evidence_count=2 if claimed is not None else 1,
            claimed_total_hpm=claimed))
    reg_labels = dict(REGULATED)
    for k in d.get("regulated", []):
        if k in reg_labels:
            procs.append(ProcessInput(name=reg_labels[k], pattern=k,
                                      volume_pm=Range(10, 50), unit_time_min=Range(10, 30),
                                      role_rate_ph=350, evidence_count=2))
    biz = BusinessInput(name=str(d.get("name", "Your Business"))[:80],
                        industry=str(d.get("industry", "general"))[:60],
                        staff=max(1, int(_num(d.get("staff", 10), 1, 100_000))),
                        monthly_revenue=_num(d.get("revenue", 0), 0, 10_000_000_000.0),
                        processes=procs)
    res = score_business(biz)
    sid = uuid.uuid4().hex[:12]
    html, _ = render_html(res)
    REPORTS[sid] = html
    return dict(
        id=sid, variant=res.report_variant,
        expected=round(res.expected_total), conservative=round(res.conservative_total),
        toolcost=round(res.tool_cost_total),
        items=[dict(name=o.process.name, net=round(o.net_r.mid), tool=o.tool_name,
                    ours=o.tool_ours, conf=o.confidence, gate=o.gate_note) for o in res.recommended],
        blocked=[(p.name, reason) for p, reason in res.excluded])


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        print("  •", self.address_string(), fmt % args)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            return self._send(200, landing_page())
        if self.path.startswith("/report/"):
            sid = self.path.split("/")[-1].replace(".pdf", "")
            html = REPORTS.get(sid)
            if html and sid.isalnum():
                tip = ("<div style='position:fixed;top:0;left:0;right:0;background:#0b3d2e;color:#fff;"
                       "padding:8px;text-align:center;font-family:sans-serif;font-size:13px' class='noprint'>"
                       "This is your report — press Ctrl+P (Cmd+P on Mac) and choose “Save as PDF”."
                       "<style>@media print{.noprint{display:none}}</style></div>")
                return self._send(200, tip + html)
            return self._send(404, "Report expired — run the scan again.")
        return self._send(404, "Not found")

    def do_POST(self):
        if self.path == "/api/scan":
            try:
                n = int(self.headers.get("Content-Length", 0))
                d = json.loads(self.rfile.read(n))
                return self._send(200, json.dumps(do_scan(d)), "application/json")
            except Exception as e:
                return self._send(400, json.dumps({"error": str(e)}), "application/json")
        return self._send(404, "Not found")


if __name__ == "__main__":
    port = 8000
    srv = HTTPServer(("0.0.0.0", port), Handler)
    url = f"http://localhost:{port}"
    print("=" * 52)
    print("  ORBIT is running.")
    print(f"  Open this in your browser:  {url}")
    print("  (Press Ctrl+C here to stop the server)")
    print("=" * 52)
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()  # auto-open the browser
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
