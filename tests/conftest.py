import copy
import json
import re

import pytest

from carrier_intel import config, db, demo

AS_OF = "2026-12-23"


@pytest.fixture(scope="session")
def cfg():
    return config.load()


@pytest.fixture
def con():
    connection = db.connect(":memory:", label="test")
    yield connection
    connection.close()


@pytest.fixture
def filled(con, cfg):
    demo.build(con, cfg, AS_OF)
    return con


@pytest.fixture
def submission():
    """A valid submission for a fictional carrier; tests change one thing at a time."""
    return copy.deepcopy(demo.load_submissions(AS_OF)[0])


class FakeResponse:
    def __init__(self, body, status=200, headers=None):
        self.text = body if isinstance(body, str) else json.dumps(body)
        self.status_code, self.headers = status, headers or {}


class FakeSocrata:
    """Behaves like data.transportation.gov for the queries the importer sends."""

    def __init__(self, rows, cfg, fail_on=(), number_columns=("dot_number",), drop=()):
        wanted = cfg.research["fmcsa"]["required_columns"] + cfg.research["fmcsa"]["optional_columns"]
        self.columns = [{"fieldName": c, "dataTypeName": "number" if c in number_columns else "text"}
                        for c in wanted if c not in drop]
        self.rows, self.fail_on, self.calls = rows, set(fail_on), []

    def get(self, url, params=None, timeout=None, headers=None):
        self.calls.append((url, params, headers))
        if len(self.calls) in self.fail_on:
            return FakeResponse("busy", 503)
        if "/api/views/" in url:
            return FakeResponse({"name": "Company Census File", "rowsUpdatedAt": 1797940000, "columns": self.columns})
        after = int(re.search(r"dot_number(?:::number)? > (\d+)", params["$where"]).group(1))
        minimum = int(re.search(r"power_units(?:::number)? >= (\d+)", params["$where"]).group(1))
        keep = [r for r in self.rows if int(r["dot_number"]) > after and int(r["power_units"]) >= minimum
                and r["status_code"] == "A" and "FOR HIRE" in r["classdef"]]
        return FakeResponse(sorted(keep, key=lambda r: int(r["dot_number"]))[: params["$limit"]])
