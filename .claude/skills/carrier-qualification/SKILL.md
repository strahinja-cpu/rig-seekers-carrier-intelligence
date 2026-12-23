---
name: carrier-qualification
description: Use when deciding whether a trucking company fits Rig Seekers' target profile, when a carrier shows as "review" or "excluded", when changing the ICP, or when someone wants to make an exception for a carrier outside the rules.
---

# Carrier qualification

Decide fit using written rules in `config/icp.yaml`. Fit is not interest: a qualified carrier may have no need for us.

## Inputs
A USDOT number already in the database, or a proposed change to the ICP.

## Method
1. `python -m carrier_intel qualify`, then `report carrier --usdot N` for the reasons.
2. **eligible** - continue to research.
3. **excluded** - stop. State the rule that excluded it.
4. **review** - settle each listed reason with evidence:

| Reason | How to settle it |
|---|---|
| Fleet number over 24 months old | Newer FMCSA filing, or the carrier's own website. Record it as a `fleet_claim` |
| Few tractors | Does the careers page ask for CDL-A? No = not a target |
| Name suggests bus, waste, concrete, moving, towing | Read what they haul. Non-CDL-A work = reject |
| Name suggests brokerage | Does it run its own trucks and hire its own drivers? No = reject |
| Status or classification not confirmed | `fmcsa-research` |

5. After settling it, tell the user the result. They approve or reject; you do not.

## Exceptions
Only for a carrier the rules exclude, and only with evidence of a real opportunity (example: 62 trucks and a published call for recruiting agencies). The user must agree and give their name:
`python -m carrier_intel exception add --usdot N --reason "..." --evidence-url https://... --by "Name"`

## Source priority
FMCSA record → carrier website → careers page → news.

## Skills and tools
`icp-definition` for changing the profile, `lead-scoring-qualification` for method. Next: `hiring-signal-research`.

## Output
`status` (eligible / review / excluded / exception) and `reasons` (list), as stored by the pipeline.

## Verify
Every status has a reason a person can check. No ICP limit was changed to make one carrier fit.

## If something goes wrong
- A clear target is excluded: check the FMCSA data first (inactive number, second USDOT number), then consider an exception.
- After an ICP edit, `qualify` reports an error: undo the edit and show the message.

## Example
"Why is this one in review?" → "It reports 140 power units but only 30 tractors. Its careers page lists Class B delivery jobs only. I suggest rejecting it. Do you agree?"

## Compliance and privacy
Judge companies by business facts only. Never use the ethnicity, religion, nationality or gender of owners or staff.
