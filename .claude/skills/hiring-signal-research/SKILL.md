---
name: hiring-signal-research
description: Use when checking whether a trucking company is hiring CDL-A drivers or recruiters, or when looking for sign-on bonuses, new terminals, fleet growth, dedicated contracts or other reasons a carrier may need recruiting help now.
---

# Hiring signal research

Record what a carrier is publicly doing about drivers, with a source and date for each fact. **A job ad shows that they advertise. It does not show a driver shortage, urgency, or interest in agencies.** Large carriers advertise all year.

## Inputs
Carrier name, USDOT number and official website.

## Method
1. **Careers page and driver application page.** Lanes, trailer types, pay, bonuses, regions, posting dates.
2. **Corporate jobs.** Driver recruiter or recruiting manager openings are stronger than driver ads.
3. **Job boards**, through search or `jobs_search`. Confirm that the posting is live and that the employer is this carrier, not an agency or a similar name.
4. **News from the last 6 months.** `"<name>" (terminal OR expansion OR "new trucks" OR dedicated OR acquisition)`.
5. **Public company posts**, only if visible without logging in.
6. Write one entry per fact, using a type from `config/signals.yaml`.

## Confirmed or inferred
| You have | Record as |
|---|---|
| Read the page and it states the fact | `confirmed`, `page_read`, with a short exact `excerpt` |
| Only a search result snippet | `inferred`, `search_excerpt` |
| Facts that suggest something nobody stated | `inferred`, and say what it rests on |
| Nothing | Add it to `not_found` |

`recruiting_difficulty` needs a quote from the company itself. `renewed_vacancy` is worked out by the pipeline from repeated checks. A posting that has gone: record it with `"state": "closed"`.

## Source priority
Carrier website → its applicant system → press release → trade news → job boards → directories.

## Skills and tools
`job-postings`, `news-coverage`, `job-posting-signals`, `funding-news-signals`. Free first: `python -m carrier_intel fetch URL`, WebSearch. Then Firecrawl after `budget check`. Playwright for pages that need JavaScript.

## Output
`signals[]` in `schemas/research_submission.schema.json`:
```json
{"type": "new_terminal", "evidence_level": "confirmed", "verification_method": "page_read",
 "summary": "Opened a terminal in Laredo, TX.", "excerpt": "our new Laredo terminal opened in October",
 "source_url": "https://carrier.example.com/news/laredo", "source_type": "carrier_website", "published_date": "2026-10-14"}
```

## Verify
Right company, not a namesake. Publication date recorded for news, or left null, never estimated. One fact per entry.

## If something goes wrong
- Page blocked, login or CAPTCHA: stop, try the next source, note it in `not_found`.
- No careers page: that is a finding, not a failure.
- Conflicting pay or bonus figures: record both with their URLs.

## Example
Careers page shows OTR reefer and a $5,000 bonus; no news found → two confirmed signals plus `"not_found": ["expansion news in the last 6 months"]`. Not: "struggling to find drivers".

## Compliance and privacy
Do not log in to, or automate, LinkedIn, Facebook, Indeed or similar sites. Do not submit a driver application to see more. Do not record drivers' names or reviews that identify them.
