"""Explainable 0-100 lead score. Every point is traced to evidence; every gap is listed."""
from __future__ import annotations

import json

from . import normalize as n
from .config import Config
from .db import today

USABLE_EMAIL = ("verified", "published")


def recency_factor(days: int, steps: list) -> float:
    for limit, factor in steps:
        if days <= limit:
            return factor
    return 0.0


def signal_date(signal) -> str | None:
    """Age of evidence. A page we read is as fresh as our visit; news is as old as its date.
    News or search snippets without a date return None: finding them today does not make them recent."""
    if signal["component"] == "expansion" or signal["verification_method"] == "search_excerpt":
        return signal["published_date"]
    return signal["last_seen"]


def load_signals(con, carrier_id: int, cfg: Config) -> list[dict]:
    rows = con.execute(
        """SELECT s.*, r.url, r.source_type FROM signals s JOIN source_records r ON r.id = s.source_id
           WHERE s.carrier_id=? ORDER BY s.last_seen DESC, s.id""", (carrier_id,)).fetchall()
    out = []
    for row in rows:
        spec = cfg.signals["types"].get(row["type"])
        if spec:
            out.append({**dict(row), "component": spec["component"], "points": spec["points"], "label": spec["label"]})
    return out


def score(con, carrier, cfg: Config, as_of: str | None = None) -> dict:
    as_of = as_of or today()
    rules, weights = cfg.scoring, cfg.scoring["weights"]
    signals = load_signals(con, carrier["id"], cfg)
    facts = con.execute("SELECT * FROM carrier_facts WHERE carrier_id=?", (carrier["id"],)).fetchall()
    contacts = con.execute("SELECT * FROM contacts WHERE carrier_id=? AND employment_status!='former'",
                           (carrier["id"],)).fetchall()
    parts: dict[str, dict] = {k: {"points": 0.0, "max": weights[k], "why": []} for k in weights}
    missing, flags, used = [], [], []

    def add(component, points, why):
        parts[component]["points"] += points
        parts[component]["why"].append(f"+{points:g} {why}")

    # 1. Fit
    pts, reasons = rules["carrier_fit_points"], json.loads(carrier["qualification_reasons"] or "[]")
    hire_terms = cfg.icp["classification"]["for_hire_terms"]
    if carrier["status_code"] in cfg.icp["classification"]["active_status_codes"] and any(
            t in (carrier["classdef"] or "").upper() for t in hire_terms):
        add("carrier_fit", pts["active_for_hire"], "active for-hire carrier (FMCSA)")
    else:
        missing.append("FMCSA confirmation of active for-hire status")
    fleet, units = cfg.icp["fleet"], carrier["power_units"]
    if units and units >= fleet["min_power_units"] and (not fleet["max_power_units"] or units <= fleet["max_power_units"]):
        add("carrier_fit", pts["fleet_in_range"],
            f"{units} power units ({carrier['fleet_source']}, reported {carrier['fleet_report_date'] or 'date unknown'})")
    elif units is None:
        missing.append("Fleet size")
    wanted = set(cfg.icp["operating"]["trailer_types"]) | set(cfg.icp["operating"]["models"])
    matched = [f for f in facts if f["kind"] in ("trailer_type", "operating_model") and f["value"] in wanted]
    if matched:
        sure = any(f["evidence_level"] == "confirmed" for f in matched)
        add("carrier_fit", pts["relevant_operation"] * (1 if sure else rules["inferred_multiplier"]),
            f"operation matches: {', '.join(sorted({f['value'] for f in matched}))}{'' if sure else ' (inferred)'}")
    else:
        missing.append("Trailer type or operating model evidence")
    if carrier["website"] and carrier["website_source_url"]:
        add("carrier_fit", pts["official_website"], "official website confirmed")
    else:
        missing.append("Website confirmed to belong to this carrier")

    # 2-4. Signals: strongest evidence per type, adjusted for age and certainty
    for component in ("hiring_signals", "agency_compatibility", "expansion"):
        best: dict[str, tuple[float, dict, str]] = {}
        for s in signals:
            if s["component"] != component or s["closed_at"] or not s["points"]:
                continue
            days = n.days_between(signal_date(s), as_of)
            factor = rules["undated_factor"] if days is None else recency_factor(days, rules["recency"])
            points = s["points"] * factor
            note = f"{s['label']}, " + ("undated" if days is None else f"{days} days old")
            if s["evidence_level"] == "inferred":
                points *= rules["inferred_multiplier"]
                note += ", inferred"
            if s["type"] not in best or points > best[s["type"]][0]:
                best[s["type"]] = (round(points, 1), s, note)
        for points, s, note in sorted(best.values(), key=lambda b: -b[0]):
            if points:
                add(component, points, f"{note} [{s['url']}]")
                used.append(s)
            else:
                parts[component]["why"].append(f"+0 {note}: too old to count")
        if parts[component]["points"] > weights[component]:
            parts[component]["why"].append(f"capped at {weights[component]}")
            parts[component]["points"] = float(weights[component])
    if not parts["hiring_signals"]["points"]:
        missing.append("Current CDL-A hiring activity")
    if not parts["agency_compatibility"]["points"]:
        missing.append("Any evidence that this carrier works with outside recruiters (unknown, not negative)")
    if not parts["expansion"]["points"]:
        missing.append("Recent expansion or trigger event")

    # 5. Decision-maker access
    pts = rules["decision_maker_points"]
    stale_after = cfg.research["freshness_days"]["contact"]
    current = [c for c in contacts if c["employment_status"] == "verified_current"
               and n.days_between(c["last_verified"], as_of) <= stale_after]
    primary = next((c for c in current if c["role"] == "primary"), None)
    if primary:
        add("decision_maker", pts["primary_current"], f"primary contact {primary['title']} verified {primary['last_verified']}")
        if (primary["business_email"] and primary["email_status"] in USABLE_EMAIL) or primary["business_phone"]:
            add("decision_maker", pts["primary_reachable"], "business email or phone available")
        else:
            missing.append("Verified business email or phone for the primary contact")
    else:
        missing.append("Primary decision-maker with currently verified employment")
    if any(c["role"] == "secondary" for c in current):
        add("decision_maker", pts["secondary_current"], "secondary contact verified")
    else:
        missing.append("Secondary decision-maker with currently verified employment")

    # 6. Evidence quality
    pts = rules["evidence_quality_points"]
    if used:
        ages = [n.days_between(signal_date(s), as_of) for s in used]
        recent = sum(a is not None and a <= pts["recent_days"] for a in ages)
        add("evidence_quality", round(pts["recent_evidence"] * recent / len(used), 1),
            f"{recent} of {len(used)} signals are from the last {pts['recent_days']} days")
        sites = {n.domain(s["url"]) for s in used}
        add("evidence_quality", min(len(sites), pts["independent_sources"]), f"{len(sites)} different website(s)")
    age = n.days_between(carrier["fleet_report_date"], as_of)
    if "FMCSA" in (carrier["fleet_source"] or "") and age is not None and age <= fleet["stale_after_months"] * 30.44:
        add("evidence_quality", pts["fresh_fleet_data"], f"fleet size filed {carrier['fleet_report_date']}")
    else:
        missing.append("Recent FMCSA fleet filing")

    total = round(sum(p["points"] for p in parts.values()))
    blockers = [s for s in signals if s["type"] == "no_agency_policy" and not s["closed_at"]]
    if any(s["evidence_level"] == "confirmed" for s in blockers):
        flags.append(f"DO NOT PITCH: states it does not accept outside recruiters [{blockers[0]['url']}]")
        total = min(total, rules["no_agency_policy_cap"])
    elif blockers:
        flags.append(f"Possible policy against outside recruiters, not confirmed [{blockers[0]['url']}]")
    if any(s["type"] in ("agency_invitation", "uses_recruiting_agency", "uses_independent_recruiters") for s in used) and blockers:
        flags.append("Conflicting evidence about agency use; resolve before contact")
    if carrier["qualification"] in ("excluded", "review", "exception"):
        flags.append(f"ICP status {carrier['qualification']}: {'; '.join(reasons)}")
    tier = "EXCLUDED" if carrier["qualification"] == "excluded" else next(
        t for t, low in sorted(rules["tiers"].items(), key=lambda kv: -kv[1]) if total >= low)
    return {"score": total, "tier": tier, "breakdown": parts, "missing": missing, "flags": flags,
            "rules": cfg.scoring_fingerprint, "scored_on": as_of}


