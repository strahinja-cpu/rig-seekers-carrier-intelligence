---
name: prospect-monitoring
description: Use when re-checking trucking companies already researched, looking for changes in their hiring, new job ads or closed ones, new trigger events, stale leads or contacts, or when asked "what changed" with our prospects.
---

# Prospect monitoring

Revisit known carriers and record what changed. Change matters more than volume.

## Inputs
None. Optional: a USDOT number or priority.

## Method
1. `python -m carrier_intel queue --mode monitor`. Carriers with priority A or B are due after 14 days, others after 45 (`config/research.yaml`). Rejected and suppressed carriers never appear.
2. For each, re-open the source pages already in its profile first. This is cheap and shows real change.
3. Record every one you checked:
   - Still there → the same `type`, `source_url` and `region`, so `last_seen` moves forward.
   - Gone → same entry with `"state": "closed"`.
   - New → a new entry.
4. One search for news since the last check.
5. `python -m carrier_intel queue --mode contacts` → `contact-verification`.
6. `ingest`, then `report daily`.

## What a change can mean
| Change | Careful reading |
|---|---|
| Same ad open on 3+ checks over 45+ days | `renewed_vacancy`, added automatically as inferred. May be an evergreen ad |
| Bonus went up | `incentive_change`, confirmed only if you have both figures with dates |
| Driver ads disappeared | Hiring may have paused. Lower priority, not "solved" |
| FMCSA power units went up | `fmcsa_fleet_increase`, automatic, inferred. May be a corrected filing |
| Recruiting leader changed | Update contacts. A new leader is a reason for a fresh look |

## Source priority
Pages already on file → careers page → news → job boards.

## Skills and tools
`job-posting-signals`, `news-coverage`, `job-postings`. Do not create Firecrawl monitors or schedules: recurring paid jobs need the owner's approval.

## Output
Submissions for changed carriers, plus a short list: carrier, what changed, source, new priority.

## Verify
"New" means not in our records before, and it is dated. Not finding a page once is not proof it closed: check that the site itself loads.

## If something goes wrong
Site redesign broke the link: find the new page and record a new source. Close the old signal only if the job is really gone.

## Example
"What changed?" → "3 of 8 changed. Example Carrier posted a recruiting manager job (B → A). Two others removed their sign-on bonus."

## Compliance and privacy
Check pages at the normal pace of the tool. Do not track individual employees beyond their business role.
