import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.core import (asset_label, build_asset_name_table, build_project,
                      format_threshold_lines, load_asset_names, load_example_fragment,
                      make_fragment, named_validation_message, parse_guids,
                      write_submission_json)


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
    marker.write_text("preserve this data")
    with pytest.raises(FileExistsError):
        build_project(example(), output)
    assert marker.read_text() == "preserve this data"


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
        from PySide6.QtCore import QPoint, QTimer
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QPushButton, QToolButton, QToolTip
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
        submission = tmp_path / "submitted.json"
        monkeypatch.setattr(QFileDialog, "getSaveFileName",
                            lambda *_args, **_kwargs: (str(submission), "JSON files (*.json)"))
        monkeypatch.setattr(QMessageBox, "information", lambda *_args: None)
        monkeypatch.setattr(QMessageBox, "critical", lambda *_args: None)
        window.show()
        app.processEvents()
        help_button = next(button for button in window.findChildren(QToolButton)
                           if button.accessibleName() == "Help for Mod ID")
        QTest.mouseMove(help_button, QPoint(5, 5), delay=30)
        QTest.qWait(50)
        assert QToolTip.isVisible()
        assert "stable identifier" in QToolTip.text()
        QToolTip.hideText()
        QTimer.singleShot(0, lambda: next(button for button in window.findChildren(QPushButton)
             if button.text() == "Load Marudia example").click())
        next(button for button in window.findChildren(QPushButton)
             if button.text() == "Guide").click()
        next(button for button in window.findChildren(QPushButton)
             if button.text() == "Generate JSON").click()
        app.processEvents()
        submitted = json.loads(submission.read_text(encoding="utf-8"))
        assert submitted["mod_id"] == "land_of_harvests"
        assert "note" not in submitted
        assert not (tmp_path / "land_of_harvests").exists()
        next(button for button in window.findChildren(QPushButton)
             if button.text() == "Build Local Mod").click()
        output = tmp_path / window.fields["Mod ID"].text()
        assert (output / "Mod/data/script/sbr_apply.lua").is_file()
        assert window.status.text().startswith("Local test mod created:")
        window.close()
        app.processEvents()
        app.quit()
    except RuntimeError as error:
        pytest.skip(str(error))


def test_asset_names_and_example_are_shipped_and_named():
    names = load_asset_names()
    assert names == build_asset_name_table()
    fragment = load_example_fragment()
    assert asset_label("2001202000", names) == "Marudia (2001202000)"
    assert "Sandhai" in " ".join(asset_label(item, names) for item in fragment["items"])
    assert format_threshold_lines(fragment["progression_thresholds"], names).find(" (") > 0
    assert asset_label("987654321", names) == "unnamed asset (987654321)"


def test_named_guid_and_threshold_inputs_round_trip():
    assert parse_guids("Sandhai (2001202102)\nunnamed asset (987654321)") == ["2001202102", "987654321"]
    rows = make_fragment(
        {"Mod ID": "x", "Mod name": "X", "Session name": "X", "Session GUID": "1",
         "GUID band start": "2", "GUID band end": "3", "Script prefix": "x"},
        "Colony01", "Marudia Materials (2001202001)", "Sandhai (2001202102)",
        "Sandhai (2001202102)", "Sandhai (2001202102) | Uzhavar (15000001) | 50",
    )
    assert rows["progression_thresholds"][0]["item"] == "2001202102"
    assert make_fragment(
        {"Mod ID": "x", "Mod name": "X", "Session name": "Marudia",
         "Session GUID": "Marudia (2001202000)", "GUID band start": "2",
         "GUID band end": "3", "Script prefix": "x"},
        "Colony01", "", "", "", "",
    )["session_guid"] == "2001202000"


def test_validation_messages_name_known_assets_and_label_unknowns():
    names = load_asset_names()
    message = named_validation_message("progression_items: 2001202102 and 987654321", names)
    assert "Sandhai (2001202102)" in message
    assert "unnamed asset (987654321)" in message


def test_submission_writes_only_validated_session_json(tmp_path):
    fragment = example()
    output = write_submission_json(fragment, tmp_path / "submission")
    assert output.name == "submission.json"
    assert json.loads(output.read_text(encoding="utf-8")) == fragment
    assert list(tmp_path.iterdir()) == [output]


def test_submission_validation_fails_before_creating_file(tmp_path):
    bad = example()
    bad["region"] = "No_Such_Region"
    with pytest.raises(ValueError, match="No_Such_Region"):
        write_submission_json(bad, tmp_path / "bad.json")
    assert list(tmp_path.iterdir()) == []


def test_submission_refuses_to_overwrite_existing_json(tmp_path):
    output = tmp_path / "existing.json"
    output.write_text("preserve this data")
    with pytest.raises(FileExistsError):
        write_submission_json(example(), output)
    assert output.read_text() == "preserve this data"
