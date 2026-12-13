# Australian pay, tax & super calculator

A personal tool for study and education purposes only, not affiliated with the ATO and not tax advice. All rates come from ato.gov.au.

## Files
| File | What it is | Who edits it |
|---|---|---|
| `index.html` | The calculator page | Only for layout or new features |
| `rates.js` | **Every tax rate and threshold, in one place**, plus `RATES_UPDATED` and the `RATE_CHANGES` log | You, when the ATO changes something |
| `log.js` | History of monthly ATO checks, shown on the page | The monthly check (automatic) |
| `scripts/watchlist.json` | The ATO pages to watch and which figures each one feeds | You, if you add a rate |
| `scripts/check_ato.py` | Reads each ATO page, compares it with last month, writes `log.js` | — |
| `.github/workflows/check-rates.yml` | Runs the check on the 1st of each month | — |

## Set up (once)
1. Create a public repository on GitHub and upload all these files, keeping the folders.
2. **Settings → Pages**: Source "Deploy from a branch", branch `main`, folder `/ (root)`. Your site appears at `https://<username>.github.io/<repo>/`.
3. **Settings → Actions → General → Workflow permissions**: choose "Read and write permissions".
4. **Actions → Check ATO rates → Run workflow** to run the first check now. It saves a fingerprint of each page; later runs compare against it.

## Each month (automatic, with your approval)
1. On the 1st of each month GitHub reads the ATO pages listed in `scripts/watchlist.json` and saves their text in `scripts/pages/`.
2. `scripts/propose_update.py` reads the key figures (tax brackets, HELP thresholds, Medicare levy surcharge, concessional cap, maximum contribution base, Division 293, LISTO, seniors offset, Medicare low-income thresholds, standard deduction) and compares them with `rates.js`.
3. If a figure differs, `tests/sanity.js` checks the new rates make sense. If they pass, GitHub opens a **pull request** showing what changed, and emails you. Click **Merge pull request** to publish; the site updates a couple of minutes later. Nothing changes on the site until you merge.
4. If the checks fail, a page can't be read, or only wording changed, GitHub opens an **issue** instead, with the changed wording, for a quick manual look.
5. Figures the checker can't read (the PAYG withholding formulas) are covered by the wording alert; update those in `rates.js` by hand.

One-time setting needed: **Settings → Actions → General → Workflow permissions**: choose "Read and write permissions" and tick **"Allow GitHub Actions to create and approve pull requests"**.

New income years appear in the calculator's year menu automatically once every figure for that year is in `rates.js`.

Expect proposals around the May Budget, 1 July and February (super cap indexation).
