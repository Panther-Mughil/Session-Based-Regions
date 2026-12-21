import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import generate


def test_public_examples_validate_and_build_policy():
    policy = generate.load_registry(ROOT / "configs" / "registry.json")
    assert {s.session_name for s in policy.sessions} == {"Marudia", "Iximil"}
    assert all(policy.hide_set(session) for session in policy.sessions)


def test_cli_json_is_the_policy_plan():
    result = subprocess.run(
        [sys.executable, "-I", str(ROOT / "src" / "generate.py"),
         "--registry", str(ROOT / "configs" / "registry.json"), "--json"],
        capture_output=True, text=True, check=True,
    )
    assert json.loads(result.stdout)["sessions"]
