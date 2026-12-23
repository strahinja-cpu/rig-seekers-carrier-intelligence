"""Load research submissions. Enforces the evidence rules that a JSON schema cannot express."""
from __future__ import annotations

import json
from pathlib import Path

import jsonschema

from . import db
from . import normalize as n
from .config import ROOT, Config

SCHEMA_PATH = ROOT / "schemas" / "research_submission.schema.json"


class SubmissionError(ValueError):
    pass


def validate(doc: dict, cfg: Config, as_of: str) -> list[str]:
    """Return every problem that makes the submission unacceptable."""
    schema = json.loads(SCHEMA_PATH.read_text())
    errors = [f"{'/'.join(map(str, e.absolute_path)) or 'document'}: {e.message}"
              for e in jsonschema.Draft202012Validator(schema).iter_errors(doc)]
    if errors:
        return errors
    dates = [("researched_on", doc["researched_on"])]
    dates += [(f"signals/{i}/published_date", s.get("published_date")) for i, s in enumerate(doc.get("signals", []))]
    dates += [(f"fleet_claims/{i}/reported_date", f.get("reported_date"))
              for i, f in enumerate(doc["carrier"].get("fleet_claims", []))]
    for where, value in dates:
        if value and not n.to_date(value):
            errors.append(f"{where}: {value} is not a real date")
        elif value and value > as_of:
            errors.append(f"{where}: {value} is in the future")
    for i, s in enumerate(doc.get("signals", [])):
        if s["type"] not in cfg.signals["types"]:
            errors.append(f"signals/{i}: unknown type '{s['type']}' (see config/signals.yaml)")
    for i, a in enumerate(doc.get("affiliations", [])):
        if a["status"] == "verified" and (not a.get("source_url") or a.get("verification_method") in (None, "search_excerpt")):
            errors.append(f"affiliations/{i}: a verified relationship needs a source_url that was actually read")
    for i, c in enumerate(doc.get("contacts", [])):
        status = c.get("email_status", "none")
        if c.get("business_email") and status == "none":
            errors.append(f"contacts/{i}: an email needs an email_status")
        if status == "verified" and not c.get("email_source"):
            errors.append(f"contacts/{i}: email marked verified without email_source (which service verified it?)")
        if status == "published" and not str(c.get("email_source") or "").startswith("http"):
            errors.append(f"contacts/{i}: a published email needs the page URL in email_source")
        if c.get("business_phone") and not c.get("phone_source_url"):
            errors.append(f"contacts/{i}: a phone number needs phone_source_url")
    if not doc["carrier"].get("usdot") and not doc["carrier"].get("hq_state"):
        errors.append("carrier: give a USDOT number, or at least the headquarters state")
    return errors


def ingest(con, doc: dict, cfg: Config, as_of: str | None = None) -> dict:
    """Validate and store one submission. Returns the carrier id and any automatic corrections."""
    as_of = as_of or db.today()
    errors = validate(doc, cfg, as_of)
    if errors:
        raise SubmissionError("\n".join(errors))
    label = db.db_label(con)
    if doc["data_label"] != label:
        raise SubmissionError(f"This is {doc['data_label']} data, but the database holds {label} data")
    notes: list[str] = []
    day = doc["researched_on"]
    with con:
        carrier_id = _carrier(con, doc["carrier"], day, notes)
        for signal in doc.get("signals", []):
            _signal(con, carrier_id, signal, day, notes)
        for contact in doc.get("contacts", []):
            _contact(con, carrier_id, contact, day, notes)
        for item in doc.get("affiliations", []):
            related = db.find_carrier(con, usdot=item.get("related_usdot")) if item.get("related_usdot") else None
            con.execute(
                """INSERT INTO affiliations (carrier_id, related_carrier_id, related_name, relationship, status, basis, source_url, checked_at)
                   VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(carrier_id, related_name, relationship) DO UPDATE SET
                     status=excluded.status, basis=excluded.basis, source_url=excluded.source_url, checked_at=excluded.checked_at""",
                (carrier_id, related["id"] if related else None, item["related_name"], item["relationship"],
                 item["status"], item["basis"], item.get("source_url"), day))
        detail = {"signals": len(doc.get("signals", [])), "contacts": len(doc.get("contacts", [])),
                  "not_found": doc.get("not_found", []), "notes": doc.get("notes"), "corrections": notes}
        db.log_history(con, carrier_id, "researched", json.dumps(detail), day)
        con.execute("UPDATE carriers SET last_researched=max(coalesce(last_researched,''),?), updated_at=? WHERE id=?",
                    (day, day, carrier_id))
    return {"carrier_id": carrier_id, "corrections": notes}


