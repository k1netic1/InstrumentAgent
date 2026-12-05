"""Build, validate and convert SoundShed tones.

Tone shape follows `Tone` / `ToneFx` / `ToneFxParam` in soundshed-app
src/core/soundshedApi.ts, and the Spark preset conversion follows
FxMappingToneToSpark in src/core/fxMapping.ts.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from .catalog import SLOT_ORDER, fx_by_id

DEVICE_TYPE = "pg.spark40"
SCHEMA_VERSION = "1"  # what FxMappingSparkToTone.mapFrom writes
PRESET_VERSION = "0.7"  # GUESS: meta.version seen in Spark presets; not checked against 1.7.3


def _clamp(v: float) -> float:
    return max(0.0, min(1.0, float(v)))


def build_tone(plan: dict) -> tuple[dict, list[str]]:
    """Turn the model's plan into a full SoundShed Tone.

    Missing params get the catalog default, unknown indices are dropped and
    values are clamped to 0..1. Returns (tone, warnings).
    """
    warnings: list[str] = []
    chain = plan.get("chain", {})
    fx_list = []

    for slot in SLOT_ORDER:
        unit = chain.get(slot)
        if unit is None:
            raise ValueError(f"plan has no '{slot}' slot")
        cat = fx_by_id(unit["dspId"])
        if cat is None:
            raise ValueError(f"unknown dspId {unit['dspId']!r} in slot {slot}")
        if cat["type"] != slot:
            raise ValueError(f"{unit['dspId']} is a {cat['type']} unit, not {slot}")

        given = {}
        for p in unit.get("params", []):
            idx = int(p["index"])
            if idx in given:
                warnings.append(f"{slot}: param {idx} given twice, kept the last one")
            given[idx] = p["value"]

        known = {p["index"] for p in cat["params"]}
        for idx in sorted(set(given) - known):
            warnings.append(f"{slot}: {cat['name']} has no param {idx}, dropped")

        params = []
        for p in cat["params"]:
            if p["index"] in given:
                raw = given[p["index"]]
                val = _clamp(raw)
                if val != raw:
                    warnings.append(f"{slot}: {p['name']}={raw} clamped to {val}")
            else:
                val = p["default"]
                warnings.append(f"{slot}: {p['name']} not set, used default {val}")
            params.append(
                {"paramId": str(p["index"]), "value": round(val, 3), "enabled": True, "name": p["name"]}
            )

        fx_list.append(
            {"type": cat["dspId"], "name": cat["name"], "enabled": bool(unit.get("enabled", True)), "params": params}
        )

    bpm = int(plan.get("bpm") or 120)
    if not 40 <= bpm <= 250:
        warnings.append(f"bpm {bpm} out of range, set to 120")
        bpm = 120

    tone = {
        "toneId": str(uuid.uuid4()),
        "userId": None,
        "deviceType": DEVICE_TYPE,
        "categories": [],
        "artists": [],
        "tags": ["ai-generated"],
        "name": (plan.get("name") or "AI Tone")[:60],
        "description": plan.get("description") or "",
        "version": PRESET_VERSION,
        "bpm": bpm,
        "timeSig": "4/4",
        "schemaVersion": SCHEMA_VERSION,
        "datecreated": datetime.now(timezone.utc).isoformat(),
        "fx": fx_list,
    }
    return tone, warnings


def validate_tone(tone: dict) -> list[str]:
    """Return a list of problems; empty means the tone matches the format."""
    errors = []
    for key in ("toneId", "deviceType", "name", "description", "bpm", "schemaVersion", "fx"):
        if key not in tone:
            errors.append(f"missing field {key}")
    fx = tone.get("fx", [])
    if len(fx) != len(SLOT_ORDER):
        errors.append(f"expected {len(SLOT_ORDER)} fx, got {len(fx)}")
    for i, unit in enumerate(fx):
        cat = fx_by_id(unit.get("type", ""))
        if cat is None:
            errors.append(f"fx[{i}]: unknown type {unit.get('type')!r}")
            continue
        if i < len(SLOT_ORDER) and cat["type"] != SLOT_ORDER[i]:
            errors.append(f"fx[{i}]: {cat['type']} unit in {SLOT_ORDER[i]} slot")
        if not isinstance(unit.get("enabled"), bool):
            errors.append(f"fx[{i}]: enabled must be bool")
        ids = [p.get("paramId") for p in unit.get("params", [])]
        want = [str(p["index"]) for p in cat["params"]]
        if ids != want:
            errors.append(f"fx[{i}]: params {ids} != expected {want}")
        for p in unit.get("params", []):
            v = p.get("value")
            if not isinstance(v, (int, float)) or not 0 <= v <= 1:
                errors.append(f"fx[{i}] param {p.get('paramId')}: value {v!r} not in 0..1")
    return errors


def to_spark_preset(tone: dict) -> dict:
    """Same mapping as FxMappingToneToSpark.mapFrom in soundshed-app."""
    sigpath = []
    for unit in tone["fx"]:
        dsp = unit["type"].replace("pg.spark40.", "")
        params = [{"index": int(p["paramId"]), "value": p["value"]} for p in unit["params"]]
        if dsp.startswith("bias.reverb."):
            variant = int(dsp[-1])
            params.append({"index": 6, "value": variant / 10})
            params.append({"index": 7, "value": 1 if unit["enabled"] else 0})
            dsp = "bias.reverb"
        sigpath.append({"dspId": dsp, "active": unit["enabled"], "params": params})
    return {
        "meta": {
            "name": tone["name"],
            "description": tone["description"],
            "id": tone["toneId"],
            "version": tone["version"],
            "icon": "icon.png",
        },
        "sigpath": sigpath,
        "type": "jamup_speaker",
        "bpm": tone["bpm"],
    }
