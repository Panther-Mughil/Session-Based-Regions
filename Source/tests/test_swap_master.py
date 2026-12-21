"""Regression checks for the frozen master-list live hide-set swap."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import generate  # noqa: E402

MASTER = ROOT / "menu_scanner_out" / "master"
REGISTRY = ROOT / "configs" / "registry.json"
STREETS = ROOT / "configs" / "mods" / "Streets_Unified.json"


class FrozenMasterHideSetTest(unittest.TestCase):
    def test_host_master_build_guids_reach_each_live_hide_set(self):
        data = generate.load_registry_data(REGISTRY)
        policy = generate.build_policy(data, source=str(REGISTRY))
        global_keep = set(policy.global_keep_unlocked)

        for session in policy.sessions:
            master = json.loads(
                (MASTER / f"{session.region}.json").read_text(encoding="utf-8")
            )
            host = set(master["hide_set"])
            expected = host - global_keep - set(session.keep_unlocked)
            hide = set(policy.hide_set(session))
            self.assertTrue(expected <= hide, session.session_name)
            self.assertFalse(global_keep & hide, session.session_name)

            build = {
                str(entry["GUID"])
                for entry in master["entries"]
                if entry.get("mode") == "build"
            }
            ornament = {
                str(entry["GUID"])
                for entry in master["entries"]
                if entry.get("mode") == "ornament"
            }
            self.assertFalse((ornament - build) & hide, session.session_name)

    def test_obrero_trading_company_entries_reach_the_new_world_master_and_enclave_hide_sets(self):
        expected = {"1404003215", "1500040200", "1500040201", "1500040202"}
        master = json.loads(
            (MASTER / "Colony01.json").read_text(encoding="utf-8")
        )
        self.assertTrue(expected <= set(master["hide_set"]))
        data = generate.load_registry_data(REGISTRY)
        policy = generate.build_policy(data, source=str(REGISTRY))
        self.assertEqual(len(policy.sessions), 3)
        # The New World (Colony01) sessions carry those entries; Manuhiva is
        # in the Old World and does not hide Colony01 menu items.
        for session in policy.sessions:
            if session.region != "Colony01":
                continue
            self.assertTrue(expected <= set(policy.hide_set(session)),
                            session.session_name)

    def test_streets_leaves_and_settings_building_are_global_keeps(self):
        registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
        self.assertTrue(
            {
                "1000178",
                "1010035",
                "101308",
                "101309",
                "112113",
                "114523",
                "119029",
                "1500005200",
            }
            <= set(registry["global_keep_unlocked"])
        )

        streets = json.loads(STREETS.read_text(encoding="utf-8"))
        self.assertEqual(
            streets["regions"],
            {
                "Moderate": ["2001229950"],
                "Colony01": ["2001229951"],
                "Arctic": ["2001229953"],
                "Africa": ["2001229952"],
            },
        )


if __name__ == "__main__":
    unittest.main()
