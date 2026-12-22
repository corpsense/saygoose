import json
import threading
import time

import numpy as np
from PySide6.QtCore import QEvent, QRectF, QSignalBlocker, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPalette, QPen, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QWidget,
)

import audio
import cloud
import editing
import models
import native
from engine_host import effective
from storage import DEFAULTS
from visual import (
    brand_label, button, desktop_size, editor_text, glyph, label, layout, panel,
    row, safe_tip, scroll,
)


def preferences_style(dark):
    canvas, rail, ink, muted, line, field, hover, pressed, ring = (
        (
            "#1b1b1b",
            "#141414",
            "#f7f7f7",
            "#b3b3b3",
            "#343434",
            "#262626",
            "#303030",
            "#383838",
            "#bdbdbd",
        )
        if dark
        else (
            "#ffffff",
            "#f6f6f6",
            "#191919",
            "#626262",
            "#e7e7e7",
            "#fafafa",
            "#efefef",
            "#e5e5e5",
            "#5a5a5a",
        )
    )
    return f"""
    QDialog, QScrollArea, QFrame#footer {{background:{canvas}}}
    QFrame#rail {{background:{rail};border-right:1px solid {line}}}
    QFrame#footer {{border-top:1px solid {line}}}
    QFrame#sectionBody {{border:0;background:transparent}}
    QFrame#settingRow {{border:0;border-bottom:1px solid {line}}}
    QLabel#title {{font-size:25px;font-weight:650;letter-spacing:-0.6px}}
    QLabel#brand {{font-size:20px;font-weight:700;letter-spacing:-0.6px}}
    QLabel#group {{padding:0;font-size:13px;font-weight:600;color:{muted}}}
    QLabel#muted {{font-size:13px;font-weight:400;color:{muted}}}
    QLabel#fieldTitle {{font-size:14px;font-weight:500}}
    QComboBox,QSpinBox,QLineEdit,QPlainTextEdit,QPushButton {{
        border-radius:7px;border:1px solid {line};background:{field};padding:7px 11px}}
    QComboBox {{padding:7px 28px 7px 11px}}
    QComboBox QAbstractItemView {{background:{canvas};color:{ink};outline:0;selection-background-color:{pressed};selection-color:{ink}}}
    QComboBox QAbstractItemView::item {{min-height:28px}}
    QSpinBox {{padding:6px 2px}}
    QPushButton#nav {{text-align:left;background:transparent;padding:8px 11px;border:1px solid transparent;border-radius:8px}}
    QPushButton#nav:checked {{background:{pressed};font-weight:600;color:{ink}}}
    QPushButton#flat,QPushButton#clearBinding,QPushButton#disclose {{background:transparent;border:1px solid transparent;border-radius:6px}}
    QPushButton#disclose {{text-align:left;font-weight:600;font-size:13px;padding:7px 6px}}
    QPushButton#clearBinding {{padding:0}}
    QPushButton#flat {{padding:6px 9px}}
    QPushButton:hover,QComboBox:hover,QSpinBox:hover,QPushButton#nav:hover,QPushButton#flat:hover,QPushButton#disclose:hover,QPushButton#clearBinding:hover {{background:{hover}}}
    QPushButton:pressed,QPushButton#flat:pressed,QPushButton#disclose:pressed {{background:{pressed}}}
    QPushButton#primary {{background:{ink};color:{canvas};border:1px solid {ink};font-weight:600;padding:7px 18px}}
    QPushButton#primary:hover {{background:{"#dddddd" if dark else "#393939"}}}
    QPushButton#primary:pressed {{background:{"#c0c0c0" if dark else "#555555"}}}
    QPushButton:disabled,QPushButton#primary:disabled,QComboBox:disabled,QLineEdit:disabled,QSpinBox:disabled {{
        color:{muted};background:{rail};border-color:{line}}}
    QPushButton:focus,QPushButton#primary:focus,QPushButton#disclose:focus,QPushButton#flat:focus,QPushButton#nav:focus,
    QPushButton#clearBinding:focus,QLineEdit:focus,QSpinBox:focus,QComboBox:focus,QPlainTextEdit:focus {{border:1px solid {ring}}}
    QProgressBar {{border:0;background:{line};border-radius:4px;min-height:8px;max-height:8px}}
    QProgressBar::chunk {{background:{ink};border-radius:4px}}
    """


class WidgetPreview(QWidget):
    """Static proportion and placement preview. Never opens an audio device."""

    def __init__(self, dialog):
        super().__init__()
        self.dialog = dialog
        from PySide6.QtCore import QVariantAnimation
        from overlay import Gesture

        self.pose = Gesture()
        self.gesture = QVariantAnimation(self)
        self.gesture.setStartValue(0.0)
        self.gesture.setEndValue(1.0)
        self.gesture.setDuration(510)
        self.gesture.valueChanged.connect(self.step)
        self.setFixedHeight(138)
        self.setAccessibleName(dialog.t("Положение виджета", "Widget placement"))

    def step(self):
        from time import perf_counter

        self.pose.advance(perf_counter())
        self.update()

    def gesture_to(self, state):
        from time import perf_counter
        from overlay import Gesture, reduced_motion

        c = self.dialog.controls
        self.gesture.stop()
        if (
            state == "idle"
            or not all(c[k].isChecked() for k in ("goose", "motion", "goose_motion"))
            or c["game"].isChecked()
            or reduced_motion()
        ):
            self.pose = Gesture()
            self.update()
            return
        self.pose.enter(state, perf_counter())
        self.gesture.start()

    def enterEvent(self, event):
        self.gesture_to("hover")
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.gesture_to("returning")
        super().leaveEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        dark = self.dialog.dark
        w, h = self.width(), self.height()
        p.setPen(QPen(QColor("#383838" if dark else "#e8e8e8"), 1))
        p.setBrush(QColor("#242424" if dark else "#f7f7f7"))
        p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 10, 10)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#474747" if dark else "#dedede"))
        for i in range(3):
            p.drawEllipse(QRectF(15 + i * 10, 13, 5, 5))
        controls = self.dialog.controls
        factor = controls["size"].value() / 100
        pos = controls["position"].currentData()
        x = {"left": 14 + 52 * factor, "bottom": w / 2, "right": w - 14 - 52 * factor}[pos]
        p.translate(x, h - 14 - 14 * factor if pos == "bottom" else h / 2)
        p.scale(factor * 104 / 154, factor * 104 / 154)
        p.translate(-77, -19)
        p.setBrush(QColor("#141414"))
        p.drawRoundedRect(QRectF(0, 0, 154, 38), 19, 19)
        p.setBrush(QColor("#ffffff"))
        has_goose = controls["goose"].isChecked()
        if has_goose:
            self.pose.paint(p)
        for i, size in enumerate(
            (5, 9, 14, 11, 8, 7, 10, 16, 7, 4, 12, 19, 14, 6, 9, 18, 14, 7, 9, 6, 4)
        ):
            if has_goose and i < 5:
                continue
            p.drawRoundedRect(QRectF(16 + 3.5 * i, 19 - size / 2, 2.4, size), 1.2, 1.2)
        p.setPen(QColor("#ffffff"))
        font = p.font()
        font.setPixelSize(13)
        p.setFont(font)
        p.drawText(QRectF(93, 0, 54, 38), Qt.AlignCenter, "00:08")
        p.end()


class Switch(QCheckBox):
    def __init__(self, title):
        super().__init__()
        self.setFixedSize(40, 24)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(title)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.4)
        elif self.isDown() or self.underMouse():
            p.setOpacity(0.68 if self.isDown() else 0.86)
        dark = self.palette().color(QPalette.WindowText).lightness() > 128
        if self.hasFocus():
            p.setPen(QPen(QColor("#e0e0e0" if dark else "#414141"), 1))
            p.drawRoundedRect(QRectF(0.5, 0.5, 39, 23), 11.5, 11.5)
        p.setPen(Qt.NoPen)
        p.setBrush(
            QColor(
                ("#f3f3f3" if dark else "#191919")
                if self.isChecked()
                else ("#707070" if dark else "#858585")
            )
        )
        p.drawRoundedRect(QRectF(2, 2, 36, 20), 10, 10)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#191919" if dark and self.isChecked() else "#ffffff"))
        p.drawEllipse(QRectF(20 if self.isChecked() else 4, 4, 16, 16))
        p.end()


class StatusLabel(QLabel):
    """Empty device and update messages take no space."""

    def __init__(self, value=""):
        super().__init__()
        self.setTextFormat(Qt.PlainText)
        self.setObjectName("muted")
        self.setWordWrap(True)
        self.setMinimumWidth(30)
        self.setText(value)

    def setText(self, value):
        super().setText(value)
        if self.parentWidget() or not value:
            self.setVisible(bool(value))

    def clear(self):
        self.setText("")


class NumberField(QSpinBox):
    """Scroll the page until the user deliberately focuses the number."""

    def __init__(self):
        super().__init__()
        self.setFocusPolicy(Qt.StrongFocus)

    def wheelEvent(self, event):
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()


class Choice(QComboBox):
    def initStyleOption(self, option):
        super().initStyleOption(option)
        # Keep the full device ID in the model and in the tooltip.
        if self.width() > 60 and not self.isEditable():
            option.currentText = self.fontMetrics().elidedText(
                option.currentText, Qt.ElideMiddle, self.width() - 54
            )

    def wheelEvent(self, event):
        event.ignore()

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(self.palette().color(QPalette.Text), 1.25))
        x, y = self.width() - 14, self.height() // 2
        p.drawLine(x - 4, y - 2, x, y + 2)
        p.drawLine(x, y + 2, x + 4, y - 2)
        p.end()


