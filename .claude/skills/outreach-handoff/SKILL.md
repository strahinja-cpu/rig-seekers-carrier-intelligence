---
name: outreach-handoff
description: Use when approved trucking company leads should go to the rig-seekers-carrier-outreach repository, when preparing research for personalised emails, or when recording replies, bounces and opt-outs that came back from outreach.
---

# Outreach handoff

Pass on only what is approved, current and confirmed, so outreach can write truthful emails without repeating the research. **This skill sends nothing to carriers.**

## Inputs
- Leads the user has reviewed.
- The name of the person approving.

## Method
1. Show each candidate: score, flags, evidence links, primary contact, angle. Ask for a decision.
2. Record it only after the user says yes to that carrier:
   `python -m carrier_intel approve --usdot N --by "Name" --note "..."`
   or `reject --usdot N --by "Name" --note "why" [--retry-after YYYY-MM-DD]`
3. `python -m carrier_intel handoff` → `output/live/handoff-live-<date>.json`.
4. Report `held_back` with the reasons, and fix those with the right skill.
5. Give the file to the user, or place it in the outreach repository's git-ignored inbox if they ask. Both repositories are public, so never commit it.
6. When results return: `python -m carrier_intel outcome --lead-id ID --status replied` (also `contacted meeting not_interested bounced unsubscribed`; the last two need `--email`).

## A lead is held back when
It is not approved, suppressed or excluded; it has a confirmed no-agency policy; research is over 45 days old; the primary contact's job is not verified in the last 90 days; there is no usable email or business phone; there is no confirmed fact; or it was already handed off.

## Source priority
The database only.

## Skills and tools
`outbound-compliance`, `suppression-list-management`. The writing itself happens in the outreach repository.

## Output
`schemas/outreach_handoff.schema.json`, version 1.0. Per lead: `company`, `contacts` (with `email_ok_to_send`), `facts` (confirmed only, with links), `outreach.angle`, `outreach.do_not_say`, `priority`, `approval`. See `docs/HANDOFF.md`.

## Verify
`data_label` is `live`. The file validated (the command stops if not). Unconfirmed items appear only under `do_not_say`.

## If something goes wrong
- "leads": 0 - read `held_back`. Do not loosen a check to get a file.
- The outreach repository needs another field: change the schema version in both repositories together.

## Example
"Hand off the A leads" → "Two A leads are waiting. Example Carrier is ready. Sample Lines has no verified contact. Do you approve Example Carrier, and under what name?"

## Compliance and privacy
Never approve on the user's behalf. Never set an address as sendable by hand. Opt-outs are suppressed at once and forever. Commercial email must meet CAN-SPAM (`outbound-compliance`); calls and texts have separate rules (TCPA, Do Not Call), so ask a lawyer when unsure.
