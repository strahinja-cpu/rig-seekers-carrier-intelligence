"""Import carriers from the official FMCSA Company Census File (data.transportation.gov, az4n-8mr2)."""
from __future__ import annotations

import csv
import json
import logging
import os
import re
from datetime import datetime, timezone

from . import normalize as n
from .db import log_history, source_id, today
from .web import Client

log = logging.getLogger("carrier_intel")

# FMCSA cargo boxes -> a hint about equipment. Hints are shown to researchers, never scored.
CARGO_HINTS = {
    "crgo_genfreight": "general freight (often dry van)",
    "crgo_coldfood": "refrigerated food (often reefer)",
    "crgo_metalsheet": "metal sheets/coils/rolls (often flatbed)",
    "crgo_bldgmat": "building materials (often flatbed)",
    "crgo_machlrg": "machinery/large objects (often flatbed/step deck)",
    "crgo_household": "household goods",
    "crgo_passengers": "passengers",
    "crgo_garbage": "garbage/refuse",
}


class SchemaMismatch(RuntimeError):
    pass


def headers() -> dict:
    token = os.environ.get("SOCRATA_APP_TOKEN")
    return {"X-App-Token": token} if token else {}


def record_url(cfg: dict, usdot: int) -> str:
    """A link anyone can open to see this carrier's official census record."""
    return f"{cfg['base_url']}/resource/{cfg['dataset_id']}.json?dot_number={usdot}"


def inspect_schema(client: Client, cfg: dict) -> dict:
    """Read the live dataset's column list and compare it with what the importer expects."""
    meta = client.get_json(f"{cfg['base_url']}/api/views/{cfg['dataset_id']}.json", headers=headers(), cache=False)
    columns = {c["fieldName"]: c["dataTypeName"] for c in meta["columns"]}
    updated = meta.get("rowsUpdatedAt")
    return {
        "name": meta.get("name"),
        "updated": datetime.fromtimestamp(updated, timezone.utc).date().isoformat() if updated else None,
        "columns": columns,
        "descriptions": {c["fieldName"]: c.get("description", "") for c in meta["columns"]},
        "missing_required": [c for c in cfg["required_columns"] if c not in columns],
        "missing_optional": [c for c in cfg["optional_columns"] if c not in columns],
        "attachments": [a.get("filename") or a.get("name")
                        for a in (meta.get("metadata") or {}).get("attachments", [])],
    }


def build_where(schema: dict, icp: dict, after_dot: int, states: list[str] | None = None) -> str:
    """Server-side filter: active, for-hire, large enough. Everything else is judged locally with reasons."""
    def number(col):
        return col if schema["columns"][col] == "number" else f"{col}::number"

    statuses = ",".join(f"'{s}'" for s in icp["classification"]["active_status_codes"])
    hire = " OR ".join(f"upper(classdef) like '%{t}%'" for t in icp["classification"]["for_hire_terms"])
    clauses = [
        f"status_code in ({statuses})",
        f"{number('power_units')} >= {int(icp['fleet']['min_power_units'])}",
        f"({hire})",
        f"{number('dot_number')} > {int(after_dot)}",
    ]
    if icp["fleet"].get("max_power_units"):
        clauses.append(f"{number('power_units')} <= {int(icp['fleet']['max_power_units'])}")
    states = states or icp["geography"]["states"]
    if states:
        clauses.append("phy_state in ({})".format(",".join(f"'{s.upper()[:2]}'" for s in states)))
    return " AND ".join(clauses)


