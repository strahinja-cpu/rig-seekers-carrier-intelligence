---
name: agency-compatibility-research
description: Use when finding out whether a trucking company works with outside recruiters, recruiting agencies, staffing vendors or independent recruiters, has an agency partner page, or states that it does not accept agency submissions.
---

# Agency compatibility research

Answer one question: is there evidence that this carrier uses, invites or refuses outside recruiters? It is worth 25 of 100 points, so it must rest on evidence. **"Unknown" is the usual and correct answer.**

## Inputs
Carrier name, website, and its careers page URL.

## Method
1. Read the careers page footer and FAQ, the corporate jobs page and the vendor or supplier page. Look for "agencies", "third party", "recruiting partners", "unsolicited resumes".
2. Search:
   - `"<name>" driver recruiting agency partner`
   - `"<name>" "third-party recruiters" OR "recruiting agencies" OR "independent recruiters"`
   - `site:<domain> agency OR vendor OR "recruiting partner"`
3. Check whether a driver agency advertises jobs *for* this carrier by name. Read the page: an agency can list a carrier without a contract.
4. Record the finding, or record that nothing was found.

## What counts
| Evidence | Type | Level |
|---|---|---|
| Carrier's own page invites agencies | `agency_invitation` | confirmed |
| Carrier or agency states a current working relationship | `uses_recruiting_agency` | confirmed |
| Carrier says it pays independent recruiters per hire | `uses_independent_recruiters` | confirmed |
| Agency ad names the carrier, relationship not stated | `uses_recruiting_agency` | inferred |
| "We do not accept agency submissions" | `no_agency_policy` | confirmed |
| Many job ads, big fleet, high turnover | nothing | Not evidence of agency use |
| Driver referral bonus for employees | `referral_bonus` | Not evidence of agency use |

If a page or snippet gives only part of the name ("Coldchain") and does not show which company it means, do not record a signal. Open the page to settle it, or put it in `notes`.

A policy about *corporate* résumés may not cover drivers. Quote it, and record it as `inferred` if the scope is unclear.

## Source priority
Carrier's own page → the agency's client page or case study → news → job ads.

## Skills and tools
`firecrawl-deep-research` (A-priority carriers only), `competitor-profiling` (to study the agencies found). Next: `carrier-lead-scoring`.

## Output
`signals[]` entries with an exact `excerpt`, or `"not_found": ["agency policy or partnerships"]`.

## Verify
The excerpt is on the page. It concerns recruiting drivers. It is about this carrier, not its parent, unless the parent's page says it applies.

## If something goes wrong
Evidence both ways: record both. The pipeline flags the conflict, and a person decides.

## Example
FAQ says "We do not work with third-party recruiters" → `no_agency_policy`, confirmed, with the quote. The score is capped and the profile says DO NOT PITCH. That saves us an unwanted call.

## Compliance and privacy
Never pose as a driver, client or agency to get an answer. Never contact the carrier during research. Respect a stated no-agency policy.
