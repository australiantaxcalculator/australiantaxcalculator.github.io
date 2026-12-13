#!/usr/bin/env python3
"""Read the saved ATO page text (scripts/pages/*.txt), pull out the key figures, compare them with
rates.js, and write any differences into rates.js for a person to approve.

Only figures that can be read unambiguously are updated automatically. Everything else that changed
is listed in the report with the changed wording, so it can be checked by hand in the same approval.

Usage: python scripts/propose_update.py      (run after check_ato.py, from the repository root)
Writes: rates.js (only if a figure differs), update-report.md, and prints "changed=N".
"""
import json, pathlib, re, subprocess, datetime, difflib

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGES = ROOT / "scripts" / "pages"
RATES = ROOT / "rates.js"

def num(s):
    return int(s.replace(",", "").replace("$", "").strip())

def fy_key(start_year):
    """'2026' (for 2026-27) -> rates.js key 2027 (the year the income year ends)."""
    return int(start_year) + 1

def text(name):
    p = PAGES / f"{name}.txt"
    return re.sub(r"\s+", " ", p.read_text()) if p.exists() else ""

DASH = r"\s*[–—-]\s*"

# ---------- extractors: each returns {key: value} using rates.js names, or {} ----------
def x_resident():
    t = text("resident-tax-rates")
    out = {}
    # Each year's table is introduced or captioned "Resident tax rates 2026–27"; read the table that follows
    # the heading 'Australian resident tax rates ... to YYYY' (newest year first).
    for m in re.finditer(r"Resident tax rates (\d{4})" + DASH + r"\d{2}", t):
        yr = fy_key(m.group(1))
        # look backwards for the table nearest before the caption, else forwards
        seg = t[max(0, m.start() - 900):m.start()] if "Taxable income" in t[max(0, m.start() - 900):m.start()] else t[m.end():m.end() + 900]
        rows = None
        for rows in re.finditer(r"0" + DASH + r"\$([\d,]+) Nil \$[\d,]+" + DASH + r"\$([\d,]+) (\d+)c for each \$1 over \$[\d,]+ "
                         r"\$[\d,]+" + DASH + r"\$([\d,]+) \$[\d,]+ plus (\d+)c for each \$1 over \$[\d,]+ "
                         r"\$[\d,]+" + DASH + r"\$([\d,]+) \$[\d,]+ plus (\d+)c for each \$1 over \$[\d,]+ "
                         r"\$[\d,]+ and over \$[\d,]+ plus (\d+)c", seg):
            pass  # keep the last table before the caption (nearest to it)
        if rows and f"B.r{yr}" not in out:
            a, b, r1, c, r2, d, r3, r4 = rows.groups()
            out[f"B.r{yr}"] = [[num(a), 0], [num(b), int(r1) / 100], [num(c), int(r2) / 100], [num(d), int(r3) / 100], ["Infinity", int(r4) / 100]]
    return out

def x_help():
    t = text("help-repayment-thresholds")
    out = {}
    for m in re.finditer(r"Table \d+: (\d{4})" + DASH + r"\d{2} repayment thresholds and rates", t):
        seg = t[max(0, m.start() - 700):m.start()]
        r = None
        for r in re.finditer(r"\$0" + DASH + r"\$([\d,]+) Nil \$[\d,]+" + DASH + r"\$([\d,]+) 15c for each \$1 over \$[\d,]+ "
                      r"\$[\d,]+" + DASH + r"\$([\d,]+) \$([\d,]+) plus 17c for each \$1 over \$[\d,]+ \$[\d,]+ and over 10%", seg):
            pass
        if r:
            out[f"HELP.{fy_key(m.group(1))}"] = [num(r.group(1)), num(r.group(2)), num(r.group(4)), num(r.group(3))]
    return out

def x_mls():
    t = text("medicare-levy-surcharge")
    out = {}
    for m in re.finditer(r"Income threshold and rates for (\d{4})" + DASH + r"\d{2}", t):
        seg = t[m.end():m.end() + 800]
        r = re.search(r"Single threshold \$([\d,]+) or less \$[\d,]+" + DASH + r"\$([\d,]+) \$[\d,]+" + DASH + r"\$([\d,]+)", seg)
        if r:
            y = fy_key(m.group(1))
            out[f"MLS_S.{y}"] = num(r.group(1))
            out[f"MLS_T.{y}"] = [num(r.group(2)), num(r.group(3))]
    return out

def x_cap():
    t = text("concessional-cap")
    m = re.search(r"From 1 July (\d{4}), the general concessional contributions cap is \$([\d,]+)", t)
    return {f"CAP.{fy_key(m.group(1))}": num(m.group(2))} if m else {}

