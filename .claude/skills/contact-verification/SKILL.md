---
name: contact-verification
description: Use when checking whether a trucking company contact still works there, whether a business email or phone is real and usable, or when contacts are older than 90 days or about to be used for outreach.
---

# Contact verification

Two separate questions: does this person hold this job **now**, and is this address **usable**? Answer each with evidence and a date.

## Inputs
Name, title, company. Optional: email, phone. Or run `python -m carrier_intel queue --mode contacts`.

## Method
1. **Employment.** Open a current page that shows the person, title and company: company site first, then a news item from the last 6 months. Found = `verified_current`. Contradicted = `former`. Neither = `unverified`.
2. **Email.** Use only an address that a page publishes or a provider returns. Give it an honest status:

| Status | Meaning | Can be emailed |
|---|---|---|
| `published` | Shown on the company's own page (URL in `email_source`) | Yes |
| `verified` | A verification service confirmed it (service name in `email_source`) | Yes |
| `catch_all` | Domain accepts everything, so it cannot be confirmed | No |
| `risky`, `unverified` | Not confirmed | No |
| `guessed` | Built from a pattern | Not stored |
| `invalid` | Does not exist | Not stored |

3. **Phone.** Business number from the company's site or a business listing, with its URL.
4. Put the result in a submission with today's `researched_on` and `ingest` it.

## Source priority
Company website → licensed provider (Apollo, Firecrawl enrichment; `budget check` first) → recent news → directory.

## Skills and tools
`email-verification`, `catch-all-risky-emails`, `enrich-lead`, `business-contact-research`, `crm-data-hygiene`.

## Output
Updated `contacts[]` entry with `employment_status, evidence_url, verification_method, email_status, email_source`.

## Verify
"Verified" is never used for something you worked out. "Correct format", "same pattern as a colleague" and "the domain has a mail server" are not verification.

## If something goes wrong
- No verification tool: leave the email `unverified` or out, and suggest the main office phone or a contact form.
- The person has left: record `former`, then look for the successor with `decision-maker-discovery`.

## Example
Trade article from March names the VP of Recruiting; the company team page now shows someone else → old person `former`, new person `verified_current` from the team page.

## Compliance and privacy
Do not send test emails or probe mail servers. Do not store personal addresses (Gmail and similar) or personal mobile numbers. If someone asks to be removed: `suppress add --kind email --value ... --reason "asked for removal"`.