class ShortcutField(QPushButton):
    """Record a single Windows chord only while this control is armed."""

    FLAGS = {Qt.ControlModifier: 2, Qt.AltModifier: 1, Qt.ShiftModifier: 4, Qt.MetaModifier: 8}
    MODIFIERS = {
        Qt.Key_Control: 2,
        Qt.Key_Alt: 1,
        Qt.Key_Shift: 4,
        Qt.Key_Meta: 8,
        Qt.Key_Super_L: 8,
        Qt.Key_Super_R: 8,
        Qt.Key_AltGr: 3,
    }
    SPECIAL = {
        Qt.Key_Escape: 27,
        Qt.Key_Space: 32,
        Qt.Key_Return: 13,
        Qt.Key_Enter: 13,
        Qt.Key_Tab: 9,
        Qt.Key_Backtab: 9,
        Qt.Key_Backspace: 8,
        Qt.Key_Pause: 19,
        Qt.Key_CapsLock: 20,
        Qt.Key_NumLock: 144,
        Qt.Key_ScrollLock: 145,
        Qt.Key_Print: 44,
        Qt.Key_Menu: 93,
        Qt.Key_Insert: 45,
        Qt.Key_Delete: 46,
        Qt.Key_Home: 36,
        Qt.Key_End: 35,
        Qt.Key_PageUp: 33,
        Qt.Key_PageDown: 34,
        Qt.Key_Left: 37,
        Qt.Key_Right: 39,
        Qt.Key_Up: 38,
        Qt.Key_Down: 40,
    }

    def __init__(self, dialog, action: str, title: str):
        super().__init__()
        self.dialog = dialog
        self.action = action
        self.recording = False
        self.pending = ""
        self.setAutoDefault(False)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(198, 36)
        self.clear_button = button(
            "", self.clear_binding, "clearBinding", dialog.t("Очистить · ", "Clear · ") + title
        )
        self.clear_button.setAutoDefault(False)
        self.clear_button.setFixedSize(32, 32)
        self.clear_button.setIcon(glyph("close", getattr(dialog.owner, "dark", False)))
        self.clear_button.setIconSize(QSize(16, 16))
        policy = self.clear_button.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.clear_button.setSizePolicy(policy)
        self.setAccessibleName(title)
        self.set_binding(dialog.cfg[action])
        self.clicked.connect(self.begin)

    def set_binding(self, value: str):
        self.value = value
        display = value.replace("+", " + ")
        if self.fontMetrics().horizontalAdvance(display) > self.width() - 26:
            display = value
        self.setText(self.fontMetrics().elidedText(display, Qt.ElideMiddle, self.width() - 26))
        self.setToolTip(safe_tip(value) or self.dialog.t("Назначить клавишу", "Assign shortcut"))
        self.setAccessibleDescription(value or self.dialog.t("Не назначено", "Unassigned"))
        self.clear_button.setVisible(bool(value))
        if hasattr(self.dialog, "initial"):
            self.dialog.sync_dirty()

    def clear_binding(self):
        self.dialog.stop_recording()
        self.set_binding("")
        self.dialog.show_key_hint()

    def begin(self):
        if self.recording:
            self.finish()
            return
        self.dialog.stop_recording()
        self.setFocus(Qt.MouseFocusReason)
        self.dialog.owner.keys.clear()
        self.dialog.recorder = self
        self.held_mask = 0
        self.pair_candidate = 0
        self.single_candidate = 0
        self.recording = True
        QApplication.instance().installEventFilter(self)
        self.setObjectName("listening")
        self.setStyleSheet("QPushButton#listening {border: 2px solid #777777;}")
        self.dialog.key_hint.setText(
            self.dialog.t(
                "Отпустите клавиши, чтобы закончить. Щёлкните вне поля для отмены.",
                "Release the keys to finish. Click outside to cancel.",
            )
        )
        self.setText(self.dialog.t("Нажмите клавиши…", "Press keys…"))

    def finish(self, commit=False):
        if not self.recording:
            return
        self.recording = False
        QApplication.instance().removeEventFilter(self)
        self.dialog.recorder = None
        self.set_binding(self.pending if commit and self.pending else self.value)
        self.pending = ""
        self.setObjectName("")
        self.setStyleSheet("")
        self.dialog.show_key_hint()
        try:
            self.dialog.owner.keys.bind(self.dialog.cfg)
        except ValueError as exc:
            self.dialog.key_hint.setText(str(exc))

    def eventFilter(self, obj, event):
        if self.recording and (
            (event.type() == QEvent.MouseButtonPress and obj is not self)
            or (event.type() == QEvent.WindowDeactivate and obj is self.dialog)
        ):
            self.finish()
        return False

    def focusOutEvent(self, event):
        self.finish()
        super().focusOutEvent(event)

    @classmethod
    def vk(cls, event) -> int:
        # Windows VKeys stay the same when typing Russian instead of English.
        key = event.key()
        if event.nativeVirtualKey():
            return event.nativeVirtualKey()
        if Qt.Key_F1 <= key <= Qt.Key_F24:
            return 112 + key - Qt.Key_F1
        if Qt.Key_0 <= key <= Qt.Key_9 and event.modifiers() & Qt.KeypadModifier:
            return 96 + key - Qt.Key_0
        if Qt.Key_A <= key <= Qt.Key_Z or Qt.Key_0 <= key <= Qt.Key_9:
            return key
        return cls.SPECIAL.get(key, 0)

    def event(self, event):
        if getattr(self, "recording", False):
            if event.type() == QEvent.ShortcutOverride:
                event.accept()
                return True
            if event.type() in (QEvent.KeyPress, QEvent.KeyRelease):
                event.accept()
                if not event.isAutoRepeat():
                    self.record(event)
                return True
        return super().event(event)

    def record(self, event):
        if event.nativeVirtualKey() == native.MENU_MASK:
            return
        mask = sum(bit for flag, bit in self.FLAGS.items() if event.modifiers() & flag)
        modifier = self.MODIFIERS.get(event.key(), 0)
        if event.type() == QEvent.KeyRelease:
            self.held_mask &= ~modifier
            if self.pair_candidate & modifier:
                self.pending = native.shortcut_name(self.pair_candidate)
                self.finish(True)
            elif modifier and self.single_candidate == modifier:
                self.pending = native.shortcut_name(modifier)
                self.finish(True)
            elif self.pending and not modifier:
                self.finish(True)
            elif not self.pending and modifier:
                self.preview(mask & ~modifier)
                if not mask & ~modifier:
                    self.setText(self.dialog.t("Добавьте основную клавишу", "Add a main key"))
            return
        if self.pending:
            return
        self.pair_candidate = 0
        self.single_candidate = 0
        if modifier:
            self.held_mask |= modifier
            mask |= self.held_mask
            if mask == modifier and modifier in native.MOD.values():
                self.single_candidate = modifier
                if modifier == 8 and event.nativeVirtualKey():
                    native.mask_start_menu()
            # Wait for a release so a third key can still complete a longer shortcut.
            if mask.bit_count() == 2 and event.key() != Qt.Key_AltGr:
                self.pair_candidate = mask
                if mask & 8 and event.nativeVirtualKey():
                    native.mask_start_menu()
                self.setText(native.shortcut_name(mask).replace("+", " + "))
            else:
                self.preview(mask)
            return
        vk = self.vk(event)
        if vk not in native.KEY_NAMES:
            self.setText(self.dialog.t("Другая клавиша…", "Try another key…"))
            return
        self.pending = native.shortcut_name(mask | self.held_mask, vk)
        self.setText(self.pending.replace("+", " + "))

    def preview(self, mask):
        self.setText(
            native.shortcut_name(mask).replace("+", " + ") + " + …"
            if mask
            else self.dialog.t("Нажмите клавиши…", "Press keys…")
        )


def invalid_shortcut(cfg):
    for action in ("hold", "toggle", "cancel", "repeat"):
        try:
            native.parse(cfg[action])
        except ValueError:
            return action
    return None


def microphone_available(devices, selected):
    if selected:
        return selected in devices
    try:
        inputs_exist = bool(devices) or getattr(devices, "ambiguous", False)
        return inputs_exist and audio.sd.default.device[0] >= 0
    except Exception:
        return False


