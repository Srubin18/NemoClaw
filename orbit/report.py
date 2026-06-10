"""Report generator: ScanResult -> HTML (and PDF via weasyprint).
Every rand figure printed is registered in a ledger; the numeral lint verifies
no number appears in the report that the engine didn't compute.

Design system (ORBIT brand, matches the webapp):
  deep navy #0c1228 / #070b18, gold #f0c36b, teal #5eead4, dim #9aa0b5.
Weasyprint-compatible CSS only: tables and block layout, named @page for the
full-bleed dark cover, inline SVG for the bar chart and the orbit mark.
"""
import re
from engine import ScanResult, NEVER

CSS = """
 body{font-family:Helvetica,Arial,sans-serif;color:#232636;font-size:9.5pt;line-height:1.5}
 @page{size:A4;margin:17mm 15mm 20mm;
  @bottom-left{content:"ORBIT \\2014  AI Automation Scan \\00b7 Confidential";
   font-size:6.8pt;color:#9aa0b5;letter-spacing:1pt;text-transform:uppercase}
  @bottom-right{content:counter(page) " of " counter(pages);font-size:7pt;color:#9aa0b5}}
 @page cover{size:A4;margin:0;
  background:linear-gradient(155deg,#1a2547 0%,#0c1228 52%,#070b18 100%);
  @bottom-left{content:none}
  @bottom-right{content:none}}

 /* ---- cover ---- */
 .cover{page:cover;page-break-after:always;height:297mm;box-sizing:border-box;
  padding:22mm 20mm;color:#e8e6f0}
 .brand{font-size:13pt;letter-spacing:7pt;color:#f0c36b;font-weight:bold}
 .product{font-size:8pt;letter-spacing:3.5pt;color:#5eead4;text-transform:uppercase;margin-top:1.5mm}
 .cover h1{font-size:26pt;color:#fff;margin:9mm 0 2mm;line-height:1.15;font-weight:bold}
 .cover .meta{color:#9aa0b5;font-size:9.5pt;margin:0 0 4mm}
 .orbitline{margin:6mm 0 2mm}
 .cardrow{width:100%;border-collapse:separate;border-spacing:0;margin:6mm 0 0}
 .cardrow td{vertical-align:top;width:50%;padding:0 2mm 0 0}
 .cardrow td+td{padding:0 0 0 2mm}
 .card{background:#121a38;border:1pt solid #283461;border-radius:3mm;padding:5.5mm 6mm}
 .card .lbl{font-size:7.2pt;letter-spacing:2pt;text-transform:uppercase;color:#5eead4;font-weight:bold}
 .card .num{font-size:23pt;font-weight:bold;color:#f0c36b;margin:1.5mm 0 1mm}
 .card .sub{font-size:8pt;color:#9aa0b5;line-height:1.45}
 .coverfoot{margin-top:11mm;border-top:.6pt solid #283461;padding-top:4mm;
  font-size:8pt;color:#9aa0b5;line-height:1.6}
 .goldtxt{color:#f0c36b;font-weight:bold}
 .tealtxt{color:#5eead4;font-weight:bold}

 /* ---- interior typography ---- */
 .page{page-break-after:always}.page:last-child{page-break-after:avoid}
 h1{font-size:20pt;color:#0c1228;margin:0 0 2mm}
 h2{font-size:14.5pt;color:#0c1228;margin:0 0 2.5mm;border-bottom:2pt solid #f0c36b;
  padding-bottom:1.2mm;letter-spacing:.3pt}
 h3{font-size:11pt;color:#0c1228;margin:5mm 0 1.5mm}
 .kicker{font-size:7.5pt;letter-spacing:2.5pt;text-transform:uppercase;color:#b07d2b;font-weight:bold}
 .small{font-size:8.2pt;color:#5b6072}
 .money{color:#0f766e;font-weight:bold}
 .big{font-size:19pt;font-weight:bold;color:#0c1228}

 /* ---- tables ---- */
 table{border-collapse:collapse;width:100%;margin:2mm 0;font-size:9.2pt}
 th{background:#0c1228;color:#f0c36b;text-align:left;padding:2mm 2.5mm;
  font-size:8pt;letter-spacing:1pt;text-transform:uppercase}
 td{border-bottom:.5pt solid #d9dce8;padding:1.8mm 2.5mm;vertical-align:top}
 tr{page-break-inside:avoid}
 tr.alt td{background:#f6f7fb}

 /* ---- badges / boxes ---- */
 .tag{display:inline-block;font-size:7.5pt;font-weight:bold;padding:.6mm 2.2mm;
  border-radius:1.5mm;color:#fff;letter-spacing:.5pt}
 .A{background:#0f766e}.B{background:#b07d2b}.C{background:#6b7280}
 .box{border:1pt solid #d9c89a;background:#fdf9ef;padding:3mm 3.5mm;margin:2.5mm 0;
  border-radius:2mm;page-break-inside:avoid}
 .nobox{border:1pt solid #e3b4b4;border-left:4pt solid #b91c1c;background:#fdf3f3;
  padding:3mm 3.5mm;margin:2.5mm 0;border-radius:2mm;page-break-inside:avoid}
 .notag{display:inline-block;font-size:7pt;font-weight:bold;letter-spacing:1.5pt;
  color:#fff;background:#b91c1c;padding:.6mm 2.2mm;border-radius:1.5mm;
  text-transform:uppercase;margin-right:2mm}
 .flag{background:#fff7e8;border:1pt solid #ecd3a0;border-left:3pt solid #d09a3e;
  border-radius:1.5mm;padding:1.8mm 2.5mm;margin:1.5mm 0;font-size:8.2pt;
  color:#6b4f17;page-break-inside:avoid}
 .opp{border:1pt solid #d9dce8;border-left:3.5pt solid #f0c36b;border-radius:2mm;
  padding:3mm 4mm 2.5mm;margin:0 0 4mm;page-break-inside:avoid;background:#fff}
 .opp h3{margin:0 0 1.5mm}
 .opp table{margin:1mm 0}

 /* ---- how-to-read strip ---- */
 .howto{width:100%;border-collapse:separate;border-spacing:0;margin:2mm 0 3.5mm}
 .howto td{width:25%;border:none;padding:0 1.5mm 0 0;vertical-align:top}
 .howto td+td{padding-left:1.5mm}
 .howcell{background:#f2f4fa;border:1pt solid #d9dce8;border-top:2.5pt solid #5eead4;
  border-radius:2mm;padding:2mm 2.6mm;font-size:7.6pt;color:#3a4060;line-height:1.38;height:100%}
 .howcell b{display:block;color:#0c1228;font-size:8pt;margin-bottom:.7mm}

 /* ---- chart ---- */
 .chartwrap{border:1pt solid #d9dce8;border-radius:2mm;padding:3mm 4mm 1.5mm;
  margin:2.5mm 0;background:#fbfcfe;page-break-inside:avoid}
"""

