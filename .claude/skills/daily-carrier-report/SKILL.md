---
name: daily-carrier-report
description: Use when Rig Seekers asks for today's carrier report, a morning update on prospects, today's best trucking leads, or what to research today.
---

# Daily carrier report

A one-minute read: what changed, who to look at, what to do next.

## Inputs
None. Settings: `reports.daily` in `config/research.yaml`.

## Method
1. `python -m carrier_intel report daily` → `output/live/daily-<date>.md`.
2. Read it. Open the evidence links of any new A lead before you recommend it.
3. Answer in chat, in this order:
   1. **Decide today**: A and B leads waiting for approval, at most 3, one line each: why, and the biggest unknown.
   2. **Changed since yesterday**: new and closed signals.
   3. **Research next**: up to 5 carriers.
   4. **Problems**: stale contacts, budget, failed imports.
4. Offer to start the first research item.

This reports stored data. It does no new research and spends nothing. If the user wants fresh facts, run `prospect-monitoring` first.

## Source priority
The database only.

## Skills and tools
`prospect-monitoring`, `carrier-company-research`, `outreach-handoff`.

## Output
The Markdown file, plus the chat summary above.

## Verify
Numbers match the file. Unconfirmed items are called unconfirmed. If the banner says FICTIONAL TEST DATA, say that first.

## If something goes wrong
- "No researched carriers yet": suggest `carrier-discovery`.
- Nothing changed: say "Nothing changed" and stop. Do not fill the space.

## Example
"One lead needs your decision: Example Carrier (A, 84). It invites agencies on its vendor page. Unknown: who approves vendors. Nothing else changed. Next I suggest researching 3 Ohio flatbed carriers."

## Compliance and privacy
Reports contain contact details. Keep them in `output/`, never commit them, and share them only when the user asks. Do not schedule this report without approval (`docs/OPERATIONS.md`).
