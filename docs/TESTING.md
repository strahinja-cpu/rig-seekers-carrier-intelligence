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
| SAFER | One snapshot page becomes an official record; wrong or unreadable pages are refused; known tractor counts are kept |
| Evidence | Missing sources, future dates, unknown types, guessed or personal emails, unproven ownership |
| Score | Parts add up, size alone does not win, ageing, no-agency cap, undated news |
| Guard rails | Suppression, rejection, budgets, robots.txt, blocked sites, CAPTCHA, log redaction, test/live separation |
| Handoff | Schema, held-back reasons, no double handoff, opt-outs |
| Repository | No private files, keys or real email addresses would be committed |

## First live pilot, 2026-12-23
Five real carriers (117 to 965 trucks). Names and contacts are not listed here because this repository is public.

| Check | Result |
|---|---|
| Fleet and status | 5 of 5 read from FMCSA SAFER: active, for-hire, 70+ trucks, filed within 13 months |
| Bulk FMCSA import | **Not proven live.** The column list was read and matches; every carrier query was refused (429). Works in tests with a simulated server |
| Source reliability | Third-party copies showed 73 and 98 trucks for a carrier whose FMCSA filing says 117 |
| Hiring signals | All `inferred`: only search results could be read. Most were undated or over 6 months old, so they earned few points |
| People | 6 names found, 0 confirmed as current, 0 emails. None were guessed |
| Duplicates | One same-name, same-address company with a second USDOT number was recorded as unverified |
| Scores | 19-22, all priority D, 15.6 of 20 for fit. Correct for this evidence: fit is good, proof is missing |
| Agency use | Unknown for all 5 |

The pilot led to these fixes: the `add-carrier` command, researcher's notes in the reports, a sentence that explains a low score with a good fit, and clearer next steps.

## Check live results by hand
For each A or B lead, before you approve it:
1. Open every evidence link. Does the page say it?
2. Is it the right company (state, phone, USDOT number)?
3. Is the person still shown in that job?
4. Look the carrier up on [SAFER](https://safer.fmcsa.dot.gov/CompanySnapshot.aspx). Do the fleet size and status agree?
