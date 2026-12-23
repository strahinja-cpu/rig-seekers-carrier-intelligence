"""Decide whether a carrier fits the ICP, always with written reasons."""
from __future__ import annotations

import json
import re

from . import normalize as n
from .db import today


def evaluate(carrier, icp: dict, as_of: str) -> tuple[str, list[str]]:
    """Return ('eligible' | 'review' | 'excluded', reasons)."""
    exclude, review = [], []
    fleet, rules = icp["fleet"], icp["classification"]
    names = f"{carrier['legal_name']} | {carrier['dba_name'] or ''}"

    if carrier["hq_country"] and carrier["hq_country"].upper() not in icp["geography"]["countries"]:
        exclude.append(f"Headquarters country is {carrier['hq_country']}")
    if icp["geography"]["states"] and carrier["hq_state"] not in icp["geography"]["states"]:
        exclude.append(f"State {carrier['hq_state']} is outside the target states")

    if not carrier["status_code"]:
        review.append("FMCSA operating status not confirmed")
    elif carrier["status_code"] not in rules["active_status_codes"]:
        exclude.append(f"FMCSA status is {carrier['status_code']}, not active")

    if not carrier["classdef"]:
        review.append("FMCSA for-hire classification not confirmed")
    elif not any(t in carrier["classdef"].upper() for t in rules["for_hire_terms"]):
        exclude.append(f"Not a for-hire carrier (FMCSA: {carrier['classdef']})")

    units = carrier["power_units"]
    if units is None:
        review.append("Fleet size unknown")
    elif units < fleet["min_power_units"]:
        exclude.append(f"{units} power units is below the minimum of {fleet['min_power_units']}")
    elif fleet["max_power_units"] and units > fleet["max_power_units"]:
        exclude.append(f"{units} power units is above the maximum of {fleet['max_power_units']}")
    else:
        if carrier["buses"] and carrier["buses"] / units > rules["max_bus_share"]:
            exclude.append(f"Passenger carrier: {carrier['buses']} buses")
        motor = (carrier["tractors"] or 0) + (carrier["trucks"] or 0)
        if carrier["tractors"] is not None and motor and carrier["tractors"] / motor < fleet["min_tractor_share"]:
            review.append(f"Only {carrier['tractors']} of {motor} trucks are tractors; may not be CDL-A work")
        if carrier["fleet_source"] and "FMCSA" not in carrier["fleet_source"]:
            review.append("Fleet size does not come from FMCSA")

    age = n.days_between(carrier["fleet_report_date"], as_of)
    if units is not None and age is None:
        review.append("No reporting date for the fleet size")
    elif age is not None and age > fleet["stale_after_months"] * 30.44:
        review.append(f"Fleet size was reported {carrier['fleet_report_date']}, over {fleet['stale_after_months']} months ago")

    for pattern in icp["names"]["exclude"]:
        if match := re.search(pattern, names, re.I):
            exclude.append(f"Name suggests a non-carrier business ({match.group(0)})")
    for pattern in icp["names"]["review"]:
        if match := re.search(pattern, names, re.I):
            review.append(f"Name suggests other work ({match.group(0)}); check before pitching")

    if exclude:
        return "excluded", exclude + review
    return ("review", review) if review else ("eligible", ["Meets every ICP rule"])


def fleet_category(units: int | None, icp: dict) -> str | None:
    if units is None:
        return None
    for label, low, high in icp["fleet"]["categories"]:
        if units >= low and (high is None or units <= high):
            return label
    return None


def run(con, icp: dict, as_of: str | None = None) -> dict:
    as_of = as_of or today()
    counts = {"eligible": 0, "review": 0, "excluded": 0, "exception": 0}
    exceptions = {r["carrier_id"]: r for r in con.execute("SELECT * FROM exceptions")}
    with con:
        for carrier in con.execute("SELECT * FROM carriers").fetchall():
            status, reasons = evaluate(carrier, icp, as_of)
            if status == "excluded" and carrier["id"] in exceptions:
                exc = exceptions[carrier["id"]]
                status = "exception"
                reasons = [f"Manual exception by {exc['approved_by']}: {exc['reason']} ({exc['evidence_url']})"] + reasons
            counts[status] += 1
            con.execute("UPDATE carriers SET qualification=?, qualification_reasons=? WHERE id=?",
                        (status, json.dumps(reasons), carrier["id"]))
    return counts
