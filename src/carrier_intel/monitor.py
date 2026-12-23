"""What to research next, and what changed since last time."""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, timedelta

from . import normalize as n
from .config import Config
from .controls import suppression_reason
from .db import today
from .qualify import fleet_category
from .scoring import latest


def queue(con, cfg: Config, mode: str, limit: int, as_of: str | None = None) -> list[dict]:
    """mode: discover (never researched) | monitor (due for a re-check) | contacts (people to re-verify)."""
    as_of = as_of or today()
    if mode == "contacts":
        return _stale_contacts(con, cfg, limit, as_of)
    rows = con.execute(
        """SELECT * FROM carriers WHERE coalesce(qualification,'review') != 'excluded'
           AND coalesce(approval,'') != 'rejected' AND last_researched IS """
        + ("NULL" if mode == "discover" else "NOT NULL")).fetchall()
    rows = [r for r in rows if not suppression_reason(con, r, as_of)]
    if mode == "discover":
        rows.sort(key=lambda r: r["fleet_report_date"] or "", reverse=True)
        rows.sort(key=lambda r: {"exception": 0, "eligible": 1}.get(r["qualification"], 2))
        # Take turns between fleet sizes so big fleets do not crowd out small ones.
        turn: dict = defaultdict(int)
        ranked = []
        for r in rows:
            key = (r["qualification"] == "review", fleet_category(r["power_units"], cfg.icp))
            ranked.append((key[0], turn[key], r))
            turn[key] += 1
        ranked.sort(key=lambda t: t[:2])
        return [_item(r, cfg, "never researched") for _, _, r in ranked[:limit]]
    due = []
    for r in rows:
        last = latest(con, r["id"])
        tier = last["tier"] if last else "C"
        allowed = cfg.research["freshness_days"]["signals_ab" if tier in "AB" else "signals_other"]
        age = n.days_between(r["last_researched"], as_of)
        if age > allowed:
            due.append((tier, -age, _item(r, cfg, f"priority {tier}, last researched {age} days ago")))
    return [item for *_, item in sorted(due, key=lambda d: d[:2])[:limit]]


def _item(r, cfg, why) -> dict:
    return {"usdot": r["usdot"], "name": r["legal_name"], "dba": r["dba_name"], "city": r["hq_city"],
            "state": r["hq_state"], "power_units": r["power_units"],
            "fleet_category": fleet_category(r["power_units"], cfg.icp), "fleet_reported": r["fleet_report_date"],
            "website": r["website"], "phone": r["phone"], "fmcsa_officer_unverified": r["fmcsa_officer"],
            "cargo_hints": json.loads(r["cargo_hints"] or "[]"), "qualification": r["qualification"], "why": why}


def _stale_contacts(con, cfg, limit, as_of) -> list[dict]:
    cutoff = (date.fromisoformat(as_of) - timedelta(days=cfg.research["freshness_days"]["contact"])).isoformat()
    rows = con.execute(
        """SELECT c.*, k.full_name, k.title, k.last_verified, k.employment_status, k.evidence_url
           FROM contacts k JOIN carriers c ON c.id=k.carrier_id
           WHERE k.employment_status!='former' AND (k.last_verified < ? OR k.employment_status='unverified')
           ORDER BY k.last_verified""", (cutoff,)).fetchall()
    return [{"usdot": r["usdot"], "name": r["legal_name"], "contact": r["full_name"], "title": r["title"],
             "last_verified": r["last_verified"], "status": r["employment_status"], "evidence_url": r["evidence_url"]}
            for r in rows if not suppression_reason(con, r, as_of)][:limit]


def derive_renewed_vacancies(con, as_of: str | None = None, sightings: int = 3, span_days: int = 45) -> int:
    """The same driver ad seen open on 3+ dates over 45+ days. Inferred: it may be evergreen, not urgent."""
    as_of = as_of or today()
    added = 0
    with con:
        for s in con.execute(
            """SELECT s.*, count(*) AS seen, min(o.observed_date) AS a, max(o.observed_date) AS b
               FROM signals s JOIN signal_observations o ON o.signal_id=s.id AND o.state='open'
               WHERE s.type='active_cdl_a_job' AND s.closed_at IS NULL GROUP BY s.id HAVING seen >= ?""", (sightings,)).fetchall():
            span = n.days_between(s["a"], s["b"])
            if span < span_days:
                continue
            added += con.execute(
                """INSERT INTO signals (carrier_id, type, evidence_level, verification_method, summary, region, source_id, first_seen, last_seen)
                   VALUES (?, 'renewed_vacancy', 'inferred', ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(carrier_id, type, source_id, region) DO UPDATE SET summary=excluded.summary, last_seen=excluded.last_seen
                   WHERE excluded.last_seen > last_seen""",
                (s["carrier_id"], s["verification_method"],
                 f"The same driver ad was open on {s['seen']} checks over {span} days. It may be an always-open ad.",
                 s["region"], s["source_id"], s["a"], s["b"])).rowcount
    return added


def changes(con, cfg: Config, since: str, as_of: str | None = None) -> dict:
    """Everything that happened after `since` (exclusive) up to and including as_of."""
    as_of = as_of or today()
    labels = {k: v["label"] for k, v in cfg.signals["types"].items()}

    def signals(column):
        return [{"usdot": r["usdot"], "name": r["legal_name"], "signal": labels.get(r["type"], r["type"]),
                 "certainty": r["evidence_level"], "summary": r["summary"], "url": r["url"]}
                for r in con.execute(
                    f"""SELECT s.*, c.usdot, c.legal_name, r.url FROM signals s JOIN carriers c ON c.id=s.carrier_id
                        JOIN source_records r ON r.id=s.source_id WHERE s.{column} > ? AND s.{column} <= ?
                        ORDER BY c.legal_name""", (since, as_of))]

    moves = []
    for c in con.execute("SELECT * FROM carriers WHERE last_researched IS NOT NULL").fetchall():
        now, before = latest(con, c["id"]), latest(con, c["id"], before=(date.fromisoformat(since) + timedelta(days=1)).isoformat())
        if now and before and now["scored_on"] > since and now["score"] != before["score"]:
            moves.append({"usdot": c["usdot"], "name": c["legal_name"], "from": before["score"], "to": now["score"],
                          "tier_from": before["tier"], "tier_to": now["tier"]})
    history = {}
    for action in ("discovered", "researched", "fleet_changed", "status_changed", "merged", "approved", "rejected"):
        history[action] = con.execute(
            "SELECT count(DISTINCT carrier_id) FROM research_history WHERE action=? AND happened_at > ? AND happened_at <= ?",
            (action, since, as_of)).fetchone()[0]
    return {"since": since, "until": as_of, "counts": history, "new_signals": signals("first_seen"),
            "closed_signals": signals("closed_at"), "score_moves": sorted(moves, key=lambda m: m["from"] - m["to"])}
