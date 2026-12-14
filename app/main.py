"""PySide6 front end for the offline Enclave builder."""

from __future__ import annotations

import sys
from pathlib import Path

try:
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import (
        QApplication, QComboBox, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
        QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton, QPlainTextEdit,
        QScrollArea, QTabWidget, QToolButton, QVBoxLayout, QWidget,
    )
except ImportError as error:
    raise SystemExit("Install the optional app extra: pip install .[app]") from error

from . import core

THEME = """
QMainWindow, QDialog, QWidget { background: #101b24; color: #e8e2d5; }
QLabel { background: transparent; color: #e8e2d5; }
QLabel#pageTitle { color: #d7b875; font-size: 18px; font-weight: 650; }
QLabel#fieldHelp { color: #aeb9b6; font-size: 11px; }
QLabel#fieldError { color: #ff9e88; font-size: 11px; }
QFrame#fieldCard, QFrame#statusCard {
  background: #1a2a34; border: 1px solid #354d58; border-radius: 8px;
}
QLabel#statusCard { background: #1a2a34; border: 1px solid #354d58;
  border-radius: 8px; padding: 14px; }
QTabWidget::pane { border: 1px solid #354d58; border-radius: 7px; top: -1px; }
QTabBar::tab { background: #1a2a34; color: #b9c4c0; padding: 10px 15px;
  margin-right: 3px; border-top-left-radius: 6px; border-top-right-radius: 6px; }
QTabBar::tab:selected { background: #293d47; color: #edcd83; border-bottom: 2px solid #d3ae66; }
QLineEdit, QPlainTextEdit, QComboBox { background: #0d171e; color: #f0eadf;
  border: 1px solid #50656c; border-radius: 5px; padding: 8px; selection-background-color: #597e80; }
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus { border: 1px solid #d3ae66; }
QPlainTextEdit { font-family: monospace; }
QPushButton { background: #c2a061; color: #142029; border: 0; border-radius: 5px;
  padding: 9px 15px; font-weight: 650; }
QPushButton:hover { background: #dfbd78; }
QPushButton#secondaryButton { background: #293d47; color: #e8d09c; border: 1px solid #627983; }
QPushButton#secondaryButton:hover { background: #354e59; }
QToolButton#helpButton { background: #263d47; color: #e8d09c; border: 1px solid #657c80;
  border-radius: 10px; min-width: 20px; max-width: 20px; min-height: 20px; max-height: 20px;
  font-weight: bold; }
QToolButton#helpButton:hover { background: #3a5962; border-color: #d3ae66; }
QToolTip { background: #263943; color: #f3ead8; border: 1px solid #c2a061; padding: 6px; }
QScrollArea { border: 0; background: transparent; }
QScrollBar:vertical { width: 11px; background: #14222b; margin: 2px; }
QScrollBar::handle:vertical { background: #526a70; border-radius: 5px; min-height: 28px; }
QScrollBar::handle:vertical:hover { background: #c2a061; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""


class App(QMainWindow):
    def __init__(self):
        super().__init__()
        QApplication.instance().setStyleSheet(THEME)
        self.setWindowTitle("Session Based Regions — Enclave Builder")
        self.setMinimumSize(980, 760)
        self.names = core.load_asset_names()
        self.fields: dict[str, QLineEdit] = {}
        self.texts: dict[str, QPlainTextEdit] = {}
        self.errors: dict[str, QLabel] = {}
        shell = QWidget()
        shell_layout = QVBoxLayout(shell)
        shell_layout.setContentsMargins(14, 12, 14, 14)
        shell_layout.setSpacing(12)
        header = QFrame()
        header.setObjectName("appHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(18, 12, 18, 12)
        heading = QVBoxLayout()
        app_title = QLabel("Enclave Submission Builder")
        app_title.setObjectName("pageTitle")
        heading.addWidget(app_title)
        subtitle = QLabel("Prepare a session JSON for owner review. Building a local test mod is optional.")
        subtitle.setObjectName("fieldHelp")
        heading.addWidget(subtitle)
        header_layout.addLayout(heading, 1)
        guide = QPushButton("Guide & example")
        guide.setObjectName("secondaryButton")
        guide.clicked.connect(self.show_example)
        header_layout.addWidget(guide)
        shell_layout.addWidget(header)
        tabs = QTabWidget()
        self.tabs = tabs
        shell_layout.addWidget(tabs, 1)
        self.setCentralWidget(shell)
        self._tab(tabs, "Host and identity", ("Mod ID", "Mod name", "Session name", "Session GUID", "Host region"))
        self._tab(tabs, "GUID band", ("GUID band start", "GUID band end", "Script prefix"))
        self._tab(tabs, "Buildings and content", (
            "Categories (GUIDs)", "Buildings (GUIDs)", "Session additions (GUIDs)",
            "Content items (GUIDs)", "Progression items (GUIDs)",
            "Always on entry (GUIDs)", "Tier goods (GUIDs)",
            "Keep unlocked (GUIDs)",
        ))
        self._tab(tabs, "Unlock thresholds", ("Unlock thresholds (item level count, one per line)",))
        generate = QWidget()
        layout = QVBoxLayout(generate)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        title = QLabel("Prepare your submission")
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        intro = QLabel("Save one session fragment JSON to attach to a pull request. It does not change the live SBR mod; the owner reviews and merges submissions.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        note_card = QFrame()
        note_card.setObjectName("fieldCard")
        note_layout = QVBoxLayout(note_card)
        note_layout.setContentsMargins(14, 12, 14, 12)
        note_header = QHBoxLayout()
        note_label = QLabel("Reviewer note (optional)")
        note_header.addWidget(note_label)
        note_help = QToolButton()
        note_help.setObjectName("helpButton")
        note_help.setText("?")
        note_help.setToolTip(core.FIELD_TOOLTIPS["Reviewer note"])
        note_header.addWidget(note_help)
        note_header.addStretch(1)
        note_layout.addLayout(note_header)
        self.note = QPlainTextEdit()
        self.note.setMaximumHeight(88)
        self.note.setPlaceholderText("Context for the owner reviewing this session fragment")
        note_layout.addWidget(self.note)
        layout.addWidget(note_card)
        self.status = QLabel("Enter your Enclave details or load the worked example.")
        self.status.setObjectName("statusCard")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        submit = QPushButton("Validate and save submission JSON…")
        submit.setToolTip("Validate the session fragment and save only a .json file for an owner-reviewed pull request.")
        submit.clicked.connect(self.choose_submission)
        layout.addWidget(submit)
        local = QPushButton("Build local test mod…")
        local.setObjectName("secondaryButton")
        local.setToolTip("Optional: create a separate local mod folder for your own testing. This is not the public submission.")
        local.clicked.connect(self.choose_local_output)
        layout.addWidget(local)
        layout.addStretch(1)
        tabs.addTab(generate, "Submit JSON")

    def _tab(self, tabs: QTabWidget, title: str, labels: tuple[str, ...]) -> None:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        page = QWidget()
        scroll.setWidget(page)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(14)
        title_label = QLabel(title)
        title_label.setObjectName("pageTitle")
        layout.addWidget(title_label)
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(14)
        list_fields = []
        for field_index, label in enumerate(labels):
            help_text = core.FIELD_HELP[label]
            example = self._field_example(label)
            tooltip = core.FIELD_TOOLTIPS[label]
            if example:
                tooltip += f"\n\nExample:\n{example}"
            card = QFrame()
            card.setObjectName("fieldCard")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(14, 12, 14, 12)
            card_layout.setSpacing(7)
            field_label = QLabel(label)
            field_header = QHBoxLayout()
            field_header.addWidget(field_label)
            help_button = QToolButton()
            help_button.setObjectName("helpButton")
            help_button.setText("?")
            help_button.setAccessibleName(f"Help for {label}")
            help_button.setToolTip(tooltip)
            field_header.addWidget(help_button)
            field_header.addStretch(1)
            card_layout.addLayout(field_header)
            help_label = QLabel(help_text)
            help_label.setObjectName("fieldHelp")
            help_label.setWordWrap(True)
            card_layout.addWidget(help_label)
            if label == "Host region":
                widget = QComboBox()
                widget.addItems(["Colony01", "Moderate", "Arctic", "Africa", "Mod2", "Mod3"])
                self.region = widget
            elif label in ("Categories (GUIDs)", "Buildings (GUIDs)", "Content items (GUIDs)",
                           "Progression items (GUIDs)",
                           "Unlock thresholds (item level count, one per line)",
                           "Session additions (GUIDs)", "Always on entry (GUIDs)",
                           "Tier goods (GUIDs)", "Keep unlocked (GUIDs)"):
                widget = QPlainTextEdit()
                widget.setMinimumHeight(112)
                widget.setPlaceholderText(example or "One entry per line")
                self.texts[label] = widget
                list_fields.append(label)
            else:
                initial = {"Mod ID": "example_enclave", "Mod name": "Example Enclave",
                           "Session name": "Example Enclave", "Script prefix": "example"}.get(label, "")
                widget = QLineEdit(initial)
                self.fields[label] = widget
            card_layout.addWidget(widget)
            error = QLabel("")
            error.setObjectName("fieldError")
            error.setWordWrap(True)
            self.errors[label] = error
            card_layout.addWidget(error)
            if list_fields:
                layout.addWidget(card)
            else:
                grid.addWidget(card, field_index // 2, field_index % 2)
        if list_fields:
            layout.addStretch(1)
        else:
            layout.addLayout(grid)
            layout.addStretch(1)
        tabs.addTab(scroll, title)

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
            "Progression items (GUIDs)": core.named_guid_lines(fragment["progression_items"][:2], self.names),
            "Session additions (GUIDs)": core.named_guid_lines(fragment.get("session_additions", [])[:2], self.names),
            "Always on entry (GUIDs)": core.named_guid_lines(fragment.get("always_on_entry", [])[:2], self.names),
            "Tier goods (GUIDs)": core.named_guid_lines(fragment.get("tier_goods", [])[:2], self.names),
            "Keep unlocked (GUIDs)": core.named_guid_lines(fragment.get("keep_unlocked", [])[:2], self.names),
            "Unlock thresholds (item level count, one per line)":
                core.format_threshold_lines(fragment["progression_thresholds"][:1], self.names),
        }
        return samples.get(label, "")

    def show_example(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Enclave example")
        dialog.setMinimumWidth(560)
        layout = QVBoxLayout(dialog)
        title = QLabel("About Enclaves and submissions")
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        explanation = QLabel(core.EXAMPLE_INFO)
        explanation.setWordWrap(True)
        layout.addWidget(explanation)
        actions = QHBoxLayout()
        load = QPushButton("Load Marudia example")
        load.setDefault(True)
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
        self.texts["Session additions (GUIDs)"].setPlainText(core.named_guid_lines(fragment.get("session_additions", []), self.names))
        self.texts["Content items (GUIDs)"].setPlainText(core.named_guid_lines(fragment["content_items"], self.names))
        self.texts["Progression items (GUIDs)"].setPlainText(core.named_guid_lines(fragment["progression_items"], self.names))
        self.texts["Always on entry (GUIDs)"].setPlainText(core.named_guid_lines(fragment.get("always_on_entry", []), self.names))
        self.texts["Tier goods (GUIDs)"].setPlainText(core.named_guid_lines(fragment.get("tier_goods", []), self.names))
        self.texts["Keep unlocked (GUIDs)"].setPlainText(core.named_guid_lines(fragment.get("keep_unlocked", []), self.names))
        threshold = "Unlock thresholds (item level count, one per line)"
        self.texts[threshold].setPlainText(core.format_threshold_lines(fragment["progression_thresholds"], self.names))
        self.note.clear()
        self.tabs.setCurrentIndex(0)

    def fragment(self) -> dict:
        value = {key: field.text().strip() for key, field in self.fields.items()}
        return core.make_fragment(
            value, self.region.currentText(),
            self.texts["Categories (GUIDs)"].toPlainText(),
            self.texts["Buildings (GUIDs)"].toPlainText(),
            self.texts["Content items (GUIDs)"].toPlainText(),
            self.texts["Unlock thresholds (item level count, one per line)"].toPlainText(),
            self.texts["Progression items (GUIDs)"].toPlainText(),
            self.texts["Session additions (GUIDs)"].toPlainText(),
            self.texts["Always on entry (GUIDs)"].toPlainText(),
            self.texts["Tier goods (GUIDs)"].toPlainText(),
            self.texts["Keep unlocked (GUIDs)"].toPlainText(),
            self.note.toPlainText(),
        )

    def choose_submission(self):
        self._clear_errors()
        try:
            fragment = self.fragment()
            suggested = str(core.default_submission_file(fragment["mod_id"]))
            filename, _ = QFileDialog.getSaveFileName(
                self, "Save session submission JSON", suggested, "JSON files (*.json)",
                options=QFileDialog.Option.DontConfirmOverwrite,
            )
            if not filename:
                return
            destination = Path(filename)
            if not destination.suffix:
                destination = destination.with_suffix(".json")
            saved = core.write_submission_json(fragment, destination)
            self.status.setText(f"Validated and saved submission JSON: {saved}")
            QMessageBox.information(
                self, "Submission file saved",
                f"Saved only this session fragment:\n{saved}\n\n"
                f"Submit it in a pull request as configs/sessions/{fragment['mod_id']}.json. "
                "This file is the only public submission. The owner reviews and merges it before the live SBR mod changes.",
            )
        except (KeyError, ValueError, OSError) as error:
            self._show_error(error)

    def choose_local_output(self):
        self._clear_errors()
        parent = QFileDialog.getExistingDirectory(self, "Choose a local test output folder", str(core.default_output_directory()))
        if not parent:
            return
        try:
            destination = Path(parent) / self.fields["Mod ID"].text().strip()
            core.build_project(self.fragment(), destination)
            self.status.setText(f"Local test mod created: {destination}")
            QMessageBox.information(self, "Local test mod created", str(destination))
        except (KeyError, ValueError, OSError) as error:
            self._show_error(error)

    def _show_error(self, error):
        label = getattr(error, "field", None)
        message = core.named_validation_message(str(error), self.names)
        if label in self.errors:
            self.errors[label].setText(message)
        self.status.setText(message)
        QMessageBox.critical(self, "Could not generate", message)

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
