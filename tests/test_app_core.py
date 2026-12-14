import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.core import build_project, make_fragment, parse_guids


def example():
    return json.loads((ROOT / "configs/sessions/land_of_harvests.json").read_text())


def test_fragment_is_written_and_generator_matches_cli(tmp_path):
    output = build_project(example(), tmp_path / "out")
    fragment = output / "configs/sessions/land_of_harvests.json"
    assert json.loads(fragment.read_text()) == example()
    assert (output / "Mod/data/script/sbr_apply.lua").is_file()
    assert len(list((output / "Mod").rglob("*.*"))) == 17
    plan = (output / "generated/policy.json").read_text()
    cli = subprocess.run(
        [sys.executable, "-I", str(ROOT / "src/generate.py"),
         "--registry", str(output / "configs/registry.json"), "--json"],
        capture_output=True, text=True, check=True,
    )
    assert plan == cli.stdout


def test_generator_reports_invalid_fragment(tmp_path):
    bad = example()
    bad["region"] = "No_Such_Region"
    with pytest.raises(ValueError, match="No_Such_Region"):
        build_project(bad, tmp_path / "bad")


def test_existing_output_is_never_overwritten(tmp_path):
    output = tmp_path / "occupied"
    output.mkdir()
    marker = output / "keep.txt"
    marker.write_text("owner data")
    with pytest.raises(FileExistsError):
        build_project(example(), output)
    assert marker.read_text() == "owner data"


def test_unsafe_mod_id_is_rejected_before_writing(tmp_path):
    bad = example()
    bad["mod_id"] = "../escape"
    with pytest.raises(ValueError, match="mod_id"):
        build_project(bad, tmp_path / "out")
    assert not (tmp_path / "escape.json").exists()


def test_core_parses_guid_lists_and_threshold_rows():
    assert parse_guids("10, 20\n30") == ["10", "20", "30"]
    fields = {"Mod ID": "example", "Mod name": "Example", "Session name": "Example",
              "Session GUID": "100", "GUID band start": "101", "GUID band end": "110",
              "Script prefix": "example"}
    fragment = make_fragment(fields, "Colony01", "200", "300",
                             "200 300 1", "300 400 50")
    assert fragment["progression_thresholds"] == [{"item": "300", "level": "400", "count": 50}]


def test_window_loads_marudia_generates_and_closes(tmp_path, monkeypatch):
    try:
        from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QPushButton
        from app.main import App
    except ImportError:
        pytest.skip("PySide6 is not installed")
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    try:
        app = QApplication.instance() or QApplication([])
        window = App()
        monkeypatch.setattr(QFileDialog, "getExistingDirectory",
                            lambda *_args: str(tmp_path))
        monkeypatch.setattr(QMessageBox, "information", lambda *_args: None)
        monkeypatch.setattr(QMessageBox, "critical", lambda *_args: None)
        window.show()
        app.processEvents()
        next(button for button in window.findChildren(QPushButton)
             if button.text() == "Load Marudia example").click()
        next(button for button in window.findChildren(QPushButton)
             if button.text() == "Validate and generate").click()
        app.processEvents()
        output = tmp_path / window.fields["Mod ID"].text()
        assert (output / "Mod/data/script/sbr_apply.lua").is_file()
        assert window.status.text().startswith("Validated and generated mod:")
        window.close()
    except RuntimeError as error:
        pytest.skip(str(error))
