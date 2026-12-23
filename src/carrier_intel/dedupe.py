"""Find duplicate records and possible corporate relationships. Similarity is never proof of ownership."""
from __future__ import annotations

from collections import defaultdict

from . import normalize as n
from .db import log_history, today


def run(con, as_of: str | None = None) -> dict:
    as_of = as_of or today()
    merged = _merge_same_company(con, as_of)
    found = 0
    rows = con.execute("SELECT * FROM carriers").fetchall()
    checks = {
        "same website": lambda c: c["website_domain"],
        "same company name": lambda c: c["name_key"],
        "same phone number": lambda c: c["phone"],
        "same street address": lambda c: c["hq_street"] and c["hq_zip"]
        and f"{n.company_key(c['hq_street'])}|{c['hq_zip'][:5]}",
    }
    evidence: dict[tuple, list[str]] = defaultdict(list)
    for basis, key_of in checks.items():
        groups = defaultdict(list)
        for row in rows:
            if key := key_of(row):
                groups[key].append(row)
        for group in groups.values():
            if 2 <= len(group) <= 15:  # a huge group is a shared service (mail drop, filing agent), not a family
                for i, a in enumerate(group):
                    for b in group[i + 1:]:
                        evidence[(a["id"], b["id"])].append(basis)
    names = {r["id"]: r["legal_name"] for r in rows}
    with con:
        for (a, b), basis in evidence.items():
            found += con.execute(
                """INSERT INTO affiliations (carrier_id, related_carrier_id, related_name, relationship, status, basis, checked_at)
                   SELECT ?,?,?,'possible_affiliate','unverified',?,?
                   WHERE NOT EXISTS (SELECT 1 FROM affiliations WHERE
                     (carrier_id=? AND related_carrier_id=?) OR (carrier_id=? AND related_carrier_id=?))""",
                (a, b, names[b], "; ".join(basis), as_of, a, b, b, a)).rowcount
    return {"merged": merged, "possible_affiliates_added": found}


def _merge_same_company(con, as_of: str) -> int:
    """A record without a USDOT number is folded into the one FMCSA record it clearly matches."""
    merged = 0
    for row in con.execute("SELECT * FROM carriers WHERE usdot IS NULL").fetchall():
        matches = con.execute(
            """SELECT * FROM carriers WHERE usdot IS NOT NULL AND name_key=? AND
                 ((website_domain IS NOT NULL AND website_domain=?) OR (hq_state IS NOT NULL AND hq_state=?))""",
            (row["name_key"], row["website_domain"], row["hq_state"])).fetchall()
        if len(matches) != 1:
            continue
        keep = matches[0]["id"]
        with con:
            for table in ("signals", "contacts", "carrier_facts", "fleet_observations", "affiliations", "dockets", "handoffs"):
                con.execute(f"UPDATE OR IGNORE {table} SET carrier_id=? WHERE carrier_id=?", (keep, row["id"]))
            con.execute("UPDATE research_history SET carrier_id=? WHERE carrier_id=?", (keep, row["id"]))
            con.execute("""UPDATE carriers SET website=coalesce(website,?), website_domain=coalesce(website_domain,?),
                           website_source_url=coalesce(website_source_url,?), last_researched=coalesce(last_researched,?)
                           WHERE id=?""", (row["website"], row["website_domain"], row["website_source_url"],
                                           row["last_researched"], keep))
            con.execute("DELETE FROM carriers WHERE id=?", (row["id"],))
            log_history(con, keep, "merged", f"Merged duplicate record '{row['legal_name']}' (no USDOT number)", as_of)
        merged += 1
    return merged