def run(con, cfg: Config, as_of: str | None = None, only_researched: bool = True) -> dict:
    as_of = as_of or today()
    counts: dict[str, int] = {}
    where = "WHERE last_researched IS NOT NULL" if only_researched else ""
    with con:
        for carrier in con.execute(f"SELECT * FROM carriers {where}").fetchall():
            r = score(con, carrier, cfg, as_of)
            counts[r["tier"]] = counts.get(r["tier"], 0) + 1
            con.execute(
                """INSERT OR REPLACE INTO lead_scores (carrier_id, scored_on, score, tier, breakdown, missing, flags, rules)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (carrier["id"], as_of, r["score"], r["tier"], json.dumps(r["breakdown"]), json.dumps(r["missing"]),
                 json.dumps(r["flags"]), r["rules"]))
    return counts


def latest(con, carrier_id: int, before: str | None = None):
    row = con.execute(
        "SELECT * FROM lead_scores WHERE carrier_id=? AND (? IS NULL OR scored_on < ?) ORDER BY scored_on DESC LIMIT 1",
        (carrier_id, before, before)).fetchone()
    if not row:
        return None
    return {**dict(row), "breakdown": json.loads(row["breakdown"]), "missing": json.loads(row["missing"]),
            "flags": json.loads(row["flags"])}
