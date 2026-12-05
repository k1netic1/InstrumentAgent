"""Spark 40 FX catalog used by SoundShed.

fx_catalog.json is extracted from soundshed/soundshed-app
(src/spork/src/devices/spark/sparkFxCatalog.ts, main branch).
Entries marked isRemoved there are left out.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

CATALOG_PATH = Path(__file__).with_name("fx_catalog.json")

# Order of the 7 slots in a Spark signal path.
SLOT_ORDER = ["gate", "comp", "drive", "amp", "modulation", "delay", "reverb"]


@lru_cache(maxsize=1)
def load_catalog() -> dict:
    with CATALOG_PATH.open(encoding="utf-8") as f:
        data = json.load(f)
    assert data["slotOrder"] == SLOT_ORDER
    return data


def all_fx() -> list[dict]:
    return load_catalog()["catalog"]


def fx_by_id(dsp_id: str) -> dict | None:
    for fx in all_fx():
        if fx["dspId"] == dsp_id:
            return fx
    return None


def fx_for_slot(slot: str) -> list[dict]:
    return [fx for fx in all_fx() if fx["type"] == slot]


def catalog_for_prompt() -> str:
    """Compact, stable text listing of every unit, grouped by slot."""
    lines = []
    for slot in SLOT_ORDER:
        lines.append(f"## {slot}")
        for fx in fx_for_slot(slot):
            params = ", ".join(
                f"{p['index']}={p['name']} (default {p['default']})" for p in fx["params"]
            )
            flag = " [experimental]" if fx["experimental"] else ""
            lines.append(f"- {fx['dspId']} \"{fx['name']}\"{flag}: {params}")
        lines.append("")
    return "\n".join(lines)
