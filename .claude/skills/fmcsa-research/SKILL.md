---
name: fmcsa-research
description: Use when checking a trucking company's official federal record, such as USDOT or MC number, operating status, for-hire authority, fleet size, or MCS-150 filing date, or when matching a company name or website to its USDOT number.
---

# FMCSA research

Establish who a carrier officially is. Every number is reported with its source and the date it was filed.

## Inputs
One of: USDOT number, MC number, or legal name plus state.

## Method
1. Look in our database first: `python -m carrier_intel report carrier --usdot N`.
2. Not there, or the filing is old: `python -m carrier_intel add-carrier --usdot N`. It reads that carrier's public SAFER page and saves it. No key needed. Read `entity_type` and `operating_authority` in the result: a broker-only record is not a target.
3. With a `FMCSA_WEBKEY`, `lookup --usdot N` shows the QCMobile API answer. If both fail, open https://safer.fmcsa.dot.gov/CompanySnapshot.aspx by hand or in the Playwright browser, one carrier at a time.
4. Only a name: search `"<legal name>" USDOT <state>`, then confirm the number on SAFER. Accept a match only when the **name and one more fact** agree (city, phone, or address).

## Reading the record
| Field | Meaning | Trap |
|---|---|---|
| `status_code` A | USDOT number is active | Active does not mean it has for-hire authority |
| `classdef` | For-hire, private, exempt... | "Private property" alone = not a target |
| `power_units` | Trucks + tractors the carrier reported | Includes straight trucks. Compare `tractors` |
| `fleet_report_date` | Date of the MCS-150 filing | Updated about every two years. Can be stale |
| Docket MC / FF / MX | Authority numbers | FF = freight forwarder. MC can be a broker, so check the authority type |

## Source priority
FMCSA census → QCMobile API → SAFER page → everything else. Third-party "DOT lookup" sites are copies: use them to find a number, never as the evidence.

## Skills and tools
Playwright MCP or manual reading for SAFER. Next: `carrier-qualification`.

## Output
`usdot, dockets, legal_name, dba_name, status, for-hire classification, power_units, tractors, filing date, source URL`. In a submission, web fleet numbers go in `carrier.fleet_claims`; they never replace the FMCSA figure.

## Verify
Name, state and USDOT number agree. The filing date is stated beside every fleet number. A filing over 24 months old is called stale.

## If something goes wrong
- Two carriers share a name: list both with city and state and ask. Do not choose.
- SAFER is down or blocked: say the record is unconfirmed; leave the carrier in `review`.

## Example
"Is Acme Freight bigger than 70 trucks?" → "FMCSA lists 84 power units (79 tractors), filed 2025-11-03, USDOT 1234567. Self-reported, about 13 months old. It qualifies."

## Compliance and privacy
SAFER is offered for one carrier at a time. Never loop `add-carrier` over a list; use `import-fmcsa` for that. Never print `FMCSA_WEBKEY`. Do not collect home addresses for one-person businesses.
