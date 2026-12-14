"""PySide6 front end for the offline Enclave builder."""

from __future__ import annotations

import sys
from pathlib import Path

try:
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import (
        QApplication, QComboBox, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
        QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton, QPlainTextEdit,
        QScrollArea, QTabWidget, QVBoxLayout, QWidget,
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
        tabs = QTabWidget()
        self.tabs = tabs
        self.setCentralWidget(tabs)
        self._tab(tabs, "Host and identity", ("Mod ID", "Mod name", "Session name", "Session GUID", "Host region"))
        self._tab(tabs, "GUID band", ("GUID band start", "GUID band end", "Script prefix"))
        self._tab(tabs, "Buildings and content", ("Categories (GUIDs)", "Buildings (GUIDs)", "Content items (GUIDs)"))
        self._tab(tabs, "Unlock thresholds", ("Unlock thresholds (item level count, one per line)",))
        generate = QWidget()
        layout = QVBoxLayout(generate)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        title = QLabel("Build your Enclave")
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        intro = QLabel("Check your session details and create a validated, installable mod folder.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.status = QLabel("Enter your Enclave details or load the worked example.")
        self.status.setObjectName("statusCard")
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
        show.setObjectName("secondaryButton")
        show.clicked.connect(self.show_example)
        buttons.addWidget(show)
        buttons.addStretch(1)
        tabs.setCornerWidget(footer)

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
            tooltip = f"{help_text}\nExample: {example}" if example else help_text
            card = QFrame()
            card.setObjectName("fieldCard")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(14, 12, 14, 12)
            card_layout.setSpacing(7)
            field_label = QLabel(label)
            field_label.setToolTip(tooltip)
            card_layout.addWidget(field_label)
            help_label = QLabel(help_text)
            help_label.setObjectName("fieldHelp")
            help_label.setWordWrap(True)
            help_label.setToolTip(tooltip)
            card_layout.addWidget(help_label)
            if label == "Host region":
                widget = QComboBox()
                widget.addItems(["Colony01", "Moderate", "Arctic", "Africa", "Mod2", "Mod3"])
                widget.setToolTip(tooltip)
                self.region = widget
            elif label in ("Categories (GUIDs)", "Buildings (GUIDs)", "Content items (GUIDs)",
                           "Unlock thresholds (item level count, one per line)"):
                widget = QPlainTextEdit()
                widget.setMinimumHeight(112)
                widget.setToolTip(tooltip)
                widget.setPlaceholderText(example or "One entry per line")
                self.texts[label] = widget
                list_fields.append(label)
            else:
                initial = {"Mod ID": "example_enclave", "Mod name": "Example Enclave",
                           "Session name": "Example Enclave", "Script prefix": "example"}.get(label, "")
                widget = QLineEdit(initial)
                widget.setToolTip(tooltip)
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
        self.texts["Content items (GUIDs)"].setPlainText(core.named_guid_lines(fragment["content_items"], self.names))
        threshold = "Unlock thresholds (item level count, one per line)"
        self.texts[threshold].setPlainText(core.format_threshold_lines(fragment["progression_thresholds"], self.names))
        self.tabs.setCurrentIndex(0)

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
