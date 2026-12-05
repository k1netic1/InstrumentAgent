import json
import unittest
from types import SimpleNamespace

from tonegen.catalog import SLOT_ORDER, all_fx, fx_for_slot
from tonegen.generator import SYSTEM_PROMPT, _plan_schema, generate_tone
from tonegen.tone import build_tone, to_spark_preset, validate_tone

PLAN = {
    "name": "Tele Twang",
    "description": "Clean country tone.",
    "bpm": 110,
    "chain": {
        "gate": {"dspId": "pg.spark40.bias.noisegate", "enabled": False, "params": [{"index": 0, "value": 0.2}, {"index": 1, "value": 0.3}]},
        "comp": {"dspId": "pg.spark40.BlueComp", "enabled": True, "params": [{"index": 0, "value": 0.5}, {"index": 1, "value": 0.6}, {"index": 2, "value": 0.3}, {"index": 3, "value": 0.6}]},
        "drive": {"dspId": "pg.spark40.Booster", "enabled": False, "params": [{"index": 0, "value": 0.3}]},
        "amp": {"dspId": "pg.spark40.Twin", "enabled": True, "params": [{"index": 0, "value": 0.25}, {"index": 1, "value": 1.4}, {"index": 9, "value": 0.5}]},
        "modulation": {"dspId": "pg.spark40.Tremolo", "enabled": False, "params": []},
        "delay": {"dspId": "pg.spark40.DelayMono", "enabled": True, "params": [{"index": 0, "value": 0.2}, {"index": 1, "value": 0.1}, {"index": 2, "value": 0.25}, {"index": 3, "value": 0}, {"index": 4, "value": 0}]},
        "reverb": {"dspId": "pg.spark40.bias.reverb.6", "enabled": True, "params": [{"index": i, "value": 0.3} for i in range(6)]},
    },
}


class CatalogTest(unittest.TestCase):
    def test_every_slot_has_units(self):
        for slot in SLOT_ORDER:
            self.assertTrue(fx_for_slot(slot), slot)

    def test_ids_unique(self):
        ids = [fx["dspId"] for fx in all_fx()]
        self.assertEqual(len(ids), len(set(ids)))

    def test_prompt_lists_every_unit(self):
        for fx in all_fx():
            self.assertIn(fx["dspId"], SYSTEM_PROMPT)

    def test_schema_enums_match_slots(self):
        chain = _plan_schema()["properties"]["chain"]["properties"]
        self.assertEqual(list(chain), SLOT_ORDER)


class BuildToneTest(unittest.TestCase):
    def test_build_fills_clamps_and_validates(self):
        tone, warnings = build_tone(PLAN)
        self.assertEqual(validate_tone(tone), [])
        amp = tone["fx"][3]
        self.assertEqual(amp["type"], "pg.spark40.Twin")
        self.assertEqual([p["paramId"] for p in amp["params"]], ["0", "1", "2", "3", "4"])
        self.assertEqual(amp["params"][1]["value"], 1.0)  # clamped
        self.assertTrue(any("clamped" in w for w in warnings))
        self.assertTrue(any("no param 9" in w for w in warnings))
        self.assertEqual(tone["deviceType"], "pg.spark40")
        self.assertEqual(tone["schemaVersion"], "1")
        json.dumps(tone)

    def test_wrong_slot_rejected(self):
        bad = json.loads(json.dumps(PLAN))
        bad["chain"]["drive"]["dspId"] = "pg.spark40.Twin"
        with self.assertRaises(ValueError):
            build_tone(bad)

    def test_spark_preset_reverb_mapping(self):
        tone, _ = build_tone(PLAN)
        preset = to_spark_preset(tone)
        self.assertEqual(len(preset["sigpath"]), 7)
        rev = preset["sigpath"][6]
        self.assertEqual(rev["dspId"], "bias.reverb")
        self.assertEqual(rev["params"][6], {"index": 6, "value": 0.6})
        self.assertEqual(rev["params"][7], {"index": 7, "value": 1})
        self.assertEqual(preset["sigpath"][3]["dspId"], "Twin")


class FakeClient:
    """Stands in for anthropic.Anthropic and records the request."""

    def __init__(self, plan):
        self.kwargs = None
        outer = self

        class _Messages:
            def create(self, **kwargs):
                outer.kwargs = kwargs
                return SimpleNamespace(
                    stop_reason="end_turn",
                    stop_details=None,
                    content=[SimpleNamespace(type="thinking", thinking=""),
                             SimpleNamespace(type="text", text=json.dumps(plan))],
                )

        self.beta = SimpleNamespace(messages=_Messages())


class GeneratorTest(unittest.TestCase):
    def test_generate_with_fake_client(self):
        client = FakeClient(PLAN)
        tone, _ = generate_tone("Tele clean country twang", client=client)
        self.assertEqual(tone["name"], "Tele Twang")
        self.assertEqual(client.kwargs["model"], "claude-opus-5-5")
        self.assertEqual(client.kwargs["output_config"]["format"]["type"], "json_schema")


if __name__ == "__main__":
    unittest.main()
