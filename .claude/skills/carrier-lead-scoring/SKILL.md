---
name: carrier-lead-scoring
description: Use when ranking or prioritising trucking company leads, explaining why a carrier got its A/B/C/D priority or score, comparing carriers, or changing the scoring weights.
---

# Carrier lead scoring

The code calculates the score from stored evidence, so the same evidence always gives the same score. Your job is to run it, explain it and find what is missing. **Never write a score yourself.**

## Inputs
Researched carriers in the database. Optional: a proposed weight change.

## The model (`config/scoring.yaml`, `config/signals.yaml`)
| Part | Max | Rewards |
|---|---|---|
| Carrier fit | 20 | Active for-hire, 70+ trucks, matching work, website. No extra for being bigger |
| Hiring signals | 25 | Current driver and recruiter hiring |
| Agency compatibility | 25 | Evidence that they use or invite outside recruiters |
| Expansion | 10 | New contract, terminal, trucks |
| Decision-maker | 10 | Verified current person who can be reached |
| Evidence quality | 10 | Recent, independent sources |

Evidence loses value with age (100% to 30 days, 75% to 60, 50% to 90, 25% to 180, then 0). Inferred evidence counts 40%. A confirmed no-agency policy caps the score at 39.

A = 80+, B = 60-79, C = 40-59, D = under 40.

## Method
1. `python -m carrier_intel score`
2. `python -m carrier_intel report brief` (all) or `report carrier --usdot N` (one).
3. Explain: the two strongest parts, the biggest gap, and the one piece of research that could change the priority.

## Source priority
The database only. If the score looks wrong, the evidence is wrong or missing: fix that through research and `ingest`.

## Skills and tools
`lead-scoring-qualification` for general method. Next: `outreach-handoff` for approved A and B leads.

## Output
`score, tier, breakdown{part: points, max, why[]}, missing[], flags[], scored_on`.

## Verify
The parts add up to the total. Every point has a source link. Flags are shown to the user before the score.

## If something goes wrong
- Everything scores low: normal when agency evidence is missing. An unknown is not a zero-quality lead; say what is missing.
- "weights add up to ...": the config edit broke the total of 100. Fix the numbers.

## Example
"Why is a 2,000-truck fleet only a D?" → "Size earns no extra points. We have only one unconfirmed job ad, and nothing about agencies or who runs recruiting. Reading its careers page is the next step."

## Compliance and privacy
Call scores a research priority. Never call them a probability, a conversion rate or a prediction. Do not raise a score because someone likes the company.
