---
name: carrier-discovery
description: Use when Rig Seekers needs new US trucking companies to target, such as "find new carriers", "who should we go after in Texas", "build a carrier list", or when the research queue is empty or the FMCSA data is out of date.
---

# Carrier discovery

Build the pool of possible clients from the official FMCSA census, then pick a small batch worth researching. The goal is a good batch of about 10, not a long list.

## Inputs
| Input | Required | Default |
|---|---|---|
| States | No | Nationwide (`config/icp.yaml`) |
| Batch size | No | 10 (`config/research.yaml`) |
| Freight focus (reefer, flatbed...) | No | Any |

## Method
1. `python -m carrier_intel status` - is there data, and is an import unfinished?
2. If there is no data, or the last import is over 30 days old: `python -m carrier_intel import-fmcsa` (add `--state TX OK` to narrow). It resumes by itself if interrupted, then applies the ICP and flags possible affiliates.
3. `python -m carrier_intel queue --mode discover --limit 10`. The queue takes turns between fleet sizes, so large carriers do not crowd out small ones, and skips suppressed and rejected carriers.
4. For a freight focus, use `cargo_hints` to choose from a longer queue. A hint is what the carrier ticked on a form, not proof of trailer type.
5. Hand each carrier to `carrier-company-research`.

## Source priority
1. FMCSA Company Census File (bulk API or CSV). The only source for a new carrier's fleet size and status.
2. Trade lists, association directories and news, to notice names. Match every name to a USDOT number with `fmcsa-research` before using it.

## Skills and tools
`lead-sourcing`, `prospecting` (method), `firecrawl-company-directories` (public directories). Next: `carrier-company-research`.

## Output
The queue's JSON: `usdot, name, state, power_units, fleet_category, fleet_reported, qualification, why`. Tell the user how many carriers were imported, how many fit, and which batch you suggest with one reason each.

## Verify
- Every carrier in the batch has a USDOT number, 70+ power units and a fleet reporting date.
- `review` carriers are shown with their reason, not mixed in silently.

## If something goes wrong
| Problem | Do this |
|---|---|
| "Network policy blocked" | Ask the user to allow `data.transportation.gov`, or import a CSV they download: `import-fmcsa --csv file.csv` |
| "dataset no longer has: ..." | Stop. Run `schema --full`, compare with the data dictionary, then fix `config/research.yaml` |
| Queue is empty | Say so. Offer to import more states. Do not lower the ICP limits |

## Example
"Find flatbed carriers in Ohio" → `import-fmcsa --state OH` → `queue --mode discover --limit 40` → pick 10 with flatbed cargo hints → "10 of 212 eligible Ohio carriers. The hints suggest flatbed; I'll confirm on their websites."

## Compliance and privacy
FMCSA census data is public. Do not import or look up `email_address` or `cell_phone`; they are often personal. The officer name on a filing is a lead to check, not a verified contact.
