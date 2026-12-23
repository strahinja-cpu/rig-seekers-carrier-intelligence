"""Build the full profile of one carrier: facts, evidence, score, angle and next step."""
from __future__ import annotations

import json

from . import normalize as n
from .config import Config
from .controls import email_suppressed, suppression_reason
from .db import today
from .qualify import fleet_category
from .scoring import USABLE_EMAIL, latest, load_signals

ANGLES = [  # first match wins; strongest and most specific first
    ("agency_invitation", "They publicly invite recruiting partners. Follow their stated process and reference it."),
    ("uses_recruiting_agency", "They already use an outside recruiting agency. Offer Rig Seekers as an additional source of CDL-A drivers."),
    ("uses_independent_recruiters", "They already work with independent recruiters. Offer Rig Seekers as an additional source of CDL-A drivers."),
    ("new_dedicated_contract", "New dedicated work means specific seats to fill. Ask how they plan to staff it."),
    ("new_terminal", "A new terminal needs local drivers. Ask about hiring plans for that location."),
    ("fleet_expansion", "They announced added trucks. Ask how they plan to seat them."),
    ("internal_recruiter_job", "They are hiring a driver recruiter. Offer extra recruiting capacity while that seat is open."),
    ("recruiting_manager_job", "They are hiring a recruiting leader. Offer extra recruiting capacity during the transition."),
    ("new_hiring_region", "They are hiring in a new region. Ask whether they need reach there."),
    ("multiple_campaigns", "They are running several driver campaigns. Ask which lanes are hardest to fill."),
    ("active_cdl_a_job", "They are advertising CDL-A jobs. Reference one specific job and ask whether they work with outside recruiters."),
]


def build(con, carrier, cfg: Config, as_of: str | None = None) -> dict:
    as_of = as_of or today()
    cid = carrier["id"]
    signals = load_signals(con, cid, cfg)
    facts = con.execute("SELECT * FROM carrier_facts WHERE carrier_id=? ORDER BY value", (cid,)).fetchall()
    contacts = [_contact(con, c, cfg, as_of) for c in con.execute(
        "SELECT * FROM contacts WHERE carrier_id=? AND employment_status!='former' ORDER BY last_verified DESC", (cid,))]
    primary = next((c for c in contacts if c["role"] == "primary"), None)
    secondary = next((c for c in contacts if c["role"] == "secondary"), None)
    score = latest(con, cid)
    blocked = suppression_reason(con, carrier, as_of)
    open_signals = [_signal(s) for s in signals if not s["closed_at"]]
    agency = [s for s in open_signals if s["component"] == "agency_compatibility"]
    profile = {
        "company_name": carrier["legal_name"], "dba_name": carrier["dba_name"], "website": carrier["website"],
        "usdot": carrier["usdot"],
        "dockets": [d["docket"] for d in con.execute("SELECT docket FROM dockets WHERE carrier_id=? ORDER BY docket", (cid,))],
        "fleet": {"power_units": carrier["power_units"], "category": fleet_category(carrier["power_units"], cfg.icp),
                  "tractors": carrier["tractors"], "drivers": carrier["drivers"], "source": carrier["fleet_source"],
                  "source_url": carrier["fleet_source_url"], "reported_date": carrier["fleet_report_date"],
                  "retrieved_on": carrier["fleet_retrieved_at"],
                  "other_claims": [dict(r) for r in con.execute(
                      """SELECT power_units, source_type, source_url, reported_date FROM fleet_observations
                         WHERE carrier_id=? AND source_type!='fmcsa'""", (cid,))]},
        "headquarters": {"city": carrier["hq_city"], "state": carrier["hq_state"], "phone": carrier["phone"]},
        "trailer_types": _facts(facts, "trailer_type"), "operating_models": _facts(facts, "operating_model"),
        "driver_types": _facts(facts, "driver_type"), "locations": _facts(facts, "location"),
        "fmcsa_cargo_hints": json.loads(carrier["cargo_hints"] or "[]"),
        "hiring_activity": [s for s in open_signals if s["component"] == "hiring_signals"],
        "expansion_signals": [s for s in open_signals if s["component"] == "expansion"],
        "agency_compatibility": {"status": agency_status(agency), "evidence": agency},
        "closed_signals": [_signal(s) for s in signals if s["closed_at"]],
        "affiliations": [dict(r) for r in con.execute(
            "SELECT related_name, relationship, status, basis, source_url FROM affiliations WHERE carrier_id=? OR related_carrier_id=?",
            (cid, cid))],
        "primary_contact": primary, "secondary_contact": secondary,
        "qualification": carrier["qualification"],
        "qualification_reasons": json.loads(carrier["qualification_reasons"] or "[]"),
        "score": score and {k: score[k] for k in ("score", "tier", "breakdown", "missing", "flags", "scored_on")},
        "suppressed": blocked, "approval": carrier["approval"], "last_researched": carrier["last_researched"],
    }
    profile |= _research_log(con, cid)
    profile["score_note"] = _score_note(profile)
    profile["outreach_angle"] = _angle(open_signals, blocked, score)
    profile["do_not_say"] = _do_not_say(profile, open_signals)
    profile["next_step"] = _next_step(profile)
    profile["evidence_links"] = sorted({s["source_url"] for s in open_signals}
                                       | {f["source_url"] for f in facts}
                                       | {c["evidence_url"] for c in (primary, secondary) if c}
                                       | ({carrier["fleet_source_url"]} if carrier["fleet_source_url"] else set()))
    return profile


