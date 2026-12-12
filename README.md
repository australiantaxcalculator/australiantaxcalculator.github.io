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

## Each month
- The check runs automatically on the 1st (morning of the 2nd in Australia) and adds a line to the page's "Monthly ATO check log".
- If an ATO page changed, GitHub opens an **issue** listing the page and the figures in `rates.js` it affects, and emails you.
- Open the page, compare, edit `rates.js` on GitHub (pencil icon), set `RATES_UPDATED` to now and add a line at the top of `RATE_CHANGES`. Commit; the site refreshes within a minute or two.

A changed page doesn't always mean a changed rate; ATO pages also change wording. Expect alerts around the May Budget, 1 July and February (super cap indexation).
