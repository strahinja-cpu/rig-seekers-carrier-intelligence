import json

import jsonschema
import pytest

from carrier_intel import cli, controls, handoff, ingest, monitor, profiles, reports, scoring
from conftest import AS_OF


def carrier(con, dot):
    return con.execute("SELECT * FROM carriers WHERE usdot=?", (dot,)).fetchone()


def scored(con, cfg, dot):
    return scoring.score(con, carrier(con, dot), cfg, AS_OF)


# --- evidence rules ----------------------------------------------------------
@pytest.mark.parametrize("change,message", [
    (lambda d: d["signals"][0].update(type="made_up"), "unknown type"),
    (lambda d: d["signals"][0].pop("source_url"), "source_url"),
    (lambda d: d["signals"][0].update(published_date="2027-05-01"), "future"),
    (lambda d: d.update(researched_on="2026-02-31"), "not a real date"),
    (lambda d: d["contacts"][0].update(email_status="verified", email_source=None), "without email_source"),
    (lambda d: d["contacts"][0].update(email_status="published", email_source="somewhere"), "needs the page URL"),
    (lambda d: d["contacts"][0].update(phone_source_url=None), "phone_source_url"),
    (lambda d: d.update(affiliations=[{"related_name": "Fictional Parent", "relationship": "parent", "status": "verified", "basis": "looks similar"}]), "actually read"),
    (lambda d: d.update(data_label="live"), "holds test data"),
])
def test_bad_submissions_are_refused(con, cfg, submission, change, message):
    change(submission)
    with pytest.raises(ingest.SubmissionError, match=message):
        ingest.ingest(con, submission, cfg, AS_OF)
    assert con.execute("SELECT count(*) FROM carriers").fetchone()[0] == 0


def test_guessed_and_personal_emails_are_not_stored(con, cfg, submission):
    submission["contacts"][0].update(business_email="tessa@prairie.example.com", email_status="guessed")
    submission["contacts"][1].update(business_email="ozzy" + "@" + "gmail.com", email_status="verified", email_source="tool")
    result = ingest.ingest(con, submission, cfg, AS_OF)
    assert len(result["corrections"]) == 3  # carrier not in FMCSA + two emails
    assert [r[0] for r in con.execute("SELECT business_email FROM contacts")] == [None, None]


def test_web_claim_does_not_replace_fmcsa_fleet_size(filled, cfg, submission):
    submission["carrier"]["fleet_claims"] = [{"power_units": 500, "source_url": "https://prairie.example.com", "source_type": "carrier_website"}]
    ingest.ingest(filled, submission, cfg, AS_OF)
    p = profiles.build(filled, carrier(filled, 99000001), cfg, AS_OF)
    assert p["fleet"]["power_units"] == 120 and p["fleet"]["other_claims"][0]["power_units"] == 500


def test_signal_dates_and_closing(con, cfg, submission):
    submission["contacts"] = []
    submission["signals"] = submission["signals"][:1]
    for day in ("2026-10-01", "2026-11-01", "2026-12-01"):
        ingest.ingest(con, {**submission, "researched_on": day}, cfg, AS_OF)
    row = con.execute("SELECT * FROM signals").fetchone()
    assert (row["first_seen"], row["last_seen"]) == ("2026-10-01", "2026-12-01")
    assert monitor.derive_renewed_vacancies(con, AS_OF) == 1
    assert monitor.derive_renewed_vacancies(con, AS_OF) == 0
    renewed = con.execute("SELECT * FROM signals WHERE type='renewed_vacancy'").fetchone()
    assert renewed["evidence_level"] == "inferred"
    submission["signals"][0]["state"] = "closed"
    ingest.ingest(con, {**submission, "researched_on": "2026-12-20"}, cfg, AS_OF)
    row = con.execute("SELECT * FROM signals WHERE type='active_cdl_a_job'").fetchone()
    assert (row["last_seen"], row["closed_at"]) == ("2026-12-01", "2026-12-20")


# --- scoring -----------------------------------------------------------------
def test_score_is_the_sum_of_its_explained_parts(filled, cfg):
    for dot in (99000001, 99000002, 99000003):
        r = scored(filled, cfg, dot)
        assert r["score"] == round(sum(p["points"] for p in r["breakdown"].values())) <= 100
        assert all(p["points"] <= p["max"] for p in r["breakdown"].values())
        assert scored(filled, cfg, dot) == r


def test_size_alone_does_not_win(filled, cfg):
    small, giant = scored(filled, cfg, 99000001), scored(filled, cfg, 99000002)
    assert small["tier"] == "A" and giant["tier"] == "D"
    assert any("outside recruiters (unknown" in m for m in giant["missing"])


def test_no_agency_policy_caps_and_flags(filled, cfg):
    r = scored(filled, cfg, 99000010)
    assert r["score"] <= 39 and r["flags"][0].startswith("DO NOT PITCH")
    assert sum(p["points"] for p in r["breakdown"].values()) > 39


def test_old_evidence_fades(filled, cfg):
    fresh = scored(filled, cfg, 99000001)["breakdown"]["hiring_signals"]["points"]
    old = scoring.score(filled, carrier(filled, 99000001), cfg, "2027-04-01")["breakdown"]["hiring_signals"]["points"]
    gone = scoring.score(filled, carrier(filled, 99000001), cfg, "2027-12-01")["breakdown"]["hiring_signals"]["points"]
    assert fresh > old > gone == 0