_CONF_FILL = {"A": "#0f766e", "B": "#c4923a", "C": "#8a8fa3"}


class Ledger:
    def __init__(self):
        self.values = set()
    def adopt(self, text: str) -> str:
        """Engine-authored strings carry engine-computed figures; ledger them."""
        self.values.update(re.findall(r"R[\d,]+\b", text))
        return text
    def r(self, x: float) -> str:
        s = f"R{x:,.0f}"
        self.values.add(s)
        return s
    def h(self, x: float) -> str:
        return f"{x:,.1f} h/m"


def _u(s) -> str:
    """Escape user-supplied text (business/process names) for HTML."""
    return (str(s).replace('&', '&amp;').replace('<', '&lt;')
            .replace('>', '&gt;').replace('"', '&quot;'))


def _esc(s: str) -> str:
    """Escape for SVG text nodes only (main HTML stays verbatim, as before)."""
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _orbit_mark(size=46, ink="#5eead4", planet="#f0c36b"):
    """Decorative ORBIT mark: two rings + a gold planet. No numerals with R."""
    c = size / 2
    return (f"<svg width='{size}' height='{size}' viewBox='0 0 {size} {size}' "
            f"xmlns='http://www.w3.org/2000/svg'>"
            f"<circle cx='{c}' cy='{c}' r='{c - 2}' fill='none' stroke='{ink}' "
            f"stroke-width='1' opacity='0.55'/>"
            f"<circle cx='{c}' cy='{c}' r='{c - 9}' fill='none' stroke='{ink}' "
            f"stroke-width='0.8' opacity='0.3'/>"
            f"<circle cx='{c}' cy='{c}' r='4' fill='{planet}'/>"
            f"<circle cx='{size - 6}' cy='{c}' r='2.2' fill='{ink}'/>"
            f"</svg>")


