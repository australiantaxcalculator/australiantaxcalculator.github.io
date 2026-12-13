"""Builds the 'after tax' salary pages (salary/<amount>-after-tax/index.html and salary/index.html).

Every figure comes from the real calculator (index.html + rates.js), run in a headless browser, so the
pages always agree with the calculator.

Run:   python scripts/build_salary_pages.py           (rebuild the pages and sitemap.xml)
       python scripts/build_salary_pages.py --check   (exit 1 if the saved pages are out of date)
Needs: pip install playwright && python -m playwright install chromium
"""
import functools, html, http.server, json, os, re, sys, threading
from datetime import date
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://australiantaxcalculator.github.io'
SALARIES = list(range(25000, 150001, 5000)) + list(range(160000, 250001, 10000)) + [275000, 300000, 400000, 500000]


def money(x, cents=False):
    x = round(x, 2) if cents else round(x)
    s = f'{abs(x):,.2f}' if cents else f'{abs(x):,.0f}'
    return ('−' if x < 0 else '') + '$' + s


def fy(y):
    return f'{y - 1}–{str(y)[2:]}'


def pct(r):
    return f'{r * 100:g}%'


# ---------------------------------------------------------------- calculator
def serve():
    h = type('Q', (http.server.SimpleHTTPRequestHandler,), {'log_message': lambda *a: None})
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(h, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def gather():
    srv = serve()
    url = f'http://127.0.0.1:{srv.server_address[1]}/index.html'
    data = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.route(re.compile('fonts.g'), lambda r: r.abort())
        pg.goto(url)
        pg.wait_for_function('window.taxResult && window.taxResult().ti!==undefined')
        R = pg.evaluate('''({years:[...document.getElementById('yrS').options].map(o=>+o.value).sort((a,b)=>b-a),B:B,HELP:HELP,MLS_S:MLS_S,CAP:CAP,D293:D293,LITO:LITO,ML:ML,
            STD:STD_DED,MCB:MCB,updated:RATES_UPDATED})''')

        def run(inp):
            pg.evaluate('localStorage.clear()')
            pg.goto(url)
            pg.wait_for_function('window.taxResult && window.taxResult().ti!==undefined')
            for k, v in inp.items():
                pg.eval_on_selector('#' + k, '(e,v)=>{if(e.type==="checkbox")e.checked=v;else e.value=v;'
                                    'e.dispatchEvent(new Event("input",{bubbles:true}));e.dispatchEvent(new Event("change",{bubbles:true}))}', v)
            pg.evaluate('calc()')
            return pg.evaluate('(()=>{const L=taxResult();return {net:L.net,base:L.base,off:L.off,tax:L.tax,med:L.med,sur:L.sur,'
                               'hl:L.hl,sg:L.sg,wh:L.wh,owe:L.owe,ti:L.ti,d293:L.d293,d293tot:L.d293tot}})()')

        yn, yp = R['years'][0], R['years'][1]
        for s in SALARIES:
            base = {'inc': str(s), 'yrS': str(yn)}
            d = {'now': run(base),
                 'help': run({**base, 'hlp': True}),
                 'prev': run({'inc': str(s), 'yrS': str(yp)}),
                 'prevhelp': run({'inc': str(s), 'yrS': str(yp), 'hlp': True}),
                 'std': run({**base, 'std': True}),
                 'nocover': run({**base, 'phi': False}),
                 'up': run({'inc': str(s + 100), 'yrS': str(yn)}),
                 'uphelp': run({'inc': str(s + 100), 'yrS': str(yn), 'hlp': True})}
            data[s] = d
            print(f'  ${s:,}: take-home {money(d["now"]["net"])}', flush=True)
        b.close()
    srv.shutdown()
    return R, data


# ---------------------------------------------------------------- page parts
CSS = '''
:root{color-scheme:light dark;--ng:#00843D;--ngold:#FFCD00;--bg:light-dark(#eef5f0,#04170d);--card:light-dark(#fff,#0a2516);--line:light-dark(#cfe3d6,#1b4430);--dev:#006B32;--dev2:#004D24;--ink:light-dark(#0d2a1a,#e6f3ea);--mut:light-dark(#4f6a5a,#9dbba8);--acc:light-dark(#006B32,#4fd08b)}
*{box-sizing:border-box}
body{margin:0;background:linear-gradient(90deg,var(--ng) 0 62%,var(--ngold) 62%) top/100% 8px no-repeat,var(--bg);color:var(--ink);font:400 16px/1.55 "Hanken Grotesk",system-ui,sans-serif}
.wrap{max-width:860px;margin:0 auto;padding:28px max(4vw,16px) 60px}
a{color:var(--acc)}
.crumb{font-size:14px;color:var(--mut);margin-bottom:6px}.crumb a{color:var(--mut);display:inline-block;padding:10px 0;margin:-10px 0}
h1{font-weight:300;font-size:clamp(28px,5vw,42px);line-height:1.1;margin:0 0 10px}
h2{font-weight:500;font-size:22px;margin:0 0 12px}
.lead{font-size:18px;margin:0 0 20px}
.hero{background:linear-gradient(155deg,var(--dev),var(--dev2));color:#fff;border-radius:24px;padding:22px;margin-bottom:18px;border-top:6px solid var(--ngold)}
.hero .lab{color:var(--ngold);font-size:14px}.hero .big{font-size:clamp(40px,8vw,56px);font-weight:300;line-height:1.1}
.per{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:14px}
.per div{background:#ffffff1a;border-radius:12px;padding:10px 12px}.per b{display:block;font-size:20px;font-weight:500}.per small{color:#cfe3dc}
.card{background:var(--card);border:1px solid var(--line);border-radius:20px;padding:20px;margin-bottom:16px}
table{width:100%;border-collapse:collapse;font-size:15px}
td,th{padding:8px 0;border-top:1px solid var(--line);text-align:left;vertical-align:top}th{font-weight:600;color:var(--mut);font-size:13px;border-top:0}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;padding-left:10px}
tr.tot td{font-weight:700;border-top:1px solid var(--ink)}
td small{display:block;color:var(--mut);font-size:12px}
.src{position:relative;font-size:11px;font-weight:600;padding:2px 5px;margin-left:6px;border:1px solid currentColor;border-radius:5px;text-decoration:none;color:var(--acc)}
.src::after{content:"";position:absolute;inset:-13px -10px}
.up{color:var(--acc);font-weight:600}.hint{font-size:14px;color:var(--mut);margin:12px 0 0}
ul.notes{margin:0;padding-left:20px}ul.notes li{margin:8px 0}
.cta{display:flex;flex-wrap:wrap;gap:10px;margin:14px 0 0}
.btn{display:inline-flex;align-items:center;min-height:46px;padding:0 18px;border-radius:12px;background:var(--dev);color:#fff;text-decoration:none;font-weight:600}
.btn.alt{background:none;color:var(--acc);border:1.5px solid var(--acc)}
.near{display:flex;flex-wrap:wrap;gap:8px}
.near a{display:inline-flex;min-height:44px;align-items:center;padding:0 14px;border-radius:12px;border:1px solid var(--line);background:var(--card);text-decoration:none;color:var(--ink);font-weight:500}
.near a[aria-current]{background:var(--dev);color:#fff;border-color:var(--dev)}
.foot{font-size:13px;color:var(--mut);margin-top:26px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.list td a{display:inline-block;padding:6px 0;font-weight:600}
.list th.n{white-space:normal}
@media(max-width:480px){.list table{font-size:14px}.list td.n,.list th.n{padding-left:6px}.card.list{padding:14px}}
@media(max-width:640px){.two{grid-template-columns:1fr}.per b{font-size:17px}}
'''


def head(title, desc, path, extra=''):
    return f'''<!DOCTYPE html>
<html lang="en-AU"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'none'; object-src 'none'; base-uri 'self'; form-action 'none'">
<meta name="referrer" content="strict-origin-when-cross-origin"><meta name="viewport" content="width=device-width,initial-scale=1">
<!-- Made by scripts/build_salary_pages.py from the calculator. Do not edit by hand. -->
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{SITE}{path}">
<meta name="theme-color" content="#00843D">
<link rel="icon" href="/img/icon.svg" type="image/svg+xml"><link rel="icon" href="/img/favicon-32.png" sizes="32x32" type="image/png"><link rel="apple-touch-icon" href="/img/apple-touch-icon.png">
<meta property="og:type" content="article"><meta property="og:site_name" content="Australian Tax Calculator"><meta property="og:locale" content="en_AU">
<meta property="og:title" content="{html.escape(title)}"><meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="{SITE}{path}"><meta property="og:image" content="{SITE}/img/share.png"><meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="/fonts/fonts.css"><link rel="preload" href="/fonts/hanken-grotesk-latin-300-normal.woff2" as="font" type="font/woff2" crossorigin>
{extra}<style>{CSS}</style></head><body><main class="wrap">
'''


FOOT = '''<p class="foot">For study and education only. Not affiliated with the ATO. Figures are for a full-year Australian resident with no other income
who claims the tax-free threshold and has private hospital cover. Rates checked {checked}. Sources: ato.gov.au.</p>
</main></body></html>
'''

SRC = {'tax': 'https://www.ato.gov.au/tax-rates-and-codes/tax-rates-australian-residents',
       'med': 'https://www.ato.gov.au/individuals-and-families/medicare-and-private-health-insurance/medicare-levy',
       'sg': 'https://www.ato.gov.au/tax-rates-and-codes/key-superannuation-rates-and-thresholds/super-guarantee',
       'help': 'https://www.ato.gov.au/tax-rates-and-codes/study-and-training-support-loans-rates-and-repayment-thresholds',
       'lito': 'https://www.ato.gov.au/individuals-and-families/income-deductions-offsets-and-records/tax-offsets/low-income-tax-offset'}


def ato(k):
    return f'<a class="src" href="{SRC[k]}" rel="noopener" aria-label="ATO source (opens ato.gov.au)">ATO</a>'


def slices(s, br):
    rows, lo = [], 0
    for hi, r in br:
        hi = float('inf') if hi is None else hi
        if s > lo:
            part = min(s, hi) - lo
            rows.append((lo, min(s, hi), part, r, part * r))
        lo = hi
    return rows


def notes(s, d, R, yn):
    now, nh = d['now'], d['help']
    keep = (d['up']['net'] - now['net']) / 100
    keeph = (d['uphelp']['net'] - nh['net']) / 100
    t, band, _, all10 = R['HELP'][str(yn)]
    mls = R['MLS_S'][str(yn)]
    cap = R['CAP'][str(yn)]
    out = []
    # 1 marginal rate
    txt = f'<b>Each extra dollar keeps {round(keep * 100)} cents.</b> '
    br = [(float('inf') if h is None else h, r) for h, r in R['B'][f'r{yn}']]
    ml = R['ML'][str(yn)]
    med = (f'and no Medicare levy until income passes {money(ml["lo"])}' if s <= ml['lo'] else
           'plus the Medicare levy, which is phasing in at 10 cents a dollar' if s < ml['hi'] else 'plus 2% Medicare')
    for k, (hi, r) in enumerate(br):
        if s < hi:
            nxt = f' The rate rises to {pct(br[k + 1][1])} above {money(hi)}.' if hi != float('inf') else ''
            txt += f'Your top tax rate is {pct(r)}, {med}.{nxt}'
            break
    if now['off'] > 0 and s > R['LITO']['t1']:
        txt += ' The low income tax offset also shrinks as income rises.' 
    if nh['hl'] > 0:
        txt += f' With a HELP debt you keep {round(keeph * 100)} cents.'
    out.append(txt)
    # 2 low income tax offset
    if now['off'] > 0:
        out.append(f'<b>Low income tax offset {money(now["off"])}.</b> It reduces your tax and phases out completely at {money(R["LITO"]["end"])}.')
    # 3 HELP
    if s <= t:
        out.append(f'<b>No HELP repayment.</b> You\'re below the {fy(yn)} repayment threshold of {money(t)}.')
    elif s >= all10:
        out.append(f'<b>HELP takes 10% of all your income</b> ({money(nh["hl"])}) because you\'re above {money(all10)}.')
    else:
        out.append(f'<b>HELP repayment {money(nh["hl"])}.</b> It\'s worked out on income above {money(t)}, not on your whole salary.')
    # 4 Medicare levy surcharge
    sur = d['nocover']['sur']
    if sur > 0:
        out.append(f'<b>Private hospital cover matters.</b> You\'re above the {money(mls)} single threshold, so without it you\'d pay the Medicare levy surcharge of {money(sur)}.')
    elif s >= mls - 15000:
        out.append(f'<b>Close to the Medicare levy surcharge.</b> It starts above {money(mls)} (single) for people without private hospital cover.')
    else:
        out.append(f'<b>No Medicare levy surcharge.</b> You\'re under the {money(mls)} single threshold, with or without private hospital cover.')
    # 5 Division 293 / super room
    if now['d293tot'] >= R['D293'] - 25000:
        if now['d293'] > 0:
            out.append(f'<b>Division 293 tax applies.</b> Income plus super contributions is {money(now["d293tot"])}, over {money(R["D293"])}, so about {money(now["d293"])} extra tax is charged on your super.')
        else:
            out.append(f'<b>Close to Division 293.</b> Income plus super contributions is {money(now["d293tot"])}; extra tax on super starts above {money(R["D293"])}.')
    elif s > R['MCB'][str(yn)]:
        out.append(f'<b>Employer super is capped.</b> The super guarantee only applies to the first {money(R["MCB"][str(yn)])} of salary (the maximum contribution base), so your employer pays {money(now["sg"])}.')
    elif now['sg'] < cap:
        out.append(f'<b>Room to salary sacrifice.</b> Your employer\'s {money(now["sg"])} leaves {money(cap - now["sg"])} under the {money(cap)} concessional cap. Contributions are taxed at 15% in the fund.')
    # 6 standard deduction
    if d['std']['net'] > now['net']:
        out.append(f'<b>Optional {money(R["STD"])} standard deduction.</b> Claiming it instead of your actual work expenses lifts take-home to {money(d["std"]["net"])}.')
    return out


def calc_link(s, yn, help_=False):
    return f'/?income={s}&amp;year={yn}' + ('&amp;help=1' if help_ else '')


def page(s, d, R, yn, yp, checked):
    now, nh, pv, pvh = d['now'], d['help'], d['prev'], d['prevhelp']
    net = now['net']
    path = f'/salary/{s}-after-tax/'
    title = f'{money(s)} after tax in Australia {fy(yn)}: {money(net)} take-home'
    desc = (f'{money(s)} a year is {money(net)} after tax in {fy(yn)}, or {money(net / 26)} a fortnight. '
            f'Income tax {money(now["tax"])}, Medicare levy {money(now["med"])}, with HELP and {fy(yp)} figures.')
    i = SALARIES.index(s)
    near = SALARIES[max(0, i - 2): i + 3]
    nav = ''.join(f'<a href="/salary/{x}-after-tax/"' + (' aria-current="page"' if x == s else '') + f'>{money(x)}</a>' for x in near)
    rows = ''.join(f'<tr><td>{money(a)} to {money(b)}' + (f' ({money(p)})' if a else '') + f'</td><td class="n">{pct(r)}</td><td class="n">{money(t)}</td></tr>'
                   for a, b, p, r, t in slices(now['ti'], R['B'][f'r{yn}']))
    off = f'<tr><td>Low income tax offset {ato("lito")}</td><td class="n"></td><td class="n">−{money(now["off"])}</td></tr>' if now['off'] else ''
    lito_note = '' if now['off'] else f'<p class="hint">The low income tax offset ends at {money(R["LITO"]["end"])}, so none applies at {money(s)}.</p>'
    t = R['HELP'][str(yn)][0]
    help_lab = 'Below the repayment threshold' if nh['hl'] == 0 else ('10% of all income' if s >= R['HELP'][str(yn)][3] else f'Worked out on income above {money(t)}')
    diff = net - pv['net']
    ref = now['wh'] - now['owe']
    faq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": f"How much is {money(s)} after tax in Australia?",
         "acceptedAnswer": {"@type": "Answer", "text": f"In {fy(yn)}, {money(s)} a year is {money(net)} after income tax and the Medicare levy: {money(net / 12)} a month, {money(net / 26)} a fortnight or {money(net / 52)} a week, for a resident with no HELP debt."}},
        {"@type": "Question", "name": f"How much tax do I pay on {money(s)}?",
         "acceptedAnswer": {"@type": "Answer", "text": f"Income tax is {money(now['tax'])} and the Medicare levy is {money(now['med'])}, a total of {money(now['tax'] + now['med'])} in {fy(yn)}."}}]}
    extra = '<script type="application/ld+json">' + json.dumps(faq, ensure_ascii=False) + '</script>\n'
    help_row = f'<tr><td>HELP repayment<small>{help_lab}</small></td><td class="n">{"−" + money(nh["hl"]) if nh["hl"] else "$0"}</td></tr>'
    return head(title, desc, path, extra) + f'''<nav class="crumb" aria-label="Breadcrumb"><a href="/">Tax calculator</a> › <a href="/salary/">Salaries</a> › {money(s)}</nav>
<h1>{money(s)} after tax in Australia ({fy(yn)})</h1>
<p class="lead">On a salary of {money(s)}, an Australian resident takes home <b>{money(net)} a year</b>, which is <b>{money(net / 26)} a fortnight</b>, after {money(now['tax'])} income tax and {'the ' + money(now['med']) + ' Medicare levy' if now['med'] else 'no Medicare levy'}. Your employer also pays {money(now['sg'])} super on top.</p>

<section class="hero" aria-label="Take-home pay">
<div class="lab">Take-home pay, {fy(yn)}</div>
<div class="big">{money(net)}</div>
<div class="per"><div><b>{money(net / 12)}</b><small>a month</small></div><div><b>{money(net / 26)}</b><small>a fortnight</small></div><div><b>{money(net / 52)}</b><small>a week</small></div></div>
</section>

<section class="card" aria-labelledby="h-brk">
<h2 id="h-brk">Where the {money(s)} goes</h2>
<table>
<tr><th>Item</th><th class="n">Per year</th><th class="n">Per fortnight</th></tr>
<tr><td>Salary</td><td class="n">{money(s)}</td><td class="n">{money(s / 26)}</td></tr>
<tr><td>Income tax {ato("tax")}</td><td class="n">−{money(now['tax'])}</td><td class="n">−{money(now['tax'] / 26)}</td></tr>
<tr><td>Medicare levy {ato("med")}</td><td class="n">−{money(now['med'])}</td><td class="n">−{money(now['med'] / 26)}</td></tr>
<tr class="tot"><td>Take-home</td><td class="n">{money(net)}</td><td class="n">{money(net / 26)}</td></tr>
<tr><td>Employer super, paid on top {ato("sg")}</td><td class="n">{money(now['sg'])}</td><td class="n">{money(now['sg'] / 26)}</td></tr>
</table>
<p class="hint">Average rate {(now['tax'] + now['med']) / s * 100:.1f}% of salary. PAYG withheld is about {money(now['wh'] / 26)} a fortnight, which leaves an expected {"refund" if ref >= 0 else "bill"} of about {money(abs(ref))} at tax time.</p>
</section>

<section class="card" aria-labelledby="h-how">
<h2 id="h-how">How the income tax is worked out</h2>
<table>
<tr><th>Slice of income</th><th class="n">Rate</th><th class="n">Tax</th></tr>
{rows}{off}<tr class="tot"><td>Income tax</td><td class="n"></td><td class="n">{money(now['tax'])}</td></tr>
</table>
{lito_note}</section>

<div class="two">
<section class="card" aria-labelledby="h-help">
<h2 id="h-help">With a HELP debt {ato("help")}</h2>
<table>
<tr><td>Take-home without HELP</td><td class="n">{money(net)}</td></tr>
{help_row}
<tr class="tot"><td>Take-home with HELP</td><td class="n">{money(nh['net'])}</td></tr>
<tr><td>Per fortnight</td><td class="n">{money(nh['net'] / 26)}</td></tr>
</table>
</section>
<section class="card" aria-labelledby="h-yr">
<h2 id="h-yr">{fy(yp)} compared with {fy(yn)}</h2>
<table>
<tr><th>Item</th><th class="n">{fy(yp)}</th><th class="n">{fy(yn)}</th></tr>
<tr><td>Income tax</td><td class="n">{money(pv['tax'])}</td><td class="n">{money(now['tax'])}</td></tr>
<tr><td>Take-home</td><td class="n">{money(pv['net'])}</td><td class="n">{money(net)}</td></tr>
<tr><td>With HELP</td><td class="n">{money(pvh['net'])}</td><td class="n">{money(nh['net'])}</td></tr>
<tr class="tot"><td>Difference</td><td class="n"></td><td class="n up">{"+" if diff >= 0 else ""}{money(diff)} a year</td></tr>
</table>
</section>
</div>

<section class="card" aria-labelledby="h-know">
<h2 id="h-know">Good to know at {money(s)}</h2>
<ul class="notes">
{"".join(f"<li>{n}</li>" for n in notes(s, d, R, yn))}
</ul>
<div class="cta"><a class="btn" href="{calc_link(s, yn)}">Open in the calculator</a><a class="btn alt" href="{calc_link(s, yn, True)}">Open with a HELP debt</a></div>
</section>

<section aria-labelledby="h-near">
<h2 id="h-near">Nearby salaries</h2>
<nav class="near" aria-label="Nearby salaries">{nav}<a href="/salary/">All salaries</a></nav>
</section>
''' + FOOT.format(checked=checked)


