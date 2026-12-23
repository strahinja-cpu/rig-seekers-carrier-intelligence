"""CSV, JSON and Markdown output. Every file from a test database is marked as fictional."""
from __future__ import annotations

import csv
import json
from datetime import date, timedelta
from pathlib import Path

from . import monitor, profiles
from .config import Config
from .controls import budget_status, suppression_reason
from .db import db_label, today

TEST_BANNER = "> **FICTIONAL TEST DATA. These companies and people do not exist.**\n"
CSV_COLUMNS = [
    "data_label", "priority", "score", "company_name", "dba_name", "usdot", "dockets", "website", "power_units", "fleet_category",
    "fleet_source", "fleet_reported_date", "hq_city", "hq_state", "company_phone", "trailer_types", "operating_models",
    "hiring_activity", "expansion_signals", "agency_status", "primary_name", "primary_title", "primary_email",
    "primary_email_status", "primary_phone", "primary_last_verified", "secondary_name", "secondary_title",
    "flags", "research_notes", "missing_evidence", "outreach_angle", "next_step", "evidence_links", "last_researched",
]


def ranked(con, cfg: Config, as_of: str | None = None, tiers=None, limit=None, include_suppressed=False) -> list[dict]:
    """Researched carriers, best first. Suppressed, rejected and excluded carriers are left out."""
    out = []
    for c in con.execute("SELECT * FROM carriers WHERE last_researched IS NOT NULL").fetchall():
        if not include_suppressed and (suppression_reason(con, c, as_of) or c["approval"] == "rejected"):
            continue
        p = profiles.build(con, c, cfg, as_of)
        if p["score"] and p["score"]["tier"] != "EXCLUDED" and (not tiers or p["score"]["tier"] in tiers):
            out.append(p)
    out.sort(key=lambda p: (-p["score"]["score"], p["company_name"]))
    return out[:limit] if limit else out


def _safe_cell(value):
    """Stop spreadsheet programs from running text that came from the web as a formula."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in "=+-@\t\r" else text


def write_csv(path: Path, items: list[dict], label: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, CSV_COLUMNS)
        writer.writeheader()
        for p in items:
            one, two, s = p["primary_contact"] or {}, p["secondary_contact"] or {}, p["score"]
            values = lambda key: "; ".join(f["value"] + (" (inferred)" if f["certainty"] == "inferred" else "") for f in p[key])
            notes = lambda key: " | ".join(f"[{x['certainty']}] {x['summary']}" for x in p[key])
            row = {
                "data_label": label, "priority": s["tier"], "score": s["score"], "company_name": p["company_name"],
                "dba_name": p["dba_name"], "usdot": p["usdot"], "dockets": "; ".join(p["dockets"]), "website": p["website"],
                "power_units": p["fleet"]["power_units"], "fleet_category": p["fleet"]["category"],
                "fleet_source": p["fleet"]["source"], "fleet_reported_date": p["fleet"]["reported_date"],
                "hq_city": p["headquarters"]["city"], "hq_state": p["headquarters"]["state"],
                "company_phone": p["headquarters"]["phone"], "trailer_types": values("trailer_types"),
                "operating_models": values("operating_models"), "hiring_activity": notes("hiring_activity"),
                "expansion_signals": notes("expansion_signals"), "agency_status": p["agency_compatibility"]["status"],
                "primary_name": one.get("full_name"), "primary_title": one.get("title"),
                "primary_email": one.get("business_email"), "primary_email_status": one.get("email_status"),
                "primary_phone": one.get("business_phone"), "primary_last_verified": one.get("last_verified"),
                "secondary_name": two.get("full_name"), "secondary_title": two.get("title"),
                "flags": " | ".join(s["flags"]), "research_notes": p["research_notes"], "missing_evidence": " | ".join(s["missing"]),
                "outreach_angle": p["outreach_angle"], "next_step": p["next_step"],
                "evidence_links": " ".join(p["evidence_links"]), "last_researched": p["last_researched"],
            }
            writer.writerow({k: _safe_cell(v) for k, v in row.items()})
    return path


def write_json(path: Path, items: list[dict], label: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"data_label": label, "generated_on": today(), "carriers": items}, indent=2, ensure_ascii=False))
    return path


def _md(text) -> str:
    """Web text is data: neutralise characters that would change the report's formatting."""
    return str(text if text is not None else "unknown").replace("\n", " ").replace("|", "\\|").replace("<", "&lt;").strip()


