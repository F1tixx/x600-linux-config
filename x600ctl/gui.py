"""PySide6 GUI for the HXSJ X600 mouse."""

from __future__ import annotations

import sys

from PySide6.QtCore import QSettings, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import backend
from .backend import BackendError, Config


class Task(QThread):
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, function):
        super().__init__()
        self._function = function

    def run(self) -> None:
        try:
            self.succeeded.emit(self._function())
        except BackendError as exc:
            self.failed.emit(str(exc))
        except Exception as exc:  # keep the UI alive on unexpected errors
            self.failed.emit(f"Unexpected error: {exc}")


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.settings = QSettings("F1tixx", "X600Config")
        self._task: Task | None = None
        self._busy = False
        self.config: Config | None = None
        self.connected: bool | None = None

        self.setWindowTitle("HXSJ X600 Configuration")
        self.resize(520, 620)
        self._build_ui()
        self._restore_settings()

        self.connected = backend.is_connected()
        if self.connected:
            self._set_status("● Mouse connected", "ok")
        else:
            self._set_status("● Mouse disconnected", "bad")

        self.poll_timer = QTimer(self)
        self.poll_timer.timeout.connect(self._poll_connection)
        self.poll_timer.start(2000)

        if self.connected:
            self.refresh()
        else:
            self.feedback.setText("Mouse not connected. Plug it in to load settings.")
        self._update_controls()

    def _build_ui(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)
        self.setCentralWidget(central)

        title = QLabel("HXSJ X600 Configuration")
        title.setObjectName("title")
        subtitle = QLabel("1bcf:08a0 · Sunplus SPCP19X · HID feature protocol")
        subtitle.setObjectName("subtitle")
        self.status_label = QLabel("Checking mouse…")
        self.status_label.setObjectName("status")
        root.addWidget(title)
        root.addWidget(subtitle)
        root.addWidget(self.status_label)

        dpi_box = QGroupBox("DPI")
        dpi_form = QFormLayout(dpi_box)
        dpi_form.setSpacing(8)
        self.stage_labels: list[QLabel] = []
        for stage in range(1, 7):
            label = QLabel("—")
            label.setObjectName("readonly")
            self.stage_labels.append(label)
            dpi_form.addRow(f"Stage {stage}", label)
        self.active_combo = QComboBox()
        self.active_combo.addItems([str(value) for value in range(1, 7)])
        dpi_form.addRow("Active stage", self.active_combo)
        self.apply_dpi_button = QPushButton("Apply active DPI stage")
        self.apply_dpi_button.clicked.connect(self.apply_dpi)
        dpi_form.addRow(self.apply_dpi_button)
        root.addWidget(dpi_box)

        rgb_box = QGroupBox("RGB lighting")
        rgb_form = QFormLayout(rgb_box)
        rgb_form.setSpacing(8)
        self.led_combo = QComboBox()
        for value, name in backend.LED_MODES.items():
            self.led_combo.addItem(f"{value} — {name}", value)
        rgb_form.addRow("Mode", self.led_combo)
        self.speed_combo = QComboBox()
        self.speed_combo.addItems([str(value) for value in backend.SPEEDS])
        rgb_form.addRow("Speed", self.speed_combo)
        self.apply_rgb_button = QPushButton("Apply lighting")
        self.apply_rgb_button.clicked.connect(self.apply_rgb)
        rgb_form.addRow(self.apply_rgb_button)
        root.addWidget(rgb_box)

        self.refresh_button = QPushButton("Refresh from mouse")
        self.refresh_button.clicked.connect(self.refresh)
        root.addWidget(self.refresh_button)

        self.feedback = QLabel("Reading configuration…")
        self.feedback.setObjectName("feedback")
        self.feedback.setWordWrap(True)
        root.addWidget(self.feedback)
        root.addStretch(1)

    def _restore_settings(self) -> None:
        geometry = self.settings.value("geometry")
        if isinstance(geometry, bytes):
            self.restoreGeometry(geometry)

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        if self._task and self._task.isRunning():
            self._task.wait(3000)
        self.settings.setValue("geometry", self.saveGeometry())
        super().closeEvent(event)

    def _set_status(self, text: str, kind: str) -> None:
        colors = {
            "ok": "#3fb950",
            "warn": "#d29922",
            "bad": "#f85149",
            "busy": "#58a6ff",
        }
        self.status_label.setText(text)
        self.status_label.setStyleSheet(f"color: {colors[kind]}; font-weight: 600;")

    def _update_controls(self) -> None:
        enabled = self.config is not None and self.connected is not False and not self._busy
        self.refresh_button.setEnabled(not self._busy and self.connected is not False)
        self.active_combo.setEnabled(enabled)
        self.led_combo.setEnabled(enabled)
        self.speed_combo.setEnabled(enabled)
        self.apply_dpi_button.setEnabled(enabled)
        self.apply_rgb_button.setEnabled(enabled)

    def _poll_connection(self) -> None:
        # The mouse briefly re-enumerates during an apply; ignore that blip.
        if self._busy:
            return
        connected = backend.is_connected()
        if connected == self.connected:
            return
        self.connected = connected
        if connected:
            self._set_status("● Mouse connected", "ok")
            self.feedback.setText("Mouse reconnected — refreshing…")
            self.refresh()
        else:
            self._set_status("● Mouse disconnected", "bad")
            self.feedback.setText("Mouse disconnected. Plug it in and wait for detection.")
            self.config = None
            for label in self.stage_labels:
                label.setText("—")
        self._update_controls()

    def _start_task(self, function, on_success) -> None:
        if self._task and self._task.isRunning():
            return
        self._busy = True
        self._set_status("◌ Working…", "busy")
        self._update_controls()
        task = Task(function)
        self._task = task
        task.succeeded.connect(lambda result, callback=on_success: self._finish(result, callback))
        task.failed.connect(self._fail)
        task.start()

    def _finish(self, result, callback) -> None:
        self._busy = False
        callback(result)
        self._update_controls()

    def _fail(self, message: str) -> None:
        self._busy = False
        self.feedback.setText(message)
        if "Permission denied" in message:
            self._set_status("⚠ Permission needed", "warn")
        else:
            self._set_status("● Mouse connected" if self.connected else "● Mouse disconnected",
                             "ok" if self.connected else "bad")
        self._update_controls()

    def refresh(self) -> None:
        self.feedback.setText("Reading configuration from the mouse…")
        self._start_task(backend.read_config, self._show_config)

    def _show_config(self, config: Config) -> None:
        self.config = config
        for label, value in zip(self.stage_labels, config.dpi_values):
            label.setText(f"{value} DPI" if value else "unknown")
        self.active_combo.setCurrentIndex(config.active_dpi - 1)
        self.led_combo.setCurrentIndex(config.led - 1)
        self.speed_combo.setCurrentIndex(config.speed - 1)
        self._set_status("● Mouse connected", "ok")
        self.feedback.setText("Configuration loaded. No changes were applied.")

    def apply_dpi(self) -> None:
        value = self.active_combo.currentIndex() + 1
        self.feedback.setText("Applying DPI stage… this takes a few seconds.")
        self._start_task(
            lambda: backend.apply_config(active_dpi=value),
            self._show_apply_result,
        )

    def apply_rgb(self) -> None:
        led = self.led_combo.currentData()
        speed = self.speed_combo.currentIndex() + 1
        self.feedback.setText("Applying lighting… this takes a few seconds.")
        self._start_task(
            lambda: backend.apply_config(led=led, speed=speed),
            self._show_apply_result,
        )

    def _show_apply_result(self, result: backend.ApplyResult) -> None:
        self._show_config(result.verified)
        if result.verified.active_dpi != result.before.active_dpi or (
            result.verified.led != result.before.led
            or result.verified.speed != result.before.speed
        ):
            self.feedback.setText("Settings applied and verified by reading the mouse again.")
        else:
            self.feedback.setText("Settings applied. The mouse reports the same values as before.")


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyleSheet(
        """
        QMainWindow { background: #0f1115; }
        QWidget { color: #e6edf3; font-size: 13px; }
        #title { font-size: 22px; font-weight: 700; }
        #subtitle { color: #8b949e; }
        #readonly { color: #8b949e; }
        #feedback { color: #c9d1d9; }
        QGroupBox {
            border: 1px solid #30363d;
            border-radius: 10px;
            margin-top: 12px;
            padding: 12px 12px 8px 12px;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 10px;
            color: #58a6ff;
            font-weight: 600;
        }
        QPushButton {
            background: #238636;
            color: white;
            border-radius: 6px;
            padding: 7px 12px;
            font-weight: 600;
        }
        QPushButton:hover { background: #2ea043; }
        QPushButton:disabled { background: #21262d; color: #6e7681; }
        QComboBox {
            background: #161b22;
            border: 1px solid #30363d;
            border-radius: 5px;
            padding: 4px 6px;
        }
        """
    )
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