def import_api(con, client: Client, cfg: dict, icp: dict, states=None, limit=None, resume=True) -> dict:
    """Download matching carriers page by page. Progress is saved, so an interrupted run continues."""
    schema = inspect_schema(client, cfg)
    if schema["missing_required"]:
        raise SchemaMismatch(f"FMCSA dataset no longer has: {', '.join(schema['missing_required'])}. "
                             "Update config/research.yaml after checking the data dictionary.")
    if schema["missing_optional"]:
        log.warning("FMCSA dataset lacks optional columns: %s", ", ".join(schema["missing_optional"]))
    select = [c for c in cfg["required_columns"] + cfg["optional_columns"] if c in schema["columns"]]
    job = f"fmcsa:{','.join(sorted(states or [])) or 'default'}:{icp['fleet']['min_power_units']}"
    saved = con.execute("SELECT position FROM checkpoints WHERE job=?", (job,)).fetchone()
    after = int(saved["position"]) if saved and resume else 0
    dot_expr = "dot_number" if schema["columns"]["dot_number"] == "number" else "dot_number::number"
    totals = {"new": 0, "updated": 0, "skipped": 0, "resumed_after": after or None, "dataset_updated": schema["updated"]}
    seen, complete = 0, False
    while limit is None or seen < limit:
        size = cfg["page_size"] if limit is None else min(cfg["page_size"], limit - seen)
        rows = client.get_json(
            f"{cfg['base_url']}/resource/{cfg['dataset_id']}.json",
            params={"$select": ",".join(select), "$where": build_where(schema, icp, after, states),
                    "$order": dot_expr, "$limit": size},
            headers=headers(),
        )
        with con:
            for row in rows:
                totals[upsert(con, row, cfg)] += 1
            if rows:
                after = max(int(float(r["dot_number"])) for r in rows)
                con.execute("INSERT OR REPLACE INTO checkpoints VALUES (?,?,?)", (job, str(after), today()))
        seen += len(rows)
        log.info("FMCSA: %s carriers processed", seen)
        if len(rows) < size:
            complete = True
            break
    if complete:  # a finished job starts from the beginning next time, to refresh everyone
        with con:
            con.execute("DELETE FROM checkpoints WHERE job=?", (job,))
    totals["complete"] = complete
    return totals


def import_csv(con, path, cfg: dict) -> dict:
    """Import a bulk CSV downloaded by hand from the dataset page. Column case does not matter."""
    totals = {"new": 0, "updated": 0, "skipped": 0}
    with open(path, newline="", encoding="utf-8-sig") as fh, con:
        reader = csv.DictReader(fh)
        names = {(c or "").strip().lower().replace(" ", "_"): c for c in reader.fieldnames or []}
        missing = [c for c in cfg["required_columns"] if c not in names]
        if missing:
            raise SchemaMismatch(f"CSV is missing columns: {', '.join(missing)}")
        for raw in reader:
            totals[upsert(con, {k: raw[v] for k, v in names.items()}, cfg)] += 1
    return totals


def upsert(con, row: dict, cfg: dict, when: str | None = None, source: str = "FMCSA Company Census File",
           url: str | None = None) -> str:
    """Insert or refresh one official FMCSA row. Returns 'new', 'updated' or 'skipped'."""
    when = when or today()
    usdot, name = n.to_int(row.get("dot_number")), (row.get("legal_name") or "").strip()
    if not usdot or not name:
        return "skipped"
    tractor_cols = [c for c in ("owntract", "trmtract", "trptract") if c in row]
    truck_cols = [c for c in ("owntruck", "trmtruck", "trptruck") if c in row]
    units, reported = n.to_int(row.get("power_units")), n.to_date(row.get("mcs150_date"))
    data = {
        "legal_name": name,
        "dba_name": (row.get("dba_name") or "").strip() or None,
        "name_key": n.company_key(name),
        "hq_street": row.get("phy_street"), "hq_city": row.get("phy_city"), "hq_state": row.get("phy_state"),
        "hq_zip": row.get("phy_zip"), "hq_country": row.get("phy_country") or "US",
        "phone": n.phone(row.get("phone")),
        "status_code": row.get("status_code"), "carrier_operation": row.get("carrier_operation"),
        "classdef": row.get("classdef"), "business_org": row.get("business_org_desc"),
        "power_units": units,
        "tractors": sum(n.to_int(row[c]) or 0 for c in tractor_cols) if tractor_cols else None,
        "trucks": sum(n.to_int(row[c]) or 0 for c in truck_cols) if truck_cols else None,
        "buses": n.to_int(row.get("bus_units")),
        "drivers": n.to_int(row.get("total_drivers")), "cdl_drivers": n.to_int(row.get("total_cdl")),
        "fleet_source": source, "fleet_source_url": url or record_url(cfg, usdot),
        "fleet_report_date": reported, "fleet_retrieved_at": when,
        "fmcsa_officer": (row.get("company_officer_1") or "").strip() or None,
        "cargo_hints": json.dumps([hint for col, hint in CARGO_HINTS.items()
                                   if str(row.get(col) or "").strip().upper() in {"X", "Y", "1", "TRUE"}]),
        "updated_at": when,
    }
    old = con.execute("SELECT * FROM carriers WHERE usdot=?", (usdot,)).fetchone()
    if old:
        # A source that does not carry a field (SAFER has no tractor count) must not wipe what we know.
        data = {k: v for k, v in data.items() if v is not None or k in row or k == "fleet_report_date"}
        con.execute(f"UPDATE carriers SET {', '.join(f'{k}=?' for k in data)} WHERE id=?", (*data.values(), old["id"]))
        carrier_id, outcome = old["id"], "updated"
        _note_changes(con, old, data, cfg, when)
    else:
        data |= {"usdot": usdot, "created_at": when}
        carrier_id = con.execute(
            f"INSERT INTO carriers ({', '.join(data)}) VALUES ({', '.join('?' * len(data))})", tuple(data.values())
        ).lastrowid
        outcome = "new"
        log_history(con, carrier_id, "discovered", f"Imported from {source}", when)
    for i in (1, 2, 3):
        docket = n.docket(row.get(f"docket{i}prefix"), row.get(f"docket{i}"))
        if docket:
            con.execute("INSERT OR REPLACE INTO dockets VALUES (?,?,?)",
                        (carrier_id, docket, row.get(f"docket{i}_status_code")))
    if units is not None:
        con.execute(
            """INSERT OR IGNORE INTO fleet_observations
               (carrier_id, power_units, source_type, source_url, reported_date, retrieved_at)
               VALUES (?,?,?,?,?,?)""", (carrier_id, units, "fmcsa", data["fleet_source_url"], reported, when))
    return outcome


