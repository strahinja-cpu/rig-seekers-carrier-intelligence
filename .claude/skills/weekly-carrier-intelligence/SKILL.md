---
name: weekly-carrier-intelligence
description: Use when Rig Seekers asks for a weekly carrier review, pipeline summary, trends across trucking prospects, or planning of next week's prospecting.
---

# Weekly carrier intelligence

Step back from single leads: is the pipeline healthy, what are we learning, and where should next week's effort go?

## Inputs
None. Settings: `reports.weekly` in `config/research.yaml`.

## Method
1. If the last FMCSA import is over 30 days old, offer `import-fmcsa`.
2. `python -m carrier_intel report weekly` → `output/live/weekly-<date>.md`.
3. `python -m carrier_intel report brief --tier A B` → brief, CSV and JSON.
4. Write the summary:
   - **Pipeline**: A/B/C/D counts and what moved.
   - **Best opportunities**: up to 5, each with its evidence and its main gap.
   - **Hiring behaviour**: who started, stopped or changed.
   - **Pattern**: only if 3 or more carriers show it. Give the count.
   - **Gaps**: the most common missing evidence, and how to close it.
   - **Outcomes**: what outreach reported back.
   - **Next week**: at most 3 actions.
5. If outcomes show that a rule is wrong, propose a config change with the reason. Do not change it yourself.

## Source priority
Database → this week's research files → trade news for context, linked.

## Skills and tools
`news-coverage`, `competitors` and `competitor-profiling` (other driver agencies), `prospecting`.

## Output
The two files and a summary of under 300 words.

## Verify
Each claim about "the market" states how many carriers it rests on. A sample of 10 carriers is described as 10 carriers, not "the industry".

## If something goes wrong
- Fewer than 5 researched carriers: report the numbers and skip trends.
- Score moves came from a config change, not from evidence: say so.

## Example
"12 researched: 1 A, 3 B, 5 C, 3 D. 9 of 12 have no evidence about agencies; that is our main gap. Next week: read vendor pages for the three B carriers first."

## Compliance and privacy
Same as the daily report: stays in `output/`, never committed. No scheduling without approval.
