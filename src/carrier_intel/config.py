"""Load and validate the editable YAML files in config/."""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Config:
    icp: dict
    scoring: dict
    signals: dict
    titles: dict
    research: dict

    @property
    def scoring_fingerprint(self) -> str:
        """Identifies the exact rules behind a stored score."""
        blob = json.dumps([self.scoring, self.signals, self.icp], sort_keys=True, default=str)
        return hashlib.sha256(blob.encode()).hexdigest()[:12]


def load(config_dir: Path | None = None) -> Config:
    base = Path(config_dir or ROOT / "config")
    data = {}
    for name in ("icp", "scoring", "signals", "titles", "research"):
        path = base / f"{name}.yaml"
        if not path.exists():
            raise ConfigError(f"Missing config file: {path}")
        data[name] = yaml.safe_load(path.read_text())
    cfg = Config(**data)
    _validate(cfg)
    return cfg


def _validate(cfg: Config) -> None:
    weights = cfg.scoring["weights"]
    if sum(weights.values()) != 100:
        raise ConfigError(f"scoring.yaml weights add up to {sum(weights.values())}, expected 100")
    for part in ("carrier_fit", "decision_maker"):
        total = sum(cfg.scoring[f"{part}_points"].values())
        if total != weights[part]:
            raise ConfigError(f"{part}_points add up to {total}, but its weight is {weights[part]}")
    quality = cfg.scoring["evidence_quality_points"]
    total = quality["recent_evidence"] + quality["independent_sources"] + quality["fresh_fleet_data"]
    if total != weights["evidence_quality"]:
        raise ConfigError(f"evidence_quality_points add up to {total}, not {weights['evidence_quality']}")
    for name, spec in cfg.signals["types"].items():
        if spec["component"] not in weights:
            raise ConfigError(f"signals.yaml: {name} uses unknown component {spec['component']}")
    if not cfg.icp["fleet"]["min_power_units"]:
        raise ConfigError("icp.yaml: fleet.min_power_units is required")


def load_env(path: Path | None = None) -> None:
    """Read .env into the environment without overwriting variables already set."""
    path = path or ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            value = value.strip().strip("'\"")
            if value:
                os.environ.setdefault(key.strip(), value)
