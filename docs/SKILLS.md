# Skill inventory

44 skills in `.claude/skills/`: 14 of our own and 30 from others.

## Our skills

| Skill | Purpose |
|---|---|
| `carrier-discovery` | Import FMCSA carriers, pick a batch |
| `fmcsa-research` | Official identity, authority, fleet |
| `carrier-qualification` | ICP decision and exceptions |
| `carrier-company-research` | Full research of one carrier |
| `hiring-signal-research` | Driver hiring and expansion evidence |
| `agency-compatibility-research` | Do they use, invite or refuse recruiters? |
| `decision-maker-discovery` | Who decides |
| `contact-verification` | Current job, usable email |
| `carrier-lead-scoring` | Run and explain scores |
| `carrier-deduplication` | Duplicates and ownership |
| `prospect-monitoring` | What changed |
| `daily-carrier-report` | Daily report |
| `weekly-carrier-intelligence` | Weekly review |
| `outreach-handoff` | Approve, export, record outcomes |

## Installed skills

Installed 2026-12-23 with `skills` 1.12.2, project level, copied unchanged with their reference files, target agent `claude-code`. Exact commits and file hashes: [`skills-lock.json`](../skills-lock.json).

### [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills)
Commit `52e78c716af7`. Licence: MIT. Uses `.agents/product-marketing.md` for context.

| Skill | Version | Used for |
|---|---|---|
| `competitor-profiling` | 2.1.9 | Studying other driver agencies |
| `competitors` | 2.3.4 | Comparison pages against other agencies |
| `customer-research` | 2.0.9 | Learning what carriers say they need |
| `prospecting` | 1.10.0 | Finding and judging prospects, buying signals |
| `reverse-engineer-marketing` | 1.2.2 | How a carrier or agency advertises |

### [manypicom/sales-skills](https://github.com/manypicom/sales-skills)
Commit `6ac9a24cca1a`. Licence: MIT. Text only. Some mention the paid ManyPI service; we do not use it.

| Skill | Version | Used for |
|---|---|---|
| `catch-all-risky-emails` | - | Unconfirmable addresses |
| `crm-data-hygiene` | - | Cleaning and duplicates |
| `email-verification` | - | Email statuses |
| `funding-news-signals` | - | Expansion and leadership news |
| `icp-definition` | - | Changing the ideal carrier profile |
| `job-posting-signals` | - | Reading job ads as signals |
| `lead-enrichment` | - | Filling missing fields |
| `lead-scoring-qualification` | - | Scoring method |
| `lead-sourcing` | - | Where to find companies |
| `linkedin-prospecting` | - | Manual LinkedIn method |
| `outbound-compliance` | - | Email law basics |
| `suppression-list-management` | - | Do-not-contact lists |
| `web-scraping-lead-data` | - | Structured extraction, limits |

### [firecrawl/firecrawl-claude-plugin](https://github.com/firecrawl/firecrawl-claude-plugin)
Commit `1378a5002434`. Licence: MIT (`firecrawl-deep-research`: ISC). Plugin version 2.22.0. Uses the Firecrawl MCP connection.

| Skill | Version | Used for |
|---|---|---|
| `business-contact-research` | - | Published business contacts |
| `enrich-lead` | - | Professional enrichment |
| `find-leads` | - | Lead generation |
| `firecrawl` | - | Live search and page reading |
| `firecrawl-deep-research` | - | Deep research |
| `job-postings` | - | Job openings |
| `news-coverage` | - | News research |

### [firecrawl/skills](https://github.com/firecrawl/skills)
Commit `611c70863330`. Licence: ISC. Command-line versions, for what the MCP connection lacks. Need `FIRECRAWL_API_KEY`.

| Skill | Version | Used for |
|---|---|---|
| `firecrawl-agent` | - | Structured data extraction |
| `firecrawl-company-directories` | 0.1.0 | Lists from directories |
| `firecrawl-crawl` | - | Website crawling |
| `firecrawl-map` | - | Listing pages of a site |
| `firecrawl-scrape` | - | Scraping, from the command line |

## Review before installing

All files were compared with a separate download of each repository: identical. A pattern search covered downloads piped to a shell, deletions, hidden instructions, keys and telemetry; the only script was read in its risky parts, not line by line.

- **One script:** `reverse-engineer-marketing/scripts/teardown.mjs`. It reads public sources such as the Internet Archive and SEC. It has no code that runs other programs. If you use its GitHub command, it sends your `GITHUB_TOKEN` to api.github.com only. It runs only when asked.
- **Firecrawl command-line skills** pre-approve `firecrawl` commands. `.claude/settings.json` overrides this so that Claude asks first. They also suggest a global install; use `npx firecrawl-cli@1.32.0` instead.
- **`email-verification`** shows a paid ManyPI address. Do not send contacts there without approval.

## Left out on purpose

| Item | Why |
|---|---|
| `firecrawl-monitor` | Creates recurring paid jobs |
| `firecrawl-lead-gen`, `firecrawl-lead-research`, `firecrawl-job-postings`, `firecrawl-business-contacts`, a second `firecrawl` and `firecrawl-deep-research` | Same purpose as the plugin versions installed |
| Firecrawl plugin itself | The same skills and connection are already in the project |
| About 260 other Firecrawl workflow and "Alexandria" skills | Unrelated. One may be useful later: `trucking-carrier-safety-vetting` (paid FMCSA lookups) |

## Updating

```bash
npx -y skills@1.12.2 check
```
Review the changes on GitHub first, then ask Claude to update one source at a time and run the tests.