def index_page(data, R, yn, checked):
    rows = ''.join(f'<tr><td><a href="/salary/{s}-after-tax/">{money(s)}</a></td><td class="n">{money(d["now"]["net"])}</td>'
                   f'<td class="n">{money(d["now"]["net"] / 26)}</td><td class="n">{money(d["help"]["net"])}</td></tr>' for s, d in data.items())
    title = f'Take-home pay for common salaries in Australia {fy(yn)}'
    desc = f'After-tax pay for {len(data)} salaries from {money(SALARIES[0])} to {money(SALARIES[-1])} in {fy(yn)}: per year, per fortnight and with a HELP debt, using ATO rates.'
    return head(title, desc, '/salary/') + f'''<nav class="crumb" aria-label="Breadcrumb"><a href="/">Tax calculator</a> › Salaries</nav>
<h1>Take-home pay for common salaries ({fy(yn)})</h1>
<p class="lead">Pick a salary for the full working: tax slices, HELP, the {fy(R['years'][1])} comparison and notes for that income. For your own details, use the <a href="/">calculator</a>.</p>
<section class="card list"><table>
<tr><th>Salary</th><th class="n">Take-home a year</th><th class="n">A fortnight</th><th class="n">With HELP</th></tr>
{rows}
</table></section>
''' + FOOT.format(checked=checked)


