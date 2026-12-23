---
name: decision-maker-discovery
description: Use when finding who at a trucking company decides on driver recruiting or approves recruiting vendors, such as an owner, VP of recruiting, director of driver recruiting, HR director or operations leader, including names, titles and business contact details.
---

# Decision-maker discovery

Find one primary and, if there really is one, one secondary contact who can say yes to a recruiting partner.

## Inputs
Carrier name, website, fleet size. A finished `carrier-company-research` helps.

## Who to look for (`config/titles.yaml`)
| Fleet | Primary | Secondary |
|---|---|---|
| 70-149 | Owner, president, GM, recruiting manager | Operations, safety or HR lead |
| 150-499 | VP or director of (driver) recruiting | President, COO, HR director |
| 500+ | VP or director of recruiting, talent acquisition | Procurement, VP HR, operations |

Fleet size unknown: use the 150-499 row. A recruiter who only calls drivers is not a decision-maker at a large carrier.

## Method
1. Company website: team, about, contact, news pages.
2. Recent press releases and trade articles that quote people with their titles.
3. Search: `"<name>" ("director of recruiting" OR "VP of recruiting" OR president)`. Keep public profile links that search shows. Do not open or automate LinkedIn.
4. Still missing on an A or B carrier: Firecrawl `people_company_search`, or Apollo if approved, after `budget check`.
5. The FMCSA filing officer (`fmcsa_officer_unverified`) is a name to search for, not an answer.
6. Send every person to `contact-verification`.

## Source priority
Company website → press release → trade news → licensed data provider → public profile seen in search → FMCSA officer name.

## Skills and tools
`find-leads`, `enrich-lead`, `linkedin-prospecting` (manual method), `business-contact-research` (company-level contacts), `lead-enrichment`.

## Output
`contacts[]` in the submission: `full_name, title, role, relevance, profile_url, employment_status, evidence_url, verification_method`, and email or phone **only if found**, with status and source.

## Verify
- `relevance` explains why this person can approve or influence a vendor.
- `verified_current` only if a page you **read** shows them in the role now. A search snippet = `unverified`.
- Two different people for primary and secondary. One good contact is better than an invented second.

## If something goes wrong
- Nobody found: say so in `not_found`, and record the main office number in `carrier.phone` with `phone_source_url`. A driver-applicant line is not a contact for a decision-maker.
- Sources disagree on the title: use the newest dated source and mention the other in `notes`.
- Common name: confirm the company on the same page as the name.

## Example
Website "Leadership" page lists "Dana Example, VP of Driver Recruiting" → primary, `verified_current`, `page_read`. No email on the page → leave the email out. Do not write `dexample@...` because colleagues use that pattern.

## Compliance and privacy
Business roles and business contact details only. No personal emails, mobile numbers from people-search sites, home addresses, ages, families or photos.