def test_undated_news_is_not_treated_as_new(con, cfg, submission):
    news = submission["signals"][-1]
    news.pop("published_date")
    ingest.ingest(con, submission, cfg, AS_OF)
    row = con.execute("SELECT * FROM carriers").fetchone()
    assert scoring.score(con, row, cfg, AS_OF)["breakdown"]["expansion"]["points"] == pytest.approx(7 * 0.25, abs=0.06)


# --- guard rails ---------------------------------------------------------------
def test_rejected_carriers_do_not_come_back(filled, cfg):
    names = lambda: {p["usdot"] for p in reports.ranked(filled, cfg, AS_OF)}
    assert 99000003 in names()
    controls.decide(filled, 99000003, "rejected", "Tester", "no budget")
    assert 99000003 not in names()
    assert 99000003 not in {q["usdot"] for q in monitor.queue(filled, cfg, "monitor", 50, "2027-06-01")}


def test_suppression_by_website_name_and_expiry(filled):
    row = carrier(filled, 99000001)
    controls.suppress(filled, "company", "Fictional Prairie Haulers", "asked us to stop", "Tester", "2027-01-01")
    assert controls.suppression_reason(filled, row, AS_OF)
    assert not controls.suppression_reason(filled, row, "2027-02-01")
    controls.suppress(filled, "domain", "https://www.prairie.example.com/jobs", "permanent", "Tester")
    controls.suppress(filled, "domain", "prairie.example.com", "later note", "Tester", "2027-01-01")
    assert controls.suppression_reason(filled, row, "2030-01-01"), "a permanent entry must stay permanent"


def test_budget_limits(con, cfg):
    budgets = cfg.research["budgets"]
    controls.budget_check(con, budgets, "firecrawl", 50, "r1", AS_OF)
    with pytest.raises(controls.BudgetError, match="per-run"):
        controls.budget_check(con, budgets, "firecrawl", 51, "r1", AS_OF)
    with pytest.raises(controls.BudgetError, match="not approved"):
        controls.budget_check(con, budgets, "apollo", 1, "r1", AS_OF)
    controls.budget_record(con, budgets, "firecrawl", 45, "r1")
    with pytest.raises(controls.BudgetError):
        controls.budget_check(con, budgets, "firecrawl", 10, "r1")


# --- handoff ---------------------------------------------------------------------
def test_only_approved_clean_leads_are_handed_off(filled, cfg, tmp_path):
    for dot in (99000001, 99000002, 99000010):
        controls.decide(filled, dot, "approved", "Tester")
    result = handoff.export(filled, cfg, tmp_path, AS_OF)
    assert result["leads"] == 1
    held = {h["company"]: " ".join(h["why"]) for h in result["held_back"]}
    assert "policy against outside recruiters" in held["FICTIONAL NO AGENCIES TRANSPORT INC"]
    assert "currently verified employment" in held["FICTIONAL BIG RIG CORP"]
    doc = json.loads(open(result["file"]).read())
    jsonschema.validate(doc, json.loads(handoff.SCHEMA_PATH.read_text()))
    lead = doc["leads"][0]
    assert doc["data_label"] == "test" and lead["contacts"][0]["email_ok_to_send"] and lead["facts"]
    assert any("driver shortage" in x for x in lead["outreach"]["do_not_say"])
    assert handoff.export(filled, cfg, tmp_path, AS_OF)["leads"] == 0, "must not hand off twice"


def test_unsubscribe_from_outreach_blocks_the_address(filled, cfg, tmp_path):
    controls.decide(filled, 99000001, "approved", "Tester")
    path = handoff.export(filled, cfg, tmp_path, AS_OF)["file"]
    lead_id = json.loads(open(path).read())["leads"][0]["lead_id"]
    handoff.outcome(filled, lead_id, "unsubscribed", "tessa@prairie.example.com")
    contact = profiles.build(filled, carrier(filled, 99000001), cfg, AS_OF)["primary_contact"]
    assert contact["business_email"] is None and not contact["email_ok_to_send"]


def test_stale_research_cannot_be_handed_off(filled, cfg, tmp_path):
    controls.decide(filled, 99000001, "approved", "Tester")
    result = handoff.export(filled, cfg, tmp_path, "2027-06-01")
    assert result["leads"] == 0 and "too old" in " ".join(result["held_back"][0]["why"])


# --- reports ---------------------------------------------------------------------
def test_reports_label_fictional_data(filled, cfg, tmp_path):
    items = reports.ranked(filled, cfg, AS_OF)
    assert "FICTIONAL TEST DATA" in reports.brief_md(filled, cfg, items, "x")
    for kind in ("daily", "weekly"):
        assert "FICTIONAL TEST DATA" in reports.periodic_md(filled, cfg, kind, AS_OF)
    text = reports.write_csv(tmp_path / "a.csv", items, "test").read_text()
    assert text.count("\ntest,") == len(items)


def test_web_text_cannot_inject_spreadsheet_formulas_or_html():
    assert reports._safe_cell("=HYPERLINK(1)").startswith("'")
    assert "<script" not in reports._md("<script>x")


def test_nothing_private_is_committed():
    assert cli.privacy_problems() == []
