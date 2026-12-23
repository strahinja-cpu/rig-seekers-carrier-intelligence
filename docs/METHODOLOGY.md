# Research method

## Evidence
| Term | Meaning |
|---|---|
| `confirmed` | The source was read and states the fact |
| `inferred` | A conclusion, or only a search snippet was seen. Counts 40% |
| `page_read`, `api`, `manual`, `search_excerpt` | How it was checked |
| first seen / last seen | Dates **we** saw it. Not the date it began |
| published | The source's own date. Left empty when unknown; undated news counts 25% |

The pipeline enforces this, whatever a researcher writes: it downgrades `confirmed` claims based on snippets, refuses future dates and claims without a URL, removes personal email addresses, and does not store guessed ones.

## Order of sources
1. FMCSA (identity, authority, fleet size)
2. The carrier's own website and application pages
3. Press releases and trade news
4. Public job listings
5. Directories and licensed data providers
6. Public social posts visible without login

LinkedIn, Facebook, Indeed, Glassdoor and ZipRecruiter are not fetched automatically. Use what a search engine shows, a licensed provider, or look by hand.

## What the evidence does not show
- **A driver ad** shows advertising. Large fleets advertise all year.
- **A renewed ad** may simply never be taken down.
- **A larger FMCSA number** may be a corrected form.
- **An agency's ad for a carrier** does not prove a contract.
- **No evidence about agencies** means unknown, not no.
- **A shared phone or address** does not prove common ownership.

## Fleet size
FMCSA counts come from the bulk list, or from the SAFER page for a single carrier (SAFER is offered for one-at-a-time queries, so we never loop over it). Both use the carrier's MCS-150 form, normally updated every two years. We store the number, its source, the filing date and the date we downloaded it. Filings over 24 months old put the carrier in `review`. A number from a website is stored next to the FMCSA number and never replaces it.

## Score
Rules: `config/scoring.yaml` and `config/signals.yaml`. Each signal type counts once per carrier, using its strongest evidence:

`points × age factor × (0.4 if inferred)`, then each part is capped at its maximum.

The report lists each point with its link, and everything that is missing. A `D` can mean a poor fit or simply little verified evidence; the report says which. A confirmed no-agency policy caps the total at 39. Each stored score records a fingerprint of the rules used, so a change in rules is not mistaken for a change at the carrier.

The weights are starting assumptions, not measured results. After about 30 outreach outcomes, compare them with what really happened and adjust.

## Privacy and compliance
Business contacts only. We do not import the FMCSA `email_address` and `cell_phone` columns because they are often personal. Suppressions apply to research queues, reports and handoffs. This is not legal advice: check email, call and text rules (CAN-SPAM, TCPA, Do Not Call, state law) before outreach.
