"""PySide6 front end for the offline Enclave builder."""

from __future__ import annotations

import json
import sys
from pathlib import Path

try:
    from PySide6.QtWidgets import (
        QApplication, QComboBox, QFileDialog, QFormLayout, QHBoxLayout,
        QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton, QPlainTextEdit,
        QVBoxLayout, QWidget,
    )
except ImportError as error:
    raise SystemExit("Install the optional app extra: pip install .[app]") from error

from .core import ROOT, build_project, make_fragment


class App(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Session Based Regions — Enclave Builder")
        panel = QWidget()
        self.setCentralWidget(panel)
        layout = QVBoxLayout(panel)
        form = QFormLayout()
        layout.addLayout(form)
        self.fields = {}
        for label, initial in (
            ("Mod ID", "example_enclave"), ("Mod name", "Example Enclave"),
            ("Session name", "Example Enclave"), ("Session GUID", ""),
            ("GUID band start", ""), ("GUID band end", ""),
            ("Script prefix", "example"),
        ):
            field = QLineEdit(initial)
            self.fields[label] = field
            form.addRow(label, field)
        self.region = QComboBox()
        self.region.addItems(["Colony01", "Moderate", "Arctic", "Africa", "Mod2", "Mod3"])
        form.addRow("Host region", self.region)
        self.texts = {}
        for label in ("Categories (GUIDs)", "Buildings (GUIDs)",
                      "Content items (GUIDs)",
                      "Unlock thresholds (item level count, one per line)"):
            edit = QPlainTextEdit()
            edit.setMaximumHeight(75)
            self.texts[label] = edit
            form.addRow(label, edit)
        buttons = QHBoxLayout()
        load = QPushButton("Load Marudia example")
        load.clicked.connect(self.fill_marudia)
        buttons.addWidget(load)
        create = QPushButton("Validate and generate")
        create.clicked.connect(self.choose_output)
        buttons.addWidget(create)
        layout.addLayout(buttons)
        self.status = QLabel("Enter your Enclave details or load the worked example.")
        layout.addWidget(self.status)

    def fill_marudia(self):
        fragment = json.loads((ROOT / "configs/sessions/land_of_harvests.json").read_text())
        for label, key in (("Mod ID", "mod_id"), ("Mod name", "mod_name"),
                           ("Session name", "session_name"), ("Session GUID", "session_guid"),
                           ("GUID band start", "guid_range.start"), ("GUID band end", "guid_range.end"),
                           ("Script prefix", "script_prefix")):
            value = fragment
            for part in key.split("."):
                value = value[part]
            self.fields[label].setText(str(value))
        self.region.setCurrentText(fragment["region"])
        self.texts["Categories (GUIDs)"].setPlainText("\n".join(fragment["categories"]))
        self.texts["Buildings (GUIDs)"].setPlainText("\n".join(fragment["items"]))
        self.texts["Content items (GUIDs)"].setPlainText("\n".join(fragment["content_items"]))
        self.texts["Unlock thresholds (item level count, one per line)"].setPlainText(
            "\n".join(f"{row['item']} {row['level']} {row['count']}"
                      for row in fragment["progression_thresholds"])
        )

    def fragment(self) -> dict:
        value = {key: field.text().strip() for key, field in self.fields.items()}
        return make_fragment(
            value, self.region.currentText(),
            self.texts["Categories (GUIDs)"].toPlainText(),
            self.texts["Buildings (GUIDs)"].toPlainText(),
            self.texts["Content items (GUIDs)"].toPlainText(),
            self.texts["Unlock thresholds (item level count, one per line)"].toPlainText(),
        )

    def choose_output(self):
        parent = QFileDialog.getExistingDirectory(self, "Choose an output folder")
        if not parent:
            return
        try:
            destination = Path(parent) / self.fields["Mod ID"].text().strip()
            build_project(self.fragment(), destination)
            self.status.setText(f"Validated and generated policy: {destination}")
            QMessageBox.information(self, "Project created", str(destination))
        except (KeyError, ValueError, OSError) as error:
            self.status.setText(str(error))
            QMessageBox.critical(self, "Could not create project", str(error))


def main():
    app = QApplication(sys.argv)
    window = App()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
