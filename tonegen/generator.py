"""Ask Claude to design a Spark tone from a text description."""
from __future__ import annotations

import json

import anthropic

from .catalog import SLOT_ORDER, catalog_for_prompt, fx_for_slot
from .tone import build_tone, validate_tone

MODEL = "claude-opus-5-5"

SYSTEM_PROMPT = """You are a guitar tone designer for the Positive Grid Spark 40 amp, \
writing presets for the SoundShed app.

The user describes a sound (genre, artist, guitar, era, feel), in any language. \
Design one preset that gets as close as the Spark can.

A Spark preset always has exactly 7 slots in this order: gate, comp, drive, amp, \
modulation, delay, reverb. Every slot needs a unit from the catalog below, even \
when you switch it off with enabled=false. Every parameter value is a float from 0 to 1 \
(0.5 is the middle of the knob). Set every parameter of the units you pick.

Guidance:
- Pick the amp first; it carries most of the tone. Keep gain low for clean sounds.
- Leave a slot disabled rather than adding an effect the description does not call for.
- Units marked [experimental] may not load on every firmware; prefer others.
- Delay and Tremolator units have a BPM param: 0 = free time, 1 = sync to preset bpm.
- Keep reverb and delay levels modest unless an ambient sound is asked for.
- name: short preset name (max 30 chars). description: one or two sentences, in the \
user's language, saying what the tone is for and how to play it (pickup, guitar volume).
- bpm: the song tempo if known, else 120.

Catalog (dspId "display name": index=param name (default)):

""" + catalog_for_prompt()


def _plan_schema() -> dict:
    slot_props = {}
    for slot in SLOT_ORDER:
        slot_props[slot] = {
            "type": "object",
            "properties": {
                "dspId": {"type": "string", "enum": [fx["dspId"] for fx in fx_for_slot(slot)]},
                "enabled": {"type": "boolean"},
                "params": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {"index": {"type": "integer"}, "value": {"type": "number"}},
                        "required": ["index", "value"],
                        "additionalProperties": False,
                    },
                },
            },
            "required": ["dspId", "enabled", "params"],
            "additionalProperties": False,
        }
    return {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "description": {"type": "string"},
            "bpm": {"type": "integer"},
            "chain": {
                "type": "object",
                "properties": slot_props,
                "required": SLOT_ORDER,
                "additionalProperties": False,
            },
        },
        "required": ["name", "description", "bpm", "chain"],
        "additionalProperties": False,
    }


class ToneGenerationError(RuntimeError):
    pass


def generate_plan(prompt: str, client: anthropic.Anthropic | None = None, effort: str = "medium") -> dict:
    client = client or anthropic.Anthropic()
    response = client.beta.messages.create(
        model=MODEL,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        thinking={"type": "adaptive"},
        output_config={
            "effort": effort,
            "format": {"type": "json_schema", "schema": _plan_schema()},
        },
        system=[{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": prompt}],
    )
    if response.stop_reason == "refusal":
        raise ToneGenerationError(f"model declined: {response.stop_details}")
    if response.stop_reason == "max_tokens":
        raise ToneGenerationError("response was cut off (max_tokens)")
    text = next((b.text for b in response.content if b.type == "text"), None)
    if text is None:
        raise ToneGenerationError("no text block in response")
    return json.loads(text)


def generate_tone(prompt: str, client: anthropic.Anthropic | None = None, effort: str = "medium") -> tuple[dict, list[str]]:
    plan = generate_plan(prompt, client=client, effort=effort)
    tone, warnings = build_tone(plan)
    errors = validate_tone(tone)
    if errors:
        raise ToneGenerationError("generated tone is invalid: " + "; ".join(errors))
    return tone, warnings
