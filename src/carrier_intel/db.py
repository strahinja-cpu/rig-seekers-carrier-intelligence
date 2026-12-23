"""SQLite storage. One database file holds either live or fictional test data, never both."""
from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE carriers (
  id INTEGER PRIMARY KEY,
  usdot INTEGER UNIQUE,
  legal_name TEXT NOT NULL,
  dba_name TEXT,
  name_key TEXT NOT NULL,
  website TEXT, website_domain TEXT, website_source_url TEXT,
  hq_street TEXT, hq_city TEXT, hq_state TEXT, hq_zip TEXT, hq_country TEXT,
  phone TEXT,
  status_code TEXT, carrier_operation TEXT, classdef TEXT, business_org TEXT,
  power_units INTEGER, tractors INTEGER, trucks INTEGER, buses INTEGER,
  drivers INTEGER, cdl_drivers INTEGER,
  fleet_source TEXT, fleet_source_url TEXT, fleet_report_date TEXT, fleet_retrieved_at TEXT,
  fmcsa_officer TEXT,                       -- name on the FMCSA filing; a lead, not a verified contact
  cargo_hints TEXT,                         -- from FMCSA cargo boxes; not proof of trailer type
  qualification TEXT, qualification_reasons TEXT,
  approval TEXT,                            -- approved | rejected (human decision)
  approval_by TEXT, approval_at TEXT, approval_note TEXT,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL, last_researched TEXT
);
CREATE INDEX carriers_name ON carriers(name_key, hq_state);
CREATE INDEX carriers_domain ON carriers(website_domain);

CREATE TABLE dockets (
  carrier_id INTEGER NOT NULL REFERENCES carriers(id) ON DELETE CASCADE,
  docket TEXT NOT NULL, status TEXT,
  PRIMARY KEY (carrier_id, docket)
);

CREATE TABLE source_records (
  id INTEGER PRIMARY KEY,
  url TEXT NOT NULL UNIQUE,
  source_type TEXT NOT NULL,
  first_retrieved TEXT NOT NULL, last_retrieved TEXT NOT NULL
);

CREATE TABLE fleet_observations (
  id INTEGER PRIMARY KEY,
  carrier_id INTEGER NOT NULL REFERENCES carriers(id) ON DELETE CASCADE,
  power_units INTEGER NOT NULL, source_type TEXT NOT NULL, source_url TEXT NOT NULL,
  reported_date TEXT, retrieved_at TEXT NOT NULL,
  UNIQUE (carrier_id, source_url, power_units, reported_date)
);

CREATE TABLE carrier_facts (                -- trailer types, operating models, driver types, locations
  id INTEGER PRIMARY KEY,
  carrier_id INTEGER NOT NULL REFERENCES carriers(id) ON DELETE CASCADE,
  kind TEXT NOT NULL CHECK (kind IN ('trailer_type','operating_model','driver_type','location')),
  value TEXT NOT NULL,
  evidence_level TEXT NOT NULL CHECK (evidence_level IN ('confirmed','inferred')),
  source_url TEXT NOT NULL, observed_date TEXT NOT NULL,
  UNIQUE (carrier_id, kind, value)
);

CREATE TABLE affiliations (
  id INTEGER PRIMARY KEY,
  carrier_id INTEGER NOT NULL REFERENCES carriers(id) ON DELETE CASCADE,
  related_carrier_id INTEGER REFERENCES carriers(id) ON DELETE CASCADE,
  related_name TEXT NOT NULL,
  relationship TEXT NOT NULL CHECK (relationship IN ('parent','subsidiary','sister','possible_affiliate','possible_duplicate')),
  status TEXT NOT NULL CHECK (status IN ('unverified','verified','rejected')),
  basis TEXT NOT NULL, source_url TEXT, checked_at TEXT NOT NULL,
  UNIQUE (carrier_id, related_name, relationship)
);

CREATE TABLE signals (
  id INTEGER PRIMARY KEY,
  carrier_id INTEGER NOT NULL REFERENCES carriers(id) ON DELETE CASCADE,
  type TEXT NOT NULL,
  evidence_level TEXT NOT NULL CHECK (evidence_level IN ('confirmed','inferred')),
  verification_method TEXT NOT NULL,
  summary TEXT NOT NULL, excerpt TEXT, region TEXT NOT NULL DEFAULT '',
  source_id INTEGER NOT NULL REFERENCES source_records(id),
  published_date TEXT,
  first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, closed_at TEXT,
  UNIQUE (carrier_id, type, source_id, region)
);
CREATE TABLE signal_observations (
  signal_id INTEGER NOT NULL REFERENCES signals(id) ON DELETE CASCADE,
  observed_date TEXT NOT NULL, state TEXT NOT NULL CHECK (state IN ('open','closed')),
  PRIMARY KEY (signal_id, observed_date)
);