def _research_log(con, cid) -> dict:
    """What the researcher wrote down last time: warnings that fit no other field, and what was looked for in vain."""
    row = con.execute("SELECT detail FROM research_history WHERE carrier_id=? AND action='researched' ORDER BY id DESC LIMIT 1", (cid,)).fetchone()
    detail = json.loads(row["detail"]) if row else {}
    return {"research_notes": detail.get("notes"), "not_found": detail.get("not_found", [])}


def _score_note(p) -> str | None:
    """Tell 'poor company' apart from 'good company we know little about'; both can end up at priority D."""
    s = p["score"]
    if not s or s["tier"] not in ("C", "D") or p["agency_compatibility"]["status"] in ("confirmed_no", "possible_no"):
        return None
    fit = s["breakdown"].get("carrier_fit")
    if p["qualification"] in ("eligible", "exception") and fit and fit["points"] >= 0.7 * fit["max"]:
        return "The company fits the profile. The score is low because little has been verified yet, not because it is a poor fit."
    return None


def reachable(p) -> bool:
    """At least one decision-maker with verified employment has a usable business email or phone."""
    return any(c and c["employment_status"] == "verified_current" and (c["email_ok_to_send"] or c["business_phone"])
               for c in (p["primary_contact"], p["secondary_contact"]))


def agency_status(agency: list[dict]) -> str:
    types = {(s["type"] == "no_agency_policy", s["certainty"]) for s in agency}
    if (True, "confirmed") in types:
        return "confirmed_no"
    if (False, "confirmed") in types:
        return "confirmed_yes"
    if any(not refuses for refuses, _ in types):
        return "possible"
    return "possible_no" if types else "unknown"


def _facts(facts, kind) -> list[dict]:
    return [{"value": f["value"], "certainty": f["evidence_level"], "source_url": f["source_url"]} for f in facts if f["kind"] == kind]


def _signal(s) -> dict:
    return {"type": s["type"], "component": s["component"], "label": s["label"], "summary": s["summary"],
            "excerpt": s["excerpt"], "certainty": s["evidence_level"], "checked_by": s["verification_method"],
            "region": s["region"] or None, "published_date": s["published_date"], "first_seen": s["first_seen"],
            "last_seen": s["last_seen"], "closed_at": s["closed_at"], "source_url": s["url"]}


def _contact(con, c, cfg, as_of) -> dict:
    age = n.days_between(c["last_verified"], as_of)
    current = c["employment_status"] == "verified_current" and age <= cfg.research["freshness_days"]["contact"]
    suppressed = email_suppressed(con, c["business_email"], as_of)
    return {"full_name": c["full_name"], "title": c["title"], "role": c["role"], "relevance": c["relevance"],
            "profile_url": c["profile_url"], "business_email": None if suppressed else c["business_email"],
            "email_status": "suppressed" if suppressed else c["email_status"],
            "email_ok_to_send": bool(c["business_email"]) and c["email_status"] in USABLE_EMAIL and not suppressed,
            "email_source": c["email_source"], "business_phone": c["business_phone"], "phone_source_url": c["phone_source_url"],
            "employment_status": c["employment_status"] if current or c["employment_status"] == "unverified" else "needs_reverification",
            "last_verified": c["last_verified"], "evidence_url": c["evidence_url"]}


def _angle(signals, blocked, score) -> str:
    if blocked or any(f.startswith("DO NOT PITCH") for f in (score or {}).get("flags", [])):
        return "None. Do not contact this carrier."
    confirmed = {s["type"] for s in signals if s["certainty"] == "confirmed"}
    for key, text in ANGLES:
        if key in confirmed:
            return text
    hints = {s["type"]: s["label"] for s in signals if s["certainty"] == "inferred"}
    for key, _ in ANGLES:
        if key in hints:
            return f"No confirmed angle yet. Check this hint first: {hints[key]}."
    return "No evidence-based angle yet. Research further before contacting."


def _do_not_say(profile, signals) -> list[str]:
    out = []
    if not any(s["type"] == "recruiting_difficulty" and s["certainty"] == "confirmed" for s in signals):
        out.append("Do not say or imply that they have a driver shortage. Job ads alone do not show that.")
    if profile["agency_compatibility"]["status"] != "confirmed_yes":
        out.append("Do not say that they work with or want outside recruiters. That is not confirmed.")
    out += [f"Do not state as fact (unconfirmed): {s['summary']}" for s in signals if s["certainty"] == "inferred"]
    return out


def _next_step(p) -> str:
    flags = (p["score"] or {}).get("flags", [])
    contact = p["primary_contact"]
    if p["suppressed"]:
        return f"Do nothing: {p['suppressed']}."
    if any(f.startswith("DO NOT PITCH") for f in flags):
        return "Do not contact. Re-check the policy only if their website changes."
    if p["qualification"] == "excluded":
        return "Outside the ICP. Leave it, or record a manual exception with evidence."
    if p["qualification"] == "review":
        return "Resolve the ICP questions first: " + "; ".join(p["qualification_reasons"])
    if not contact:
        known = p["secondary_contact"]
        return "Find and verify the person who runs driver recruiting." + (
            f" Known so far: {known['full_name']}, {known['title']}." if known else "")
    if contact["employment_status"] != "verified_current":
        return (f"Confirm that {contact['full_name']} ({contact['title']}) still holds this job, "
                "then find a verified business email or phone.")
    if not reachable(p):
        return "Get a verified business email or business phone for a decision-maker."
    if p["approval"] == "approved":
        return "Approved. Include it in the next outreach handoff."
    if p["score"] and p["score"]["tier"] in ("A", "B"):
        return "Review the evidence links, then approve or reject this lead."
    return "Keep monitoring; more evidence is needed before outreach."