def _cover_rings():
    """Wide decorative orbit-path band for the cover."""
    return ("<svg width='100%' height='34' viewBox='0 0 700 34' "
            "xmlns='http://www.w3.org/2000/svg'>"
            "<ellipse cx='350' cy='17' rx='340' ry='12' fill='none' "
            "stroke='#283461' stroke-width='1'/>"
            "<ellipse cx='350' cy='17' rx='250' ry='8' fill='none' "
            "stroke='#5eead4' stroke-width='0.7' opacity='0.45'/>"
            "<circle cx='100' cy='12' r='3.5' fill='#f0c36b'/>"
            "<circle cx='600' cy='23' r='2.5' fill='#5eead4'/>"
            "</svg>")


def _bar_chart(L: "Ledger", recommended) -> str:
    """Inline-SVG horizontal bar chart of recommended opportunities by net R/m.
    Bars sized from engine values; rand labels registered through the Ledger."""
    vals = [max(0.0, o.net_r.mid) for o in recommended]
    maxv = max(vals) if vals else 0.0
    if maxv <= 0:
        return ""
    W, ROW, LBL, VAL = 700, 30, 252, 92
    H = ROW * len(recommended) + 6
    span = W - LBL - VAL
    out = [f"<svg width='100%' viewBox='0 0 {W} {H}' "
           f"xmlns='http://www.w3.org/2000/svg' "
           f"font-family='Helvetica,Arial,sans-serif'>"]
    # faint baseline grid
    out.append(f"<line x1='{LBL}' y1='0' x2='{LBL}' y2='{H}' "
               f"stroke='#d9dce8' stroke-width='1'/>")
    for i, (o, v) in enumerate(zip(recommended, vals)):
        y = i * ROW
        name = _u(o.process.name)
        if len(name) > 36:
            name = name[:35] + "…"
        bw = max(3.0, span * (v / maxv))
        fill = _CONF_FILL.get(o.confidence, "#8a8fa3")
        out.append(f"<text x='{LBL - 10}' y='{y + 18}' text-anchor='end' "
                   f"font-size='10.5' fill='#3a4060'>{_esc(name)}</text>")
        out.append(f"<rect x='{LBL}' y='{y + 6}' width='{bw:.1f}' height='16' "
                   f"rx='3' fill='{fill}'/>")
        out.append(f"<rect x='{LBL}' y='{y + 6}' width='{bw:.1f}' height='7' "
                   f"rx='3' fill='#ffffff' opacity='0.12'/>")
        out.append(f"<text x='{LBL + bw + 7:.1f}' y='{y + 18}' font-size='10.5' "
                   f"font-weight='bold' fill='#0c1228'>{L.r(o.net_r.mid)}/m</text>")
    out.append("</svg>")
    return "".join(out)