def profile_md(p: dict) -> str:
    s, f, hq = p["score"], p["fleet"], p["headquarters"]
    lines = [f"## {_md(p['company_name'])}" + (f" (dba {_md(p['dba_name'])})" if p["dba_name"] else ""), ""]
    if s:
        lines += [f"**Priority {s['tier']}, score {s['score']}/100** (research priority, not a sales prediction)", ""]
    if p["score_note"]:
        lines += [_md(p["score_note"]), ""]
    if p["research_notes"]:
        lines += [f"> **Researcher's note:** {_md(p['research_notes'])}", ""]
    lines += [f"- ⚠️ {_md(x)}" for x in (s or {}).get("flags", [])]
    if p["suppressed"]:
        lines.append(f"- ⛔ {_md(p['suppressed'])}")
    values = lambda key: ", ".join(_md(x["value"]) + (" (inferred)" if x["certainty"] == "inferred" else "") for x in p[key]) or "not found"
    lines += [
        f"- **USDOT / MC:** {_md(p['usdot'])} / {', '.join(p['dockets']) or 'not found'}",
        f"- **Website:** {_md(p['website'] or 'not found')}",
        f"- **Headquarters:** {_md(hq['city'])}, {_md(hq['state'])}. Phone: {_md(hq['phone'] or 'not found')}",
        f"- **Fleet:** {_md(f['power_units'])} power units ({_md(f['source'])}, reported {_md(f['reported_date'])}). "
        "Self-reported; may be out of date.",
    ]
    lines += [f"  - Also claimed: {c['power_units']} ({c['source_type']}, {c['source_url']})" for c in f["other_claims"]]
    lines += [f"- **Trailer types:** {values('trailer_types')}", f"- **Operating model:** {values('operating_models')}",
              f"- **Last researched:** {_md(p['last_researched'])}", ""]
    for title, items in (("Hiring activity", p["hiring_activity"]), ("Expansion signals", p["expansion_signals"]),
                         (f"Agency compatibility: {p['agency_compatibility']['status']}", p["agency_compatibility"]["evidence"])):
        lines.append(f"**{title}**")
        lines += [f"- [{x['certainty']}] {_md(x['summary'])} First seen {x['first_seen']}, last seen {x['last_seen']}. "
                  f"[source]({x['source_url']})" for x in items] or ["- No evidence found"]
        lines.append("")
    lines.append("**Decision-makers**")
    for role, c in (("Primary", p["primary_contact"]), ("Secondary", p["secondary_contact"])):
        if not c:
            lines.append(f"- {role}: not found")
            continue
        email = f"{c['business_email']} ({c['email_status']})" if c["business_email"] else "No email" + (" (suppressed)" if c["email_status"] == "suppressed" else "")
        lines.append(f"- {role}: {_md(c['full_name'])}, {_md(c['title'])}. Employment: {c['employment_status']}, "
                     f"checked {c['last_verified']}. {email}. Phone: {c['business_phone'] or 'not found'}. "
                     f"[evidence]({c['evidence_url']})")
    if p["affiliations"]:
        lines += ["", "**Related companies**"] + [
            f"- {_md(a['related_name'])}: {a['relationship']} ({a['status']}; {_md(a['basis'])})" for a in p["affiliations"]]
    if p["not_found"]:
        lines += ["", "**Looked for, not found:** " + _md("; ".join(p["not_found"]))]
    lines += ["", f"**Angle:** {_md(p['outreach_angle'])}", "", f"**Next step:** {_md(p['next_step'])}", ""]
    if s:
        lines += ["<details><summary>How the score was calculated</summary>", "", "| Part | Points | Why |", "|---|---|---|"]
        lines += [f"| {k.replace('_', ' ')} | {v['points']:g} / {v['max']} | {_md('; '.join(v['why']) or 'no evidence')} |"
                  for k, v in s["breakdown"].items()]
        lines += ["", "Missing evidence: " + _md("; ".join(s["missing"]) or "none"), "", "</details>", ""]
    return "\n".join(lines)


