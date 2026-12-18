import json
import threading

import numpy as np
from PySide6.QtCore import QEvent, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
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
from storage import DEFAULTS, MODELS
from visual import button, glyph, label, layout, panel, row, scroll


class Switch(QCheckBox):
    def __init__(self, title):
        super().__init__()
        self.setFixedSize(46, 28)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(title)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.4)
        p.setPen(QPen(QColor("#868686"), 1.5) if self.hasFocus() else Qt.NoPen)
        dark = self.palette().color(QPalette.WindowText).lightness() > 128
        p.setBrush(
            QColor(
                ("#f3f3f3" if dark else "#191919")
                if self.isChecked()
                else ("#595959" if dark else "#bdbdbd")
            )
        )
        p.drawRoundedRect(QRectF(2, 2, 42, 24), 12, 12)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#191919" if dark and self.isChecked() else "#ffffff"))
        p.drawEllipse(QRectF(22 if self.isChecked() else 4, 4, 20, 20))
        p.end()


class Choice(QComboBox):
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
        self.setFixedSize(207, 40)
        self.clear_button = button("", self.clear_binding, "clearBinding",
                                   dialog.t("Очистить · ", "Clear · ") + title)
        self.clear_button.setAutoDefault(False)
        self.clear_button.setFixedSize(32, 32)
        self.clear_button.setIcon(glyph("close", getattr(dialog.owner, "dark", False)))
        self.clear_button.setIconSize(QSize(16, 16))
        policy = self.clear_button.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.clear_button.setSizePolicy(policy)
        self.setAccessibleName(title)
        self.setToolTip(dialog.t("Нажмите, чтобы изменить сочетание", "Click to record a shortcut"))
        self.set_binding(dialog.cfg[action])
        self.clicked.connect(self.begin)

    def set_binding(self, value: str):
        self.value = value
        self.setText(value.replace("+", " + "))
        self.setAccessibleDescription(self.text() or self.dialog.t("Не назначено", "Unassigned"))
        self.clear_button.setVisible(bool(value))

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
        self.pair_candidate = False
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
            if self.pair_candidate and modifier in (2, 8):
                self.pending = "Ctrl+Win"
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
        self.pair_candidate = False
        self.single_candidate = 0
        if modifier:
            self.held_mask |= modifier
            mask |= self.held_mask
            if mask == modifier and modifier in native.MOD.values():
                self.single_candidate = modifier
                if modifier == 8 and event.nativeVirtualKey():
                    native.mask_start_menu()
            # Wait for a release so a third key can still complete a longer shortcut.
            self.pair_candidate = self.action == "hold" and (mask, 0) == native.CTRL_WIN
            if self.pair_candidate:
                if event.nativeVirtualKey() and native.Hotkeys.pair_pressed():
                    native.mask_start_menu()
                self.setText("Ctrl + Win")
            else:
                self.preview(mask)
            return
        vk = self.vk(event)
        if vk not in native.KEY_NAMES:
            self.setText(self.dialog.t("Другая клавиша…", "Try another key…"))
            return
        self.pending = native.shortcut_name(mask, vk)
        self.setText(self.pending.replace("+", " + "))

    def preview(self, mask):
        self.setText(
            native.shortcut_name(mask).replace("+", " + ") + " + …"
            if mask
            else self.dialog.t("Нажмите клавиши…", "Press keys…")
        )