def x_mcb():
    t = text("maximum-contribution-base")
    m = re.search(r"For (\d{4})" + DASH + r"\d{2}, the maximum contribution base is \$([\d,]+)", t)
    return {f"MCB.{fy_key(m.group(1))}": num(m.group(2))} if m else {}

def x_d293():
    t = text("division-293")
    m = re.search(r"\d{4}" + DASH + r"\d{2} onwards \$([\d,]+)", t)
    return {"D293": num(m.group(1))} if m else {}

def x_listo():
    t = text("government-contributions-listo") + " " + text("government-contributions")
    m = re.search(r"earn up to \$([\d,]+) a year.{0,120}?up to \$([\d,]+)", t)
    return {"LISTO": {"thresh": num(m.group(1)), "max": num(m.group(2))}} if m else {}

def x_sapto():
    t = text("seniors-pensioners-offset")
    out = {}
    for m in re.finditer(r"Income limits for (\d{4})" + DASH + r"\d{2}", t):
        r = re.search(r"Single \$([\d,]+) \$([\d,]+) \$([\d,]+)", t[m.end():m.end() + 1200])
        if r:
            out[f"SAPTO.{fy_key(m.group(1))}"] = {"max": num(r.group(1)), "sh": num(r.group(2)), "cut": num(r.group(3))}
    return out

def x_medicare_low():
    t = text("medicare-low-income-single")
    m = re.search(r"In (\d{4})" + DASH + r"\d{2}, you don't have to pay the Medicare levy", t)
    r = re.search(r"seniors and pensioners tax offset \$([\d,]+) \$([\d,]+).{0,40}?All other taxpayers \$([\d,]+) \$([\d,]+)", t, re.I)
    if m and r:
        return {f"ML.{fy_key(m.group(1))}": {"slo": num(r.group(1)), "shi": num(r.group(2)), "lo": num(r.group(3)), "hi": num(r.group(4))}}
    return {}

def x_stdded():
    t = text("standard-deduction")
    m = re.search(r"\$([\d,]+) standard (?:tax )?deduction for work-related expenses", t)
    return {"STD_DED": num(m.group(1))} if m else {}

EXTRACTORS = [x_resident, x_help, x_mls, x_cap, x_mcb, x_d293, x_listo, x_sapto, x_medicare_low, x_stdded]

# ---------- read current rates.js values with node ----------
def current():
    js = RATES.read_text() + "\nconsole.log(JSON.stringify({B,HELP,MLS_S,MLS_T,CAP,MCB,D293,LISTO,SAPTO,ML,STD_DED},(k,v)=>v===Infinity?'Infinity':v));"
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)

def get(cur, key):
    obj = cur
    for part in key.replace("B.r", "B.r").split("."):
        if obj is None:
            return None
        obj = obj.get(part) if isinstance(obj, dict) else None
    return obj

