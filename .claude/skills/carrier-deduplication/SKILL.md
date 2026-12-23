---
name: carrier-deduplication
description: Use when the same trucking company appears twice, when carriers share a name, phone, address or website, when a company has several USDOT numbers, or when checking parent companies, subsidiaries and sister carriers.
---

# Carrier deduplication

One company must not be researched or contacted twice under two names. **Looking alike is not proof of common ownership.**

## Inputs
None for a full check, or two carriers to compare.

## Method
1. `python -m carrier_intel dedupe`. It merges a web-found record into its FMCSA record when the name and the website or state match. It lists carriers sharing a website, name, phone or address as `possible_affiliate, unverified`.
2. Two USDOT numbers = two legal carriers. Never merge them; link them.
3. To verify a link, find a page that **states** the relationship: "a subsidiary of", "part of the ... family of companies", an acquisition press release, or an annual report.
4. Record it in a submission under `affiliations[]` with `status: "verified"`, the `source_url` and `verification_method`, then `ingest`.
5. For a verified group, agree with the user on one lead company to contact, and mention the others in `notes`.

## How much a match means
| Shared | Likely meaning |
|---|---|
| Website | Strong hint, still unverified |
| Phone or street address | Hint. Could be a shared office, permit service or truck stop |
| Name only | Weak. Many unrelated carriers share names |
| Officer name | Weak without another match |

## Source priority
Company's own statement → press release or SEC filing → trade news → FMCSA similarities (hint only).

## Skills and tools
`crm-data-hygiene`, `news-coverage`, `fmcsa-research`.

## Output
`related_name, related_usdot, relationship (parent / subsidiary / sister / possible_affiliate), status, basis, source_url`.

## Verify
Each `verified` link has a page that was read. Suppressing one company: check whether its verified affiliates should be suppressed too, and ask.

## If something goes wrong
- Merge looks wrong: do not edit the database by hand. Tell the user; the merge is listed in the research history.
- Sources conflict about ownership: keep `unverified` and write both in `basis`.

## Example
Two carriers share a phone and street → listed as possible affiliates. A 2024 press release says one bought the other → `parent`, verified, with the link.

## Compliance and privacy
Do not publish or hint at ownership that is not verified. Do not research owners' families to prove a link.