class Settings(QDialog):
    progress = Signal(int)
    completed = Signal(str)
    tested = Signal(str)
    measured = Signal(object)

    def __init__(self, parent, section=0):
        super().__init__(parent)
        self.owner = parent
        self.cfg = parent.store.cfg.copy()
        self.controls = {}
        self.recorder = None
        self.jobs = set()
        self.stop = threading.Event()
        self.check = None
        self.setWindowTitle(self.t("Настройки", "Settings") + " · Flow")
        self.resize(898, 680)
        self.setMinimumSize(780, 520)
        self.rows = {}
        main = layout(self, gap=0)
        body = layout(vertical=False, gap=0)
        main.addLayout(body, 1)
        rail = panel("rail")
        rail.setFixedWidth(209)
        side = layout(rail, pad=13, gap=4)
        side.addSpacing(8)
        side.addWidget(label("  Flow", "brand"))
        side.addSpacing(15)
        body.addWidget(rail)
        self.pages = QStackedWidget()
        body.addWidget(self.pages, 1)
        self.tabs = []
        for i, (ru, en) in enumerate(
            [
                ("Основные", "General"),
                ("Звук", "Audio"),
                ("Распознавание", "Transcription"),
                ("Редактор", "AI processing"),
                ("Клавиши", "Shortcuts"),
                ("Внешний вид", "Appearance"),
                ("Приватность", "Privacy"),
                ("Обновления", "Updates"),
            ]
        ):
            b = button("  " + self.t(ru, en), lambda i=i: self.select(i), "nav")
            icon = ["general", "mic", "wave", "pen", "keys", "appearance", "privacy", "updates"][i]
            b.setIcon(glyph(icon, getattr(parent, "dark", False)))
            b.setIconSize(QSize(20, 20))
            b.setAccessibleName(self.t(ru, en))
            b.setCheckable(True)
            b.setMinimumWidth(166)
            side.addWidget(b)
            self.tabs.append(b)
            area, self.page = scroll()
            self.page.setContentsMargins(25, 21, 25, 22)
            self.page.setSpacing(9)
            self.page.addWidget(label(self.t(ru, en), "title"))
            self.page.addSpacing(4)
            self.group(
                *[
                    ("Запуск", "Startup"),
                    ("Микрофон", "Microphone"),
                    ("Режим диктовки", "Dictation mode"),
                    ("Обработка текста", "Text processing"),
                    ("Назначения", "Bindings"),
                    ("Виджет записи", "Recording widget"),
                    ("Данные", "Data"),
                    ("Версия приложения", "App version"),
                ][i]
            )
            self.pages.addWidget(area)
            [
                self.general,
                self.sound,
                self.asr,
                self.editor,
                self.keys,
                self.look,
                self.privacy,
                self.updates,
            ][i]()
            self.page.addStretch()
        side.addStretch()
        self.select(section)
        self.savebtn = button(self.t("Сохранить", "Save"), self.save, "primary")
        footer = panel("footer")
        layout(footer, pad=14).addLayout(
            row(None, button(self.t("Отмена", "Cancel"), self.reject), self.savebtn)
        )
        main.addWidget(footer)
        self.progress.connect(self.download_progress)
        self.completed.connect(self.downloaded)
        self.tested.connect(self.test_result)
        if hasattr(parent, "suspending"):
            parent.suspending.connect(self.cancel_test)
        self.measured.connect(self.show_advice)
        self.meter = QTimer(self)
        self.meter.timeout.connect(self.show_level)
        self.controls["model"].currentIndexChanged.connect(self.update_model)
        self.controls["device"].currentIndexChanged.connect(self.update_model)
        self.controls["power"].currentIndexChanged.connect(self.update_model)
        self.controls["engine"].currentIndexChanged.connect(self.update_model)
        self.controls["language"].currentIndexChanged.connect(self.update_model)
        self.controls["local"].toggled.connect(self.limit_network)
        self.controls["mixed"].toggled.connect(self.update_model)
        self.controls["profile"].currentIndexChanged.connect(self.update_model)
        self.limit_network(self.cfg["local"])
        self.update_model()

    def t(self, ru, en):
        return ru if self.cfg["ui"] == "ru" else en

    def select(self, i):
        self.stop_recording()
        if i != 1:
            self.cancel_test()
        for j, b in enumerate(self.tabs):
            b.setChecked(i == j)
        self.pages.setCurrentIndex(i)
        self.tabs[i].setFocus()

    def group(self, ru, en):
        self.page.addWidget(label(self.t(ru, en), "group"))
        card = panel()
        self.page.addWidget(card)
        self.box = layout(card, pad=14, gap=9)

    def form_row(self, k, title, w):
        item = QWidget()
        self.rows[k] = item
        box = layout(item, vertical=False, gap=15)
        caption = label(title, "", True)
        caption.setBuddy(w)
        caption.setMinimumHeight(33)
        box.addWidget(caption, 1)
        if isinstance(w, QSpinBox):
            w.setButtonSymbols(QSpinBox.NoButtons)
            w.setFixedWidth(76)
            w.setAlignment(Qt.AlignCenter)
            adjust = layout(vertical=False, gap=5)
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

    def release_source(self):
        from channel import SOURCE

        return self.controls["update_source"].text().strip() or SOURCE

    def updates(self):
        import channel
        import updates

        self.box.addWidget(label("Flow  " + updates.VERSION, "headline"))
        self.field("updates", "Проверять при запуске и раз в сутки", "Check at startup and daily")
        self.field(
            "auto_apply", "Скачивать и устанавливать при выходе", "Download and install on quit"
        )
        self.controls["auto_apply"].setEnabled(updates.INSTALLED and self.cfg["updates"])
        self.controls["updates"].toggled.connect(
            lambda on: self.controls["auto_apply"].setEnabled(on and updates.INSTALLED)
        )
        self.note(
            "Flow проверяет обновления на GitHub без отправки диктовок. Кнопка в боковой панели установит обновление и перезапустит Flow. При автоустановке можно просто выйти через трей. Модели и история сохранятся.",
            "Flow checks GitHub without sending dictations. Update from the sidebar to restart Flow, or quit from the tray with automatic installation enabled. Models and history stay on this PC.",
        )
        if not updates.INSTALLED:
            self.note(
                "В этой копии доступна только проверка. Для автоустановки установите Flow через Setup.",
                "This copy can check for updates. Install Flow with Setup to enable automatic installation.",
            )
        self.field("update_source", "Источник обновлений", "Update source")
        field = self.controls["update_source"]
        if field.text() == channel.SOURCE:
            field.clear()
        field.setPlaceholderText(self.t("GitHub · по умолчанию", "GitHub · default"))
        field.setToolTip(
            self.t(
                "Оставьте пустым для GitHub. Можно указать папку или HTTPS.",
                "Leave blank for GitHub, or specify a folder or HTTPS URL.",
            )
        )
        self.check_update = button(
            self.t("Проверить сейчас", "Check now"),
            lambda: self.owner.check_release(self.release_source(), self),
        )
        self.box.addWidget(self.check_update)
        self.update_status = label(getattr(self.owner, "update_notice", ""), "muted", True)
        self.box.addWidget(self.update_status)
        previous = updates.rollback_version()
        if previous:
            self.restore_button = button(
                self.t(f"Вернуться к версии {previous}", f"Restore version {previous}"),
                lambda: self.owner.restore_previous(self, previous),
            )
            self.box.addWidget(self.restore_button)
        if updates.INSTALLED:
            self.group("Удаление Flow", "Remove Flow")
            if (channel.BASE / "flow.files").is_file():
                self.note(
                    "Выйдите из Flow через трей и выберите Flow в списке приложений Windows. По умолчанию ваши данные сохранятся.",
                    "Quit Flow from the tray and select Flow in Windows Apps. Your data is kept by default.",
                )
                self.box.addWidget(
                    button(
                        self.t("Приложения Windows", "Windows apps"),
                        self.open_apps,
                    )
                )
            else:
                self.note(
                    "Чтобы добавить удаление через Windows, один раз установите Flow 2.3 или новее с GitHub поверх текущей версии.",
                    "To add Windows uninstall support, run the Flow 2.3 or later installer from GitHub once.",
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

    def field(self, k, ru, en, options=None):
        value = self.cfg[k]
        title = self.t(ru, en)
        if isinstance(value, bool):
            w = Switch(title)
            w.setChecked(value)
            self.form_row(k, title, w)
        else:
            if isinstance(options, dict):
                w = Choice()
                for key, name in options.items():
                    w.addItem(name, key)
                if w.findData(value) < 0:
                    w.addItem(value, value)
                w.setCurrentIndex(w.findData(value))
                w.setFixedWidth(248)
                w.setToolTip(w.currentText())
                w.currentTextChanged.connect(w.setToolTip)
            elif isinstance(value, int):
                w = QSpinBox()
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
                w.setFixedWidth(248)
            if isinstance(w, QSpinBox):
                w.setFixedWidth(112)
            w.setAccessibleName(title)
            self.form_row(k, title, w)
        self.controls[k] = w
        return w

    def general(self):
        self.field("startup", "Запускать при входе в Windows", "Start at sign-in")
        self.field("background", "При закрытии оставаться в трее", "Keep running in tray")
        self.field("game", "Игровой режим", "Game mode")
        self.note(
            "Виджет до 15 кадров/с, без анимаций перехода. Модель выгружается через 30 секунд простоя даже в режиме «Всегда готов». Следующая диктовка может занять больше времени.",
            "Up to 15 fps, no overlay transitions. Unload the model after 30 seconds idle even in Always ready. The next dictation may take longer.",
        )
        self.group("Интерфейс", "Interface")
        self.field(
            "ui", "Язык интерфейса", "Interface language", {"en": "English", "ru": "Русский"}
        )
        self.field(
            "theme",
            "Тема",
            "Theme",
            dict(
                system=self.t("Системная", "System"),
                light=self.t("Светлая", "Light"),
                dark=self.t("Тёмная", "Dark"),
            ),
        )
        self.field("baseline", "Скорость печати, слов/мин", "Typing speed, WPM", (1, 300))
        self.note(
            "Экономия времени считается относительно этой скорости.",
            "Time saved is estimated against this typing speed.",
        )

    def microphone_choices(self, devices, selected):
        items = {"": self.t("По умолчанию", "Default"), **{d: d for d in devices}}
        if selected not in items:
            items[selected] = self.t("Недоступен · ", "Unavailable · ") + selected
        return items

    def refresh_inputs(self):
        if self.check:
            return
        mic = self.controls["mic"]
        selected = mic.currentData()
        try:
            devices = audio.refresh_devices()
        except BlockingIOError:
            self.device_note.setText(self.t("Микрофон занят. Повторите позже.", "Microphone busy. Try again."))
            return
        except Exception:
            self.device_note.setText(self.t("Не удалось обновить список.", "Could not refresh devices."))
            return
        mic.clear()
        for value, name in self.microphone_choices(devices, selected).items():
            mic.addItem(name, value)
        mic.setCurrentIndex(mic.findData(selected))
        self.test_label.clear()
        self.device_note.setText(
            self.t("Микрофон недоступен", "Microphone unavailable")
            if selected and selected not in devices
            else self.t("Список обновлён", "List refreshed")
        )

    def sound(self):
        try:
            devices = audio.devices()
        except Exception:
            devices = {}
        self.field(
            "mic",
            "Микрофон",
            "Microphone",
            self.microphone_choices(devices, self.cfg["mic"]),
        )
        self.refresh_button = button(self.t("Обновить список", "Refresh devices"), self.refresh_inputs, "flat")
        self.device_note = label("", "muted", True)
        self.controls["mic"].currentIndexChanged.connect(self.device_note.clear)
        self.box.addLayout(row((self.device_note, 1), self.refresh_button))
        self.field("gain", "Усиление, %", "Gain, %", (10, 300))
        self.field("noise", "Подавление шума", "Noise suppression")
        self.field("vad", "Порог речи VAD, %", "VAD threshold, %", (5, 95))
        self.group("Звуки системы", "System audio")
        self.field("duck", "Приглушать звук при диктовке", "Reduce volume while dictating")
        self.field("reduction", "Снижение громкости, %", "Volume reduction, %", (10, 90))
        self.controls["duck"].toggled.connect(self.rows["reduction"].setEnabled)
        self.rows["reduction"].setEnabled(self.cfg["duck"])
        self.group("Проверка сигнала", "Input test")
        self.note(
            "Чем ниже порог речи, тем выше чувствительность. Проба до 5 секунд не сохраняется.",
            "Lower threshold increases sensitivity. The five-second test is discarded.",
        )
        self.level = QProgressBar()
        self.level.setAccessibleName(self.t("Уровень микрофона", "Microphone level"))
        self.level.setTextVisible(False)
        self.box.addWidget(self.level)
        self.test_button = button(self.t("Проверить микрофон", "Test microphone"), self.test)
        self.box.addWidget(self.test_button)
        self.test_label = label("", "muted", True)
        self.box.addWidget(self.test_label)

    def cancel_test(self):
        if self.check:
            self.discard_test = True
            self.check.finish(True)

    def test(self):
        if self.check:
            self.check.finish(True)
            return
        self.discard_test = False
        self.refresh_button.setEnabled(False)
        self.controls["mic"].setEnabled(False)
        c = self.check = audio.Capture(self.values())
        self.test_button.setText(self.t("Стоп", "Stop"))
        self.meter.start(40)
        self.test_label.setText("")

        def run():
            peak = 0
            try:
                for i, x in enumerate(c.stream()):
                    peak = max(peak, c.meter)
                    if i >= 249:
                        break
                self.tested.emit(
                    self.t("Есть сигнал", "Signal detected")
                    if peak > 0.0001
                    else self.t("Сигнала нет", "No signal")
                )
            except Exception:
                self.tested.emit(self.t("Микрофон недоступен", "Microphone unavailable"))

        threading.Thread(target=run, daemon=True).start()

    def show_level(self):
        if self.check:
            self.level.setValue(min(100, int(300 * np.sqrt(self.check.meter))))

    def test_result(self, msg):
        self.check = None
        self.meter.stop()
        self.level.setValue(0)
        self.refresh_button.setEnabled(True)
        self.controls["mic"].setEnabled(True)
        self.test_label.setText("" if self.discard_test else msg)
        self.test_button.setText(self.t("Проверить микрофон", "Test microphone"))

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

        threading.Thread(target=run, daemon=True).start()

    def show_advice(self, memory):
        if self.stop.is_set():
            return
        self.measuring = False
        self.update_model()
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
        for key, value in plan.items():
            box = self.controls[key]
            box.setCurrentIndex(box.findData(value))
        self.controls["review"].setChecked(False)
        self.proposal = None
        self.advice_label.setText(
            self.t(
                "Проверьте параметры ниже и нажмите «Сохранить».",
                "Review the options below, then choose Save.",
            )
        )
        self.advice_apply.hide()

    def choose_mode(self, mode):
        if self.jobs:
            return
        for key, value in models.preset(mode).items():
            box = self.controls[key]
            if isinstance(box, QCheckBox):
                box.setChecked(value)
            else:
                box.setCurrentIndex(box.findData(value))
        if not models.ready(models.PRESETS[mode]):
            self.load()
        else:
            self.update_model()
            self.mode_status.setText(self.t("Нажмите «Сохранить», чтобы применить режим.",
                                            "Choose Save to apply this mode."))

    def download_progress(self, percent):
        self.info.setText(f"{percent}%")
        self.mode_status.setText(self.t(f"Загрузка модели · {percent}%", f"Downloading model · {percent}%"))

    def asr(self):
        self.note(
            "Оба режима работают на компьютере и определяют язык автоматически. Для русского с английскими словами рекомендуем «Смешанная речь». Быстрый режим экономит время, но чаще ошибается.",
            "Both modes detect languages automatically on your PC. Choose Mixed languages for better accuracy when switching languages. Fast saves time on slower PCs.",
        )
        self.presets = {}
        for mode in models.PRESETS:
            choice = button("", lambda m=mode: self.choose_mode(m), "modeChoice")
            choice.setCheckable(True)
            self.presets[mode] = choice
        self.box.addLayout(row(*self.presets.values()))
        self.mode_status = label("", "muted", True)
        self.box.addWidget(self.mode_status)
        self.group("Производительность", "Performance")
        self.proposal = None
        self.measuring = False
        self.advice_button = button(self.t("Подобрать для ПК", "Check my PC"), self.measure_pc)
        self.advice_apply = button(self.t("Применить", "Apply"), self.apply_advice, "primary")
        self.advice_apply.hide()
        self.box.addLayout(row(self.advice_button, None, self.advice_apply))
        self.advice_label = label(
            self.t(
                "Только установленные модели. Без загрузок.", "Installed models only. No downloads."
            ),
            "muted",
            True,
        )
        self.box.addWidget(self.advice_label)
        self.field(
            "power",
            "Режим работы",
            "Power mode",
            dict(
                eco=self.t("Экономичный", "Economy"),
                balanced=self.t("Баланс", "Balanced"),
                ready=self.t("Всегда готов", "Always ready"),
            ),
        )
        self.power_note = label("", "muted", True)
        self.box.addWidget(self.power_note)
        self.group("Распознавание речи", "Speech recognition")
        self.field(
            "engine",
            "Движок",
            "Engine",
            dict(local=self.t("На компьютере", "Local"), openai="OpenAI · Cloud"),
        )
        self.field(
            "model", "Локальная модель", "Local model", {
                "small": self.t("Смешанная · Whisper Small", "Mixed · Whisper Small"),
                "tiny": self.t("Быстрый · Whisper Tiny", "Fast · Whisper Tiny"),
                models.GIGA: self.t("Русский · GigaAM v4", "Russian · GigaAM v4"),
                "turbo": "NVIDIA · Whisper Turbo",
                "large-v3": self.t("Много памяти · Large v3", "High memory · Large v3"),
            }
        )
        self.info = label("", "muted", True)
        self.loadbtn = button(self.t("Загрузить", "Download"), self.load)
        self.removebtn = button(self.t("Удалить", "Remove"), self.remove)
        self.box.addLayout(row(self.info, None, self.loadbtn, self.removebtn))
        self.note(
            "Для русского и английского выберите Whisper и «Авто». GigaAM предназначена для русской речи. Загрузка моделей требует интернета.",
            "Use Whisper for English or multilingual dictation. Auto detects the language you speak. GigaAM is for Russian. Downloads require an internet connection.",
        )
        self.field(
            "review",
            "Перепроверять смешение алфавитов через Turbo",
            "Check mixed alphabets with Turbo",
        )
        self.cpu_note = label("", "muted", True)
        self.box.addWidget(self.cpu_note)
        self.review_note = label(
            self.t(
                "При ошибках вроде «Figmу» Flow сверит фразу с Whisper. Понадобятся обе модели, больше памяти и времени.",
                "A second local pass checks words with mixed alphabets. Requires both models, more memory and time.",
            ),
            "muted",
            True,
        )
        self.box.addWidget(self.review_note)
        self.group("Параметры модели", "Model preferences")
        self.field(
            "device", "Ускорение", "Hardware", dict(auto="Auto", cuda="NVIDIA CUDA", cpu="CPU")
        )
        self.note(
            "CUDA ускоряет распознавание на совместимых видеокартах NVIDIA. Добавить её можно через установщик. Для работы на процессоре она не нужна.",
            "CUDA speeds up recognition on compatible NVIDIA graphics cards. Add it through the installer. CPU dictation works without it.",
        )
        self.field(
            "profile",
            "Режим",
            "Profile",
            dict(
                fast=self.t("Скорость", "Fast"),
                balanced=self.t("Баланс", "Balanced"),
                accuracy=self.t("Точность", "Accuracy"),
            ),
        )
        self.field(
            "language",
            "Язык речи",
            "Spoken language",
            {
                "auto": self.t("Авто · без перевода", "Auto · no translation"),
                "en": "English",
                "ru": self.t("Русский", "Russian"),
            },
        )
        self.field(
            "mixed", "Определять язык заново после паузы", "Detect language again after pauses"
        )
        self.field(
            "cloud_model",
            "Модель OpenAI",
            "OpenAI model",
            {k: k for k in ("gpt-4o-transcribe", "gpt-4o-mini-transcribe", "whisper-1")},
        )
        self.note(
            "Для облака снимите ограничение в разделе «Приватность». OpenAI получает аудио и взимает плату по тарифу API.",
            "Allow cloud in Privacy. OpenAI receives audio and charges API fees.",
        )

    def limit_network(self, local):
        for key in ("engine", "edit"):
            box = self.controls[key]
            index = box.findData("openai")
            if local and box.currentIndex() == index:
                box.setCurrentIndex(box.findData("local" if key == "engine" else "rules"))
            box.model().item(index).setEnabled(not local)
        self.controls["chat_model"].setEnabled(not local)
        self.controls["prompt"].setEnabled(not local)
        self.update_model()

    def update_model(self):
        name = self.controls["model"].currentData()
        installed = models.ready(name)
        local = self.controls["engine"].currentData() == "local"
        second = self.controls["review"]
        mode = self.controls["power"].currentData()
        eco = mode == "eco" and local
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
        self.rows["model"].layout().itemAt(0).widget().setText(
            self.t("Модель для других режимов", "Model for other modes")
            if eco
            else self.t("Локальная модель", "Local model")
        )
        device = self.controls["device"].currentData()
        fallback = models.cpu_fallback(name, device)
        self.cpu_note.setVisible(local and not eco and name != models.GIGA and
                                 (bool(fallback) or (device == "cuda" and not models.cuda_installed())))
        self.cpu_note.setText(
            self.t(f"Без CUDA Flow использует {models.label(fallback)}. Для выбранной модели укажите CPU вручную.",
                   f"Without CUDA, Flow uses {models.label(fallback)}. Select CPU under Hardware to run the selected model.")
            if fallback else self.t("CUDA не установлена. Flow использует CPU.",
                                    "CUDA is not installed. Flow will use the CPU.")
        )
        self.rows["review"].setVisible(local and name == models.GIGA and not eco)
        second.setVisible(local and name == models.GIGA and not eco)
        self.review_note.setVisible(local and name == models.GIGA and not eco)
        second.setEnabled(models.ready("turbo"))
        if not models.ready("turbo"):
            second.setChecked(False)
        self.controls["cloud_model"].setEnabled(not local)
        for k in ("device", "profile"):
            self.controls[k].setEnabled(local and name != models.GIGA and not eco)
        fixed_model = local and (eco or name == models.GIGA)
        self.controls["language"].setEnabled(not fixed_model)
        self.rows["language"].setVisible(not fixed_model)
        auto = self.controls["language"].currentData() == "auto"
        self.controls["mixed"].setEnabled(local and (fixed_model or auto))
        self.info.setText(
            self.t("Установлена", "Installed") if installed else self.t("Не загружена", "Missing")
        )
        titles = {"mixed": self.t("Смешанная речь", "Mixed languages"), "fast": self.t("Быстрый", "Fast")}
        for key, choice in self.presets.items():
            size = 486 if key == "mixed" else 78
            title = titles[key]
            present = models.ready(models.PRESETS[key])
            if not present:
                title += self.t(f"  ↓ {size} МБ", f"  ↓ {size} MB")
            choice.setText(title)
            choice.setAccessibleName(title)
            choice.setEnabled(not self.jobs)
            choice.setChecked(present and all(
                (self.controls[k].isChecked() if isinstance(self.controls[k], QCheckBox)
                 else self.controls[k].currentData()) == value
                for k, value in models.preset(key).items()
            ))
        if not self.jobs:
            self.mode_status.setText(self.t(
                "↓ При выборе загрузится модель. Для применения нажмите «Сохранить».",
                "↓ Selecting a missing model downloads it. Choose Save to apply.",
            ) if any("↓" in b.text() for b in self.presets.values()) else self.t(
                "Оба режима доступны без интернета. Нажмите «Сохранить» для применения.",
                "Both modes are available offline. Choose Save to apply.",
            ))
        self.loadbtn.setEnabled(not installed and not self.jobs)
        required = name == "turbo" and self.cfg["model"] == models.GIGA and self.cfg["review"]
        required = required or (name == models.GIGA and (eco or self.cfg["power"] == "eco"))
        required = required or name == models.cpu_fallback(self.cfg["model"], self.cfg["device"])
        self.removebtn.setEnabled(installed and name != self.cfg["model"] and not required)

    def load(self):
        name = self.controls["model"].currentData()
        self.jobs.add(name)
        self.update_model()
        self.controls["model"].setEnabled(False)
        self.loadbtn.setEnabled(False)
        self.savebtn.setEnabled(False)
        self.download_progress(0)

        progress, completed, stop = self.progress, self.completed, self.stop

        def run():
            error = ""
            try:
                models.download(name, progress.emit, stop)
            except Exception as e:
                error = type(e).__name__
            if not stop.is_set():
                try:
                    completed.emit(error)
                except RuntimeError:
                    pass  # The dialog closed before the last signal.

        threading.Thread(target=run, daemon=True).start()

    def downloaded(self, error):
        self.jobs.clear()
        self.controls["model"].setEnabled(True)
        self.savebtn.setEnabled(True)
        self.update_model()
        if error:
            self.info.setText(self.t("Ошибка · ", "Error · ") + error)
            self.mode_status.setText(self.t("Ошибка загрузки · ", "Download failed · ") + error)

    def remove(self):
        name = self.controls["model"].currentData()
        if (
            name != self.cfg["model"]
            and name in models.REPOS
            and QMessageBox.question(
                self, "Flow", self.t("Удалить модель ", "Remove model ") + name + "?"
            )
            == QMessageBox.Yes
        ):
            for f in models.GIGA_FILES if name == models.GIGA else models.FILES:
                (MODELS / name / f).unlink(missing_ok=True)
            self.update_model()

    def editor(self):
        self.field(
            "edit",
            "Обработка",
            "Processing",
            dict(
                off=self.t("Выкл.", "Off"),
                rules=self.t("Локальные правила", "Local rules"),
                openai="OpenAI",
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
        self.group("Профили приложений", "App profiles")
        self.styles = dict(self.cfg.get("styles", {}))
        self.formats = dict(self.cfg.get("formats", {}))
        self.rules = json.loads(self.cfg["rules"] or "{}")
        self.profiles = button("", self.open_profile)
        self.update_profiles()
        self.box.addWidget(self.profiles)
        self.note(
            "Включите учёт программы в разделе «Приватность». Форматирование доступно в режиме «Локальные правила».",
            "Enable app context in Privacy. Formatting options apply in Local rules mode.",
        )
        self.group("OpenAI", "OpenAI")
        self.field("chat_model", "Модель OpenAI", "OpenAI model")
        self.field("prompt", "Свой промт для OpenAI", "Custom OpenAI instructions", "memo")
        self.note(
            "В режиме OpenAI текст и инструкции уходят в облако.",
            "OpenAI editing sends text and instructions to the cloud.",
        )

    def update_profiles(self):
        count = len(self.styles.keys() | self.rules.keys() | self.formats.keys())
        self.profiles.setText(
            self.t("Правила для приложений", "Application rules") + f"  ·  {count}"
        )

    def open_profile(self):
        dlg = QDialog(self)
        dlg.setWindowTitle(self.t("Правила для приложений", "Application rules"))
        dlg.setMinimumWidth(460)
        form = layout(dlg, pad=20, gap=9)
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
                (self.rules, instructions.toPlainText().strip()),
            ]:
                if clear or not value:
                    values.pop(name, None)
                else:
                    values[name] = value
            self.update_profiles()
            dlg.accept()

        remove = button(self.t("Удалить", "Delete"), lambda: save(True))
        apply = button(self.t("Применить", "Apply"), save, "primary")
        form.addLayout(row(remove, None, button(self.t("Отмена", "Cancel"), dlg.reject), apply))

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
        self.key_hint.setMinimumHeight(44)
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
        self.note(
            "Для Ctrl + Win в первой строке доступны два режима. Удерживайте для короткой фразы или быстро нажмите дважды для записи без удержания. Ещё одно нажатие остановит запись и вставит текст.",
            "Set the first shortcut to Ctrl + Win. Hold for a short phrase or double-tap to record hands-free. Press once more to stop and insert.",
        )
        self.box.addLayout(
            row(button(self.t("Вернуть стандартные", "Restore defaults"), self.reset_keys), None)
        )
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
        self.field("size", "Размер, %", "Size, %", (70, 170))
        self.field("motion", "Анимации", "Animations")
        self.field("sounds", "Звуковые уведомления", "Sounds")

    def privacy(self):
        self.field("local", "Только локальная обработка", "Local only")
        self.field("context", "Учитывать имя активной программы", "Use active application name")
        self.field("history", "Сохранять историю", "Keep history")
        self.field("days", "Срок в днях · 0 без ограничения", "Days · 0 unlimited", (0, 3650))
        self.field("audio", "Сохранять аудио в истории", "Save audio with history")
        self.note(
            "Инкогнито включается в трее до выхода из Flow. Диктовка локальная, без истории, аудиофайлов и повтора. Вставка в одну строку без буфера обмена. При отсутствии поля текст пропадёт.",
            "Enable Incognito in the tray until you quit Flow. Local dictation only, no history, audio files or repeat. Single-line input bypasses the clipboard. Without a target, text is discarded.",
        )
        self.group("OpenAI", "OpenAI")
        self.note(
            "Ключ хранится в диспетчере учётных данных Windows. Пустое поле оставляет ключ без изменений.",
            "Keys are stored in Credential Manager. Leave blank to keep the current key.",
        )
        self.secret = QLineEdit()
        self.secret.setAccessibleName(self.t("Ключ API OpenAI", "OpenAI API key"))
        self.secret.setPlaceholderText(self.secret.accessibleName())
        self.secret.setEchoMode(QLineEdit.Password)
        self.box.addWidget(self.secret)
        self.forget = QCheckBox(self.t("Удалить ключ при сохранении", "Forget key on save"))
        self.box.addWidget(self.forget)
        self.box.addWidget(
            button(
                self.t("Очистить историю и аудио", "Clear history and audio"),
                self.owner.clear_history,
            )
        )
        self.box.addWidget(
            button(
                self.t("Разрешения микрофона Windows", "Windows microphone permissions"),
                self.open_privacy,
            )
        )

    def open_privacy(self):
        import os

        os.startfile("ms-settings:privacy-microphone")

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
                v = w.toPlainText().strip()
            else:
                v = w.text().strip()
            data[k] = v
        data["update_source"] = self.release_source()
        return data

    def save(self):
        self.stop_recording()
        cfg = self.values()
        try:
            import updates

            if not updates.INSTALLED:
                # The source tree shares prefs with an installed copy but cannot apply updates.
                cfg["auto_apply"] = self.cfg["auto_apply"]
            if cfg["updates"] and not updates.source_ok(cfg["update_source"]):
                self.select(7)
                raise ValueError(self.t("Укажите источник обновлений", "Choose an update source"))
            if cfg["engine"] == "local" and cfg["power"] == "eco" and not models.ready(models.GIGA):
                raise ValueError(self.t("Загрузите GigaAM", "Download GigaAM"))
            if cfg["local"]:
                cfg["engine"] = "local"
                if cfg["edit"] == "openai":
                    cfg["edit"] = "rules"
            if (cfg["edit"] == "openai" or cfg["engine"] == "openai") and (
                self.forget.isChecked() or not (self.secret.text().strip() or cloud.key())
            ):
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
            try:
                self.owner.keys.bind(cfg, check_cancel=True)
            except ValueError as exc:
                self.select(4)
                self.key_hint.setText(str(exc))
                raise
            if self.forget.isChecked():
                cloud.set_key("")
            elif self.secret.text().strip():
                cloud.set_key(self.secret.text().strip())
            if cfg["startup"] != self.cfg["startup"]:
                native.autostart(cfg["startup"])
            self.owner.store.save(cfg)
        except Exception as e:
            try:
                self.owner.keys.bind(self.cfg)
            except ValueError:
                pass
            QMessageBox.warning(
                self, "Flow", str(e) if isinstance(e, ValueError) else type(e).__name__
            )
            return
        self.accept()

    def done(self, code):
        self.stop_recording()
        self.cancel_test()
        self.stop.set()
        super().done(code)
