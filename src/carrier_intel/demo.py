"""End-to-end run on fictional companies. Uses its own database, labelled 'test'."""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from . import controls, db, dedupe, fmcsa, handoff, ingest, monitor, qualify, reports, scoring
from .config import ROOT, Config

FIXTURES = ROOT / "tests" / "fixtures"


def load_submissions(as_of: str) -> list[dict]:
    """Fixture dates are written as {{-10}} (ten days ago) so the demo never goes stale."""
    text = (FIXTURES / "fictional_research.json").read_text()
    base = date.fromisoformat(as_of)
    for days in range(0, 400):
        text = text.replace("{{-%d}}" % days, (base - timedelta(days=days)).isoformat())
    return json.loads(text)


def load_census(as_of: str) -> list[dict]:
    text = (FIXTURES / "fictional_census.json").read_text()
    base = date.fromisoformat(as_of)
    for days in (60, 200, 1500):
        text = text.replace("{{-%d}}" % days, (base - timedelta(days=days)).strftime("%Y%m%d"))
    return json.loads(text)


def build(con, cfg: Config, as_of: str) -> dict:
    with con:
        imported = [fmcsa.upsert(con, row, cfg.research["fmcsa"], as_of) for row in load_census(as_of)]
    results = [ingest.ingest(con, doc, cfg, as_of) for doc in load_submissions(as_of)]
    duplicates = dedupe.run(con, as_of)
    monitor.derive_renewed_vacancies(con, as_of)
    icp = qualify.run(con, cfg.icp, as_of)
    tiers = scoring.run(con, cfg, as_of)
    return {"imported": len(imported), "corrections": [c for r in results for c in r["corrections"]],
            "duplicates": duplicates, "icp": icp, "priorities": tiers}


def run_demo(cfg: Config, out: Path) -> dict:
    path = ROOT / "data" / "test" / "demo.db"
    path.unlink(missing_ok=True)
    con = db.connect(path, label="test")
    as_of = db.today()
    summary = build(con, cfg, as_of)
    controls.decide(con, 99000001, "approved", "Demo User", "fictional approval")
    items = reports.ranked(con, cfg)
    out.mkdir(parents=True, exist_ok=True)
    (out / "demo-brief.md").write_text(reports.brief_md(con, cfg, items, "Demo brief"))
    (out / "demo-daily.md").write_text(reports.periodic_md(con, cfg, "daily"))
    (out / "demo-weekly.md").write_text(reports.periodic_md(con, cfg, "weekly"))
    reports.write_csv(out / "demo-leads.csv", items, "test")
    reports.write_json(out / "demo-leads.json", items, "test")
    summary["handoff"] = handoff.export(con, cfg, out)
    summary["files"] = sorted(str(p) for p in out.iterdir())
    con.close()
    return {"NOTE": "FICTIONAL TEST DATA", **summary}