def _carrier(con, c: dict, day: str, notes: list[str]) -> int:
    usdot = c.get("usdot")
    row = db.find_carrier(con, usdot=usdot) if usdot else None
    if row is None and not usdot:
        row = db.find_carrier(con, name=c["legal_name"], state=c.get("hq_state"))
    if row is None:
        carrier_id = con.execute(
            """INSERT INTO carriers (usdot, legal_name, dba_name, name_key, hq_city, hq_state, hq_country, created_at, updated_at)
               VALUES (?,?,?,?,?,?,'US',?,?)""",
            (usdot, c["legal_name"], c.get("dba_name"), n.company_key(c["legal_name"]),
             c.get("hq_city"), c.get("hq_state"), day, day)).lastrowid
        db.log_history(con, carrier_id, "discovered", "Added from web research; not yet matched to FMCSA", day)
        notes.append("Carrier was not in the FMCSA import; fleet size and authority still need FMCSA confirmation")
    else:
        carrier_id = row["id"]
        if n.company_key(c["legal_name"]) not in {row["name_key"], n.company_key(row["dba_name"])}:
            notes.append(f"Name mismatch: research says '{c['legal_name']}', our record says '{row['legal_name']}'. Check identity")
    if c.get("website"):
        con.execute("UPDATE carriers SET website=?, website_domain=?, website_source_url=? WHERE id=?",
                    (c["website"], n.domain(c["website"]), c.get("website_source_url"), carrier_id))
        if not c.get("website_source_url"):
            notes.append("Website is not proven to belong to this carrier (no website_source_url), so it earns no points")
    if c.get("phone") and c.get("phone_source_url") and n.phone(c["phone"]):
        con.execute("UPDATE carriers SET phone=coalesce(phone,?) WHERE id=?", (n.phone(c["phone"]), carrier_id))
    if c.get("docket"):
        con.execute("INSERT OR IGNORE INTO dockets VALUES (?,?,NULL)", (carrier_id, c["docket"]))
    for claim in c.get("fleet_claims", []):
        con.execute(
            """INSERT OR IGNORE INTO fleet_observations (carrier_id, power_units, source_type, source_url, reported_date, retrieved_at)
               VALUES (?,?,?,?,?,?)""",
            (carrier_id, claim["power_units"], claim["source_type"], claim["source_url"], claim.get("reported_date"), day))
        # A web claim never overwrites an FMCSA figure; it only fills a gap and stays labelled.
        con.execute(
            """UPDATE carriers SET power_units=?, fleet_source=?, fleet_source_url=?, fleet_report_date=?, fleet_retrieved_at=?
               WHERE id=? AND (fleet_source IS NULL OR fleet_source NOT LIKE 'FMCSA%')""",
            (claim["power_units"], claim["source_type"], claim["source_url"], claim.get("reported_date"), day, carrier_id))
    for fact in c.get("facts", []):
        level = fact["evidence_level"]
        if level == "confirmed" and fact["verification_method"] == "search_excerpt":
            level = "inferred"
            notes.append(f"{fact['value']}: downgraded to inferred because the page itself was not read")
        con.execute(
            """INSERT INTO carrier_facts (carrier_id, kind, value, evidence_level, source_url, observed_date)
               VALUES (?,?,?,?,?,?) ON CONFLICT(carrier_id, kind, value) DO UPDATE SET
                 evidence_level=excluded.evidence_level, source_url=excluded.source_url, observed_date=excluded.observed_date""",
            (carrier_id, fact["kind"], fact["value"], level, fact["source_url"], day))
    return carrier_id


