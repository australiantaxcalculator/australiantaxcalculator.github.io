#!/usr/bin/env python3
"""Watch the ATO pages that feed rates.js and report when any of them change.

For each page in watchlist.json it downloads the page, keeps only the main text, hashes it and compares
the hash with the one saved in scripts/snapshots.json. A changed page means "have a look", not
"the number is wrong": ATO pages also change for wording and dates.

Usage:  python scripts/check_ato.py [watchlist.json] [snapshots.json]
Writes report.md (only when something needs attention) and updates snapshots.json.
Exit code is always 0 so the workflow can decide what to do with the report.
"""
import hashlib, html, json, re, sys, urllib.request, pathlib

here = pathlib.Path(__file__).parent
watch = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else here / "watchlist.json"
snap_path = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else here / "snapshots.json"
UA = "Mozilla/5.0 (compatible; au-tax-calculator-rate-watch; personal study project)"

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", "replace")

def main_text(raw):
    m = re.search(r"<main\b.*?</main>", raw, re.S | re.I)
    body = m.group(0) if m else raw
    body = re.sub(r"<(script|style|noscript)\b.*?</\1>", " ", body, flags=re.S | re.I)
    body = re.sub(r"<[^>]+>", " ", body)
    return re.sub(r"\s+", " ", html.unescape(body)).strip()

old = json.loads(snap_path.read_text()) if snap_path.exists() else {}
new, changed, failed, first = dict(old), [], [], []
for item in json.loads(watch.read_text()):
    name, url = item["name"], item["url"]
    try:
        text = main_text(fetch(url))
        if len(text) < 500:
            raise ValueError("page text too short, probably blocked or empty")
    except Exception as e:
        failed.append((item, str(e)))
        continue
    pages = here / "pages"; pages.mkdir(exist_ok=True)
    tp = pages / f"{name}.txt"
    if tp.exists():
        tp.with_suffix(".prev").write_text(tp.read_text())
    tp.write_text(text + "\n")
    h = hashlib.sha256(text.encode()).hexdigest()
    if name not in old:
        first.append(item)
    elif old[name] != h:
        changed.append(item)
    new[name] = h

snap_path.write_text(json.dumps(new, indent=1, sort_keys=True) + "\n")
lines = []
if changed:
    lines += ["## Pages that changed since the last check", ""]
    lines += [f"- **{i['name']}**: {i['url']}\n  - Check these in `rates.js`: {i['affects']}" for i in changed]
    lines += ["", "Open each page, compare with `rates.js`, edit any figure that differs, set `RATES_UPDATED` to now and add a line to `RATE_CHANGES` in `rates.js`.", ""]
if failed:
    lines += ["## Pages that could not be read", ""]
    lines += [f"- {i['name']}: {i['url']} ({err})" for i, err in failed]
    lines += ["", "The ATO site sometimes blocks automated requests. Check these pages by hand.", ""]
rep = pathlib.Path("report.md")
if lines:
    rep.write_text("\n".join(lines))
elif rep.exists():
    rep.unlink()
# append this run to log.js (shown on the page), keep the last 36 runs
import datetime
log_path = here.parent / "log.js"
txt = log_path.read_text() if log_path.exists() else "const CHECK_LOG=\n[]\n;\n"
start, end = txt.index("["), txt.rindex("]") + 1
entries = json.loads(txt[start:end])
entries.append({"at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "by": "monthly check", "checked": len(json.loads(watch.read_text())) - len(failed),
                "changed": [i["name"] for i in changed], "failed": [i["name"] for i, _ in failed],
                "note": "first fingerprints saved" if first and not changed else ""})
entries = entries[-36:]
body = "[\n" + ",\n".join(" " + json.dumps(e) for e in entries) + "\n]"
log_path.write_text(txt[:start] + body + txt[end:])
print(f"checked={len(new)} changed={len(changed)} first_seen={len(first)} failed={len(failed)}")