def _cover(p, L, res, price_date, headline, sub):
    b = res.business
    p("<div class='cover'>")
    p("<table style='width:100%;border-collapse:collapse'><tr>"
      f"<td style='border:none;padding:0;width:14mm'>{_orbit_mark()}</td>"
      "<td style='border:none;padding:0 0 0 4mm;vertical-align:middle'>"
      "<div class='brand'>ORBIT</div>"
      "<div class='product'>AI Automation Scan</div></td></tr></table>")
    p(f"<h1>{_u(b.name)}</h1>")
    p(f"<p class='meta'>{_u(b.industry)} &middot; {b.staff} staff &middot; "
      f"prices as at {price_date}, valid 90 days</p>")
    p(f"<div class='orbitline'>{_cover_rings()}</div>")
    p(f"<div style='font-size:14pt;color:#fff;margin:4mm 0 1mm;font-weight:bold'>{headline}</div>")
    p(f"<div style='font-size:9.5pt;color:#9aa0b5;margin-bottom:2mm'>{sub}</div>")


def _how_to_read(p, L):
    p("<div class='kicker'>How to read this report</div>")
    p("<table class='howto'><tr>")
    p("<td><div class='howcell'><b>Ranges, not promises</b>"
      "All values are ranges anchored to your stated volumes and times. "
      "The maths is shown per item &mdash; check it.</div></td>")
    p("<td><div class='howcell'><b>Confidence grades</b>"
      "<span class='tag A'>A</span> corroborated &middot; "
      "<span class='tag B'>B</span> single-source &middot; "
      "<span class='tag C'>C</span> wide or flagged. Grades cap how hard "
      "you should lean on a number.</div></td>")
    p(f"<td><div class='howcell'><b>The viability bar</b>"
      f"Only items clearing {L.r(500)}/m net after tool costs and at least "
      f"2 saved hours/month are recommended.</div></td>")
    p("<td><div class='howcell'><b>&#9888; Evidence flags</b>"
      "Where your claimed totals disagreed with volume &times; unit-time, "
      "we used the conservative bound and flagged it.</div></td>")
    p("</tr></table>")


