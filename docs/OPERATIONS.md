# Operations

## A normal week
| When | What | About |
|---|---|---|
| Daily | "Daily report", decide on waiting leads, research 3-5 carriers | 15 min of your time |
| Weekly | "Weekly intelligence", hand off approved leads, record outcomes | 30 min |
| Monthly | New FMCSA import, re-verify contacts | 10 min |

## Workflows
| Goal | How |
|---|---|
| Discover | `import-fmcsa` → `queue --mode discover` → research → `ingest` |
| Monitor | `queue --mode monitor` → re-open known pages → `ingest` |
| Contacts | `queue --mode contacts` → verify → `ingest` |
| Changes in hiring | first/last seen dates, closed signals, `renewed_vacancy`, score moves in the reports |
| No recycling | `reject` and `suppress` remove a carrier from queues, reports and handoffs, permanently or until a date |

An interrupted import continues where it stopped. Submissions are stored one carrier at a time, so an error in one does not affect the others.

## Scheduling (off)
Nothing runs by itself. When you are ready, there are two ways:

1. **Claude scheduled task.** Ask: "Every weekday at 7:40, run the daily report." It uses your Claude plan. The database must still exist when it runs. Cloud sessions start empty, so this needs a private place for `data/` first: a private repository or your own computer.
2. **Your own computer.** The daily report costs nothing and uses no AI:
```bash
cd /path/to/rig-seekers-carrier-intelligence && PYTHONPATH=src python3 -m carrier_intel report daily
```
On Mac or Linux, add it to `cron` (`40 7 * * 1-5`). On Windows, use Task Scheduler.

Do not schedule research that uses Firecrawl or Apollo until you have watched a few runs and know their cost.

## Backup
Everything is in `data/carriers.db`. Copy that file to a private place, such as your own drive. To restore it, put it back.

## Problems
| Message | Meaning |
|---|---|
| Network policy blocked ... | The site is not allowed in this Claude environment. See [SETUP](SETUP.md#1-allow-the-websites) |
| firecrawl: ... would pass the per-month limit | Working as intended. Change `config/research.yaml` to raise it |
| dataset no longer has: ... | FMCSA changed its file. Ask Claude to run `schema --full` and update the config |
| This is test data, but the database holds live data | Protection against mixing fictional and real companies |