def sitemap(lastmod):
    urls = ['/'] + ['/salary/'] + [f'/salary/{s}-after-tax/' for s in SALARIES]
    body = ''.join(f'  <url><loc>{SITE}{u}</loc><lastmod>{lastmod}</lastmod><changefreq>monthly</changefreq></url>\n' for u in urls)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{body}</urlset>\n'


def build():
    R, data = gather()
    yn, yp = R['years'][0], R['years'][1]
    upd = R['updated'][:10]
    checked = date.fromisoformat(upd).strftime('%-d %B %Y')
    files = {'salary/index.html': index_page(data, R, yn, checked)}
    for s, d in data.items():
        files[f'salary/{s}-after-tax/index.html'] = page(s, d, R, yn, yp, checked)
    files['sitemap.xml'] = sitemap(upd)
    return files


def main():
    check = '--check' in sys.argv
    files = build()
    stale = []
    for rel, txt in files.items():
        fp = os.path.join(ROOT, rel)
        old = open(fp, encoding='utf-8').read() if os.path.exists(fp) else None
        if old != txt:
            stale.append(rel)
            if not check:
                os.makedirs(os.path.dirname(fp) or ROOT, exist_ok=True)
                open(fp, 'w', encoding='utf-8').write(txt)
    if check:
        print(f'{len(files)} salary files checked, {len(stale)} out of date')
        for f in stale:
            print('  OUT OF DATE', f)
        print('Run: python scripts/build_salary_pages.py' if stale else '')
        sys.exit(1 if stale else 0)
    print(f'{len(files)} files written, {len(stale)} changed')


if __name__ == '__main__':
    main()
