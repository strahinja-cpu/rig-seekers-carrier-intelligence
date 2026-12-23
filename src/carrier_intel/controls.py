"""Guard rails: suppression list, manual decisions and paid-tool budgets."""
from __future__ import annotations

import csv
from datetime import date

from . import normalize as n
from .db import log_history, today


# --- suppression -----------------------------------------------------------
def _clean(kind: str, value: str) -> str:
    value = str(value).strip()
    if kind == "usdot":
        number = n.to_int(value)
        if not number:
            raise ValueError(f"'{value}' is not a USDOT number")
        return str(number)
    if kind == "domain":
        found = n.domain(value)
        if not found:
            raise ValueError(f"'{value}' is not a website")
        return found
    if kind == "email":
        if "@" not in value:
            raise ValueError(f"'{value}' is not an email address")
        return value.lower()
    if kind == "company":
        return n.company_key(value)
    raise ValueError(f"Unknown suppression kind '{kind}'")


def suppress(con, kind: str, value: str, reason: str, by: str, expires: str | None = None) -> str:
    """Add an entry. An existing permanent entry is never shortened by a later one with an end date."""
    if expires:
        date.fromisoformat(expires)
    value = _clean(kind, value)
    with con:
        con.execute(
            """INSERT INTO suppressions (kind, value, reason, added_by, added_at, expires_at) VALUES (?,?,?,?,?,?)
               ON CONFLICT(kind, value) DO UPDATE SET reason=excluded.reason, added_by=excluded.added_by,
                 expires_at=CASE WHEN expires_at IS NULL THEN NULL ELSE excluded.expires_at END""",
            (kind, value, reason, by, today(), expires))
    return value


def suppress_csv(con, path, by: str) -> int:
    """CSV columns: kind,value,reason[,expires_at]"""
    with open(path, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    for row in rows:
        suppress(con, row["kind"], row["value"], row["reason"], by, row.get("expires_at") or None)
    return len(rows)


def suppression_reason(con, carrier, as_of: str | None = None) -> str | None:
    """Why this carrier must not be researched, reported as a lead, or handed over. None = clear."""
    keys = [("usdot", str(carrier["usdot"])), ("domain", carrier["website_domain"]), ("company", carrier["name_key"])]
    if carrier["dba_name"]:
        keys.append(("company", n.company_key(carrier["dba_name"])))
    for kind, value in keys:
        if value and (row := _active(con, kind, value, as_of)):
            return f"{kind} suppressed: {row['reason']}"
    return None


def email_suppressed(con, email: str | None, as_of: str | None = None) -> bool:
    if not email:
        return False
    email = email.lower()
    return bool(_active(con, "email", email, as_of) or _active(con, "domain", email.split("@")[-1], as_of))


def _active(con, kind, value, as_of=None):
    return con.execute("SELECT * FROM suppressions WHERE kind=? AND value=? AND (expires_at IS NULL OR expires_at > ?)",
                       (kind, value, as_of or today())).fetchone()


# --- human decisions -------------------------------------------------------
def decide(con, usdot: int, decision: str, by: str, note: str = "", retry_after: str | None = None) -> None:
    """Record approve / reject. A rejection also suppresses the carrier so it is not recycled."""
    if decision not in ("approved", "rejected"):
        raise ValueError(decision)
    row = con.execute("SELECT id FROM carriers WHERE usdot=?", (usdot,)).fetchone()
    if not row:
        raise ValueError(f"USDOT {usdot} is not in the database")
    if decision == "rejected":
        suppress(con, "usdot", str(usdot), f"rejected: {note or 'no reason given'}", by, retry_after)
    with con:
        con.execute("UPDATE carriers SET approval=?, approval_by=?, approval_at=?, approval_note=? WHERE id=?",
                    (decision, by, today(), note, row["id"]))
        log_history(con, row["id"], decision, f"by {by}. {note}".strip())


def add_exception(con, usdot: int, reason: str, evidence_url: str, by: str) -> None:
    row = con.execute("SELECT id FROM carriers WHERE usdot=?", (usdot,)).fetchone()
    if not row:
        raise ValueError(f"USDOT {usdot} is not in the database")
    if not evidence_url.startswith("http"):
        raise ValueError("An exception needs a link to the evidence")
    with con:
        con.execute("INSERT OR REPLACE INTO exceptions VALUES (?,?,?,?,?)", (row["id"], reason, evidence_url, by, today()))
        log_history(con, row["id"], "exception", f"by {by}: {reason} ({evidence_url})")


# --- budgets ---------------------------------------------------------------
class BudgetError(RuntimeError):
    pass


def budget_status(con, budgets: dict, provider: str, run: str, as_of: str | None = None) -> dict:
    as_of = as_of or today()
    if provider not in budgets:
        raise BudgetError(f"No budget is defined for '{provider}' in config/research.yaml")

    def used(where, arg):
        return con.execute(f"SELECT coalesce(sum(amount),0) FROM usage WHERE provider=? AND {where}", (provider, arg)).fetchone()[0]

    b = budgets[provider]
    return {"provider": provider, "approved": b["approved"], "unit": b["unit"],
            "run": [used("run=?", run), b["per_run"]],
            "day": [used("used_on=?", as_of), b["per_day"]],
            "month": [used("substr(used_on,1,7)=?", as_of[:7]), b["per_month"]]}


def budget_check(con, budgets: dict, provider: str, amount: float, run: str, as_of: str | None = None) -> dict:
    """Raise BudgetError if spending `amount` would break a limit or the provider is not approved."""
    status = budget_status(con, budgets, provider, run, as_of)
    if not status["approved"]:
        raise BudgetError(f"{provider} is not approved. The owner must set budgets.{provider}.approved: true "
                          "in config/research.yaml first")
    for period in ("run", "day", "month"):
        used, limit = status[period]
        if used + amount > limit:
            raise BudgetError(f"{provider}: {used:g} + {amount:g} {status['unit']} would pass the per-{period} limit of {limit}")
    return status


def budget_record(con, budgets: dict, provider: str, amount: float, run: str, note: str = "") -> None:
    if provider not in budgets:
        raise BudgetError(f"No budget is defined for '{provider}'")
    with con:
        con.execute("INSERT INTO usage (provider, amount, used_on, run, note) VALUES (?,?,?,?,?)",
                    (provider, amount, today(), run, note))
