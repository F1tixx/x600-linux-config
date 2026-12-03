"""PySide6 GUI for the HXSJ X600 mouse."""

from __future__ import annotations

import sys

from PySide6.QtCore import QSettings, QThread, QTimer, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QSlider,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import backend
from .backend import BackendError, Config

ACCENT = "#58a6ff"
PALETTE = [
    "#ff4d6d",
    "#ff9f43",
    "#ffe14d",
    "#4ce6a0",
    "#4dc4ff",
    "#a56bff",
]


def mode_colors(mode: int, count: int = 6) -> list[str]:
    """Pick a colour sequence that roughly matches the LED mode."""
    if mode == 7:  # Off
        return ["#242a31"] * count
    if mode == 1:  # DPI
        return PALETTE[:count]
    if mode == 6:  # Four Seasons
        return ["#4dc4ff", "#4ce6a0", "#ffe14d", "#ff7a59", "#a56bff", "#ff4d6d"][:count]
    if mode == 5:  # Waltz
        return ["#ff4d6d", "#a56bff", "#4dc4ff", "#4ce6a0", "#ffe14d", "#ff9f43"][:count]
    return [PALETTE[i % len(PALETTE)] for i in range(count)]


class AnimatedWidget(QWidget):
    """Base class for the small live previews."""

    def __init__(self) -> None:
        super().__init__()
        self._phase = 0.0
        self.speed = 4
        self.mode = 6
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(60)

    def _tick(self) -> None:
        self._phase = (self._phase + 0.01 * self.speed) % 1.0
        self.update()

    def _colors(self, count: int) -> list[str]:
        colors = mode_colors(self.mode, count)
        if self.mode in (2, 3, 4):  # multicolour / rainbow / flow
            shift = int(self._phase * len(colors)) % len(colors)
            return colors[shift:] + colors[:shift]
        return colors

    def set_state(self, mode: int, speed: int) -> None:
        self.mode = mode
        self.speed = max(1, speed)
        self.update()