def brief_md(con, cfg: Config, items: list[dict], title: str) -> str:
    label = db_label(con)
    head = [f"# {title}", "", f"Data: **{label}**. Generated {today()}.", ""]
    if label == "test":
        head.insert(1, "\n" + TEST_BANNER)
    head += ["| Priority | Score | Carrier | Trucks | State | Agency use | Next step |", "|---|---|---|---|---|---|---|"]
    head += [f"| {p['score']['tier']} | {p['score']['score']} | {_md(p['company_name'])} | {_md(p['fleet']['power_units'])} | "
             f"{_md(p['headquarters']['state'])} | {p['agency_compatibility']['status']} | {_md(p['next_step'])} |" for p in items]
    return "\n".join(head) + "\n\n" + "\n---\n\n".join(profile_md(p) for p in items)


def periodic_md(con, cfg: Config, kind: str, as_of: str | None = None) -> str:
    """kind: daily | weekly"""
    as_of = as_of or today()
    settings = cfg.research["reports"][kind]
    since = (date.fromisoformat(as_of) - timedelta(days=settings["lookback_days"])).isoformat()
    c = monitor.changes(con, cfg, since, as_of)
    batch = cfg.research["reports"]["research_batch"]
    label = db_label(con)
    out = [f"# {kind.capitalize()} carrier report, {as_of}", ""]
    if label == "test":
        out += [TEST_BANNER]
    n = c["counts"]
    out += [f"Covers changes after {since}. New carriers imported: {n['discovered']}. Carriers researched: {n['researched']}. "
            f"Fleet size changes: {n['fleet_changed']}. FMCSA status changes: {n['status_changed']}.", "", "## Best opportunities", ""]
    top = ranked(con, cfg, as_of, limit=settings["top"])
    out += [f"{i}. **{_md(p['company_name'])}** ({p['score']['tier']}, {p['score']['score']}). {_md(p['next_step'])}"
            for i, p in enumerate(top, 1)] or ["No researched carriers yet."]

    def section(title, rows):
        out.extend(["", f"## {title}", ""] + (rows or ["None."]))

    section("New signals", [f"- {_md(s['name'])}: {s['signal']} [{s['certainty']}]. {_md(s['summary'])} [source]({s['url']})" for s in c["new_signals"]])
    section("Signals that ended", [f"- {_md(s['name'])}: {s['signal']}. [source]({s['url']})" for s in c["closed_signals"]])
    section("Score changes", [f"- {_md(m['name'])}: {m['from']} → {m['to']} ({m['tier_from']} → {m['tier_to']})" for m in c["score_moves"]])
    if kind == "weekly":
        everyone = ranked(con, cfg, as_of)
        tiers = {t: sum(p["score"]["tier"] == t for p in everyone) for t in cfg.scoring["tiers"]}
        section("Pipeline by priority", [f"- {t} ({cfg.scoring['tier_meaning'][t]}): {k}" for t, k in tiers.items()])
        gaps: dict[str, int] = {}
        for p in everyone:
            for m in p["score"]["missing"]:
                gaps[m] = gaps.get(m, 0) + 1
        section("Most common evidence gaps", [f"- {g}: {k} carrier(s)" for g, k in sorted(gaps.items(), key=lambda x: -x[1])[:8]])
    section("Research next", [f"- {_md(q['name'])} (USDOT {q['usdot']}, {q['state']}, {q['power_units']} trucks): {q['why']}"
                              for mode in ("monitor", "discover") for q in monitor.queue(con, cfg, mode, batch, as_of)][:batch])
    section("Contacts to re-verify", [f"- {_md(q['contact'])}, {_md(q['title'])} at {_md(q['name'])}: {q['status']}, last checked {q['last_verified']}"
                                      for q in monitor.queue(con, cfg, "contacts", batch, as_of)])
    held = sum(bool(suppression_reason(con, r, as_of)) for r in con.execute("SELECT * FROM carriers").fetchall())
    section("Controls", [f"- Suppressed carriers held back: {held}"] + [
        "- {provider}: {m[0]:g} of {m[1]} {unit} used this month{note}".format(
            m=b["month"], note="" if b["approved"] else " (not approved)", **{k: b[k] for k in ("provider", "unit")})
        for b in (budget_status(con, cfg.research["budgets"], p, "report", as_of) for p in cfg.research["budgets"])])
    return "\n".join(out) + "\n"
