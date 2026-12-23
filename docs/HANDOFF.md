# Handoff to rig-seekers-carrier-outreach

Contract: [`schemas/outreach_handoff.schema.json`](../schemas/outreach_handoff.schema.json), version 1.0.
When this was built (2026-12-23) the outreach repository was still empty, so there was no format to match. This schema is the proposal it should adopt; copy it there.

**File:** `output/live/handoff-live-<date>.json`. It contains contact details and both repositories are public. Move it by hand into a git-ignored folder.

## What the outreach side must do
1. Validate the file against the schema. Stop if it fails.
2. Stop if `data_label` is `test`.
3. Email only contacts with `email_ok_to_send: true`. Otherwise use the business phone or do nothing.
4. State only what is in `facts` and `company`. Never use anything in `do_not_say`.
5. Check its own opt-out list as well, at the time of sending.
6. Return each result with its `lead_id`:

```bash
python -m carrier_intel outcome --lead-id rs-1234567-20261223 --status unsubscribed --email person@carrier.example.com
```

Statuses: `contacted`, `replied`, `meeting`, `not_interested`, `bounced`, `unsubscribed`. The last two suppress the address; `not_interested` suppresses the carrier.

## Example lead (fictional)
```json
{
  "lead_id": "rs-99000001-20261223",
  "company": {"legal_name": "FICTIONAL PRAIRIE HAULERS LLC", "usdot": 99000001, "state": "TX", "trailer_types": ["dry_van"],
    "fleet": {"power_units": 120, "category": "70-149", "source": "FMCSA Company Census File", "reported_date": "2026-10-24"}},
  "contacts": [{"full_name": "Tessa Testperson", "title": "President", "role": "primary", "email": "tessa@prairie.example.com",
    "email_status": "published", "email_ok_to_send": true, "employment_verified_on": "2026-12-21", "evidence_url": "https://prairie.example.com/about"}],
  "facts": [{"type": "agency_invitation", "statement": "Vendor page invites recruiting agencies to apply as partners.",
    "last_seen": "2026-12-21", "source_url": "https://prairie.example.com/vendors"}],
  "agency_compatibility": "confirmed_yes",
  "outreach": {"angle": "They publicly invite recruiting partners. Follow their stated process and reference it.",
    "do_not_say": ["Do not say or imply that they have a driver shortage. Job ads alone do not show that."]},
  "priority": {"score": 93, "tier": "A"},
  "approval": {"approved_by": "Demo User", "approved_on": "2026-12-23", "note": null},
  "last_researched": "2026-12-21", "suppression_checked_on": "2026-12-23"
}
```
