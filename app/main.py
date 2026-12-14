"""PySide6 front end for the offline Enclave builder."""

from __future__ import annotations

import sys
from pathlib import Path

try:
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import (
        QApplication, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout,
        QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton, QPlainTextEdit,
        QTabWidget, QVBoxLayout, QWidget,
    )
except ImportError as error:
    raise SystemExit("Install the optional app extra: pip install .[app]") from error

from . import core


class App(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Session Based Regions — Enclave Builder")
        self.setMinimumSize(860, 680)
        self.names = core.load_asset_names()
        self.fields: dict[str, QLineEdit] = {}
        self.texts: dict[str, QPlainTextEdit] = {}
        self.errors: dict[str, QLabel] = {}
        tabs = QTabWidget()
        self.setCentralWidget(tabs)
        self._tab(tabs, "Host and identity", ("Mod ID", "Mod name", "Session name", "Session GUID", "Host region"))
        self._tab(tabs, "GUID band", ("GUID band start", "GUID band end", "Script prefix"))
        self._tab(tabs, "Buildings and content", ("Categories (GUIDs)", "Buildings (GUIDs)", "Content items (GUIDs)"))
        self._tab(tabs, "Unlock thresholds", ("Unlock thresholds (item level count, one per line)",))
        generate = QWidget()
        layout = QVBoxLayout(generate)
        layout.addWidget(QLabel("Validate the fragment and generate a consumer mod folder."))
        self.status = QLabel("Enter your Enclave details or load the worked example.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        create = QPushButton("Validate and generate")
        create.clicked.connect(self.choose_output)
        layout.addWidget(create)
        layout.addStretch(1)
        tabs.addTab(generate, "Generate")
        footer = QWidget()
        buttons = QHBoxLayout(footer)
        show = QPushButton("Show example")
        show.clicked.connect(self.show_example)
        buttons.addWidget(show)
        buttons.addStretch(1)
        tabs.setCornerWidget(footer)

    def _tab(self, tabs: QTabWidget, title: str, labels: tuple[str, ...]) -> None:
        page = QWidget()
        form = QFormLayout(page)
        form.setHorizontalSpacing(18)
        form.setVerticalSpacing(12)
        for label in labels:
            help_text = core.FIELD_HELP[label]
            example = self._field_example(label)
            tooltip = f"{help_text}\nExample: {example}" if example else help_text
            if label == "Host region":
                widget = QComboBox()
                widget.addItems(["Colony01", "Moderate", "Arctic", "Africa", "Mod2", "Mod3"])
                widget.setToolTip(tooltip)
                self.region = widget
            elif label in ("Categories (GUIDs)", "Buildings (GUIDs)", "Content items (GUIDs)",
                           "Unlock thresholds (item level count, one per line)"):
                widget = QPlainTextEdit()
                widget.setMinimumHeight(140)
                widget.setToolTip(tooltip)
                self.texts[label] = widget
            else:
                initial = {"Mod ID": "example_enclave", "Mod name": "Example Enclave",
                           "Session name": "Example Enclave", "Script prefix": "example"}.get(label, "")
                widget = QLineEdit(initial)
                widget.setMinimumWidth(440)
                widget.setToolTip(tooltip)
                self.fields[label] = widget
            field_label = QLabel(label)
            field_label.setToolTip(tooltip)
            form.addRow(field_label, widget)
            error = QLabel("")
            error.setStyleSheet("color: #b00020")
            error.setWordWrap(True)
            self.errors[label] = error
            form.addRow("", error)
        tabs.addTab(page, title)

    def _field_example(self, label: str) -> str:
        fragment = core.load_example_fragment()
        if label == "Session GUID":
            return core.asset_label(fragment["session_guid"], self.names)
        if label == "GUID band start":
            return f"apply trigger GUID band start ({fragment['guid_range']['start']})"
        if label == "GUID band end":
            return f"apply trigger GUID band end ({fragment['guid_range']['end']})"
        samples = {
            "Categories (GUIDs)": core.named_guid_lines(fragment["categories"][:2], self.names),
            "Buildings (GUIDs)": core.named_guid_lines(fragment["items"][:2], self.names),
            "Content items (GUIDs)": core.named_guid_lines(fragment["content_items"][:2], self.names),
            "Unlock thresholds (item level count, one per line)":
                core.format_threshold_lines(fragment["progression_thresholds"][:1], self.names),
        }
        return samples.get(label, "")

    def show_example(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Enclave example")
        dialog.setMinimumWidth(560)
        layout = QVBoxLayout(dialog)
        explanation = QLabel(core.EXAMPLE_INFO)
        explanation.setWordWrap(True)
        layout.addWidget(explanation)
        actions = QHBoxLayout()
        load = QPushButton("Load Marudia example")
        load.clicked.connect(self.fill_marudia)
        load.clicked.connect(dialog.accept)
        actions.addWidget(load)
        close = QPushButton("Close")
        close.clicked.connect(dialog.reject)
        actions.addWidget(close)
        layout.addLayout(actions)
        dialog.exec()

    def fill_marudia(self):
        fragment = core.load_example_fragment()
        for label, key in (("Mod ID", "mod_id"), ("Mod name", "mod_name"),
                           ("Session name", "session_name"), ("Session GUID", "session_guid"),
                           ("GUID band start", "guid_range.start"), ("GUID band end", "guid_range.end"),
                           ("Script prefix", "script_prefix")):
            value = fragment
            for part in key.split("."):
                value = value[part]
            self.fields[label].setText(
                core.asset_label(value, self.names) if label == "Session GUID" else str(value)
            )
        self.region.setCurrentText(fragment["region"])
        self.texts["Categories (GUIDs)"].setPlainText(core.named_guid_lines(fragment["categories"], self.names))
        self.texts["Buildings (GUIDs)"].setPlainText(core.named_guid_lines(fragment["items"], self.names))
        self.texts["Content items (GUIDs)"].setPlainText(core.named_guid_lines(fragment["content_items"], self.names))
        threshold = "Unlock thresholds (item level count, one per line)"
        self.texts[threshold].setPlainText(core.format_threshold_lines(fragment["progression_thresholds"], self.names))

    def fragment(self) -> dict:
        value = {key: field.text().strip() for key, field in self.fields.items()}
        return core.make_fragment(
            value, self.region.currentText(),
            self.texts["Categories (GUIDs)"].toPlainText(),
            self.texts["Buildings (GUIDs)"].toPlainText(),
            self.texts["Content items (GUIDs)"].toPlainText(),
            self.texts["Unlock thresholds (item level count, one per line)"].toPlainText(),
        )

    def choose_output(self):
        self._clear_errors()
        parent = QFileDialog.getExistingDirectory(self, "Choose an output folder", str(core.default_output_directory()))
        if not parent:
            return
        try:
            destination = Path(parent) / self.fields["Mod ID"].text().strip()
            core.build_project(self.fragment(), destination)
            self.status.setText(f"Validated and generated mod: {destination}")
            QMessageBox.information(self, "Project created", str(destination))
        except (KeyError, ValueError, OSError) as error:
            label = getattr(error, "field", None)
            message = core.named_validation_message(str(error), self.names)
            if label in self.errors:
                self.errors[label].setText(message)
            self.status.setText(message)
            QMessageBox.critical(self, "Could not create project", message)

    def _clear_errors(self):
        for label in self.errors.values():
            label.clear()


def main():
    app = QApplication(sys.argv)
    window = App()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