class Settings(QDialog):
    progress = Signal(int)
    completed = Signal(str)
    tested = Signal(str, object)
    measured = Signal(object)

    def __init__(self, parent, section=0):
        super().__init__(parent)
        self.owner = parent
        self.cfg = parent.store.cfg.copy()
        self.controls = {}
        self.recorder = None
        self.jobs = set()
        self.reloaded = set()
        self.stop = threading.Event()
        self.check = None
        self.discard_test = False
        self.setWindowTitle(self.t("Настройки", "Settings") + " · SayGoose")
        self.dark = getattr(parent, "dark", False)
        self.setStyleSheet(preferences_style(self.dark))
        width, height = desktop_size(parent)
        short = height < 468
        self.resize(min(900, width), min(660, height))
        self.setMinimumSize(min(720, width), min(468, height))
        self.rows = {}
        self.descriptions = {}
        self.folds = {}
        self.details = {}
        self.order = (0, 4, 1, 2, 3, 5, 6, 7)
        frame = layout(self, vertical=False, gap=0)
        rail = panel("rail")
        rail.setFixedWidth(202)
        if short:
            rail.setStyleSheet("QPushButton#nav {padding: 3px 11px;}")
        side = layout(rail, pad=8 if short else 13, gap=1 if short else 3)
        brand = QWidget()
        logo_row = layout(brand, vertical=False, gap=9)
        logo_row.setContentsMargins(11, 3 if short else 10, 0, 6 if short else 18)
        logo_row.addWidget(brand_label(self.dark))
        logo_row.addStretch()
        side.addWidget(brand)
        frame.addWidget(rail)
        main = layout(gap=0)
        frame.addLayout(main, 1)
        self.pages = QStackedWidget()
        main.addWidget(self.pages, 1)
        sections = [
            ("Основные", "General", "general", self.general),
            ("Звук", "Audio", "mic", self.sound),
            ("Диктовка", "Dictation", "wave", self.asr),
            ("Текст", "Text", "pen", self.editor),
            ("Клавиши", "Shortcuts", "keys", self.keys),
            ("Виджет", "Widget", "appearance", self.look),
            ("Приватность", "Privacy", "privacy", self.privacy),
            ("Обновления", "Updates", "updates", self.updates),
        ]
        self.tabs = [None] * len(sections)
        for i in self.order:
            ru, en, icon, _ = sections[i]
            if i == 6:
                side.addSpacing(2 if short else 8)
                side.addWidget(panel("line"))
                side.addSpacing(2 if short else 8)
            b = button("  " + self.t(ru, en), lambda i=i: self.select(i), "nav")
            b.setIcon(glyph(icon, self.dark))
            b.setIconSize(QSize(18, 18))
            b.setAccessibleName(self.t(ru, en))
            b.setCheckable(True)
            b.setAutoDefault(False)
            b.installEventFilter(self)
            side.addWidget(b)
            self.tabs[i] = b
        side.addStretch()
        for i, (ru, en, _, build) in enumerate(sections):
            self.section = i
            area, self.page = scroll()
            area.setFocusPolicy(Qt.NoFocus)
            if width < 740 or short:
                self.page.setContentsMargins(18, 14, 18, 14)
            else:
                self.page.setContentsMargins(30, 25, 30, 20)
            self.page.setSpacing(0)
            self.page.addWidget(label(self.t(ru, en), "title"))
            self.page.addSpacing(15)
            self.pages.addWidget(area)
            self.box = self.page
            build()
            self.page.addStretch()
        self.select(section)
        self.savebtn = button(self.t("Сохранить", "Save"), self.save, "primary")
        self.savebtn.setToolTip(self.t("Сохранить", "Save") + "  Ctrl+S")
        self.cancelbtn = button(self.t("Отмена", "Cancel"), self.reject)
        self.savebtn.setMinimumWidth(94)
        self.cancelbtn.setMinimumWidth(84)
        footer = panel("footer")
        actions = layout(footer, pad=0)
        if width < 740 or short:
            actions.setContentsMargins(18, 8, 18, 8)
        else:
            actions.setContentsMargins(30, 12, 30, 12)
        self.dirty = label("", "muted", True)
        actions.addLayout(row((self.dirty, 1), self.cancelbtn, self.savebtn))
        main.addWidget(footer)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)
        QShortcut(QKeySequence.Save, self, activated=self.savebtn.click)
        self.progress.connect(lambda n: self.info.setText(
            self.t("Проверка файлов…", "Checking files…") if n == 100 else f"{n}%"
        ))

        self.completed.connect(self.downloaded)
        self.tested.connect(self.test_result)
        if hasattr(parent, "suspending"):
            parent.suspending.connect(self.cancel_test)
        if hasattr(parent, "stopping"):
            parent.stopping.connect(self.stop_workers)
        if hasattr(parent, "model_issue_changed"):
            parent.model_issue_changed.connect(self.model_health)
        self.measured.connect(self.show_advice)
        self.meter = QTimer(self)
        self.meter.timeout.connect(self.show_level)
        self.model_edited = False
        self.controls["model"].currentIndexChanged.connect(self.select_model)
        self.controls["model"].activated.connect(self.select_model)
        self.controls["device"].currentIndexChanged.connect(self.update_model)
        self.controls["power"].currentIndexChanged.connect(self.update_model)
        self.controls["engine"].currentIndexChanged.connect(self.update_model)
        self.controls["language"].currentIndexChanged.connect(self.update_model)
        self.controls["local"].toggled.connect(self.limit_network)
        self.limit_network(self.cfg["local"])
        self.update_model()

        self.controls["edit"].currentIndexChanged.connect(self.update_editor)
        self.controls["context"].toggled.connect(self.update_editor)
        self.update_editor()
        self.initial = self.values()
        for w in (*self.controls.values(), self.secret, self.forget):
            if isinstance(w, QCheckBox):
                w.toggled.connect(self.sync_dirty)
            elif isinstance(w, QComboBox):
                w.currentIndexChanged.connect(self.sync_dirty)
            elif isinstance(w, QSpinBox):
                w.valueChanged.connect(self.sync_dirty)
            elif isinstance(w, (QPlainTextEdit, QLineEdit)):
                w.textChanged.connect(self.sync_dirty)

    def t(self, ru, en):
        return ru if self.cfg["ui"] == "ru" else en

    def select(self, i):
        self.stop_recording()
        if i != 1:
            self.cancel_test()
        for j, b in enumerate(self.tabs):
            b.setChecked(i == j)
            b.setFocusPolicy(Qt.StrongFocus if i == j else Qt.ClickFocus)
        self.pages.setCurrentIndex(i)
        self.tabs[i].setFocus()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.KeyPress and obj in self.tabs:
            step = {Qt.Key_Up: -1, Qt.Key_Down: 1}.get(event.key())
            if step:
                pos = self.order.index(self.tabs.index(obj))
                self.select(self.order[(pos + step) % len(self.order)])
                return True
        return super().eventFilter(obj, event)

    def sync_dirty(self):
        changed = (
            self.values() != self.initial or self.forget.isChecked() or bool(self.secret.text())
        )
        self.dirty.setText(self.t("Есть изменения", "Unsaved changes") if changed else "")

    def group(self, ru, en):
        self.page.addSpacing(18)
        title = label(self.t(ru, en), "group")
        self.page.addWidget(title)
        self.page.addSpacing(3)
        self.box = self.page
        return title

    def advanced(self, ru="Дополнительно", en="Advanced"):
        i = self.section
        title = self.t(ru, en)
        toggle = button("  " + title, lambda: None, "disclose")
        toggle.setAccessibleName(title)
        toggle.setCheckable(True)
        toggle.setIconSize(QSize(16, 16))
        inner = panel("sectionBody")
        self.page.addSpacing(12)
        self.page.addWidget(toggle)
        self.page.addWidget(inner)
        self.box = layout(inner, gap=0)
        self.folds[i], self.details[i] = toggle, inner

        def reveal():
            if inner.isVisible():
                area = self.pages.widget(i)
                scroll_bar = area.verticalScrollBar()
                # Show the end of short groups, or the start of taller ones.
                top = toggle.y() - 8
                bottom = inner.geometry().bottom() + 6 - area.viewport().height()
                scroll_bar.setValue(max(scroll_bar.value(), min(top, bottom)))

        def show_details(opened):
            toggle.setIcon(glyph("expanded" if opened else "collapsed", self.dark))
            inner.setVisible(opened)
            if opened:
                QTimer.singleShot(0, inner, reveal)

        toggle.toggled.connect(show_details)
        show_details(False)

    def form_row(self, k, title, w, detail=""):
        item = panel("settingRow")
        self.rows[k] = item
        box = layout(item, vertical=False, gap=16)
        box.setContentsMargins(0, 10, 0, 10)
        desc = layout(gap=3)
        caption = label(title, "fieldTitle", True)
        caption.setBuddy(w)
        desc.addWidget(caption)
        hint = label(detail, "muted", True)
        self.descriptions[k] = hint
        hint.setVisible(bool(detail))
        desc.addWidget(hint)
        if detail:
            w.setAccessibleDescription(detail)
        box.addLayout(desc, 1)
        item.setMinimumHeight(54)
        if isinstance(w, QSpinBox):
            w.setButtonSymbols(QSpinBox.NoButtons)
            w.setFixedWidth(80)
            w.setAlignment(Qt.AlignCenter)
            adjust = layout(vertical=False, gap=4)
            for name, action in (("−", w.stepDown), ("+", w.stepUp)):
                control = button(name, action, tip=title + " " + name)
                control.setFixedSize(34, 34)
                adjust.addWidget(control)
            adjust.insertWidget(1, w)
            box.addLayout(adjust)
        elif isinstance(w, ShortcutField):
            box.addLayout(row(w, w.clear_button, gap=6))
        else:
            box.addWidget(w, 0, Qt.AlignRight | Qt.AlignVCenter)
        self.box.addWidget(item)

    def explain(self, key, text):
        hint = self.descriptions[key]
        hint.setText(text)
        hint.setVisible(bool(text))
        self.controls[key].setAccessibleDescription(text)

    def action_line(self, *children):
        line = QWidget()
        bar = row(*children)
        bar.setContentsMargins(0, 9, 0, 8)
        line.setLayout(bar)
        self.box.addWidget(line)
        return line

    def release_source(self):
        from channel import SOURCE

        return self.controls["update_source"].text().strip() or SOURCE

    def updates(self):
        import channel
        import updates

        self.check_update = button(
            self.t("Проверить сейчас", "Check now"),
            lambda: self.owner.check_release(self.release_source(), self),
        )
        self.action_line(label("SayGoose " + updates.VERSION, "headline"), None, self.check_update)
        self.update_status = StatusLabel(getattr(self.owner, "update_notice", ""))
        self.box.addWidget(self.update_status)
        check = self.field(
            "updates",
            "Проверять автоматически",
            "Check automatically",
            detail=self.t(
                "При запуске и раз в сутки. Диктовки не отправляются.",
                "At startup and daily. No dictations are sent.",
            ),
        )
        self.field(
            "auto_apply",
            "Устанавливать при выходе",
            "Install on quit",
            detail=self.t("Загружать обновления в фоне.", "Download updates in the background."),
        )
        self.rows["auto_apply"].setVisible(updates.INSTALLED and check.isChecked())
        check.toggled.connect(
            lambda on: self.rows["auto_apply"].setVisible(on and updates.INSTALLED)
        )
        if not updates.INSTALLED:
            self.page.addSpacing(12)
            self.note(
                "В версии для разработки доступна только проверка обновлений.",
                "This development copy can check for updates only.",
            )
        previous = updates.rollback_version() if updates.INSTALLED else None
        if previous:
            self.restore_button = button(
                self.t(f"Вернуться к версии {previous}", f"Restore version {previous}"),
                lambda: self.owner.restore_previous(self, previous),
            )
        self.advanced()
        if previous:
            self.action_line(self.restore_button, None)
        self.field(
            "update_source",
            "Источник обновлений",
            "Update source",
            detail=self.t(
                "Папка или HTTPS. Пустое поле оставляет GitHub.",
                "Folder or HTTPS URL. Leave blank for GitHub.",
            ),
        )
        field = self.controls["update_source"]
        if field.text() == channel.SOURCE:
            field.clear()
        field.setPlaceholderText(self.t("GitHub · по умолчанию", "GitHub · default"))
        if updates.INSTALLED:
            if (channel.BASE / "flow.files").is_file():
                self.action_line(
                    button(self.t("Приложения Windows", "Windows apps"), self.open_apps), None
                )
                self.note(
                    "Для удаления выйдите из SayGoose через трей и выберите SayGoose в списке приложений.",
                    "To uninstall, quit SayGoose from the tray and select SayGoose in Windows Apps.",
                )
            else:
                self.note(
                    "Для удаления через Windows установите SayGoose поверх текущей версии.",
                    "Run the SayGoose installer once to enable Windows uninstall.",
                )

    def open_apps(self):
        import os

        try:
            os.startfile("ms-settings:appsfeatures")
        except OSError:
            self.update_status.setText(
                self.t("Откройте настройки Windows.", "Open Windows Settings.")
            )

    def note(self, ru, en):
        self.box.addWidget(label(self.t(ru, en), "muted", True))

    def field(self, k, ru, en, options=None, detail=""):
        value = self.cfg[k]
        title = self.t(ru, en)
        if isinstance(value, bool):
            w = Switch(title)
            w.setChecked(value)
            self.form_row(k, title, w, detail)
        else:
            if isinstance(options, dict):
                w = Choice()
                for key, name in options.items():
                    w.addItem(name, key)
                if w.findData(value) < 0:
                    w.addItem(value, value)
                w.setCurrentIndex(w.findData(value))
                w.setFixedWidth(236)
                w.setToolTip(safe_tip(w.currentText()))
                w.currentTextChanged.connect(lambda text: w.setToolTip(safe_tip(text)))
            elif isinstance(value, int):
                w = NumberField()
                w.setRange(*options)
                w.setValue(value)
            elif options == "memo":
                self.box.addWidget(label(title))
                w = QPlainTextEdit(value)
                w.setAccessibleName(title)
                w.setTabChangesFocus(True)
                w.setMinimumHeight(78)
                self.box.addWidget(w)
                self.controls[k] = w
                return w
            else:
                w = QLineEdit(value)
                w.setFixedWidth(236)
            if isinstance(w, QSpinBox):
                if k in ("gain", "size", "vad", "reduction"):
                    w.setSuffix(" %")
                elif k == "days":
                    w.setSpecialValueText(self.t("Всегда", "Forever"))
            w.setAccessibleName(title)
            self.form_row(k, title, w, detail)
        self.controls[k] = w
        return w

    def general(self):
        self.field(
            "ui", "Язык интерфейса", "Interface language", {"en": "English", "ru": "Русский"}
        )
        self.field(
            "theme",
            "Тема",
            "Theme",
            dict(
                system=self.t("Как в Windows", "Match Windows"),
                light=self.t("Светлая", "Light"),
                dark=self.t("Тёмная", "Dark"),
            ),
        )
        self.group("Запуск и работа в фоне", "Startup and background")
        self.field("startup", "Запускать при входе в Windows", "Start SayGoose when I sign in")
        self.field(
            "background",
            "Оставлять SayGoose в трее",
            "Keep SayGoose in the system tray",
            detail=self.t(
                "После закрытия окна можно продолжать диктовать.",
                "Keep dictating after closing the window.",
            ),
        )
        self.advanced()
        self.field(
            "game",
            "Игровой режим",
            "Game mode",
            detail=self.t(
                "Меньше анимаций и расхода памяти. Следующая диктовка может начаться медленнее.",
                "Reduce animation and memory use. The next dictation may start more slowly.",
            ),
        )
        self.field(
            "baseline",
            "Скорость печати, слов/мин",
            "Typing speed, words/min",
            (1, 300),
            self.t("Для оценки сэкономленного времени.", "Used to estimate time saved."),
        )

    def microphone_choices(self, devices, selected):
        items = {"": self.t("По умолчанию", "Default"), **{d: d for d in devices}}
        if selected not in items:
            items[selected] = self.t("Недоступен · ", "Unavailable · ") + selected
        return items

    def microphone_changed(self):
        self.test_label.clear()
        self.test_hint.show()
        selected = self.controls["mic"].currentData()
        missing = bool(selected and selected not in self.devices)
        self.test_button.setEnabled(not missing)
        names = getattr(self.devices, "duplicates", ())
        old_name, _, old_index = (selected or "").rpartition(" · #")
        ambiguous = getattr(self.devices, "ambiguous", False)
        if ambiguous and (not missing or selected in names or (old_index.isdigit() and old_name in names)):
            self.device_note.setText(self.t(
                "Входы с одинаковым именем скрыты. Переименуйте их в Windows и обновите список "
                "или выберите системный микрофон.",
                "Inputs with duplicate names are hidden. Rename them in Windows and refresh "
                "the list, or select the system default.",
            ))
        elif microphone_available(self.devices, selected):
            self.device_note.clear()
        else:
            self.device_note.setText(self.t(
                "Микрофон недоступен. Подключите его и обновите список.",
                "Microphone unavailable. Connect it, then refresh the device list.",
            ))

        reason = self.device_note.text() if missing else ""
        self.test_button.setToolTip(reason)
        self.test_button.setAccessibleDescription(reason)

    def refresh_inputs(self):
        if self.check:
            return
        self.test_label.clear()
        mic = self.controls["mic"]
        selected = mic.currentData()
        try:
            devices = audio.refresh_devices()
        except BlockingIOError:
            self.device_note.setText(
                self.t("Микрофон занят. Повторите позже.", "Microphone busy. Try again.")
            )
            return
        except Exception:
            self.device_note.setText(
                self.t("Не удалось обновить список.", "Could not refresh devices.")
            )
            return
        self.devices = devices
        with QSignalBlocker(mic):
            mic.clear()
            for value, name in self.microphone_choices(devices, selected).items():
                mic.addItem(name, value)
            mic.setCurrentIndex(mic.findData(selected))
        mic.setToolTip(safe_tip(mic.currentText()))
        self.microphone_changed()
        if not self.device_note.text():
            self.device_note.setText(self.t("Список обновлён", "List refreshed"))

    def sound(self):
        try:
            devices = audio.devices()
        except Exception:
            devices = {}
        mic = self.field(
            "mic", "Микрофон", "Microphone", self.microphone_choices(devices, self.cfg["mic"])
        )
        self.refresh_button = button(
            self.t("Обновить список", "Refresh devices"), self.refresh_inputs, "flat"
        )
        self.device_note = StatusLabel()
        self.devices = devices
        self.test_button = button(self.t("Проверить микрофон", "Test microphone"), self.test)
        self.action_line(self.test_button, None, self.refresh_button)
        self.level = QProgressBar()
        self.level.setAccessibleName(self.t("Уровень микрофона", "Microphone level"))
        self.level.setTextVisible(False)
        self.level.setValue(0)
        self.box.addWidget(self.level)
        self.test_label = StatusLabel()
        self.test_label.setObjectName("fieldTitle")
        mic.currentIndexChanged.connect(self.microphone_changed)
        self.test_hint = label(
            self.t(
                "Проверка длится 5 секунд. Запись не сохраняется.",
                "The five-second test isn’t saved.",
            ),
            "muted",
            True,
        )
        self.box.addSpacing(6)
        for w in (self.test_hint, self.test_label, self.device_note):
            self.box.addWidget(w)
        self.microphone_changed()
        self.group("Звук других приложений", "Other apps")
        duck = self.field("duck", "Приглушать звук при диктовке", "Lower volume while dictating")
        self.field("reduction", "Снизить громкость на", "Reduce volume by", (10, 90))
        duck.toggled.connect(self.rows["reduction"].setVisible)
        self.rows["reduction"].setVisible(duck.isChecked())
        self.advanced("Настройки микрофона", "Advanced microphone settings")
        self.field("noise", "Подавление шума", "Noise suppression")
        self.field("gain", "Усиление микрофона", "Microphone gain", (10, 300))
        self.field(
            "vad",
            "Порог речи",
            "Speech threshold",
            (5, 95),
            self.t(
                "Уменьшите, если пропадают тихие слова.", "Lower this if quiet words are missed."
            ),
        )
        self.permissions = button(
            self.t("Доступ к микрофону в Windows", "Windows microphone permissions"),
            self.open_privacy,
            "flat",
        )
        self.action_line(self.permissions, None)

    def cancel_test(self):
        if self.check:
            self.discard_test = True
            self.check.finish(True)
            self.test_result("")

    def test(self):
        if self.check:
            self.cancel_test()
            return
        selected = self.controls["mic"].currentData()
        if selected and selected not in self.devices:
            # Keep the more specific duplicate/disconnected-device explanation.
            self.microphone_changed()
            return
        self.discard_test = False
        self.refresh_button.setEnabled(False)
        self.controls["mic"].setEnabled(False)
        c = self.check = audio.Capture(self.values())
        c.limit_start()
        self.test_button.setText(self.t("Стоп", "Stop"))
        self.meter.start(40)
        self.test_hint.show()
        self.test_label.clear()
        self.device_note.clear()
        signal = self.t("Есть сигнал", "Signal detected")
        quiet = self.t("Сигнала нет", "No signal")
        error = self.t("Микрофон недоступен", "Microphone unavailable")
        stop, tested = self.stop, self.tested

        def run():
            peak = 0
            try:
                for i, x in enumerate(c.stream()):
                    peak = max(peak, c.meter)
                    if i >= 249:
                        break
                msg = signal if peak > 0.0001 else quiet
            except Exception:
                msg = error
            if not stop.is_set():
                try:
                    tested.emit(msg, c)
                except RuntimeError:
                    pass  # The dialog closed while the driver was stopping.

        try:
            threading.Thread(target=run, daemon=True).start()
        except (RuntimeError, OSError):
            self.test_result(error)

    def show_level(self):
        c = self.check
        if not c:
            return
        # A test normally ends after five seconds of frames. A stuck driver
        # must not leave the selector locked after Stop, sleep or a lost stream.
        if (c.late_start() or c.missing_frames()
                or (c.first is not None and time.perf_counter() - c.first > 6)):
            c.finish(True)
            self.test_result(self.t("Микрофон недоступен", "Microphone unavailable"), c)
            return
        self.level.setValue(min(100, int(300 * np.sqrt(c.meter))))

    def test_result(self, msg, capture=None):
        if capture is not None and capture is not self.check:
            return
        self.check = None
        self.meter.stop()
        self.level.setValue(0)
        self.refresh_button.setEnabled(True)
        self.controls["mic"].setEnabled(True)
        self.test_label.setText("" if self.discard_test else msg)
        self.test_hint.setVisible(self.discard_test or not msg)
        self.test_button.setText(self.t("Проверить микрофон", "Test microphone"))
        if self.discard_test:
            return
        if msg == self.t("Микрофон недоступен", "Microphone unavailable"):
            self.device_note.setText(self.t(
                "Проверьте подключение и разрешение на доступ к микрофону в Windows.",
                "Check the connection and microphone permissions in Windows.",
            ))
        elif msg == self.t("Сигнала нет", "No signal"):
            self.device_note.setText(self.t(
                "Проверьте, не выключен ли звук, или выберите другой микрофон.",
                "Check the mute switch or try another microphone.",
            ))

    def measure_pc(self):
        self.advice_button.setEnabled(False)
        self.advice_label.setText(self.t("Проверяем память…", "Checking memory…"))
        self.advice_apply.hide()
        self.measuring = True
        stop, measured = self.stop, self.measured

        def run():
            try:
                result = models.available_memory()
            except Exception:
                result = None
            if not stop.is_set():
                try:
                    measured.emit(result)
                except RuntimeError:
                    pass  # The dialog closed while the driver was responding.

        try:
            threading.Thread(target=run, daemon=True).start()
        except (RuntimeError, OSError):
            self.show_advice(None)

    def show_advice(self, memory):
        if self.stop.is_set():
            return
        self.measuring = False
        self.update_model()
        if self.controls["engine"].currentData() != "local":
            self.advice_label.setText(self.t(
                "Только установленные модели. Без загрузок.",
                "Installed models only. No downloads.",
            ))
            return
        if not memory:
            self.advice_label.setText(
                self.t("Не удалось проверить память.", "Memory check failed.")
            )
            return
        ram, gpu = memory
        language = self.controls["language"].currentData()
        self.proposal = models.recommend(ram, gpu, language)
        if not self.proposal:
            self.advice_label.setText(
                self.t(
                    "Нет подходящей установленной модели для этого языка и объёма памяти.",
                    "No installed model matches the language and available memory.",
                )
            )
            return
        plan = self.proposal
        names = [models.label(plan["model"])]
        if plan["model"] != models.GIGA:
            names.append("CUDA · Auto" if plan["device"] == "auto" else "CPU")
            names.append(
                self.controls["profile"].itemText(
                    self.controls["profile"].findData(plan["profile"])
                )
            )
        else:
            names.append(self.t("CPU · русский", "CPU · Russian"))
        power = self.controls["power"].itemText(self.controls["power"].findData(plan["power"]))
        if power not in names:
            names.append(power)
        free = self.t(f"Свободно {ram / 1024:.1f} ГБ ОЗУ", f"{ram / 1024:.1f} GB RAM free")
        if gpu:
            free += self.t(f" · {gpu / 1024:.1f} ГБ видеопамяти", f" · {gpu / 1024:.1f} GB VRAM")
        self.advice_label.setText(" · ".join(names) + "\n" + free)
        self.advice_apply.setVisible(self.advice_button.isEnabled())

    def apply_advice(self):
        plan = self.proposal
        if not plan or self.jobs or not models.ready(plan["model"]):
            self.advice_apply.hide()
            self.advice_label.setText(self.t("Повторите подбор.", "Check again."))
            return
        self.model_edited = True
        for key, value in plan.items():
            box = self.controls[key]
            box.setCurrentIndex(box.findData(value))
        self.controls["review"].setChecked(False)
        self.proposal = None
        self.advice_label.setText(
            self.t(
                "Выбор изменён. Чтобы применить его, нажмите «Сохранить».",
                "Choose Save to use the selected settings.",
            )
        )
        self.advice_apply.hide()

    def select_model(self):
        # Activating the displayed fallback explicitly pins it, even at the same index.
        self.model_edited = True
        self.update_model()
        if hasattr(self, "initial"):
            self.sync_dirty()

    def asr(self):
        self.field(
            "engine",
            "Обработка речи",
            "Process speech",
            dict(
                local=self.t("На компьютере", "On this PC"),
                openai=self.t("OpenAI · Облако", "OpenAI · Cloud"),
            ),
        )
        self.field(
            "language",
            "Язык диктовки",
            "Spoken language",
            {
                "auto": self.t("Авто · без перевода", "Auto · no translation"),
                "en": "English",
                "ru": self.t("Русский", "Russian"),
            },
        )
        self.field(
            "mixed",
            "Определять язык после паузы",
            "Detect language after pauses",
            detail=self.t(
                "Для смены языка во время диктовки.", "For switching languages as you speak."
            ),
        )
        self.field(
            "model",
            "Модель распознавания",
            "Speech model",
            {k: models.label(k) for k in ("turbo", "small", "tiny", models.GIGA, "large-v3")},
        )
        self.cpu_note = label("", "muted", True)
        self.info = label("", "muted", True)
        self.loadbtn = button(self.t("Загрузить", "Download"), self.load)
        self.removebtn = button(self.t("Удалить", "Remove"), self.remove)
        self.model_actions = self.action_line((self.info, 1), self.loadbtn, self.removebtn)
        self.field(
            "cloud_model",
            "Модель OpenAI",
            "OpenAI model",
            {k: k for k in ("gpt-4o-transcribe", "gpt-4o-mini-transcribe", "whisper-1")},
            self.t(
                "Аудио передаётся в OpenAI. Действуют тарифы API.",
                "Audio goes to OpenAI. API charges apply.",
            ),
        )
        self.proposal = None
        self.measuring = False
        self.advice_button = button(self.t("Подобрать для ПК", "Check my PC"), self.measure_pc)
        self.advice_apply = button(self.t("Применить", "Apply"), self.apply_advice, "primary")
        self.advice_apply.hide()
        self.advice_actions = self.action_line(self.advice_button, None, self.advice_apply)
        self.advice_label = label(
            self.t(
                "Только установленные модели. Без загрузок.", "Installed models only. No downloads."
            ),
            "muted",
            True,
        )
        self.box.addWidget(self.advice_label)
        self.advanced()
        self.field(
            "power",
            "Использование памяти",
            "Memory use",
            dict(
                eco=self.t("Экономия · русский", "Economy · Russian"),
                balanced=self.t("Баланс", "Balanced"),
                ready=self.t("Всегда готов", "Always ready"),
            ),
        )
        self.power_note = self.descriptions["power"]
        self.power_note.show()
        self.field(
            "device",
            "Ускорение",
            "Hardware",
            dict(auto=self.t("Автоматически", "Automatic"), cuda="NVIDIA CUDA", cpu="CPU"),
        )
        self.box.addWidget(self.cpu_note)
        self.field(
            "profile",
            "Скорость и точность",
            "Speed and accuracy",
            dict(
                fast=self.t("Скорость", "Faster"),
                balanced=self.t("Баланс", "Balanced"),
                accuracy=self.t("Точность", "More accurate"),
            ),
        )
        self.field("review", "Проверять смешение алфавитов", "Check mixed alphabets")
        self.review_note = label(
            self.t(
                "Проверка через Whisper Turbo требует обеих моделей и больше времени.",
                "A second pass takes longer and needs Whisper Turbo installed.",
            ),
            "muted",
            True,
        )
        self.box.addWidget(self.review_note)

    def limit_network(self, local):
        for key in ("engine", "edit"):
            box = self.controls[key]
            index = box.findData("openai")
            if local and box.currentIndex() == index:
                box.setCurrentIndex(box.findData("local" if key == "engine" else "rules"))
            box.model().item(index).setEnabled(not local)
            box.view().setRowHidden(index, local)
        self.controls["chat_model"].setEnabled(not local)
        self.controls["prompt"].setEnabled(not local)
        self.update_model()

    def model_health(self):
        if not self.jobs:
            self.update_model()

    def update_model(self):
        box = self.controls["model"]
        engine = self.controls["engine"].currentData()
        local = engine == "local"
        second = self.controls["review"]
        mode = self.controls["power"].currentData()
        eco = mode == "eco" and local
        device = self.controls["device"].currentData()
        preferred = box.currentData() if self.model_edited else self.cfg["model"]
        active = effective(
            dict(self.cfg, engine=engine, power=mode, device=device, model=preferred)
        )
        fallback = not eco and active["model"] != preferred
        # The model picker doubles as a download list. Keep deliberate selections
        # visible, but open it on the same model the home screen reports.
        if not self.model_edited:
            displayed = active["model"] if fallback else preferred
            with QSignalBlocker(box):
                box.setCurrentIndex(box.findData(displayed))
            box.setToolTip(safe_tip(box.currentText()))
        name = box.currentData()
        installed = models.ready(name)
        self.power_note.setText(
            dict(
                eco=self.t(
                    "GigaAM на CPU для русской речи. Модель выгружается через 30 секунд без диктовки.",
                    "GigaAM on CPU for Russian. Sleeps after 30 seconds idle.",
                ),
                balanced=self.t(
                    "Освобождает память через 5 минут без диктовки.",
                    "Releases memory after five minutes idle.",
                ),
                ready=self.t(
                    "Модель остаётся в памяти для быстрого старта.",
                    "Keeps the model in memory for faster starts.",
                ),
            )[mode]
            if local
            else self.t("Используется облако.", "Using cloud recognition.")
        )
        self.controls["power"].setEnabled(local)
        self.advice_actions.setVisible(local)
        self.advice_label.setVisible(local)
        self.advice_button.setEnabled(local and not self.measuring and not self.jobs)
        if self.proposal:
            self.proposal = None
            self.advice_apply.hide()
            self.advice_label.setText(
                self.t(
                    "Только установленные модели. Без загрузок.",
                    "Installed models only. No downloads.",
                )
            )

        note = ""
        if fallback:
            running = models.label(active["model"])
            saved = models.label(preferred)
            note = self.t(
                f"{saved} не установлена. Пока используется {running} на CPU.",
                f"{saved} is missing. SayGoose is using {running} on CPU.",
            )
        elif name in ("turbo", "large-v3") and active["device"] == "cpu":
            note = self.t(
                "На CPU распознавание может занять несколько секунд. Для ускорения на совместимой NVIDIA добавьте CUDA через установщик.",
                "Recognition may take several seconds on CPU. For faster results on a compatible NVIDIA card, add CUDA through setup.",
            )
        elif device == "cuda" and not models.cuda_installed():
            note = self.t(
                "CUDA не установлена. SayGoose использует CPU.",
                "CUDA is not installed. SayGoose will use the CPU.",
            )
        self.cpu_note.setText(note)
        self.cpu_note.setVisible(local and not eco and name != models.GIGA and bool(note))
        self.rows["review"].setVisible(local and name == models.GIGA and not eco)
        second.setVisible(local and name == models.GIGA and not eco)
        self.review_note.setVisible(local and name == models.GIGA and not eco)
        second.setEnabled(models.ready("turbo"))
        self.controls["cloud_model"].setEnabled(not local)
        for k in ("device", "profile"):
            self.controls[k].setEnabled(local and name != models.GIGA and not eco)
        fixed_model = local and (eco or name == models.GIGA)
        self.controls["language"].setEnabled(not fixed_model)
        self.rows["language"].setVisible(not fixed_model)
        auto = self.controls["language"].currentData() == "auto"
        self.controls["mixed"].setEnabled(local and (fixed_model or auto))
        self.rows["engine"].setVisible(not self.controls["local"].isChecked())
        self.rows["model"].setVisible(local)
        self.model_actions.setVisible(local)
        self.rows["cloud_model"].setVisible(not local)
        self.folds[2].setVisible(local)
        self.details[2].setVisible(local and self.folds[2].isChecked())
        self.rows["mixed"].setVisible(local and (fixed_model or auto))
        for key in ("device", "profile"):
            self.rows[key].setVisible(not fixed_model)
        hints = {
            "turbo": self.t(
                "Точная диктовка на разных языках.", "Accurate multilingual dictation."
            ),
            "small": self.t(
                "Для компьютеров с небольшим объёмом памяти.", "For PCs with limited memory."
            ),
            "tiny": self.t("Быстрее, но чаще ошибается.", "Fast, with more transcription errors."),
            models.GIGA: self.t("Для русской речи.", "For Russian speech."),
            "large-v3": self.t(
                "Высокая точность. Требует больше памяти.", "High accuracy. Uses more memory."
            ),
        }
        self.explain(
            "model",
            self.t(
                "Экономия использует GigaAM. Этот выбор действует в других режимах.",
                "Economy uses GigaAM. Your choice applies to other modes.",
            )
            if eco
            else note
            if fallback
            else hints.get(name, ""),
        )
        # File presence is deliberately cheap. A failed initialization is
        # sufficient reason to offer an explicit, verified replacement.
        repair = installed and name == getattr(self.owner, "failed_model", None) and name not in self.reloaded
        if repair:
            self.info.setText(self.t("Сбой запуска · нужен интернет", "Couldn't start · internet needed"))
            self.loadbtn.setText(self.t("Загрузить заново", "Download again"))
            self.loadbtn.setToolTip(self.t(
                "Повторно скачать модель целиком. Проверьте подключение и свободное место.",
                "Download the full model again. Check your connection and free space.",
            ))
        else:
            self.info.setText(
                self.t("Установлена на компьютере", "Installed on this PC")
                if installed
                else self.t("Для загрузки нужен интернет", "Internet needed to download")
            )
            self.loadbtn.setText(self.t("Загрузить", "Download"))
            self.loadbtn.setToolTip("")
        self.loadbtn.setVisible(not installed or repair)
        self.loadbtn.setEnabled((not installed or repair) and not self.jobs)
        required = name == "turbo" and self.cfg["model"] == models.GIGA and self.cfg["review"]
        required = required or (name == models.GIGA and (eco or self.cfg["power"] == "eco"))
        required = required or name == models.cpu_fallback(self.cfg["model"], self.cfg["device"])
        self.removebtn.setEnabled(installed and name != self.cfg["model"] and not required)
        self.removebtn.setVisible(self.removebtn.isEnabled() and not self.jobs)

    def load(self):
        if self.jobs or self.stop.is_set():
            return
        name = self.controls["model"].currentData()
        self.jobs.add(name)
        self.update_model()
        self.controls["model"].setEnabled(False)
        self.loadbtn.setEnabled(False)
        self.savebtn.setEnabled(False)
        self.info.setText("0%")

        progress, completed, stop = self.progress, self.completed, self.stop

        def run():
            error = ""
            try:
                models.download(name, progress.emit, stop)
            except OSError as e:
                import errno
                error = ("ModelSpaceError" if e.errno == errno.ENOSPC
                         or getattr(e, "winerror", None) in (39, 112) else type(e).__name__)
            except Exception as e:
                error = type(e).__name__
            if not stop.is_set():
                try:
                    completed.emit(error)
                except RuntimeError:
                    pass  # The dialog closed before the last signal.

        try:
            threading.Thread(target=run, daemon=True).start()
        except (RuntimeError, OSError):
            self.downloaded("busy")

    def downloaded(self, error):
        if not error:
            self.reloaded.update(self.jobs)
        self.jobs.clear()
        self.controls["model"].setEnabled(True)
        self.savebtn.setEnabled(True)
        self.update_model()
        if error == "busy":
            self.info.setText(self.t(
                "Не удалось начать загрузку. Повторите позже.",
                "Could not start the download. Try again later.",
            ))
        elif error == "ModelSpaceError":
            self.info.setText(self.t(
                "Не хватает места на диске. Освободите место и повторите загрузку.",
                "Not enough disk space. Free up space and try again.",
            ))
        elif error == "PermissionError":
            self.info.setText(self.t(
                "Нет доступа к папке модели. Проверьте права на запись и повторите.",
                "Cannot write to the model folder. Check permissions and try again.",
            ))
        elif error:
            self.info.setText(
                self.t(
                    "Не удалось загрузить. Проверьте подключение и место на диске.",
                    "Download failed. Check your connection and free disk space.",
                )
            )

    def remove(self):
        name = self.controls["model"].currentData()
        if (self.jobs or not self.removebtn.isEnabled() or name == self.cfg["model"]
                or name not in models.REPOS):
            return
        title = models.label(name)
        if QMessageBox.question(
            self, "SayGoose", self.t(f"Удалить модель {title}?", f"Remove model {title}?"),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        ) != QMessageBox.Yes:
            return
        try:
            models.remove(name)
        except OSError:
            self.update_model()
            self.info.setText(self.t(
                "Не удалось удалить все файлы модели. Закройте использующие её программы и повторите.",
                "Could not remove all model files. Close any apps using this model and try again.",
            ))
            return
        self.update_model()

    def editor(self):
        self.field(
            "edit",
            "Форматирование",
            "Formatting",
            dict(
                off=self.t("Выкл.", "Off"),
                rules=self.t("Локальные правила", "Local rules"),
                openai="OpenAI",
            ),
        )
        self.field(
            "first_case",
            "Первая буква диктовки",
            "First letter of dictation",
            dict(
                upper=self.t("А · Заглавная", "A · Uppercase"),
                lower=self.t("а · Строчная", "a · Lowercase"),
            ),
            detail=self.t(
                "Кроме кода, шаблонов и дословного ввода.",
                "Except for code, snippets and verbatim text.",
            ),
        )
        self.field(
            "style",
            "Стиль",
            "Style",
            dict(
                natural=self.t("По контексту", "Automatic"),
                chat=self.t("Переписка", "Chat"),
                mail=self.t("Письмо", "Email"),
                code=self.t("Код", "Code"),
                document=self.t("Документ", "Document"),
                prompt=self.t("Промт", "Prompt"),
            ),
        )
        self.styles = dict(self.cfg.get("styles", {}))
        self.formats = dict(self.cfg.get("formats", {}))
        self.rules = json.loads(self.cfg["rules"] or "{}")
        self.profiles = button("", self.open_profile)
        self.update_profiles()
        self.profile_title = self.group("Для отдельных приложений", "Per-app formatting")
        self.context_link = button(
            self.t("Перейти в «Приватность»", "Open Privacy"), self.open_context, "flat"
        )
        self.profile_area = self.action_line(self.profiles, None, self.context_link)
        self.profile_hint = label(
            self.t(
                "Чтобы правила работали, включите учёт активного приложения.",
                "Enable app context in Privacy to use these rules.",
            ),
            "muted",
            True,
        )
        self.page.addWidget(self.profile_hint)
        self.cloud_editor = QWidget()
        self.page.addWidget(self.cloud_editor)
        self.box = layout(self.cloud_editor, gap=8)
        self.field("chat_model", "Модель OpenAI", "OpenAI model")
        self.field("prompt", "Инструкции для OpenAI", "OpenAI instructions", "memo")
        self.note(
            "Текст и инструкции отправляются в OpenAI.", "Text and instructions are sent to OpenAI."
        )

    def update_editor(self):
        edit = self.controls["edit"].currentData()
        self.rows["first_case"].setVisible(edit != "off")
        self.rows["style"].setVisible(edit != "off")
        self.cloud_editor.setVisible(edit == "openai")
        self.profile_area.setVisible(edit != "off")
        self.profile_title.setVisible(edit != "off")
        needs_context = edit != "off" and not self.controls["context"].isChecked()
        self.context_link.setVisible(needs_context)
        self.profile_hint.setVisible(needs_context)
        self.explain(
            "edit",
            {
                "off": self.t("Без автоматической правки.", "Skip automatic formatting."),
                "rules": self.t(
                    "Расставляет знаки препинания на компьютере.",
                    "Clean up punctuation on this PC.",
                ),
                "openai": self.t("Правка в облаке.", "Edit in the cloud."),
            }[edit],
        )

    def open_context(self):
        self.select(6)
        self.controls["context"].setFocus(Qt.TabFocusReason)

    def update_profiles(self):
        count = len(self.styles.keys() | self.rules.keys() | self.formats.keys())
        self.profiles.setText(
            self.t("Настроить правила", "Edit rules") + (f"  ·  {count}" if count else "")
        )

        if hasattr(self, "initial"):
            self.sync_dirty()

    def open_profile(self):
        dlg = QDialog(self)
        dlg.setWindowTitle(self.t("Правила для приложений", "Application rules"))
        dlg.setMinimumWidth(460)
        height = desktop_size(self.owner)[1]
        if height < 480:
            dlg.resize(480, height)
            actions = layout(dlg, pad=14, gap=8)
            area, form = scroll()
            area.setFocusPolicy(Qt.NoFocus)
            form.setContentsMargins(2, 0, 12, 6)
            form.setSpacing(9)
            actions.addWidget(area, 1)
        else:
            actions = form = layout(dlg, pad=20, gap=9)
        program = Choice()
        program.setAccessibleName(self.t("Программа без .exe", "Application without .exe"))
        form.addWidget(label(program.accessibleName()))
        program.setEditable(True)
        program.lineEdit().setAccessibleName(program.accessibleName())
        known = self.styles.keys() | self.rules.keys() | self.formats.keys()
        program.addItems(sorted(known) + sorted(editing.CONTEXT.keys() - known))
        form.addWidget(program)
        choice = Choice()
        default = self.controls["style"]
        choice.addItem(self.t("Общая настройка", "Use global style"), None)
        for i in range(default.count()):
            choice.addItem(default.itemText(i), default.itemData(i))
        choice.setAccessibleName(self.t("Стиль", "Style"))
        form.addLayout(row(label(choice.accessibleName()), None, choice))
        form.addWidget(label(self.t("Локальные правила", "Local rules"), "group"))
        options = {
            "verbatim": Switch(
                self.t("Только словарь и заготовки", "Dictionary and snippets only")
            ),
            "single": Switch(self.t("Вставлять одной строкой", "Keep on one line")),
            "no_period": Switch(
                self.t("Не добавлять точку в конце", "Skip automatic final period")
            ),
        }
        for option in options.values():
            caption = label(option.accessibleName(), "", True)
            caption.setBuddy(option)
            form.addLayout(row((caption, 1), option))
        for key in ("single", "no_period"):
            options["verbatim"].toggled.connect(options[key].setDisabled)
        instructions = QPlainTextEdit(dlg)
        instructions.setFixedHeight(74)
        if self.controls["local"].isChecked():
            instructions.hide()
        else:
            instructions.setAccessibleName(self.t("Инструкции для OpenAI", "OpenAI instructions"))
            instructions.setTabChangesFocus(True)
            form.addWidget(label(instructions.accessibleName()))
            form.addWidget(instructions)
        if not self.controls["context"].isChecked():
            form.addWidget(
                label(
                    self.t(
                        "Чтобы применить профиль, включите учёт программы в разделе «Приватность».",
                        "To use this profile, enable app context in Privacy.",
                    ),
                    "muted",
                    True,
                )
            )

        def app_name():
            return program.currentText().strip().casefold().removesuffix(".exe")

        def save(clear=False):
            name = app_name()
            if not name:
                return
            for values, value in [
                (self.styles, choice.currentData()),
                (
                    self.formats,
                    [key for key, box in options.items() if box.isChecked() and box.isEnabled()],
                ),
                (self.rules, editor_text(instructions, self.rules.get(name, ""))),
            ]:
                if clear or not value:
                    values.pop(name, None)
                else:
                    values[name] = value
            self.update_profiles()
            dlg.accept()

        remove = button(self.t("Удалить", "Delete"), lambda: save(True))
        apply = button(self.t("Применить", "Apply"), save, "primary")
        apply.setDefault(True)
        actions.addLayout(row(remove, None, button(self.t("Отмена", "Cancel"), dlg.reject), apply))

        def load():
            name = app_name()
            choice.setCurrentIndex(max(0, choice.findData(self.styles.get(name))))
            instructions.setPlainText(self.rules.get(name, ""))
            for key, box in options.items():
                box.setChecked(key in self.formats.get(name, ()))
            remove.setEnabled(name in known)
            apply.setEnabled(bool(name))

        program.currentTextChanged.connect(load)
        load()
        dlg.exec()
        dlg.deleteLater()

    def keys(self):
        self.key_hint = label("", "muted", True)
        self.key_hint.setMinimumHeight(36)
        self.box.addWidget(self.key_hint)
        self.key_titles = {
            "hold": self.t("Удерживать для записи", "Hold to talk"),
            "toggle": self.t("Старт и стоп", "Hands-free"),
            "cancel": self.t("Отмена записи", "Cancel recording"),
            "repeat": self.t("Вставить последний текст", "Paste last text"),
        }
        for action, title in self.key_titles.items():
            field = ShortcutField(self, action, title)
            self.controls[action] = field
            self.form_row(action, title, field)
        self.box.addSpacing(8)
        self.handsfree_tip = label(
            self.t(
                "Нажмите сочетание первой строки дважды для записи без удержания. Ещё одно нажатие завершит диктовку.",
                "Double-tap the Hold to talk shortcut for hands-free recording. Press once more to finish.",
            ),
            "muted",
            True,
        )
        self.page.addWidget(self.handsfree_tip)
        self.reset_button = button(
            self.t("Вернуть стандартные", "Restore defaults"), self.reset_keys
        )
        self.action_line(self.reset_button, None)
        self.show_key_hint()

    def stop_recording(self):
        if self.recorder:
            self.recorder.finish()

    def reset_keys(self):
        self.stop_recording()
        for key in self.key_titles:
            self.controls[key].set_binding(DEFAULTS[key])
        self.show_key_hint()

    def show_key_hint(self):
        invalid = invalid_shortcut({key: self.controls[key].value for key in self.key_titles})
        if invalid:
            self.handsfree_tip.hide()
            title = self.key_titles[invalid]
            self.key_hint.setText(self.t(
                f"Назначьте клавишу для действия «{title}» заново или нажмите ×.",
                f"Choose a new shortcut for “{title}” or click × to clear it.",
            ))
            return
        mask, vk = native.parse(self.controls["hold"].value)
        self.handsfree_tip.setVisible(not vk and mask.bit_count() == 2)
        seen = {}
        for action, title in self.key_titles.items():
            current = self.controls[action].value
            if not current:
                continue
            combo = native.parse(current)
            if combo in seen:
                self.key_hint.setText(
                    self.t(
                        f"Совпадают сочетания для действий «{seen[combo]}» и «{title}».",
                        f"Same shortcut for “{seen[combo]}” and “{title}”.",
                    )
                )
                return
            seen[combo] = title
        if any(not mask and vk not in (19, 27, *range(112, 136)) for mask, vk in seen):
            hint = self.t(
                "Одиночная клавиша может стать недоступна при наборе в других приложениях. Чтобы убрать её, нажмите ×.",
                "A single key may stop working for typing in other apps. Click × to clear it.",
            )
        elif any(not vk and mask in native.MOD.values() for mask, vk in seen):
            hint = self.t(
                "Для удержания зажмите клавишу отдельно на мгновение. Остальные действия сработают при отпускании. × убирает назначение.",
                "Hold a modifier alone briefly to dictate. Other actions fire on release. Click × to clear.",
            )
        else:
            hint = self.t(
                "Выберите поле и нажмите клавишу или сочетание. Крестик убирает назначение.",
                "Select a field, then press a key or a combination. Click × to clear the shortcut.",
            )
        self.key_hint.setText(hint)

    def look(self):
        self.preview = WidgetPreview(self)
        self.box.addWidget(self.preview)
        self.box.addSpacing(10)
        self.field(
            "position",
            "Положение",
            "Position",
            dict(
                bottom=self.t("Снизу", "Bottom"),
                left=self.t("Слева", "Left"),
                right=self.t("Справа", "Right"),
            ),
        )
        self.field("size", "Размер", "Size", (70, 170))
        self.controls["size"].valueChanged.connect(lambda: self.preview.update())
        self.controls["position"].currentIndexChanged.connect(lambda: self.preview.update())
        goose = self.field("goose", "Показывать гуся", "Show the goose")
        animated = self.field(
            "goose_motion",
            "Анимировать гуся",
            "Animate the goose",
            detail=self.t("Клюв двигается в такт голосу.", "The beak follows your voice."),
        )
        motion = self.field("motion", "Анимации виджета", "Widget animations")

        def update_goose():
            from overlay import reduced_motion

            self.rows["goose_motion"].setVisible(goose.isChecked())
            game = self.controls["game"].isChecked()
            reduced = reduced_motion()
            animated.setEnabled(motion.isChecked() and not game and not reduced)
            if game:
                detail = self.t("В игровом режиме анимации отключены.",
                                "Game mode disables animations.")
            elif reduced:
                detail = self.t("В Windows отключены анимации.",
                                "Windows animations are turned off.")
            elif not motion.isChecked():
                detail = self.t("Сначала включите анимации виджета.",
                                "Turn on widget animations first.")
            else:
                detail = self.t("Клюв двигается в такт голосу.", "The beak follows your voice.")
            self.explain("goose_motion", detail)
            self.preview.gesture_to("idle")

        for control in (goose, animated, motion, self.controls["game"]):
            control.toggled.connect(update_goose)
        update_goose()
        self.field("sounds", "Звуковые уведомления", "Sounds")

    def privacy(self):
        self.field(
            "local",
            "Обрабатывать только на компьютере",
            "Process on this PC only",
            detail=self.t(
                "Запрещает отправку аудио и текста в облако.",
                "Prevent audio and text from being sent to the cloud.",
            ),
        )
        self.field(
            "context",
            "Учитывать активное приложение",
            "Use app context",
            detail=self.t(
                "Использовать имя программы для выбора стиля текста.",
                "Use the app name to choose a writing style.",
            ),
        )
        self.group("История", "History")
        history = self.field(
            "history",
            "Сохранять диктовки",
            "Keep dictation history",
            detail=self.t(
                "Выключение не удалит старые записи. В режиме инкогнито история и облако отключены.",
                "Turning this off keeps existing entries. Incognito disables history and cloud processing.",
            ),
        )
        self.field(
            "days",
            "Срок хранения в днях",
            "Days to keep",
            (0, 3650),
            self.t("0 — без ограничения срока.", "Set to 0 to keep forever."),
        )
        self.field("audio", "Сохранять аудиозаписи", "Include audio recordings")
        for key in ("audio", "days"):
            history.toggled.connect(self.rows[key].setVisible)
            self.rows[key].setVisible(history.isChecked())
        self.clear_button = button(
            self.t("Очистить историю и аудио", "Clear history and audio"), self.owner.clear_history
        )
        self.action_line(self.clear_button, None)
        self.advanced("Ключ OpenAI", "OpenAI key")
        self.note(
            "Ключ хранится в Windows. Оставьте поле пустым, чтобы сохранить текущий ключ.",
            "Stored in Windows Credential Manager. Leave blank to keep your current key.",
        )
        self.secret = QLineEdit()
        self.secret.setAccessibleName(self.t("Ключ API OpenAI", "OpenAI API key"))
        self.secret.setPlaceholderText(self.secret.accessibleName())
        self.secret.setEchoMode(QLineEdit.Password)
        self.box.addSpacing(8)
        self.box.addWidget(self.secret)
        self.forget = Switch(self.t("Удалить ключ при сохранении", "Forget key on save"))
        self.forget.toggled.connect(self.secret.setDisabled)
        self.form_row("forget", self.forget.accessibleName(), self.forget)

    def open_privacy(self):
        import os

        try:
            os.startfile("ms-settings:privacy-microphone")
        except OSError:
            self.device_note.setText(
                self.t(
                    "Откройте настройки микрофона в Windows.",
                    "Open microphone permissions in Windows Settings.",
                )
            )

    def values(self):
        data = dict(
            setup_id=self.cfg["setup_id"],
            styles=self.styles.copy(),
            formats=self.formats.copy(),
            rules=json.dumps(self.rules, ensure_ascii=False),
        )
        for k, w in self.controls.items():
            if isinstance(w, ShortcutField):
                v = w.value
            elif isinstance(w, QCheckBox):
                v = w.isChecked()
            elif isinstance(w, QComboBox):
                v = w.currentData()
            elif isinstance(w, QSpinBox):
                v = w.value()
            elif isinstance(w, QPlainTextEdit):
                v = editor_text(w, self.cfg[k])
            else:
                v = w.text().strip()
            data[k] = v
        if not self.model_edited:
            data["model"] = self.cfg["model"]
        data["update_source"] = self.release_source()
        return data

    def confirm_retention(self, days):
        old = self.cfg["days"]
        if not days or (old and days >= old):
            return True
        count = self.owner.store.expiring_count(days)
        if not count:
            return True
        return QMessageBox.question(
            self, "SayGoose", self.t(
                f"Сохранить новый срок — {days} дн.? Старые записи ({count}) "
                "и их аудио удалятся безвозвратно.",
                f"Keep the last {days} {'day' if days == 1 else 'days'}? "
                f"Saving will permanently delete {count} older "
                f"{'dictation' if count == 1 else 'dictations'} and any saved audio.",
            ),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        ) == QMessageBox.Yes

    def apply_services(self, cfg, undo):
        # The database write and retention check already succeeded inside an
        # uncommitted transaction. External state changes only on explicit edits.
        if cfg["startup"] != self.cfg["startup"]:
            try:
                restore = native.autostart(cfg["startup"])
                if restore is not None:
                    undo.append(restore)
            except FileExistsError:
                self.select(0)
                raise ValueError(self.t(
                    "Эта запись автозапуска занята другой программой. Она не изменена.",
                    "The startup entry belongs to another program. It was left unchanged.",
                )) from None
            except OSError:
                self.select(0)
                raise ValueError(self.t(
                    "Не удалось изменить автозапуск. Проверьте права доступа.",
                    "Could not change startup settings. Check your permissions.",
                )) from None

        clear = self.forget.isChecked()
        new = "" if clear else self.secret.text().strip()
        if not clear and not new:
            return
        try:
            previous = cloud.key()
            cloud.set_key(new)
        except Exception:
            self.select(6)
            self.folds[6].setChecked(True)
            raise ValueError(self.t(
                "Не удалось обновить ключ OpenAI. Проверьте доступ к учётным данным Windows.",
                "Could not update the OpenAI key. Check Windows Credential Manager access.",
            )) from None

        def restore_key():
            if cloud.key() != new:
                raise OSError("Credential changed elsewhere")
            cloud.set_key(previous)

        undo.append(restore_key)

    def save(self):
        self.stop_recording()
        cfg = self.values()
        undo = []
        try:
            import updates

            if not updates.INSTALLED:
                # The source tree shares prefs with an installed copy but cannot apply updates.
                cfg["auto_apply"] = self.cfg["auto_apply"]
            if cfg["updates"] and not updates.source_ok(cfg["update_source"]):
                self.select(7)
                self.folds[7].setChecked(True)
                self.controls["update_source"].setFocus()
                raise ValueError(self.t("Укажите источник обновлений", "Choose an update source"))
            if cfg["engine"] == "local" and cfg["power"] == "eco" and not models.ready(models.GIGA):
                self.select(2)
                self.folds[2].setChecked(True)
                raise ValueError(self.t("Загрузите GigaAM", "Download GigaAM"))
            if cfg["local"]:
                cfg["engine"] = "local"
                if cfg["edit"] == "openai":
                    cfg["edit"] = "rules"
            if (cfg["edit"] == "openai" or cfg["engine"] == "openai") and (
                self.forget.isChecked() or not (self.secret.text().strip() or cloud.key())
            ):
                self.select(6)
                self.folds[6].setChecked(True)
                self.secret.setFocus()
                raise ValueError(
                    self.t(
                        "Нужен ключ OpenAI в разделе «Приватность»", "Enter an API key in Privacy"
                    )
                )
            if (
                cfg["engine"] == "local"
                and not models.ready(cfg["model"])
                and cfg["model"] != self.cfg["model"]
            ):
                self.select(2)
                raise ValueError(self.t("Сначала загрузите модель", "Download this model first"))
            rules = json.loads(cfg["rules"] or "{}")
            if not isinstance(rules, dict) or not all(isinstance(v, str) for v in rules.values()):
                raise ValueError("JSON")
            cfg["rules"] = json.dumps(rules, ensure_ascii=False)
            # Save only deliberate edits. Defaults and recovered subsets of
            # partially damaged preference maps are not replacements for the
            # original rows. Preserve the original JSON if only layout changed.
            if rules == json.loads(self.cfg["rules"] or "{}"):
                cfg["rules"] = self.cfg["rules"]
            changes = {key: value for key, value in cfg.items() if value != self.cfg[key]}
            invalid = getattr(self.owner.store, "invalid_prefs", ())
            if changes.get("updates") and "update_source" in invalid:
                changes["update_source"] = cfg["update_source"]
            if changes.get("history") and "days" in invalid and not cfg["days"]:
                if QMessageBox.question(
                    self, "SayGoose", self.t(
                        "Не удалось прочитать срок хранения. Сохранять диктовки без ограничения срока?",
                        "The retention period could not be read. Keep dictations indefinitely?",
                    ),
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
                ) != QMessageBox.Yes:
                    self.select(6)
                    return
                changes["days"] = 0
            if not self.confirm_retention(cfg["days"]):
                return
            try:
                self.owner.keys.bind(cfg, check_cancel=True)
            except ValueError as exc:
                self.select(4)
                self.key_hint.setText(str(exc))
                raise
            credentials_changed = self.forget.isChecked() or bool(self.secret.text().strip())
            # Revoke work still preparing a request before a consent, retention
            # or credential change can take effect. Already sent data cannot be recalled.
            if getattr(self.owner, "reprocessing", None) and (
                credentials_changed or any(cfg[k] != self.cfg[k] for k in (
                    "local", "edit", "history", "days", "chat_model", "prompt", "rules"
                ))
            ):
                self.owner.cancel_reprocessing()
            if credentials_changed or cfg["startup"] != self.cfg["startup"]:
                self.owner.store.save(changes, before_commit=lambda: self.apply_services(cfg, undo))
            else:
                self.owner.store.save(changes)
        except Exception as e:
            incomplete = False
            for restore in reversed(undo):
                try:
                    restore()
                except Exception:
                    incomplete = True
            try:
                self.owner.keys.bind(self.cfg)
            except ValueError:
                pass
            message = safe_tip(str(e)) if isinstance(e, ValueError) else self.t(
                "Не удалось сохранить настройки. Проверьте место на диске и доступ к папке.",
                "Could not save settings. Check disk space and folder permissions.",
            )
            if incomplete:
                message = self.t(
                    "Не все изменения удалось отменить. Проверьте автозапуск и ключ OpenAI.",
                    "Could not undo every change. Check startup settings and the OpenAI key.",
                )
            QMessageBox.warning(self, "SayGoose", message)
            return
        self.accept()

    def stop_workers(self):
        self.stop.set()
        self.meter.stop()
        self.cancel_test()
        self.stop_recording()

    def done(self, code):
        self.stop_workers()
        super().done(code)
