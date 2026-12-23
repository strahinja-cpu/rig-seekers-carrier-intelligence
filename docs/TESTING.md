# Tests

```bash
python3 -m pytest -q
```

```bash
PYTHONPATH=src python3 -m carrier_intel demo
```

The demo runs the full pipeline on 10 **fictional** carriers (USDOT numbers 99000001-99000010, `example.com` addresses) in its own database, and writes to `output/test/`. Every file carries a fictional-data notice.

| Area | What is checked |
|---|---|
| Import | Paging, resuming after a failure, retries, changed columns, CSV, re-import without duplicates |
| ICP | Size limits, inactive, private, staffing, old filings, fleet categories |
| Evidence | Missing sources, future dates, unknown types, guessed or personal emails, unproven ownership |
| Score | Parts add up, size alone does not win, ageing, no-agency cap, undated news |
| Guard rails | Suppression, rejection, budgets, robots.txt, blocked sites, CAPTCHA, log redaction, test/live separation |
| Handoff | Schema, held-back reasons, no double handoff, opt-outs |
| Repository | No private files, keys or real email addresses would be committed |

## Check live results by hand
For each A or B lead, before you approve it:
1. Open every evidence link. Does the page say it?
2. Is it the right company (state, phone, USDOT number)?
3. Is the person still shown in that job?
4. Look the carrier up on [SAFER](https://safer.fmcsa.dot.gov/CompanySnapshot.aspx). Do the fleet size and status agree?
