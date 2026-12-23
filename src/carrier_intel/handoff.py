"""Export approved leads for the rig-seekers-carrier-outreach repository, and take outcomes back."""
from __future__ import annotations

import json
from pathlib import Path

import jsonschema

from . import normalize as n
from . import profiles
from .config import ROOT, Config
from .controls import suppress
from .db import db_label, log_history, today

SCHEMA_PATH = ROOT / "schemas" / "outreach_handoff.schema.json"
OUTCOMES = ("contacted", "replied", "meeting", "not_interested", "bounced", "unsubscribed")


def blockers(p: dict, cfg: Config, as_of: str) -> list[str]:
    """Every reason this carrier may not go to outreach yet."""
    out = []
    if p["suppressed"]:
        out.append(p["suppressed"])
    if p["approval"] != "approved":
        out.append("not approved by a person")
    if p["qualification"] not in ("eligible", "exception", "review"):
        out.append(f"ICP status is {p['qualification']}")
    if not p["score"]:
        out.append("not scored")
    if p["agency_compatibility"]["status"] == "confirmed_no":
        out.append("confirmed policy against outside recruiters")
    age = n.days_between(p["last_researched"], as_of)
    if age is None or age > cfg.research["freshness_days"]["handoff_max_age"]:
        out.append("research is missing or too old")
    c = p["primary_contact"]
    if not c or c["employment_status"] != "verified_current":
        out.append("no primary contact with currently verified employment")
    elif not (c["email_ok_to_send"] or c["business_phone"]):
        out.append("no usable business email or phone for the primary contact")
    if not _facts(p):
        out.append("no confirmed fact to base a message on")
    return out


def _facts(p: dict) -> list[dict]:
    signals = p["agency_compatibility"]["evidence"] + p["expansion_signals"] + p["hiring_activity"]
    return [{"type": s["type"], "statement": s["summary"], "excerpt": s["excerpt"], "published_date": s["published_date"],
             "last_seen": s["last_seen"], "source_url": s["source_url"]}
            for s in signals if s["certainty"] == "confirmed"]


def lead(p: dict, carrier, lead_id: str, as_of: str) -> dict:
    sure = lambda key: [f["value"] for f in p[key] if f["certainty"] == "confirmed"]
    contacts = [c for c in (p["primary_contact"], p["secondary_contact"]) if c and c["employment_status"] == "verified_current"]
    return {
        "lead_id": lead_id,
        "company": {"legal_name": p["company_name"], "dba_name": p["dba_name"], "usdot": p["usdot"], "dockets": p["dockets"],
                    "website": p["website"], "city": p["headquarters"]["city"], "state": p["headquarters"]["state"],
                    "trailer_types": sure("trailer_types"), "operating_models": sure("operating_models"),
                    "fleet": {k: p["fleet"][k] for k in ("power_units", "category", "source", "reported_date")}},
        "contacts": [{"full_name": c["full_name"], "title": c["title"], "role": c["role"], "relevance": c["relevance"],
                      "email": c["business_email"], "email_status": c["email_status"], "email_ok_to_send": c["email_ok_to_send"],
                      "phone": c["business_phone"], "profile_url": c["profile_url"],
                      "employment_verified_on": c["last_verified"], "evidence_url": c["evidence_url"]} for c in contacts],
        "facts": _facts(p),
        "agency_compatibility": p["agency_compatibility"]["status"],
        "outreach": {"angle": p["outreach_angle"], "do_not_say": p["do_not_say"]},
        "priority": {"score": p["score"]["score"], "tier": p["score"]["tier"]},
        "approval": {"approved_by": carrier["approval_by"], "approved_on": carrier["approval_at"], "note": carrier["approval_note"]},
        "last_researched": p["last_researched"], "suppression_checked_on": as_of,
    }


def export(con, cfg: Config, out_dir: Path, as_of: str | None = None, again: bool = False) -> dict:
    as_of = as_of or today()
    leads, held = [], []
    chosen = []
    for carrier in con.execute("SELECT * FROM carriers WHERE approval='approved' ORDER BY legal_name").fetchall():
        p = profiles.build(con, carrier, cfg, as_of)
        why = blockers(p, cfg, as_of)
        if not again and con.execute("SELECT 1 FROM handoffs WHERE carrier_id=?", (carrier["id"],)).fetchone():
            why.append("already handed off (use --again to resend)")
        if why:
            held.append({"company": p["company_name"], "why": why})
            continue
        lead_id = f"rs-{carrier['usdot'] or 'c' + str(carrier['id'])}-{as_of.replace('-', '')}"
        leads.append(lead(p, carrier, lead_id, as_of))
        chosen.append((carrier["id"], lead_id))
    doc = {"schema_version": "1.0", "data_label": db_label(con), "generated_on": as_of,
           "producer": "rig-seekers-carrier-intelligence", "leads": leads}
    jsonschema.validate(doc, json.loads(SCHEMA_PATH.read_text()))
    path = None
    if leads:
        path = Path(out_dir) / f"handoff-{doc['data_label']}-{as_of}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(doc, indent=2, ensure_ascii=False))
        with con:
            for carrier_id, lead_id in chosen:
                con.execute("INSERT OR REPLACE INTO handoffs (carrier_id, lead_id, status, exported_at, file) VALUES (?,?,?,?,?)",
                            (carrier_id, lead_id, "exported", as_of, path.name))
                log_history(con, carrier_id, "handed_off", lead_id, as_of)
    return {"file": str(path) if path else None, "leads": len(leads), "held_back": held}


def outcome(con, lead_id: str, status: str, email: str | None = None) -> None:
    """Record what outreach reported. Opt-outs and bounces are suppressed immediately."""
    if status not in OUTCOMES:
        raise ValueError(f"status must be one of: {', '.join(OUTCOMES)}")
    row = con.execute("SELECT * FROM handoffs WHERE lead_id=?", (lead_id,)).fetchone()
    if not row:
        raise ValueError(f"Unknown lead id {lead_id}")
    if status in ("unsubscribed", "bounced") and not email:
        raise ValueError(f"'{status}' needs --email so the address can be suppressed")
    if email and status in ("unsubscribed", "bounced"):
        suppress(con, "email", email, status, "outreach")
    if status == "not_interested":
        usdot = con.execute("SELECT usdot FROM carriers WHERE id=?", (row["carrier_id"],)).fetchone()[0]
        if usdot:
            suppress(con, "usdot", str(usdot), "said not interested", "outreach")
    with con:
        con.execute("UPDATE handoffs SET status=? WHERE id=?", (status, row["id"]))
        log_history(con, row["carrier_id"], "outreach_outcome", f"{lead_id}: {status}")