CREATE TABLE contacts (
  id INTEGER PRIMARY KEY,
  carrier_id INTEGER NOT NULL REFERENCES carriers(id) ON DELETE CASCADE,
  full_name TEXT NOT NULL, name_key TEXT NOT NULL, title TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('primary','secondary','other')),
  relevance TEXT NOT NULL,
  profile_url TEXT,
  business_email TEXT, email_status TEXT NOT NULL DEFAULT 'none', email_source TEXT,
  business_phone TEXT, phone_source_url TEXT,
  employment_status TEXT NOT NULL CHECK (employment_status IN ('verified_current','unverified','former')),
  evidence_url TEXT NOT NULL, verification_method TEXT NOT NULL, last_verified TEXT NOT NULL,
  UNIQUE (carrier_id, name_key)
);

CREATE TABLE research_history (
  id INTEGER PRIMARY KEY, carrier_id INTEGER REFERENCES carriers(id) ON DELETE SET NULL,
  happened_at TEXT NOT NULL, action TEXT NOT NULL, detail TEXT NOT NULL
);

CREATE TABLE lead_scores (
  id INTEGER PRIMARY KEY,
  carrier_id INTEGER NOT NULL REFERENCES carriers(id) ON DELETE CASCADE,
  scored_on TEXT NOT NULL, score INTEGER NOT NULL, tier TEXT NOT NULL,
  breakdown TEXT NOT NULL, missing TEXT NOT NULL, flags TEXT NOT NULL, rules TEXT NOT NULL,
  UNIQUE (carrier_id, scored_on)
);

CREATE TABLE handoffs (
  id INTEGER PRIMARY KEY, carrier_id INTEGER NOT NULL REFERENCES carriers(id) ON DELETE CASCADE,
  lead_id TEXT NOT NULL UNIQUE, status TEXT NOT NULL, exported_at TEXT NOT NULL, file TEXT NOT NULL
);

CREATE TABLE suppressions (
  id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('usdot','domain','email','company')),
  value TEXT NOT NULL, reason TEXT NOT NULL, added_by TEXT NOT NULL,
  added_at TEXT NOT NULL, expires_at TEXT,
  UNIQUE (kind, value)
);

CREATE TABLE exceptions (
  carrier_id INTEGER PRIMARY KEY REFERENCES carriers(id) ON DELETE CASCADE,
  reason TEXT NOT NULL, evidence_url TEXT NOT NULL, approved_by TEXT NOT NULL, created_at TEXT NOT NULL
);

CREATE TABLE checkpoints (job TEXT PRIMARY KEY, position TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE usage (
  id INTEGER PRIMARY KEY, provider TEXT NOT NULL, amount REAL NOT NULL,
  used_on TEXT NOT NULL, run TEXT NOT NULL, note TEXT
);
"""


class DatabaseError(RuntimeError):
    pass


def today() -> str:
    return date.today().isoformat()


def connect(path: str | Path, label: str | None = None) -> sqlite3.Connection:
    """Open a database, creating it if needed. label is 'live' or 'test'."""
    path = Path(path)
    is_new = str(path) == ":memory:" or not path.exists()
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    if is_new:
        with con:
            con.executescript(SCHEMA)
            con.executemany(
                "INSERT INTO meta VALUES (?, ?)",
                [("schema_version", str(SCHEMA_VERSION)), ("label", label or "live")],
            )
    version = con.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0]
    if int(version) != SCHEMA_VERSION:
        raise DatabaseError(f"Database is version {version}; this code needs {SCHEMA_VERSION}")
    if label and label != db_label(con):
        raise DatabaseError(f"{path} holds {db_label(con)} data; refusing to use it for {label} data")
    return con


def db_label(con) -> str:
    return con.execute("SELECT value FROM meta WHERE key='label'").fetchone()[0]


def log_history(con, carrier_id, action: str, detail: str, when: str | None = None) -> None:
    con.execute(
        "INSERT INTO research_history (carrier_id, happened_at, action, detail) VALUES (?,?,?,?)",
        (carrier_id, when or today(), action, detail),
    )


def source_id(con, url: str, source_type: str, retrieved: str) -> int:
    from .normalize import clean_url

    url = clean_url(url)
    con.execute(
        """INSERT INTO source_records (url, source_type, first_retrieved, last_retrieved)
           VALUES (?,?,?,?) ON CONFLICT(url) DO UPDATE SET
             last_retrieved = max(last_retrieved, excluded.last_retrieved)""",
        (url, source_type, retrieved, retrieved),
    )
    return con.execute("SELECT id FROM source_records WHERE url=?", (url,)).fetchone()[0]


def find_carrier(con, usdot: int | None = None, name: str | None = None, state: str | None = None):
    from .normalize import company_key

    if usdot:
        return con.execute("SELECT * FROM carriers WHERE usdot=?", (usdot,)).fetchone()
    rows = con.execute(
        "SELECT * FROM carriers WHERE name_key=? AND (? IS NULL OR hq_state=?)",
        (company_key(name), state, state),
    ).fetchall()
    return rows[0] if len(rows) == 1 else None
