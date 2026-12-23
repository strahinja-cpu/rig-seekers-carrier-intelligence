# Data dictionary

SQLite file `data/carriers.db`. The exact definition is in [`src/carrier_intel/db.py`](../src/carrier_intel/db.py). Dates are `YYYY-MM-DD`.

| Table | One row is | Key columns |
|---|---|---|
| `carriers` | One company, usually one USDOT number | `usdot`, `legal_name`, `dba_name`, `power_units`, `fleet_source`, `fleet_report_date` (filing date), `fleet_retrieved_at` (our download), `qualification`, `qualification_reasons`, `approval`, `last_researched` |
| `dockets` | One MC, MX or FF number | `docket`, `status` |
| `fleet_observations` | One fleet number from one source | `power_units`, `source_type`, `source_url`, `reported_date` |
| `carrier_facts` | A trailer type, operating model, driver type or location | `kind`, `value`, `evidence_level`, `source_url` |
| `affiliations` | A link between two companies | `relationship`, `status` (unverified / verified / rejected), `basis`, `source_url` |
| `signals` | One piece of hiring, agency or expansion evidence | `type`, `evidence_level`, `verification_method`, `summary`, `excerpt`, `published_date`, `first_seen`, `last_seen`, `closed_at` |
| `signal_observations` | One check of a signal | `observed_date`, `state` (open / closed) |
| `source_records` | One web page or API record used | `url`, `source_type`, `first_retrieved`, `last_retrieved` |
| `contacts` | One person at one carrier | `title`, `role`, `employment_status`, `email_status`, `evidence_url`, `last_verified` |
| `lead_scores` | One score on one day | `score`, `tier`, `breakdown`, `missing`, `flags`, `rules` (fingerprint of the config) |
| `research_history` | One event | `action`, `detail`, `happened_at` |
| `suppressions` | One do-not-contact entry | `kind` (usdot / domain / email / company), `value`, `reason`, `expires_at` (empty = forever) |
| `exceptions` | One manual ICP exception | `reason`, `evidence_url`, `approved_by` |
| `handoffs` | One lead sent to outreach | `lead_id`, `status`, `file` |
| `usage` | One use of a paid tool | `provider`, `amount`, `run` |
| `checkpoints` | Progress of an unfinished import | `job`, `position` |

## Values
- **qualification:** `eligible`, `review` (a person should look), `excluded`, `exception`
- **email_status:** `verified` (service confirmed), `published` (on an official page), `catch_all`, `risky`, `unverified`, `none`. Only the first two may be emailed. `guessed` and `invalid` are accepted in a submission but never stored.
- **employment_status:** `verified_current`, `unverified`, `former`. Shown as `needs_reverification` after 90 days.
- **agency status:** `confirmed_yes`, `possible`, `unknown`, `possible_no`, `confirmed_no`
- **signal types and points:** `config/signals.yaml`

## FMCSA columns we use
From the [Company Census File](https://data.transportation.gov/Trucking-and-Motorcoaches/Company-Census-File/az4n-8mr2). The list is in `config/research.yaml` and is compared with the live dataset at every import.

| FMCSA column | Ours | Note |
|---|---|---|
| `dot_number` | `usdot` | Unique |
| `status_code` | same | A active, I inactive, P pending |
| `classdef` | same | For-hire, private, exempt... |
| `power_units` | same | Trucks + tractors, self-reported |
| `owntract` + `trmtract` + `trptract` | `tractors` | Owned, term-leased, trip-leased |
| `owntruck` + `trmtruck` + `trptruck` | `trucks` | Straight trucks |
| `mcs150_date` | `fleet_report_date` | Date of the filing |
| `docket1`-`docket3` with prefix | `dockets` | MC, MX, FF |
| `crgo_*` | `cargo_hints` | Hint about equipment. Not scored |
| `company_officer_1` | `fmcsa_officer` | Unverified lead |
| `email_address`, `cell_phone` | not imported | Often personal |

`add-carrier` fills the same fields from the public SAFER page for one carrier, with `fleet_source` = `FMCSA SAFER Company Snapshot`. SAFER has no tractor count, so `tractors` stays empty unless the bulk list supplied it.

## Other fields you see in reports
- **website_source_url** (`carriers`): the page that proves the website belongs to the carrier. Empty = not proven, no points.
- **research_notes**, **not_found**: from the latest `researched` event in `research_history`.
- **score_note**: appears when a carrier fits but has a C or D because little is verified.
