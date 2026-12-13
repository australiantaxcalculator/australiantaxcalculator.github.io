"""Automatic tests for the Australian Tax Calculator.

Run:  pip install playwright && playwright install chromium
      python tests/run_tests.py            (from the repository folder)
      python tests/run_tests.py --update   (rewrite tests/golden.json from the current page; only after checking the changes)

Two parts:
 1. Independent check. Tax, low income tax offset, Medicare levy and HELP are worked out again here in Python,
    straight from the ATO rules, for resident incomes from $18,000 to $1,000,000 in both years, and compared
    with the page to within $1.
 3. Salary pages. The 40 'after tax' pages must match what the calculator gives today.
 2. Golden cases. Fixed scenarios (super, Division 293, fringe benefits, leave, redundancy, private health,
    sole trader, seniors offset and more) whose results were checked by hand against ATO examples.
    The page must still give the same figures.
Exits with code 1 if anything fails, so GitHub marks the run red.
"""
import functools, http.server, json, os, re, sys, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOLDEN = os.path.join(ROOT, 'tests', 'golden.json')
FIELDS = ['ti', 'tax', 'med', 'sur', 'hl', 'owe', 'net', 'wh', 'sn', 'd293', 'listo', 'sapto',
          'lvOff', 'sbito', 'rdFree', 'etpTax', 'phiAdj', 'rfb', 'd293tot']

# ---------- independent reference (ATO rules typed out separately from the page) ----------
BRACKETS = {'2027': [(18200, 0), (45000, .15), (135000, .30), (190000, .37), (float('inf'), .45)],
            '2026': [(18200, 0), (45000, .16), (135000, .30), (190000, .37), (float('inf'), .45)]}
MED_LOW = {'2027': (28011, 35013), '2026': (28011, 35013)}   # single low-income thresholds (2026-27 provisional)
HELP = {'2027': (69528, 129717, 9028, 186050), '2026': (67000, 125000, 8700, 179285)}


def ref(income, yr, help_debt):
    tax, lo = 0.0, 0
    for hi, r in BRACKETS[yr]:
        if income > lo:
            tax += (min(income, hi) - lo) * r
        lo = hi
    lito = 700 if income <= 37500 else 700 - .05 * (income - 37500) if income <= 45000 else max(0, 325 - .015 * (income - 45000))
    tax = max(0, tax - lito)
    a, b = MED_LOW[yr]
    med = 0 if income <= a else min(.10 * (income - a), .02 * income)
    hl = 0
    if help_debt:
        t, band, base, all10 = HELP[yr]
        if income >= all10:
            hl = .10 * income
        elif income > band:
            hl = base + .17 * (income - band)
        elif income > t:
            hl = .15 * (income - t)
    return {'tax': tax, 'med': med, 'hl': hl}


INCOMES = [18000, 18200, 25000, 30000, 37500, 40000, 45000, 50000, 60000, 66667, 70000, 80000, 90000,
           100000, 120000, 135000, 150000, 180000, 190000, 250000, 500000, 1000000]


def serve():
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(type('Q', (http.server.SimpleHTTPRequestHandler,), {'log_message': lambda *a: None}), directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def main():
    update = '--update' in sys.argv
    golden = json.load(open(GOLDEN))
    srv = serve()
    url = f'http://127.0.0.1:{srv.server_address[1]}/index.html'
    fails, n = [], 0
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        errors = []
        pg.on('pageerror', lambda e: errors.append(str(e)))
        pg.route(re.compile('fonts.g'), lambda r: r.abort())

        def run(inputs):
            pg.evaluate('localStorage.clear()')
            pg.goto(url)
            pg.wait_for_function('window.taxResult && window.taxResult().ti!==undefined')
            for k, v in inputs.items():
                pg.eval_on_selector('#' + k, '(e,v)=>{if(e.type==="checkbox")e.checked=v;else e.value=v;e.dispatchEvent(new Event("input",{bubbles:true}));e.dispatchEvent(new Event("change",{bubbles:true}))}', v)
            pg.evaluate('calc()')
            return pg.evaluate('(F=>{const L=window.taxResult(),o={};F.forEach(k=>o[k]=Math.round((+L[k]||0)*100)/100);return o})', FIELDS)

        pg.goto(url)
        # 1. independent check
        for yr in ('2027', '2026'):
            for inc in INCOMES:
                for hd in (False, True):
                    n += 1
                    got = run({'yrS': yr, 'inc': str(inc), 'hlp': hd})
                    want = ref(inc, yr, hd)
                    for k, v in want.items():
                        if abs(got[k] - v) > 1:
                            fails.append(f'independent {yr} ${inc:,} HELP={hd}: {k} page {got[k]:.2f} vs ATO rule {v:.2f}')
        # 2. golden cases
        for c in golden['cases']:
            n += 1
            got = run(c['inputs'])
            if update:
                c['expect'] = {k: got[k] for k in c.get('check', FIELDS)}
                continue
            for k, v in c['expect'].items():
                if abs(got[k] - v) > 1:
                    fails.append(f"golden '{c['name']}': {k} page {got[k]} vs expected {v}")
        b.close()
    srv.shutdown()
    if update:
        json.dump(golden, open(GOLDEN, 'w'), indent=1)
        print(f'golden.json rewritten from the current page ({len(golden["cases"])} cases)')
    for e in errors:
        fails.append('page error: ' + e)
    # 3. the salary pages must match the calculator
    if not update and '--skip-pages' not in sys.argv:
        import subprocess
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'build_salary_pages.py'), '--check'], capture_output=True, text=True)
        if r.returncode:
            fails.append('salary pages out of date: run python scripts/build_salary_pages.py\n' + r.stdout.strip())
        else:
            print('salary pages up to date')
    print(f'{n} scenarios checked, {len(fails)} problem(s)')
    for f in fails:
        print('  FAIL', f)
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
