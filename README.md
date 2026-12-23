# Rig Seekers carrier intelligence

This finds American trucking companies that may want help hiring CDL-A drivers. It researches them, shows the proof, ranks them, and prepares approved leads for your outreach.

You use it by **talking to Claude** in this repository. You do not need to type commands.

## Before you start
⚠️ **This repository is public on GitHub.** Research, contacts and reports are therefore kept out of it automatically: they stay in the `data` and `output` folders on the machine where Claude works. To keep them in GitHub, first make the repository private (GitHub → Settings → General → Danger Zone → Change visibility).

In a cloud session, those folders disappear when the session ends. Ask Claude to send you the files before you finish.

First-time setup takes about 10 minutes: [docs/SETUP.md](docs/SETUP.md).

## What to say to Claude
| You want | Say |
|---|---|
| New companies | "Find 10 new flatbed carriers in Ohio and Indiana." |
| Research on one | "Research USDOT 1234567." |
| Today's update | "Give me the daily carrier report." |
| A review of the week | "Prepare the weekly carrier intelligence." |
| The reason for a score | "Why is this carrier only a C?" |
| To approve | "Approve Example Carrier. My name is ..." |
| To drop one for good | "Reject this carrier, they hire only Class B." |
| To pause one | "Reject it, but look again in June." |
| Never to contact someone | "Put example.com on the do-not-contact list." |
| Leads for outreach | "Prepare the outreach handoff." |
| To see it work with made-up companies | "Run the demo." |

More examples: [docs/PROMPTS.md](docs/PROMPTS.md).

## How it works
1. **Find.** It downloads the government's list of trucking companies (FMCSA) and keeps active, for-hire carriers with 70+ trucks. This needs a free key ([setup step 3](docs/SETUP.md#3-free-keys)).
2. **Research.** Claude reads the company's website, job ads and news. Each fact is saved with its link and date.
3. **Score.** Each carrier gets 0-100, with every point explained.
4. **Decide.** You approve or reject. Nothing goes further without you.
5. **Hand off.** Approved leads become a file for `rig-seekers-carrier-outreach`.

## Reading the results
| Priority | Score | Meaning |
|---|---|---|
| A | 80-100 | Look at it now |
| B | 60-79 | Promising |
| C | 40-59 | Needs more research |
| D | under 40 | Low priority, or too little verified so far. The report says which |

- The score says **what to look at first**. It does not predict who will buy.
- **confirmed** = we read it on the page. **inferred** = a hint that still needs checking.
- **Agency use: unknown** is normal. Most carriers do not say publicly whether they use agencies.
- Truck counts are reported by the carriers themselves and can be up to two years old. The date is always shown.
- ⚠️ **DO NOT PITCH** = the carrier says it does not accept outside recruiters.

## Changing the rules
Ask Claude, for example "Change the minimum fleet to 100 trucks". The rules are in the `config` folder:

| File | Controls |
|---|---|
| `icp.yaml` | Which carriers fit |
| `scoring.yaml`, `signals.yaml` | How points are given |
| `titles.yaml` | Which job titles to look for |
| `research.yaml` | Spending limits, speed limits, report size |

## Cost
It works without paid tools. Firecrawl has a free monthly allowance, and paid use stops at the limits in `research.yaml`. Apollo stays off until you turn it on. Details: [docs/SETUP.md](docs/SETUP.md#what-it-costs).

## More
[Setup](docs/SETUP.md) · [Prompts](docs/PROMPTS.md) · [Method](docs/METHODOLOGY.md) · [Operations and schedules](docs/OPERATIONS.md) · [Skills](docs/SKILLS.md) · [Data dictionary](docs/DATA_DICTIONARY.md) · [Outreach handoff](docs/HANDOFF.md) · [Tests](docs/TESTING.md)