def render_html(res: ScanResult, price_date: str = "10 June 2026"):
    L = Ledger()
    b = res.business
    rows = []
    p = rows.append
    p(f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>")

    # ---- NOT_YET variant: branded cover + honest single page -----------------
    if res.report_variant == "NOT_YET":
        _cover(p, L, res, price_date,
               "Our honest finding: not yet.",
               "Nothing currently clears the viability bar &mdash; and we don't pad thin reports.")
        p("<div class='coverfoot'>This outcome is the product working as designed. "
          "Inside: every process we checked, why it didn't clear the bar, and the "
          "triggers that should bring you back.</div>")
        p("</div>")  # /cover
        p("<div class='page'>")
        p("<h2>Our honest finding: not yet</h2>")
        p("<div class='box'>Nothing in your business currently clears our bar of "
          f"{L.r(500)}/month net or 2 saved hours/month after tool costs. Automating below that bar "
          "costs more attention than it returns. Below: what we checked, and the triggers that should bring you back.</div>")
        p("<table><tr><th>Checked</th><th>Why it didn't clear the bar</th></tr>")
        shade = 0
        for proc, reason in list(res.parked) + list(res.excluded):
            cls = " class='alt'" if shade % 2 else ""
            p(f"<tr{cls}><td>{_u(proc.name)}</td><td>{L.adopt(reason)}</td></tr>")
            shade += 1
        p("</table><p class='small'>No charge applies to a Not-Yet outcome beyond the scan fee; this page is the product working as designed — we don't pad thin reports.</p></div>")
        p("</body></html>")
        return "".join(rows), L

    # ---- FULL variant ---------------------------------------------------------
    n_a = sum(1 for o in res.recommended if o.confidence == "A")
    n_b = sum(1 for o in res.recommended if o.confidence == "B")
    n_c = sum(1 for o in res.recommended if o.confidence == "C")

    # cover with big scorecard numbers
    _cover(p, L, res, price_date,
           f"{len(res.recommended)} automations recommended. "
           f"{len(res.excluded)} processes deliberately kept human.",
           "Every figure below is engine-computed, range-bounded and shown with its working.")
    p("<table class='cardrow'><tr>")
    p("<td><div class='card'><div class='lbl'>Money on the table</div>"
      f"<div class='num'>{L.r(res.expected_total)}/m</div>"
      f"<div class='sub'>expected net, after tool costs &middot; conservative case "
      f"<span class='tealtxt'>{L.r(res.conservative_total)}/m</span></div></div></td>")
    p("<td><div class='card'><div class='lbl'>Cost to run</div>"
      f"<div class='num'>{L.r(res.tool_cost_total)}/m</div>"
      f"<div class='sub'>tool rent across all recommendations, plus &plusmn;"
      f"{res.setup_hours_total:.0f} hours once-off setup</div></div></td>")
    p("</tr></table>")
    p("<table class='cardrow'><tr>")
    p("<td><div class='card'><div class='lbl'>Confidence mix</div>"
      f"<div class='num' style='font-size:15pt'>"
      f"<span class='tag A'>A</span> {n_a} &nbsp; "
      f"<span class='tag B'>B</span> {n_b} &nbsp; "
      f"<span class='tag C'>C</span> {n_c}</div>"
      "<div class='sub'>corroborated &middot; single-source &middot; wide/flagged "
      "&mdash; grading rules inside</div></div></td>")
    p("<td><div class='card'><div class='lbl'>Kept human on purpose</div>"
      f"<div class='num' style='font-size:15pt'>{len(res.excluded)} blocked &middot; "
      f"{len(res.parked)} parked</div>"
      "<div class='sub'>money moves, legal commitments and bad news always get a "
      "human &mdash; see the red-flag page</div></div></td>")
    p("</tr></table>")
    p("<div class='coverfoot'>Prepared by the ORBIT scan engine &mdash; deterministic "
      "scoring, closed tool catalog, our own tools disclosed and priced against "
      "alternatives. <span class='goldtxt'>Validity:</span> pricing holds 90 days "
      f"from {price_date}.</div>")
    p("</div>")  # /cover

    # ---- scorecard page -------------------------------------------------------
    p("<div class='page'>")
    p("<h2>The Scorecard</h2>")
    _how_to_read(p, L)
    p("<table style='margin:1mm 0'><tr><td style='border-bottom:none;padding:1mm 2.5mm'><div class='kicker'>Money on the table</div>"
      f"<div class='big'>{L.r(res.expected_total)}/m</div>"
      f"<div class='small'>conservative case {L.r(res.conservative_total)}/m &mdash; arithmetic shown per item</div></td>")
    p("<td style='border-bottom:none;padding:1mm 2.5mm'><div class='kicker'>Cost to run</div>"
      f"<div class='big'>{L.r(res.tool_cost_total)}/m</div>"
      f"<div class='small'>plus &plusmn;{res.setup_hours_total:.0f} hours once-off setup</div></td></tr></table>")
    chart = _bar_chart(L, res.recommended)
    if chart:
        p("<div class='chartwrap'>")
        p("<div class='kicker'>Recommended opportunities by expected net value</div>")
        p(chart)
        p("<div class='small'>Bar colour = confidence grade "
          "(<span class='tag A'>A</span> teal &middot; <span class='tag B'>B</span> gold "
          "&middot; <span class='tag C'>C</span> grey). Values are expected net per month, "
          "engine-computed.</div>")
        p("</div>")
    p("<table><tr><th>#</th><th>Automation</th><th>Net value (expected)</th><th>Range</th><th>Tool route</th><th>Confidence</th></tr>")
    for i, o in enumerate(res.recommended, 1):
        ours = " <span class='small'>(ours — margin disclosed; alternatives in full block)</span>" if o.tool_ours else ""
        cls = " class='alt'" if i % 2 == 0 else ""
        p(f"<tr{cls}><td>{i}</td><td>{_u(o.process.name)}</td><td class='money'>{L.r(o.net_r.mid)}/m</td>"
          f"<td class='small'>{L.r(max(0, o.net_r.lo))}&ndash;{L.r(o.net_r.hi)}</td>"
          f"<td>{o.tool_name}{ours} &middot; {L.r(o.rent_pm)}/m</td>"
          f"<td><span class='tag {o.confidence}'>{o.confidence}</span></td></tr>")
    p("</table>")
    p("</div>")

    # ---- per-opportunity blocks -----------------------------------------------
    p("<div class='page'><h2>The opportunities — maths shown</h2>")
    p("<p class='small'>Each block shows the full chain: time freed &times; role rate "
      "= gross, less tool rent, amortised setup and the human oversight time that "
      "never goes away. Ranges carry through; we never quote a single point.</p>")
    for i, o in enumerate(res.recommended, 1):
        p("<div class='opp'>")
        p(f"<h3><span class='kicker'>#{i}</span> &nbsp;{_u(o.process.name)} "
          f"&nbsp;<span class='tag {o.confidence}'>{o.confidence}</span></h3>")
        p(f"<table><tr><td>Time freed: {o.hours_pm.lo:,.0f}&ndash;{o.hours_pm.hi:,.0f} h/m at {L.r(o.process.role_rate_ph)}/h"
          f"</td><td class='money'>{L.r(o.gross_r.mid)}/m gross</td></tr>")
        p(f"<tr><td>Less tool rent {L.r(o.rent_pm)}/m, setup {L.r(o.setup_once)} amortised, and human oversight time</td>"
          f"<td class='money'>{L.r(o.net_r.mid)}/m net (range {L.r(max(0,o.net_r.lo))}&ndash;{L.r(o.net_r.hi)})</td></tr>")
        if o.payback_weeks:
            p(f"<tr><td>Payback</td><td><b>week {o.payback_weeks:.0f}</b></td></tr>")
        p(f"<tr><td>Tool route</td><td>{o.tool_name}"
          + (" <span class='small'>(ours — margin disclosed)</span>" if o.tool_ours else "")
          + "</td></tr>")
        p("</table>")
        if o.gate_note:
            p(f"<div class='box'><b>Guardrail:</b> {o.gate_note}</div>")
        for f in o.flags:
            p(f"<div class='flag'>&#9888; {f}</div>")
        p("</div>")
    p("</div>")

    # ---- not-to-automate page ---------------------------------------------------
    p("<div class='page'><h2>What NOT to automate — and why</h2>")
    p("<p class='small'>These were assessed and deliberately blocked. This page is "
      "part of the product: knowing where automation destroys value is worth as much "
      "as knowing where it creates it.</p>")
    if res.excluded:
        for proc, reason in res.excluded:
            p(f"<div class='nobox'><span class='notag'>Do not automate</span>"
              f"<b>{_u(proc.name)}.</b> {L.adopt(reason)}</div>")
    p("<div class='box'><b>The standing rule:</b> money moves, legal commitments and bad news always get a human.</div>")
    if res.parked:
        p("<h2 style='margin-top:6mm'>Parked — revisit in 6 months</h2>")
        p("<table><tr><th>Process</th><th>Why parked</th></tr>")
        for j, (proc, reason) in enumerate(res.parked):
            cls = " class='alt'" if j % 2 else ""
            p(f"<tr{cls}><td>{_u(proc.name)}</td><td>{L.adopt(reason)}</td></tr>")
        p("</table>")
    p("</div></body></html>")
    return "".join(rows), L


_R_TOKEN = re.compile(r"R[\d,]+\b")

def numeral_lint(html: str, ledger: Ledger):
    """Every rand figure in the report must exist in the computation ledger."""
    bad = [t for t in _R_TOKEN.findall(html) if t not in ledger.values and t != "R" ]
    return bad


def render_pdf(res: ScanResult, path: str):
    html, ledger = render_html(res)
    bad = numeral_lint(html, ledger)
    if bad:
        raise ValueError(f"numeral lint failed: {bad[:5]}")
    import weasyprint
    weasyprint.HTML(string=html).write_pdf(path)
    return path