def same(a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        return all(same(a[k], b.get(k)) for k in a)
    return json.dumps(a) == json.dumps(b)

# ---------- edit rates.js ----------
def js_val(v):
    if isinstance(v, list):
        return "[" + ",".join(js_val(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{" + ",".join(f"{k}:{js_val(x)}" for k, x in v.items()) + "}"
    if v == "Infinity":
        return "Infinity"
    if isinstance(v, float):
        return ("%g" % v).replace("0.", ".", 1) if 0 < v < 1 else "%g" % v
    return str(v)

def set_in(src, key, value, cur):
    name, _, sub = key.partition(".")
    if name == "B":
        yr = sub  # r2027
        pat = re.compile(rf"(\b{re.escape(yr)}:)\[\[.*?\]\](?=[,}}\s])")
        if pat.search(src):
            return pat.sub(lambda m: m.group(1) + js_val(value), src, count=1)
        return src.replace("const B={", "const B={" + f"{yr}:{js_val(value)},\n ", 1)
    if not sub:  # simple constant or whole object
        if isinstance(value, dict):  # merge into object literal, e.g. LISTO={thresh:..,max:..}
            for k, v in value.items():
                src = re.sub(rf"(const {name}=\{{[^}}]*?\b{k}:)[\d.]+", lambda m: m.group(1) + js_val(v), src, count=1)
            return src
        return re.sub(rf"((?:const |, ?){name}=)[\d.]+", lambda m: m.group(1) + js_val(value), src, count=1)
    # year-keyed object: NAME={2027:...,
    start = re.search(rf"(?:const |, ?){name}=\{{", src)
    if not start:
        return src
    i = start.end()
    entry = re.compile(rf"\b{sub}:")
    m = entry.search(src, i)
    # find end of NAME's object (balanced braces)
    depth, j = 1, i
    while depth and j < len(src):
        depth += {"{": 1, "}": -1}.get(src[j], 0)
        j += 1
    if m and m.start() < j:
        k = m.end()
        if src[k] in "[{":
            open_, close = src[k], "]" if src[k] == "[" else "}"
            d, e = 0, k
            while True:
                d += (src[e] == open_) - (src[e] == close)
                e += 1
                if d == 0:
                    break
            old = src[k:e]
            if isinstance(value, dict) and open_ == "{":  # keep keys we don't extract (e.g. fam, kid)
                new = old
                for kk, vv in value.items():
                    new = re.sub(rf"\b{kk}:[\d.]+", f"{kk}:{js_val(vv)}", new, count=1)
                return src[:k] + new + src[e:]
            return src[:k] + js_val(value) + src[e:]
        e = re.search(r"[,}]", src[k:]).start() + k
        return src[:k] + js_val(value) + src[e:]
    # new year: copy the newest existing entry's unextracted keys for objects, insert at the front
    if isinstance(value, dict):
        prev = max((int(y) for y in (cur.get(name) or {}) if str(y).isdigit()), default=None)
        full = dict(cur[name][str(prev)]) if prev else {}
        full.update(value)
        full["provisional"] = True if name == "ML" else full.get("provisional", False)
        full = {k: v for k, v in full.items() if v is not False}
        value = full
    return src[:i] + f"{sub}:{js_val(value)}," + src[i:]

def main():
    cur = current()
    found, changes = {}, []
    for fn in EXTRACTORS:
        try:
            found.update(fn())
        except Exception as e:  # never let one page stop the rest
            changes.append(("error", fn.__name__, str(e)))
    src = RATES.read_text()
    applied = []
    for key, val in found.items():
        have = get(cur, key)
        if have is None or not same(val, have):
            new_src = set_in(src, key, val, cur)
            if new_src != src:
                applied.append((key, have, val))
                src = new_src
    lines = ["## Automatic ATO rate check", "", f"Figures read from ato.gov.au: **{len(found)}**. Differences found: **{len(applied)}**.", ""]
    if applied:
        today = datetime.date.today().isoformat()
        src = re.sub(r"const RATES_UPDATED='[^']*'", f"const RATES_UPDATED='{today}T09:00:00+10:00'", src, count=1)
        what = "; ".join(f"{k} {json.dumps(o)} -> {json.dumps(n)}" for k, o, n in applied)
        src = src.replace("const RATE_CHANGES=[   // newest first: [date, what changed, ATO source]\n",
                          "const RATE_CHANGES=[   // newest first: [date, what changed, ATO source]\n"
                          f" [{json.dumps(today)},{json.dumps('Automatic update from ato.gov.au: ' + what)},'ato.gov.au (automatic check, approved by owner)'],\n", 1)
        RATES.write_text(src)
        lines += ["| Figure in rates.js | Was | Now (from ATO) |", "|---|---|---|"]
        lines += [f"| `{k}` | `{json.dumps(o)}` | `{json.dumps(n)}` |" for k, o, n in applied]
        lines += ["", "If these look right, click **Merge pull request**. The site updates a couple of minutes later."]
    else:
        lines += ["No figure that the checker can read has changed."]
    # wording changes on pages, for figures the checker can't read (withholding tables etc.)
    diffs = []
    for p in sorted(PAGES.glob("*.txt")):
        prev = p.with_suffix(".prev")
        if prev.exists() and prev.read_text() != p.read_text():
            a = re.split(r"(?<=[.|])\s+", prev.read_text())
            b = re.split(r"(?<=[.|])\s+", p.read_text())
            d = [l for l in difflib.unified_diff(a, b, lineterm="", n=0) if l[:1] in "+-" and not l.startswith(("+++", "---"))]
            if d:
                diffs.append((p.stem, d[:40]))
    if diffs:
        lines += ["", "## Wording that changed on ATO pages", "Check whether any of these affect figures the checker doesn't read (such as withholding formulas):", ""]
        for name, d in diffs:
            lines += [f"<details><summary><b>{name}</b> ({len(d)} lines)</summary>", "", "```diff", *d, "```", "</details>", ""]
    for c in changes:
        lines += [f"- Could not read with `{c[1]}`: {c[2]}"]
    (ROOT / "update-report.md").write_text("\n".join(lines) + "\n")
    print(f"changed={len(applied)} wording={len(diffs)}")

if __name__ == "__main__":
    main()