SAFER_URL = ("https://safer.fmcsa.dot.gov/query.asp?searchtype=ANY&query_type=queryCarrierSnapshot"
             "&query_param=USDOT&query_string={}")
# SAFER checkbox label -> (census column, census value)
SAFER_CLASSES = {"Auth. For Hire": "AUTHORIZED FOR HIRE", "Exempt For Hire": "EXEMPT FOR HIRE",
                 "Private(Property)": "PRIVATE PROPERTY", "Priv. Pass. (Business)": "PRIVATE PASSENGER, BUSINESS",
                 "Priv. Pass.(Non-business)": "PRIVATE PASSENGER, NON-BUSINESS"}
SAFER_CARGO = {"General Freight": "crgo_genfreight", "Refrigerated Food": "crgo_coldfood",
               "Metal: sheets, coils, rolls": "crgo_metalsheet", "Building Materials": "crgo_bldgmat",
               "Machinery, Large Objects": "crgo_machlrg", "Household Goods": "crgo_household",
               "Passengers": "crgo_passengers", "Garbage/Refuse": "crgo_garbage"}


def parse_snapshot(page_text: str) -> dict:
    """Turn the text of one SAFER Company Snapshot into a census-shaped row. Missing fields stay out."""
    lines = [" ".join(x.split()) for x in page_text.splitlines()]
    lines = [x for x in lines if x and x != "SAFER Layout"]

    def after(label, count=1):
        if label not in lines:
            return []
        start = lines.index(label) + 1
        found = []
        for line in lines[start:start + count]:
            if line.endswith(":"):  # next label: this field is empty
                break
            found.append(line)
        return found

    def first(label):
        return (after(label) or [None])[0]

    checked = {lines[i + 1] for i, line in enumerate(lines[:-1]) if line == "X"}
    status = (first("USDOT Status:") or "").upper()
    filed = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", first("MCS-150 Form Date:") or "")
    address = after("Physical Address:", 3)
    place = next((m for x in address if (m := re.fullmatch(r"(.+), ([A-Z]{2})\s*([\d-]*)", x))), None)
    row = {
        "dot_number": first("USDOT Number:"), "legal_name": first("Legal Name:"), "dba_name": first("DBA Name:"),
        "status_code": {"ACTIVE": "A", "INACTIVE": "I"}.get(status, status or None),
        "mcs150_date": f"{filed[3]}{filed[1]}{filed[2]}" if filed else None,
        "power_units": (first("Power Units:") or "").replace(",", "") or None,
        "total_drivers": (first("Drivers:") or "").replace(",", "") or None,
        "phone": first("Phone:"),
        "classdef": ";".join(v for k, v in SAFER_CLASSES.items() if k in checked) or None,
        "carrier_operation": next((c for label, c in (("Interstate", "A"), ("Intrastate Only (HM)", "B"),
                                                      ("Intrastate Only (Non-HM)", "C")) if label in checked), None),
        **{col: "X" for label, col in SAFER_CARGO.items() if label in checked},
    }
    if place:
        row |= {"phy_street": address[0], "phy_city": place[1], "phy_state": place[2], "phy_zip": place[3] or None}
    for i, (prefix, number) in enumerate(re.findall(r"\b(MC|MX|FF)-(\d+)", " ".join(after("MC/MX/FF Number(s):", 3))), 1):
        if i <= 3:
            row |= {f"docket{i}prefix": prefix, f"docket{i}": number}
    return {k: v for k, v in row.items() if v is not None}