class MouseView(AnimatedWidget):
    """Original vector illustration of the X600 with live RGB accents."""

    def __init__(self) -> None:
        super().__init__()
        self.active_stage = 6
        self.setMinimumSize(260, 320)

    def set_state(self, config: Config | None) -> None:  # type: ignore[override]
        if config is None:
            self.mode, self.speed, self.active_stage = 6, 4, 6
        else:
            self.mode, self.speed, self.active_stage = config.led, config.speed, config.active_dpi
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        scale = min(w / 300, h / 380)
        painter.translate(w / 2, h / 2)
        painter.scale(scale, scale)
        painter.translate(-150, -190)

        glow = QLinearGradient(0, 40, 0, 350)
        glow.setColorAt(0, QColor(ACCENT).lighter(140))
        glow.setColorAt(1, QColor("#0f1115"))
        painter.fillRect(-150, -190, 300, 380, QBrush(glow))

        # Soft shadow under the mouse.
        shadow = QLinearGradient(0, 330, 0, 372)
        shadow.setColorAt(0, QColor(0, 0, 0, 150))
        shadow.setColorAt(1, QColor(0, 0, 0, 0))
        painter.setBrush(shadow)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(38, 332, 224, 40)

        # Ambient RGB halo.
        colors = self._colors(6)
        for index, color in enumerate(colors):
            halo = QColor(color)
            halo.setAlpha(28)
            painter.setBrush(halo)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(35 + index * 9, 70 + index * 34, 200, 230)

        # Braided cable.
        cable = QPainterPath()
        cable.moveTo(150, 48)
        cable.cubicTo(178, 22, 132, -18, 164, -48)
        cable.cubicTo(190, -74, 150, -110, 174, -145)
        painter.setPen(QPen(QColor("#7d8590"), 5, Qt.PenStyle.SolidLine))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(cable)

        # Mouse shell.
        body = QPainterPath()
        body.moveTo(150, 52)
        body.cubicTo(72, 52, 42, 118, 42, 208)
        body.cubicTo(42, 300, 88, 340, 150, 340)
        body.cubicTo(212, 340, 258, 300, 258, 208)
        body.cubicTo(258, 118, 228, 52, 150, 52)
        shell = QLinearGradient(50, 60, 250, 330)
        shell.setColorAt(0, QColor("#3a4149"))
        shell.setColorAt(0.45, QColor("#1c2128"))
        shell.setColorAt(1, QColor("#0d1117"))
        painter.setBrush(shell)
        painter.setPen(QPen(QColor("#565f6b"), 2))
        painter.drawPath(body)

        # Bottom RGB underglow.
        underglow = QLinearGradient(70, 310, 230, 310)
        for index, color in enumerate(colors):
            shade = QColor(color)
            shade.setAlpha(90)
            underglow.setColorAt(index / (len(colors) - 1), shade)
        painter.setBrush(underglow)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(70, 306, 160, 22, 11, 11)

        # Top shell highlight.
        painter.setPen(QPen(QColor(255, 255, 255, 30), 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        highlight = QPainterPath()
        highlight.moveTo(96, 70)
        highlight.cubicTo(120, 58, 180, 58, 204, 70)
        painter.drawPath(highlight)

        # Centre split and grip texture.
        painter.setPen(QPen(QColor("#30363d"), 2))
        painter.drawLine(150, 66, 150, 328)
        painter.setPen(QPen(QColor("#2a3038"), 1))
        for offset in (0, 8, 16):
            painter.drawLine(58 + offset, 226, 62 + offset, 292)
            painter.drawLine(242 - offset, 226, 238 - offset, 292)

        # Scroll wheel.
        wheel = QLinearGradient(140, 80, 160, 130)
        wheel.setColorAt(0, QColor("#4b5563"))
        wheel.setColorAt(1, QColor("#161b22"))
        painter.setBrush(wheel)
        painter.setPen(QPen(QColor(ACCENT), 2))
        painter.drawRoundedRect(139, 82, 22, 50, 10, 10)

        # Left / right click seam.
        painter.setPen(QPen(QColor("#484f58"), 2))
        painter.drawLine(150, 66, 150, 82)
        painter.drawLine(150, 132, 150, 150)

        # Side buttons.
        painter.setBrush(QColor("#21262d"))
        painter.setPen(QPen(QColor("#484f58"), 1))
        painter.drawRoundedRect(50, 148, 15, 28, 6, 6)
        painter.drawRoundedRect(50, 184, 15, 28, 6, 6)

        # Six DPI LEDs along the top, active one brighter.
        for index, color in enumerate(colors):
            point = QColor(color)
            if index + 1 != self.active_stage:
                point.setAlpha(110)
            radius = 7 if index + 1 == self.active_stage else 5
            painter.setBrush(point)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(104 + index * 17, 150, radius * 2, radius * 2)


class DpiBar(QWidget):
    """Small horizontal bar used in the DPI tab."""

    def __init__(self) -> None:
        super().__init__()
        self.value = 500
        self.active = False
        self.setFixedHeight(18)

    def set_state(self, value: int, active: bool) -> None:
        self.value = value
        self.active = active
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor("#21262d"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(self.rect(), 8, 8)
        width = int(self.width() * min(self.value / 8000, 1.0))
        color = ACCENT if self.active else "#3f6f9e"
        gradient = QLinearGradient(0, 0, width, 0)
        gradient.setColorAt(0, QColor(color).darker(130))
        gradient.setColorAt(1, QColor(color))
        painter.setBrush(gradient)
        painter.drawRoundedRect(0, 0, width, self.height(), 8, 8)


class LedPreview(AnimatedWidget):
    """Animated lighting swatch."""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedHeight(170)

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        gradient = QLinearGradient(0, 0, self.width(), 0)
        colors = self._colors(5)
        for index, color in enumerate(colors):
            gradient.setColorAt(index / (len(colors) - 1), QColor(color))
        painter.setBrush(gradient)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(self.rect(), 16, 16)

        overlay = QLinearGradient(0, 0, 0, self.height())
        overlay.setColorAt(0, QColor(0, 0, 0, 0))
        overlay.setColorAt(1, QColor(15, 17, 21, 190))
        painter.fillRect(self.rect(), QBrush(overlay))

        painter.setPen(QColor("#ffffff"))
        label = "LED OFF" if self.mode == 7 else f"MODE {self.mode} · SPEED {self.speed}"
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, label)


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
        self._load_note = "Configuration loaded. No changes were applied."

        self.setWindowTitle("HXSJ X600 Configuration")
        self.resize(760, 680)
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
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(10)
        self.setCentralWidget(central)

        header = QHBoxLayout()
        title = QLabel("HXSJ X600 Configuration")
        title.setObjectName("title")
        subtitle = QLabel("Native Linux control · 1bcf:08a0 · HID feature protocol")
        subtitle.setObjectName("subtitle")
        header_box = QVBoxLayout()
        header_box.addWidget(title)
        header_box.addWidget(subtitle)
        header.addLayout(header_box)
        header.addStretch(1)
        self.status_label = QLabel("Checking mouse…")
        self.status_label.setObjectName("status")
        header.addWidget(self.status_label)
        root.addLayout(header)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_overview(), "Overview")
        self.tabs.addTab(self._build_dpi(), "DPI stages")
        self.tabs.addTab(self._build_lighting(), "Lighting")
        self.tabs.addTab(self._build_buttons(), "Buttons")
        root.addWidget(self.tabs, 1)

        self.feedback = QLabel("Reading configuration…")
        self.feedback.setObjectName("feedback")
        self.feedback.setWordWrap(True)
        root.addWidget(self.feedback)

    def _build_overview(self) -> QWidget:
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(18)

        self.mouse_view = MouseView()
        layout.addWidget(self.mouse_view, 1)

        side = QVBoxLayout()
        side.setSpacing(12)
        summary = QGroupBox("Current state")
        grid = QGridLayout(summary)
        grid.setSpacing(10)
        self.summary_labels: dict[str, QLabel] = {}
        for row, key in enumerate(("Active stage", "Sensitivity", "LED mode", "LED speed")):
            name = QLabel(key)
            name.setObjectName("muted")
            value = QLabel("—")
            value.setObjectName("value")
            self.summary_labels[key] = value
            grid.addWidget(name, row, 0)
            grid.addWidget(value, row, 1)
        side.addWidget(summary)

        note = QLabel(
            "Every apply writes only the fields you changed, then reads the mouse "
            "back to confirm the values. Nothing is written when the app opens."
        )
        note.setObjectName("muted")
        note.setWordWrap(True)
        side.addWidget(note)

        self.refresh_button = QPushButton("Refresh from mouse")
        self.refresh_button.clicked.connect(self.refresh)
        side.addWidget(self.refresh_button)

        self.defaults_button = QPushButton("Restore original settings")
        self.defaults_button.setObjectName("secondary")
        self.defaults_button.setToolTip(
            "Restore the configuration captured from this mouse when the tool was first set up."
        )
        self.defaults_button.clicked.connect(self.restore_defaults)
        side.addWidget(self.defaults_button)

        backup_row = QHBoxLayout()
        self.backup_button = QPushButton("Back up to file…")
        self.backup_button.setObjectName("secondary")
        self.backup_button.clicked.connect(self.backup_file)
        self.restore_button = QPushButton("Restore from file…")
        self.restore_button.setObjectName("secondary")
        self.restore_button.clicked.connect(self.restore_file)
        backup_row.addWidget(self.backup_button)
        backup_row.addWidget(self.restore_button)
        side.addLayout(backup_row)

        side.addStretch(1)
        layout.addLayout(side, 1)
        return page

    def _build_dpi(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(8)

        helper = QLabel(
            "Choose the DPI value for each stage and the stage the mouse should use. "
            "All six values are stored on the mouse."
        )
        helper.setObjectName("muted")
        helper.setWordWrap(True)
        layout.addWidget(helper)

        self.stage_combos: list[QComboBox] = []
        self.stage_bars: list[DpiBar] = []
        self.active_group = QButtonGroup(self)
        for index in range(backend.DPI_STAGE_COUNT):
            row = QHBoxLayout()
            radio = QRadioButton(f"Stage {index + 1}")
            self.active_group.addButton(radio, index)
            combo = QComboBox()
            for code, dpi in backend.DPI_OPTIONS.items():
                combo.addItem(f"{dpi} DPI", code)
            bar = DpiBar()
            row.addWidget(radio)
            row.addWidget(combo)
            row.addWidget(bar, 1)
            self.stage_combos.append(combo)
            self.stage_bars.append(bar)
            layout.addLayout(row)

        self.apply_dpi_button = QPushButton("Apply DPI stages")
        self.apply_dpi_button.clicked.connect(self.apply_dpi)
        layout.addWidget(self.apply_dpi_button)
        layout.addStretch(1)
        return page

    def _build_lighting(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        self.led_preview = LedPreview()
        layout.addWidget(self.led_preview)

        form = QFormLayout()
        form.setSpacing(10)
        self.led_combo = QComboBox()
        for value, name in backend.LED_MODES.items():
            self.led_combo.addItem(f"{value} — {name}", value)
        self.led_combo.currentIndexChanged.connect(self._preview_lighting)
        form.addRow("Mode", self.led_combo)

        self.led_enabled_check = QCheckBox("Lighting enabled")
        form.addRow("Status", self.led_enabled_check)

        self.brightness_combo = QComboBox()
        self.brightness_combo.addItem("All", "all")
        self.brightness_combo.addItem("Half", "half")
        form.addRow("Brightness", self.brightness_combo)

        speed_row = QHBoxLayout()
        self.speed_slider = QSlider(Qt.Orientation.Horizontal)
        self.speed_slider.setRange(1, 8)
        self.speed_slider.valueChanged.connect(self._preview_lighting)
        self.speed_label = QLabel("4")
        speed_row.addWidget(self.speed_slider)
        speed_row.addWidget(self.speed_label)
        form.addRow("Speed", speed_row)
        layout.addLayout(form)

        self.apply_rgb_button = QPushButton("Apply lighting")
        self.apply_rgb_button.clicked.connect(self.apply_rgb)
        layout.addWidget(self.apply_rgb_button)
        layout.addStretch(1)
        return page

    def _build_buttons(self) -> QWidget:
        page = QWidget()
        root = QVBoxLayout(page)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        self.button_combos: dict[str, list[QComboBox]] = {}
        columns = QHBoxLayout()
        columns.setSpacing(14)
        for name, title in (("A", "Mode A"), ("B", "Mode B")):
            group = QGroupBox(title)
            form = QFormLayout(group)
            form.setSpacing(6)
            combos: list[QComboBox] = []
            for index in range(backend.BUTTON_COUNT):
                combo = QComboBox()
                self._fill_action_combo(combo, None)
                combo.activated.connect(lambda _i, c=combo: self._maybe_custom(c))
                if index == 0:
                    combo.setEnabled(False)
                    combo.setToolTip("The left button must stay usable.")
                combos.append(combo)
                form.addRow(backend.BUTTON_LABELS[index], combo)
            self.button_combos[name] = combos
            columns.addWidget(group, 1)
        root.addLayout(columns, 1)

        note = QLabel(
            "Actions are stored on the mouse and work on any system. The left "
            "button is locked because the firmware needs a working left click."
        )
        note.setObjectName("muted")
        note.setWordWrap(True)
        root.addWidget(note)

        self.apply_buttons_button = QPushButton("Apply button maps")
        self.apply_buttons_button.clicked.connect(self.apply_buttons)
        root.addWidget(self.apply_buttons_button)
        return page

    def _fill_action_combo(self, combo: QComboBox, current: bytes | None) -> None:
        """Fill a combo with every known action, keeping an unknown code intact."""
        if combo.count() == 0:
            for label, code in backend.actions.action_table():
                combo.addItem(label, code.hex())
            combo.addItem("Custom (raw hex)…", "")
        if current is None:
            combo.setCurrentIndex(0)
            return
        target = bytes(current).hex()
        for index in range(combo.count()):
            if combo.itemData(index) == target:
                combo.setCurrentIndex(index)
                return
        combo.addItem(f"Custom {bytes(current).hex(' ').upper()}", target)
        combo.setCurrentIndex(combo.count() - 1)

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
            "busy": ACCENT,
        }
        self.status_label.setText(text)
        self.status_label.setStyleSheet(f"color: {colors[kind]}; font-weight: 600;")

    def _update_controls(self) -> None:
        enabled = self.config is not None and self.connected is not False and not self._busy
        for button in (
            self.refresh_button,
            self.defaults_button,
            self.apply_dpi_button,
            self.apply_rgb_button,
            self.apply_buttons_button,
            self.backup_button,
            self.restore_button,
        ):
            button.setEnabled(not self._busy and self.connected is not False)
        self.apply_dpi_button.setEnabled(enabled)
        self.apply_rgb_button.setEnabled(enabled)
        self.apply_buttons_button.setEnabled(enabled)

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
            self.mouse_view.set_state(None)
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
            self._set_status(
                "● Mouse connected" if self.connected else "● Mouse disconnected",
                "ok" if self.connected else "bad",
            )
        self._update_controls()

    def refresh(self) -> None:
        self.feedback.setText("Reading configuration from the mouse…")
        self._start_task(backend.read_config, self._show_config)

    def _show_config(self, config: Config) -> None:
        self.config = config
        self.summary_labels["Active stage"].setText(str(config.active_dpi))
        self.summary_labels["Sensitivity"].setText(f"{config.dpi_values[config.active_dpi - 1]} DPI")
        self.summary_labels["LED mode"].setText(backend.LED_MODES[config.led])
        self.summary_labels["LED speed"].setText(str(config.speed))
        self.mouse_view.set_state(config)

        for index, (combo, bar, code) in enumerate(
            zip(self.stage_combos, self.stage_bars, config.stages)
        ):
            combo.setCurrentIndex(combo.findData(code))
            bar.set_state(backend.DPI_OPTIONS[code], index + 1 == config.active_dpi)
        button = self.active_group.button(config.active_dpi - 1)
        if button:
            button.setChecked(True)

        for name, combos in self.button_combos.items():
            base = backend.BUTTON_MAP_ADDRS[name]
            for index, combo in enumerate(combos):
                offset = base + index * 3
                self._fill_action_combo(combo, config.raw[offset: offset + 3])

        self.led_combo.setCurrentIndex(config.led - 1)
        self.led_enabled_check.setChecked(config.led_enabled)
        self.brightness_combo.setCurrentIndex(self.brightness_combo.findData(config.brightness))
        self.speed_slider.setValue(config.speed)
        self._preview_lighting()
        self._set_status("● Mouse connected", "ok")
        self.feedback.setText(self._load_note)
        self._load_note = "Configuration loaded. No changes were applied."

    def _preview_lighting(self) -> None:
        mode = self.led_combo.currentData() or 6
        speed = self.speed_slider.value()
        self.speed_label.setText(str(speed))
        self.led_preview.set_state(mode, speed)
        if self.config:
            self.mouse_view.mode = mode
            self.mouse_view.speed = speed

    def restore_defaults(self) -> None:
        answer = QMessageBox.question(
            self,
            "Restore original settings",
            "This overwrites the current DPI stages, active stage and lighting "
            "with the configuration captured when this tool was first set up. Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.feedback.setText("Restoring original settings…")
        self._start_task(backend.restore_defaults, self._show_restored)

    def _show_restored(self, config: Config) -> None:
        self._show_config(config)
        self.feedback.setText("Original settings restored and verified.")

    def backup_file(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Back up configuration", "x600-config.hex", "Hex dump (*.hex)"
        )
        if not path:
            return
        try:
            raw = backend.read_raw()
            with open(path, "w", encoding="ascii") as handle:
                handle.write(raw.hex())
        except OSError as exc:
            QMessageBox.warning(self, "Back up", f"Could not write the file: {exc}")
            return
        except BackendError as exc:
            QMessageBox.warning(self, "Back up", str(exc))
            return
        self.feedback.setText(f"Saved {len(raw)} bytes to {path}.")

    def restore_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Restore configuration", "", "Hex dump (*.hex);;All files (*)"
        )
        if not path:
            return
        try:
            with open(path, encoding="ascii") as handle:
                raw = bytes.fromhex(handle.read())
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Restore", f"Could not read the file: {exc}")
            return
        if len(raw) != backend.REPORT_SIZE:
            QMessageBox.warning(
                self,
                "Restore",
                f"That file is {len(raw)} bytes; a full dump is {backend.REPORT_SIZE}.",
            )
            return
        answer = QMessageBox.question(
            self,
            "Restore from file",
            "This overwrites the whole configuration on the mouse. Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.feedback.setText("Restoring configuration…")
        self._start_task(lambda: backend.write_raw(raw), self._show_raw_written)

    def _show_raw_written(self, raw: bytes) -> None:
        self._load_note = f"Restored {len(raw)} bytes and verified the read-back."
        self.refresh()

    def apply_dpi(self) -> None:
        stages = tuple(combo.currentData() for combo in self.stage_combos)
        active = self.active_group.checkedId() + 1
        self.feedback.setText("Applying DPI settings… this takes a few seconds.")
        self._start_task(
            lambda: backend.apply_config(stages=stages, active_dpi=active),
            self._show_apply_result,
        )

    def apply_rgb(self) -> None:
        led = self.led_combo.currentData()
        speed = self.speed_slider.value()
        self.feedback.setText("Applying lighting… this takes a few seconds.")
        self._start_task(
            lambda: backend.apply_config(
                led=led,
                speed=speed,
                led_enabled=self.led_enabled_check.isChecked(),
                brightness=self.brightness_combo.currentData(),
            ),
            self._show_apply_result,
        )

    def apply_buttons(self) -> None:
        maps: dict[str, list[bytes]] = {}
        for name, combos in self.button_combos.items():
            entries: list[bytes] = []
            for index, combo in enumerate(combos):
                code = combo.currentData()
                if not code:
                    self.feedback.setText(
                        f"{name} {backend.BUTTON_LABELS[index]} needs a custom code first."
                    )
                    return
                entries.append(bytes.fromhex(code))
            maps[name] = entries
        self.feedback.setText("Writing button maps… this takes a few seconds.")
        self._start_task(
            lambda: backend.apply_config(button_maps=maps),
            self._show_apply_result,
        )

    def _maybe_custom(self, combo: QComboBox) -> None:
        if combo.currentData():
            return
        text, ok = QInputDialog.getText(
            self, "Custom action", "Three hex bytes, for example: 02 01 06"
        )
        if not ok:
            combo.setCurrentIndex(0)
            return
        try:
            code = backend.encode_button(text)
        except ValueError as exc:
            QMessageBox.warning(self, "Custom action", str(exc))
            combo.setCurrentIndex(0)
            return
        self._fill_action_combo(combo, code)

    def _show_apply_result(self, result: backend.ApplyResult) -> None:
        self._show_config(result.verified)
        self.feedback.setText("Settings applied and verified by reading the mouse again.")


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyleSheet(
        """
        QMainWindow { background: #0f1115; }
        QWidget { color: #e6edf3; font-size: 13px; }
        #title { font-size: 22px; font-weight: 700; }
        #subtitle, #muted { color: #8b949e; }
        #value { font-size: 18px; font-weight: 700; color: #58a6ff; }
        #value-small { color: #c9d1d9; }
        #feedback { color: #c9d1d9; }
        QTabWidget::pane { border: 1px solid #30363d; border-radius: 8px; }
        QTabBar::tab {
            background: #161b22; color: #8b949e; padding: 8px 18px;
            border-top-left-radius: 6px; border-top-right-radius: 6px;
        }
        QTabBar::tab:selected { background: #21262d; color: #e6edf3; font-weight: 600; }
        QGroupBox {
            border: 1px solid #30363d; border-radius: 10px;
            margin-top: 12px; padding: 12px 12px 8px 12px;
        }
        QGroupBox::title {
            subcontrol-origin: margin; left: 10px;
            color: #58a6ff; font-weight: 600;
        }
        QPushButton {
            background: #238636; color: white; border-radius: 6px;
            padding: 8px 14px; font-weight: 600;
        }
        QPushButton:hover { background: #2ea043; }
        QPushButton:disabled { background: #21262d; color: #6e7681; }
        QPushButton#secondary { background: #30363d; color: #c9d1d9; }
        QPushButton#secondary:hover { background: #3d444d; }
        QComboBox, QSlider {
            background: #161b22; border: 1px solid #30363d;
            border-radius: 5px; padding: 4px 6px;
        }
        QRadioButton::indicator { width: 14px; height: 14px; }
        """
    )
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