def _signal(con, carrier_id: int, s: dict, day: str, notes: list[str]) -> None:
    level = s["evidence_level"]
    if level == "confirmed" and s["verification_method"] == "search_excerpt":
        level = "inferred"
        notes.append(f"{s['type']}: downgraded to inferred because the page itself was not read")
    state, region = s.get("state", "open"), s.get("region") or ""
    sid = db.source_id(con, s["source_url"], s["source_type"], day)
    con.execute(
        """INSERT INTO signals (carrier_id, type, evidence_level, verification_method, summary, excerpt, region,
             source_id, published_date, first_seen, last_seen, closed_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(carrier_id, type, source_id, region) DO UPDATE SET
             evidence_level=excluded.evidence_level, verification_method=excluded.verification_method,
             summary=excluded.summary, excerpt=coalesce(excluded.excerpt, excerpt),
             published_date=coalesce(excluded.published_date, published_date),
             first_seen=min(first_seen, excluded.first_seen),
             last_seen=CASE WHEN excluded.closed_at IS NULL THEN max(last_seen, excluded.last_seen) ELSE last_seen END,
             closed_at=excluded.closed_at
           WHERE excluded.last_seen >= last_seen""",
        (carrier_id, s["type"], level, s["verification_method"], s["summary"], s.get("excerpt"), region, sid,
         s.get("published_date"), day, day, day if state == "closed" else None))
    signal_id = con.execute("SELECT id FROM signals WHERE carrier_id=? AND type=? AND source_id=? AND region=?",
                            (carrier_id, s["type"], sid, region)).fetchone()[0]
    con.execute("INSERT OR REPLACE INTO signal_observations VALUES (?,?,?)", (signal_id, day, state))


def _contact(con, carrier_id: int, c: dict, day: str, notes: list[str]) -> None:
    who, employment = c["full_name"], c["employment_status"]
    if employment == "verified_current" and c["verification_method"] == "search_excerpt":
        employment = "unverified"
        notes.append(f"{who}: employment marked unverified because the source page was not read")
    email, status = c.get("business_email"), c.get("email_status", "none")
    if email and n.is_free_mail(email):
        email, status = None, "none"
        notes.append(f"{who}: personal email address removed (business contact details only)")
    if email and status in ("guessed", "invalid"):
        notes.append(f"{who}: {status} email address was not stored")
        email, status = None, "none"
    phone = n.phone(c.get("business_phone"))
    if c.get("business_phone") and not phone:
        notes.append(f"{who}: phone number is not a valid US number and was dropped")
    con.execute(
        """INSERT INTO contacts (carrier_id, full_name, name_key, title, role, relevance, profile_url, business_email,
             email_status, email_source, business_phone, phone_source_url, employment_status, evidence_url,
             verification_method, last_verified)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(carrier_id, name_key) DO UPDATE SET
             title=excluded.title, role=excluded.role, relevance=excluded.relevance,
             profile_url=coalesce(excluded.profile_url, profile_url),
             business_email=coalesce(excluded.business_email, business_email),
             email_status=CASE WHEN excluded.business_email IS NULL THEN email_status ELSE excluded.email_status END,
             email_source=CASE WHEN excluded.business_email IS NULL THEN email_source ELSE excluded.email_source END,
             business_phone=coalesce(excluded.business_phone, business_phone),
             phone_source_url=coalesce(excluded.phone_source_url, phone_source_url),
             employment_status=excluded.employment_status, evidence_url=excluded.evidence_url,
             verification_method=excluded.verification_method, last_verified=excluded.last_verified
           WHERE excluded.last_verified >= last_verified""",
        (carrier_id, who, " ".join(who.upper().split()), c["title"], c["role"], c["relevance"], c.get("profile_url"),
         email, status, c.get("email_source") if email else None, phone, c.get("phone_source_url") if phone else None,
         employment, c["evidence_url"], c["verification_method"], day))


def ingest_file(con, path: Path, cfg: Config) -> list[dict]:
    """A file may hold one submission or a list. Each is stored independently."""
    doc = json.loads(Path(path).read_text())
    results = []
    for item in doc if isinstance(doc, list) else [doc]:
        name = item.get("carrier", {}).get("legal_name", "?") if isinstance(item, dict) else "?"
        try:
            results.append({"carrier": name, **ingest(con, item, cfg)})
        except SubmissionError as err:
            results.append({"carrier": name, "errors": str(err).splitlines()})
    return results