def add_from_safer(con, client: Client, cfg: dict, usdot: int) -> dict:
    """Load ONE carrier from its public SAFER snapshot. SAFER is offered for one-at-a-time queries, not bulk."""
    url = SAFER_URL.format(int(usdot))
    text = client.get_page(url)["text"]
    row = parse_snapshot(text)
    if n.to_int(row.get("dot_number")) != int(usdot) or not row.get("legal_name"):
        raise ValueError(f"SAFER has no readable record for USDOT {usdot}. Check it by hand: {url}")
    with con:
        outcome = upsert(con, row, cfg, source="FMCSA SAFER Company Snapshot", url=url)
    authority = re.search(r"Operating Authority Status:\s*(.*?)\s*For Licensing", text, re.S)
    return {"result": outcome, "usdot": int(usdot), "legal_name": row["legal_name"],
            "entity_type": (re.search(r"Entity Type:\s*(.+)", text) or [None, None])[1],
            "operating_authority": " ".join(authority[1].split()) if authority else None,
            "power_units": n.to_int(row.get("power_units")), "filed": n.to_date(row.get("mcs150_date")), "source": url}


def _note_changes(con, old, new: dict, cfg: dict, when: str) -> None:
    before, after = old["power_units"], new.get("power_units")
    if before and after and before != after:
        log_history(con, old["id"], "fleet_changed", f"FMCSA power units {before} -> {after}", when)
        newer_filing = (new["fleet_report_date"] or "") > (old["fleet_report_date"] or "")
        if newer_filing and after >= before * 1.1:
            sid = source_id(con, new["fleet_source_url"], "fmcsa", when)
            con.execute(
                """INSERT INTO signals (carrier_id, type, evidence_level, verification_method, summary, source_id,
                     published_date, first_seen, last_seen) VALUES (?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(carrier_id, type, source_id, region) DO UPDATE SET
                     summary=excluded.summary, published_date=excluded.published_date, last_seen=excluded.last_seen""",
                (old["id"], "fmcsa_fleet_increase", "inferred", "api",
                 f"FMCSA-reported power units rose from {before} to {after}. "
                 "This may be real growth or simply a corrected filing.",
                 sid, new["fleet_report_date"], when, when))
    if old["status_code"] and new.get("status_code") and old["status_code"] != new["status_code"]:
        log_history(con, old["id"], "status_changed", f"FMCSA status {old['status_code']} -> {new['status_code']}", when)


def lookup_qcmobile(client: Client, usdot: int) -> dict:
    """Double-check one carrier with FMCSA's official QCMobile API (needs a free FMCSA_WEBKEY)."""
    key = os.environ.get("FMCSA_WEBKEY")
    if not key:
        raise RuntimeError("FMCSA_WEBKEY is not set. See docs/SETUP.md, or check the carrier by hand at "
                           "https://safer.fmcsa.dot.gov/CompanySnapshot.aspx")
    return client.get_json(f"https://mobile.fmcsa.dot.gov/qc/services/carriers/{int(usdot)}",
                           params={"webKey": key}, cache=False)
