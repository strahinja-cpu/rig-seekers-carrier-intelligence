"""Small pure helpers for names, websites, phones, docket numbers and dates."""
from __future__ import annotations

import re
from datetime import date, datetime
from urllib.parse import urlsplit, urlunsplit

_SUFFIXES = {
    "INC", "INCORPORATED", "LLC", "LC", "LTD", "LIMITED", "CORP", "CORPORATION", "CO", "COMPANY",
    "LP", "LLP", "PLLC", "THE",
}
FREE_MAIL = {
    "gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "aol.com", "icloud.com", "msn.com",
    "live.com", "comcast.net", "att.net", "sbcglobal.net", "protonmail.com", "me.com", "ymail.com",
    "bellsouth.net", "verizon.net",
}


def company_key(name: str | None) -> str:
    """'The Acme Trucking Co., L.L.C.' -> 'ACME TRUCKING' (for matching only)."""
    text = (name or "").upper().replace("&", " AND ")
    text = re.sub(r"[.'’]", "", text)
    words = re.sub(r"[^A-Z0-9]+", " ", text).split()
    kept = [w for w in words if w not in _SUFFIXES]
    return " ".join(kept or words)


def domain(url: str | None) -> str | None:
    if not url:
        return None
    text = url.strip().lower()
    host = urlsplit(text if "//" in text else "//" + text).hostname or ""
    host = host.removeprefix("www.")
    return host if "." in host else None


def clean_url(url: str) -> str:
    """Stable form of a URL so the same page is not stored twice."""
    parts = urlsplit(url.strip())
    query = "&".join(
        p for p in parts.query.split("&")
        if p and not re.match(r"(utm_\w+|gclid|fbclid|msclkid)=", p, re.I)
    )
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/"), query, ""))


def phone(value: str | None) -> str | None:
    digits = re.sub(r"\D", "", value or "")
    if len(digits) == 11 and digits[0] == "1":
        digits = digits[1:]
    if len(digits) != 10 or digits[0] in "01" or len(set(digits)) == 1:
        return None
    return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"


def docket(prefix: str | None, number: str | None) -> str | None:
    """('MC', '0123456') -> 'MC123456'."""
    digits = re.sub(r"\D", "", number or "").lstrip("0")
    if not digits:
        return None
    letters = re.sub(r"[^A-Z]", "", (prefix or number or "").upper()) or "MC"
    return letters + digits


def to_int(value) -> int | None:
    try:
        return int(float(str(value).replace(",", "").strip()))
    except (TypeError, ValueError):
        return None


def to_date(value) -> str | None:
    """Accept FMCSA (YYYYMMDD, optionally with a time), ISO and US dates; return ISO or None."""
    text = str(value or "").strip()
    if not text:
        return None
    head = text.split("T")[0].split(" ")[0]
    for fmt in ("%Y%m%d", "%Y-%m-%d", "%m/%d/%Y", "%d-%b-%y", "%d-%b-%Y"):
        try:
            return datetime.strptime(head, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def days_between(earlier: str | None, later: str) -> int | None:
    if not earlier:
        return None
    return (date.fromisoformat(later[:10]) - date.fromisoformat(earlier[:10])).days


def is_free_mail(email: str) -> bool:
    return email.rsplit("@", 1)[-1].lower() in FREE_MAIL
