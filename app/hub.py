import json
import os
import re
import sqlite3
import threading
import time
from datetime import date, datetime
from pathlib import Path

import psutil
from PySide6.QtCore import QEvent, QEasingCurve, QIODevice, QPropertyAnimation, QSaveFile, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QBoxLayout,
    QDialog,
    QFileDialog,
    QGraphicsOpacityEffect,
    QGridLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpacerItem,
    QSystemTrayIcon,
    QWidget,
)

import audio
import editing
import models
import native
from engine_host import effective
from settings import Choice, Settings, invalid_shortcut, microphone_available
from visual import (
    Banner, DeviceLabel, brand_label, button, desktop_size, editor_text, glyph, label,
    layout, logo, panel, panel_is_light,
    row, russian_qt, scroll, theme, tray_icon,
)


class PreviewLabel(QLabel):
    """Elide individual long identifiers, preserving the original in storage."""

    def __init__(self, text, limit):
        super().__init__()
        self.setTextFormat(Qt.PlainText)
        self.setWordWrap(True)
        self.setMinimumWidth(30)
        self.ensurePolished()
        self.excerpt = text[:limit] + ("…" if len(text) > limit else "")
        self.limit = None
        self.fit_text(350)

    def fit_text(self, width):
        width = min(350, max(1, width))
        if self.limit == width:
            return
        self.limit = width
        metrics = self.fontMetrics()
        self.setText(re.sub(
            r"\S+", lambda m: metrics.elidedText(m[0], Qt.ElideMiddle, width), self.excerpt
        ))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit_text(self.contentsRect().width())


class HistoryJob(threading.Event):
    """Stop a pending rewrite at expiry even between scheduled cleanups."""

    def __init__(self, entry, days):
        super().__init__()
        self.entry = entry
        self.expires = entry["at"] + days * 86400 if days else None

    def is_set(self):
        return super().is_set() or (self.expires is not None and time.time() > self.expires)


class Hub(QMainWindow):
    processed = Signal(object, float, str, bool)

    def __init__(self, store):
        super().__init__()
        self.store = store
        self.setWindowTitle("SayGoose")
        self.setWindowIcon(logo())
        width, height = desktop_size(self)
        self.resize(min(1138, width), min(750, height))
        self.setMinimumSize(min(940, width), min(600, height))
        self.desktop_handle = None
        self.narrow = width < 820
        self.short = height < 455
        self.tiny_rail = height < 350
        self.private = False
        self.stats_days = 0
        self.offer = None
        self.offer_state = ""
        self.dismissed_version = None
        self.home_dirty = False
        self.current = 0
        self.practice = None
        self.shortcut_error = ""
        self.qt_ru = None
        self.qt_language = None
        self.samples = []
        self.reprocessing = {}
        self.record_view = None
        self.status = "…"
        self.tray = QSystemTrayIcon(tray_icon(panel_is_light()), self)
        self.tray.activated.connect(
            lambda reason: (
                self.open_window()
                if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick)
                else None
            )
        )
        self.tray.setToolTip("SayGoose")
        self.processed.connect(self.after_process)
        self.build()
        self.meters = {}
        self.monitor_timer = QTimer(self)
        self.monitor_timer.timeout.connect(self.measure_load)
        self.tray.show()
        QApplication.styleHints().colorSchemeChanged.connect(self.system_theme)

    def desktop_changed(self, screen):
        if screen is None:
            return
        width, height = desktop_size(self)
        self.setMinimumSize(min(940, width), min(600, height))
        if not (self.isMaximized() or self.isFullScreen()):
            self.resize(min(width, self.width()), min(height, self.height()))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not hasattr(self, "body"):
            return
        width, height = event.size().width(), event.size().height()
        dimensions = width < 820, height < 455, height < 350
        if dimensions == (self.narrow, self.short, self.tiny_rail):
            return
        self.narrow, self.short, self.tiny_rail = dimensions
        self.fit_rail()
        self.fit_page()
        if self.current == 0:
            # Switch direction in place. Never rebuild a live page while resizing.
            self.columns.setDirection(
                QBoxLayout.TopToBottom if self.narrow else QBoxLayout.LeftToRight
            )
            self.columns.setSpacing(14 if self.narrow else 20)

    def showEvent(self, event):
        super().showEvent(event)
        handle = self.windowHandle()
        if handle is not None and handle is not self.desktop_handle:
            self.desktop_handle = handle
            handle.screenChanged.connect(self.desktop_changed)
        if self.current == 0 and self.home_dirty:
            self.navigate(0)
        if hasattr(self, "monitor_timer"):
            self.measure_load()
            self.monitor_timer.start(2000)

    def hideEvent(self, event):
        super().hideEvent(event)
        if hasattr(self, "monitor_timer"):
            self.monitor_timer.stop()

    def measure_load(self):
        if not hasattr(self, "pipe"):
            return
        child = self.pipe.speech.process
        pids = [os.getpid()] + ([child.pid] if child else [])
        helper = self.sound_guard.process
        if helper:
            pids.append(helper.pid)
        cpu = ram = 0
        self.meters = {k: v for k, v in self.meters.items() if k in pids}
        for pid in pids:
            try:
                if pid not in self.meters:
                    self.meters[pid] = psutil.Process(pid)
                proc = self.meters[pid]
                cpu += proc.cpu_percent() / max(1, os.cpu_count() or 1)
                ram += proc.memory_info().rss
            except psutil.Error:
                pass
        self.load_label.setText(f"CPU  {cpu:.1f}%   ·   {ram / 2**20:.0f} " + self.t("МиБ", "MiB"))

    def modes(self):
        return dict(
            eco=self.t("Экономичный", "Economy"),
            balanced=self.t("Баланс", "Balanced"),
            ready=self.t("Всегда готов", "Always ready"),
        )

    def dictation_cfg(self) -> dict:
        cfg = self.store.cfg.copy()
        if self.private:
            cfg.update(private=True, local=True, engine="local", history=False, audio=False)
            if cfg["edit"] == "openai":
                cfg["edit"] = "rules"
        return cfg

    def sync_modes(self):
        self.private_action.setChecked(self.private)
        self.game_action.setChecked(self.store.cfg["game"])
        self.private_button.setChecked(self.private)
        self.tray.setToolTip("SayGoose · " + self.private_action.text() if self.private else "SayGoose")

    def forget_last(self):
        # Revoke the queued copy too, including a retry waiting for modifiers.
        self.last = ""
        self.last_record = None
        self.last_tap = None
        self.delivery_id += 1
        if (self.click or getattr(self, "repeat_pending", False)) and not self.active:
            self.stop_wait()

    def storage_error(self, parent):
        QMessageBox.warning(
            parent, "SayGoose", self.t(
                "Не удалось изменить данные. Проверьте место на диске и доступ к папке.",
                "Could not save changes. Check disk space and folder permissions.",
            )
        )

    def toggle_private(self):
        if self.active or self.practice or QApplication.activeModalWidget():
            self.sync_modes()
            self.notify(
                self.t(
                    "Завершите запись или закройте диалог", "Finish recording or close the dialog"
                )
            )
            return
        self.private = not self.private
        if self.private:
            self.cancel_reprocessing()
        self.forget_last()
        self.sync_modes()
        if self.current == 0:
            self.navigate(0)
        self.warm()
        if self.private:
            self.notify(
                self.t(
                    "Инкогнито до выхода. Без истории и повтора. Выберите поле до конца диктовки.",
                    "Incognito until quit. No history or repeat. Choose a field before you stop.",
                )
            )

    def quick_set(self, key, val):
        if self.active or QApplication.activeModalWidget():
            self.sync_modes()
            self.notify(
                self.t(
                    "Сначала завершите запись или закройте диалог",
                    "Finish recording or close the dialog first",
                )
            )
            return
        cfg = self.store.cfg
        changes = {key: val}
        if key == "model":
            changes["engine"] = "local"
            if cfg["power"] == "eco":
                changes["power"] = "balanced"
        try:
            self.store.save(changes)
        except (sqlite3.Error, OSError):
            self.sync_modes()
            self.storage_error(self)
            return
        self.cancel_reprocessing(missing_only=True)
        self.sync_modes()
        self.samples.clear()
        self.refresh_practice()
        self.navigate(self.current, history=self.history_snapshot())
        self.warm()

    def quick_menu(self):
        self.sync_modes()
        self.private_action.setEnabled(not self.active and not self.practice)
        self.game_action.setEnabled(not self.active)
        cfg = self.dictation_cfg()
        try:
            inputs = audio.devices()
        except Exception:
            inputs = {}
        modes = self.modes()
        if not models.ready(models.GIGA):
            modes.pop("eco")
        for menu, key, options in [
            (self.mode_menu, "power", modes),
            (
                self.model_menu,
                "model",
                {k: models.label(k) for k in models.REPOS if models.ready(k)},
            ),
            (
                self.mic_menu,
                "mic",
                {"": self.t("Системный", "System default"), **{d: d for d in inputs}},
            ),
        ]:
            menu.clear()
            menu.setEnabled(not self.active and (key != "power" or cfg["engine"] == "local"))
            for val, title in options.items():
                action = menu.addAction(title.replace("&", "&&"))
                action.setCheckable(True)
                action.setChecked(
                    val == effective(cfg)[key] and (key != "model" or cfg["engine"] == "local")
                )
                action.triggered.connect(lambda checked=False, k=key, v=val: self.quick_set(k, v))

    def t(self, ru, en):
        return ru if self.store.cfg["ui"] == "ru" else en

    def changeEvent(self, event):
        from PySide6.QtCore import QEvent
        super().changeEvent(event)
        if hasattr(self, "tray") and event.type() in (QEvent.ThemeChange, QEvent.ApplicationPaletteChange):
            self.tray.setIcon(tray_icon(panel_is_light()))

    def system_theme(self, *args):
        if getattr(self, "shutting", False):
            return
        self.tray.setIcon(tray_icon(panel_is_light()))
        if self.store.cfg["theme"] != "system":
            return
        # The settings sheet has a theme-specific palette and artwork. Switching
        # the global stylesheet beneath it can make its text disappear.
        for dialog in self.findChildren(Settings):
            if dialog.isVisible():
                if not getattr(dialog, "theme_pending", False):
                    dialog.theme_pending = True
                    dialog.finished.connect(self.resume_theme, Qt.SingleShotConnection)
                return
        if self.dark != (QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark):
            self.build()

    def resume_theme(self, _result):
        # Wait until settings has committed or discarded all changes.
        QTimer.singleShot(0, self, self.system_theme)

    def history_snapshot(self):
        if self.current != 1:
            return None
        edit = self.search
        cursor = edit.cursorPosition()
        anchor = edit.selectionStart() if cursor == edit.selectionEnd() else edit.selectionEnd()
        scroll_y = self.surface.itemAt(0).widget().verticalScrollBar().value()
        return edit.text(), cursor, anchor, edit.hasFocus(), self.history_limit, scroll_y

    def build(self):
        history = self.history_snapshot()
        cfg = self.store.cfg
        if self.qt_language != cfg["ui"]:
            self.qt_language = cfg["ui"]
            if self.qt_language == "ru":
                if self.qt_ru is None:
                    self.qt_ru = russian_qt(self)
                QApplication.instance().installTranslator(self.qt_ru)
            elif self.qt_ru is not None:
                QApplication.instance().removeTranslator(self.qt_ru)
        self.dark = cfg["theme"] == "dark" or (
            cfg["theme"] == "system"
            and QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        )
        QApplication.instance().setStyleSheet(theme(self.dark))
        outer = QWidget()
        self.setCentralWidget(outer)
        box = layout(outer, vertical=False, pad=8, gap=8)
        self.aside = aside = QWidget()
        left = layout(aside)
        self.brand_top = QSpacerItem(0, 11)
        self.brand_bottom = QSpacerItem(0, 21)
        left.addSpacerItem(self.brand_top)
        left.addLayout(row(label(" "), brand_label(self.dark), None))
        left.addSpacerItem(self.brand_bottom)
        self.tabs = []
        self.titles = [
            self.t("Главная", "Home"),
            self.t("История", "History"),
            self.t("Словарь", "Dictionary"),
            self.t("Заготовки", "Snippets"),
            self.t("Настройки", "Settings"),
        ]
        for i, code in enumerate(["home", "history", "book", "snippets", "general"]):
            if i == 4:
                left.addStretch()
                left.addWidget(self.build_update_card())
                self.private_button = button(
                    self.t("Инкогнито", "Incognito"),
                    self.toggle_private,
                    "nav",
                    self.t(
                        "До выхода из SayGoose, без истории и повтора",
                        "Until quit, no history or repeat",
                    ),
                )
                self.private_button.setCheckable(True)
                self.private_button.setIcon(glyph("privacy", self.dark))
                self.private_button.setIconSize(QSize(20, 20))
                left.addWidget(self.private_button)
            b = button("  " + self.titles[i], lambda i=i: self.navigate(i), "nav")
            b.setIcon(glyph(code, self.dark))
            b.setIconSize(QSize(20, 20))
            b.setCheckable(i != 4)
            self.tabs.append(b)
            left.addWidget(b)
        left.addSpacing(5)
        self.load_label = label("", "metric")
        self.load_label.setAlignment(Qt.AlignCenter)
        left.addWidget(self.load_label)
        self.fit_rail()
        rail = QScrollArea()
        rail.setWidgetResizable(True)
        rail.setFocusPolicy(Qt.NoFocus)
        rail.setFrameShape(QScrollArea.NoFrame)
        rail.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        rail.setWidget(aside)
        rail.setFixedWidth(198)
        box.addWidget(rail)
        self.sheet = panel("sheet")
        self.surface = layout(self.sheet, pad=8, gap=0)
        box.addWidget(self.sheet, 1)
        if hasattr(self, "menu"):
            self.menu.deleteLater()
        self.menu = QMenu(self)
        self.menu.addAction(self.t("Открыть SayGoose", "Open SayGoose"), self.open_window)
        self.private_action = self.menu.addAction(self.t("Инкогнито", "Incognito"))
        self.private_action.setCheckable(True)
        self.private_action.triggered.connect(self.toggle_private)
        self.game_action = self.menu.addAction(self.t("Игровой режим", "Game mode"))
        self.game_action.setCheckable(True)
        self.game_action.triggered.connect(lambda on: self.quick_set("game", on))
        self.sync_modes()
        self.menu.addSeparator()
        self.mode_menu = self.menu.addMenu(self.t("Режим работы", "Performance"))
        self.model_menu = self.menu.addMenu(self.t("Локальная модель", "Local model"))
        self.mic_menu = self.menu.addMenu(self.t("Микрофон", "Microphone"))
        self.menu.aboutToShow.connect(self.quick_menu)
        self.menu.addAction(self.titles[4], lambda: self.navigate(4))
        self.menu.addSeparator()
        self.menu.addAction(self.t("Выйти", "Quit"), self.shutdown)
        self.tray.setContextMenu(self.menu)
        self.navigate(self.current, history=history)

    def fit_rail(self):
        side = self.aside.layout()
        side.setSpacing(1 if self.short else 4)
        self.brand_top.changeSize(0, 2 if self.short else 11)
        self.brand_bottom.changeSize(0, 6 if self.short else 21)
        padding = 2 if self.tiny_rail else 4
        style = f"QPushButton#nav {{padding: {padding}px 10px;}}" if self.short else ""
        self.aside.setStyleSheet(style)
        self.load_label.setVisible(not self.tiny_rail)
        side.invalidate()

    def build_update_card(self):
        self.update_card = panel("updateCard")
        box = layout(self.update_card, pad=5 if self.short else 12, gap=2 if self.short else 4)
        icon = label("")
        icon.setPixmap(glyph("updates", self.dark).pixmap(17, 17))
        self.offer_title = label("", "offerTitle")
        self.dismiss_offer = button("", self.dismiss_update, "dismissOffer",
                                    self.t("Скрыть обновление", "Hide update"))
        self.dismiss_offer.setIcon(glyph("close", self.dark))
        self.dismiss_offer.setIconSize(QSize(14, 14))
        self.dismiss_offer.setFixedSize(21, 21)
        box.addLayout(row(icon, (self.offer_title, 1), self.dismiss_offer, gap=7))
        self.offer_status = label("", "offerStatus", True)
        box.addWidget(self.offer_status)
        box.addSpacing(3)
        self.update_button = button("", lambda: self.install_offer(), "installOffer")
        box.addWidget(self.update_button)
        self.show_offer(self.offer, self.offer_state)
        return self.update_card

    def dismiss_update(self):
        if self.offer:
            self.dismissed_version = self.offer["version"]
        self.update_card.hide()

    def show_offer(self, data, state="available"):
        self.offer, self.offer_state = data, state
        if not data or data["version"] == self.dismissed_version:
            self.update_card.hide()
            return
        version = "SayGoose " + data["version"]
        title = self.offer_title
        title.setText(title.fontMetrics().elidedText(version, Qt.ElideRight, 112))
        title.setToolTip(version)
        title.setAccessibleName(version)
        detail, action = {
            "available": (("Доступно обновление", "Update available"), ("Обновить сейчас", "Update now")),
            "downloading": (("Доступно обновление", "Update available"), ("Загрузка…", "Downloading…")),
            "ready": (("Готово к установке", "Ready to install"), ("Обновить сейчас", "Update now")),
            "busy": (("Завершите диктовку", "Finish dictating first"), ("Обновить сейчас", "Update now")),
            "error": (("Не удалось обновить", "Update failed"), ("Повторить", "Retry")),
            "developer": (("Доступно обновление", "Update available"), ("Открыть GitHub", "Open GitHub")),
        }[state]
        self.offer_status.setText(self.t(*detail))
        self.update_button.setText(self.t(*action))
        self.update_button.setAccessibleName(self.t(*action) + " · " + version)
        self.update_button.setEnabled(state != "downloading")
        self.update_button.setToolTip(
            self.t("Открыть страницу проекта", "Open project page") if state == "developer"
            else self.t("Установить обновление и перезапустить SayGoose", "Install the update and restart SayGoose")
        )
        self.update_card.show()

    def open_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def fit_page(self):
        if self.narrow or self.short:
            self.body.setContentsMargins(16, 14, 16, 14)
            self.body.setSpacing(12)
        else:
            self.body.setContentsMargins(30, 26, 30, 26)
            self.body.setSpacing(18)

    def navigate(self, i, *, history=None):
        if i == 4:
            self.settings()
            return
        transition = self.current != i and self.store.cfg["motion"] and self.isVisible()
        self.current = i
        for j, b in enumerate(self.tabs):
            b.setChecked(i == j)
        if self.surface.count():
            old = self.surface.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        area, self.body = scroll()
        area.setAccessibleName(self.titles[i])
        self.surface.addWidget(area)
        self.fit_page()
        if i == 0:
            self.home()
        elif i == 1:
            self.history(history)
            if history and history[-1]:
                QTimer.singleShot(0, area, lambda: area.verticalScrollBar().setValue(history[-1]))
        else:
            self.vocabulary("dict" if i == 2 else "snippet")
        self.body.addStretch()
        if transition:
            effect = QGraphicsOpacityEffect(area)
            area.setGraphicsEffect(effect)
            anim = QPropertyAnimation(effect, b"opacity", area)
            anim.setDuration(125)
            anim.setEasingCurve(QEasingCurve.OutCubic)
            anim.setStartValue(0.35)
            anim.setEndValue(1.0)
            anim.finished.connect(lambda: area.setGraphicsEffect(None))
            anim.start()

    def settings(self, section=0):
        if self.active:
            self.notify(self.t("Сначала завершите запись", "Finish dictation first"))
            return
        self.open_window()
        dlg = Settings(self, section)
        before = self.store.cfg.copy()
        saved = dlg.exec()
        if saved:
            self.shortcut_error = ""
            self.cancel_reprocessing(missing_only=True)
            if before["history"] and not self.store.cfg["history"]:
                self.forget_last()
            elif getattr(self, "last_record", None):
                # Any preferences save also prunes expired records, even a theme change.
                try:
                    retained = self.store.has_record(*self.last_record)
                except (sqlite3.Error, OSError):
                    retained = False
                if not retained:
                    self.forget_last()
            self.update_preferences(before)
            if any(
                self.store.cfg[k] != before[k]
                for k in (
                    "engine",
                    "power",
                    "model",
                    "device",
                    "review",
                    "profile",
                    "mic",
                    "edit",
                    "cloud_model",
                    "chat_model",
                    "language",
                    "noise",
                    "mixed",
                    "vad",
                )
            ):
                self.samples.clear()
            self.build()
            self.refresh_practice()
        # A completed download also survives dismissal of preference edits.
        # Check an explicitly repaired active model once, including Economy
        # and Game modes. Their normal idle timeout still applies.
        if not self.shutting:
            current = effective(self.dictation_cfg())
            loaded = current["engine"] == "local" and current["model"] in dlg.reloaded
            if loaded and not saved and self.current == 0:
                self.navigate(0)
            if loaded and current["model"] == self.failed_model:
                self.warm(force=True)
            elif saved or loaded:
                self.warm()
        dlg.deleteLater()

    def notify(self, msg):
        if self.tray.isVisible():
            self.tray.showMessage("SayGoose", msg, QSystemTrayIcon.Information, 3500)

    def home(self):
        self.home_dirty = False
        cfg = self.dictation_cfg()
        try:
            recent = [] if self.private else self.store.records(limit=5)
        except (sqlite3.Error, OSError):
            recent = None
        any_history = recent is None or bool(recent)
        local_model = effective(cfg)["model"] if cfg["engine"] == "local" else None
        missing = bool(local_model and not models.ready(local_model))
        failed = bool(local_model and local_model == getattr(self, "failed_model", None))
        # Home is constructed before native shortcuts are bound. A malformed
        # legacy binding must not prevent the user opening Settings to fix it.
        unbound = bool(self.shortcut_error or invalid_shortcut(cfg) or not (cfg["hold"] or cfg["toggle"]))
        try:
            dev = audio.devices()
            available = microphone_available(dev, cfg["mic"])
        except Exception:
            available = False
        can_try = not missing and not failed and not unbound and available
        first_run = not any_history and not self.private
        self.body.addLayout(
            row(
                label(
                    self.t("Диктовка", "Dictation")
                    if any_history or self.private or not cfg["history"]
                    else self.t("Добро пожаловать в SayGoose", "Welcome to SayGoose"),
                    "title",
                ),
                None,
                button(
                    self.t("Пробная диктовка", "Try dictating"), self.practice_window, "primary"
                ) if can_try and not first_run else None,
            )
        )
        self.columns = top = layout(vertical=self.narrow, gap=14 if self.narrow else 20)
        col = layout(gap=16)
        if unbound:
            banner = Banner(
                self.t("Настройте клавишу записи", "Set a recording shortcut"),
                self.shortcut_error or self.t(
                    "Выберите клавишу для удержания или записи без рук.",
                    "Choose a shortcut for hold-to-talk or hands-free dictation.",
                ),
                self.t("Настроить клавиши", "Edit shortcuts"),
                lambda: self.settings(4),
            )
        elif failed and not missing and not self.private:
            banner = Banner(
                self.t("Модель не запустилась", "Model failed to start"),
                self.t(
                    "Повторите диктовку. Если ошибка останется, выберите другую модель или загрузите эту заново.",
                    "Try dictating again. If it still fails, choose another model or download this one again.",
                ),
                self.t("Выбрать модель", "Choose model"),
                lambda: self.settings(2),
            )
        elif self.private and not missing:
            banner = Banner(
                self.t("Инкогнито до выхода", "Incognito until quit"),
                self.t(
                    "Только локально. Без истории и повтора. Выберите поле до остановки, иначе текст пропадёт. Вставка в одну строку без буфера обмена.",
                    "Local only. No history or repeat. Choose a field before stopping or text is discarded. Single-line input bypasses the clipboard.",
                ),
                self.t("Выключить", "Turn off"),
                self.toggle_private,
            )
        elif missing:
            banner = Banner(
                self.t("Настройте распознавание", "Set up dictation"),
                self.t(
                    "Загрузите модель один раз, чтобы диктовать без интернета.",
                    "Download a model once to dictate offline on this computer.",
                ),
                self.t("Выбрать модель", "Choose model"),
                lambda: self.settings(2),
            )
        elif not available:
            banner = Banner(
                self.t("Подключите микрофон", "Connect a microphone"),
                self.t(
                    "Обновите список устройств, выберите микрофон и проверьте звук.",
                    "Refresh the device list, choose your microphone and test the input.",
                ),
                self.t("Выбрать микрофон", "Choose microphone"),
                lambda: self.settings(1),
            )
        else:
            hold, toggle = cfg["hold"], cfg["toggle"]
            if hold:
                title = self.t(f"Зажмите {hold}", f"Hold {hold}")
                desc = self.t(
                    "Выберите поле в другом приложении, скажите фразу и отпустите клавиши для вставки.",
                    "Choose a text field in another app. Speak, then release the keys to insert your text.",
                )
                if not first_run and native.is_modifier_pair(hold):
                    desc = self.t(
                        "Выберите поле и отпустите клавиши для вставки. "
                        "Чтобы диктовать без удержания, нажмите сочетание дважды.",
                        "Choose a field and release to insert. Double-tap the shortcut for hands-free dictation.",
                    )
            else:
                title = self.t(f"Нажмите {toggle}", f"Press {toggle}")
                desc = self.t(
                    "Выберите поле в другом приложении, скажите фразу и нажмите ещё раз для вставки.",
                    "Choose a field in another app. Speak, then press again to insert your text.",
                )
            banner = Banner(
                title, desc,
                self.t("Пробная диктовка", "Try dictating") if first_run
                else self.t("Настроить клавиши", "Edit shortcuts"),
                self.practice_window if first_run else lambda: self.settings(4),
            )
        col.addWidget(banner)
        setup = panel()
        lines = layout(setup, pad=15, gap=9)
        mic = (
            (cfg["mic"].split(" · ")[0] or self.t("Системный микрофон", "Default microphone"))
            if available
            else self.t("Микрофон недоступен", "Microphone unavailable")
        )
        lines.addLayout(
            row(
                (DeviceLabel(mic, cfg["mic"] or mic) if available else label(mic, "", True), 1),
                button(
                    self.t("Микрофон", "Microphone") if available else self.t("Выбрать", "Choose"),
                    lambda: self.settings(1), "flat",
                    self.t("Выбрать и проверить микрофон", "Choose and test your microphone"),
                ),
            )
        )
        lines.addWidget(panel("line"))
        status = self.t("Модель не загружена", "No model downloaded") if missing else self.status
        self.engine_label = label(status, "muted", True)
        lines.addLayout(
            row(
                (self.engine_label, 1),
                button(self.t("Модель", "Model"), lambda: self.settings(2), "flat"),
            )
        )
        lines.addWidget(panel("line"))
        lines.addLayout(
            row(
                label(self.t("Режим работы", "Performance"), "muted"),
                None,
                button(
                    self.t("Игровой", "Game") if cfg["game"] else self.modes()[cfg["power"]],
                    lambda: self.settings(0 if cfg["game"] else 2),
                    "link",
                ),
            )
        )
        col.addWidget(setup)
        top.addLayout(col, 7)
        stats = panel("stats")
        stats.setMinimumWidth(185)
        right = layout(stats, pad=20, gap=6)
        if first_run and unbound:
            self.body.addLayout(top)
            return
        if first_run:
            right.addWidget(label(self.t("КЛАВИШИ", "SHORTCUTS"), "section"))
            for key, ru, en in (
                ("hold", "Удерживать для записи", "Hold to talk"),
                ("toggle", "Начать и остановить", "Start or stop"),
                ("cancel", "Отменить диктовку", "Cancel dictation"),
            ):
                if cfg[key] and not self.shortcut_error:
                    right.addStretch()
                    right.addWidget(label(cfg[key].replace("+", " + "), "title", True))
                    right.addWidget(label(self.t(ru, en), "muted", True))
            right.addStretch()
            right.addWidget(button(self.t("Изменить", "Edit shortcuts"), lambda: self.settings(4),
                                   "flat", self.t("Изменить клавиши", "Edit shortcuts")))
            top.addWidget(stats, 3)
            self.body.addLayout(top)
            if can_try:
                note = self.practice_notice()
                if cfg["engine"] == "local" and cfg["edit"] != "openai":
                    note = self.t("Речь распознаётся на компьютере. ",
                                  "Speech is recognized on your computer. ") + note
                self.body.addWidget(label(note, "muted", True))
            return
        self.period = Choice()
        self.period.setAccessibleName(self.t("Период статистики", "Statistics period"))
        for days, ru, en in (
            (0, "Всё время", "All time"),
            (1, "Сегодня", "Today"),
            (7, "7 дней", "7 days"),
            (30, "30 дней", "30 days"),
        ):
            self.period.addItem(self.t(ru, en), days)
        self.period.setCurrentIndex(self.period.findData(self.stats_days))
        self.period.currentIndexChanged.connect(self.refresh_stats)
        right.addWidget(self.period)
        self.stat_values = []
        for text in (
            self.t("слов продиктовано", "words dictated"),
            self.t("слов в минуту", "words per minute"),
            self.t("минут сэкономлено", "minutes saved"),
        ):
            self.stat_values.append(label("", "value"))
            right.addWidget(self.stat_values[-1])
            right.addWidget(label(text, "muted", True))
            right.addStretch()
        right.addWidget(panel("line"))
        self.stats_note = label("", "muted", True)
        right.addWidget(self.stats_note)
        self.refresh_stats()
        top.addWidget(stats, 3)
        self.body.addLayout(top)
        if self.private:
            return
        self.body.addLayout(
            row(
                label(self.t("ПОСЛЕДНИЕ ДИКТОВКИ", "RECENT DICTATIONS"), "section"),
                None,
                button(self.t("Вся история", "All history"), lambda: self.navigate(1), "flat"),
            )
        )
        if recent is None:
            self.read_retry(self.body, lambda: self.navigate(0))
        else:
            self.cards(self.body, recent, True)

    def refresh_stats(self):
        self.stats_days = self.period.currentData()
        try:
            values = self.store.stats(self.stats_days)
        except (sqlite3.Error, OSError):
            self.stats_note.setText(self.t("Статистика недоступна", "Statistics unavailable"))
            for widget in self.stat_values:
                widget.setText("—")
            return
        self.stats_note.setText(self.t("По сохранённой истории", "Based on saved history"))
        for widget, value in zip(self.stat_values, values):
            widget.setText(f"{value:,}".replace(",", " "))

    def practice_step(self, completed=None):
        cfg = self.dictation_cfg()
        if completed:
            self.practiced.add(completed)
        hold, toggle, cancel = (cfg[k] for k in ("hold", "toggle", "cancel"))
        pair = hold.replace("+", " + ") if native.is_modifier_pair(hold) else ""
        if not hold and not toggle:
            title = self.t("Нет клавиши для записи", "No recording shortcut")
            hint = self.t("Назначьте её в настройках в разделе «Клавиши».",
                          "Open Settings and choose a recording shortcut under Shortcuts.")
        elif self.practiced:
            title = self.t("Проба удалась", "Ready to dictate")
            hint = self.t(
                "Нажмите «Готово», выберите поле в другом приложении и продиктуйте текст.",
                "Choose Done, select a field in another app and dictate there.",
            )
            if "toggle" not in self.practiced and (toggle or pair):
                if pair:
                    hint += self.t(
                        f"\nБез удержания — два нажатия {pair}. Для остановки — одно.",
                        f"\nFor hands-free dictation, double-tap {pair}. Press once more to stop.",
                    )
                else:
                    hint += self.t(
                        f"\nДля записи без удержания нажмите {toggle}. Нажмите ещё раз для остановки.",
                        f"\nFor hands-free dictation, press {toggle}. Press again to stop.",
                    )
        elif hold:
            title = self.t("Короткая фраза", "Short phrase")
            hint = self.t(
                f"Зажмите {hold}, скажите «Привет, SayGoose» и отпустите.",
                f"Hold {hold}, say “Hello, SayGoose” and release.",
            )
        else:
            title = self.t("Без удержания", "Hands-free")
            hint = self.t(
                f"Нажмите {toggle}, скажите «Привет, SayGoose» и снова нажмите {toggle}.",
                f"Press {toggle}, say “Hello, SayGoose” and press {toggle} again.",
            )
        if cancel and (hold or toggle) and not self.practiced:
            hint += self.t(f" Для отмены нажмите {cancel}.", f" Press {cancel} to cancel.")
        self.practice_title.setText(title)
        self.practice_hint.setText(hint)

    def practice_window(self):
        if self.practice is not None:
            self.practice.showNormal()
            self.practice.activateWindow()
            return
        if self.active:
            self.notify(self.t("Сначала завершите запись", "Finish dictation first"))
            return
        cfg = self.dictation_cfg()
        if self.shortcut_error or invalid_shortcut(cfg) or not (cfg["hold"] or cfg["toggle"]):
            self.settings(4)
            return
        if cfg["engine"] == "local" and not models.ready(effective(cfg)["model"]):
            self.settings(2)
            return
        self.abort()  # Disarm pending field selection, repeat retries and double taps.
        d = QDialog(self)
        self.practice = d
        d.installEventFilter(self)
        height = desktop_size(self)[1]
        d.resize(620, min(430, height))
        box = layout(d, pad=15 if height < 380 else 24, gap=8 if height < 380 else 15)
        self.practice_title = label("", "title", True)
        self.practice_hint = label("", "", True)
        box.addWidget(self.practice_title)
        box.addWidget(self.practice_hint)
        self.practice_input = QPlainTextEdit()
        self.practice_input.setTabChangesFocus(True)
        box.addWidget(self.practice_input)
        self.practice_metrics = label("", "muted", True)
        box.addWidget(self.practice_metrics)
        self.practice_clear = button("", self.clear_practice)
        self.practice_latency = button("", self.latency_window, "flat")
        self.practice_done = button("", d.close, "primary")
        self.practice_done.setDefault(True)
        box.addLayout(row(self.practice_clear, self.practice_latency, None, self.practice_done))
        self.refresh_practice()
        d.finished.connect(self.end_practice)
        d.show()
        self.practice_input.setFocus()

    def refresh_practice(self):
        if self.practice is None:
            return
        # The non-modal practice can stay open across a language, shortcut or cloud change.
        self.practice.setWindowTitle(self.t("Пробная диктовка", "Try dictating"))
        self.practice_input.setAccessibleName(self.t("Пробная диктовка", "Practice dictation"))
        self.practice_input.setPlaceholderText(
            self.t("Результат появится здесь", "Your text will appear here")
        )
        self.practice_clear.setText(self.t("Очистить", "Clear"))
        self.practice_latency.setText(self.t("Задержки", "Latency"))
        self.practice_done.setText(self.t("Готово", "Done"))
        self.practiced = set()
        self.practice_step()
        self.practice_metrics.setText(self.practice_notice())

    def practice_ready(self):
        d = self.practice
        return d is not None and d.isVisible() and not d.isMinimized() and d.isActiveWindow()

    def eventFilter(self, obj, event):
        if obj is self.practice and (
            event.type() == QEvent.Hide
            or (event.type() == QEvent.WindowStateChange and obj.isMinimized())
        ):
            self.cancel_practice()
        return super().eventFilter(obj, event)

    def practice_notice(self):
        cfg = self.dictation_cfg()
        if cfg["engine"] != "local" or cfg["edit"] == "openai":
            return self.t(
                "Включена облачная обработка. Пробные фразы не сохраняются в истории.",
                "Cloud processing is on. Practice phrases are excluded from history.",
            )
        return self.t(
            "Пробные фразы не записываются в историю.",
            "Practice phrases are excluded from history.",
        )

    def clear_practice(self):
        self.cancel_practice()
        self.practice_input.clear()
        self.practiced.clear()
        self.practice_step()
        self.practice_metrics.setText(self.practice_notice())
        self.practice_input.setFocus()

    def latency_window(self):
        import numpy as np

        d = QDialog(self.practice or self)
        d.setWindowTitle(self.t("Задержки", "Latency") + " · SayGoose")
        d.resize(575, min(620, self.screen().availableGeometry().height() - 60))
        box = layout(d, pad=24, gap=15)
        box.addWidget(label(self.t("Скорость диктовки", "Dictation speed"), "title"))
        box.addWidget(label(self.status, "muted", True))
        viewport, tables = scroll()
        tables.setContentsMargins(2, 0, 15, 4)
        box.addWidget(viewport, 1)
        metrics = [
            ("paint", None, "Первый кадр виджета", "Widget paint"),
            ("capture", None, "Первый блок звука", "First audio block"),
            ("partial", None, "Первый черновик", "First draft"),
            ("partial", "signal", "От сигнала до черновика", "Signal to draft"),
            ("closed", "release", "Завершение записи", "Capture tail"),
            ("recognized", "closed", "Финальное распознавание", "Final recognition"),
            ("edited", "recognized", "Редактирование", "Editing"),
            ("insert", "edited", "Передача текста", "Text delivery"),
            ("insert", "release", "После отпускания", "After release"),
        ]
        for practice in (True, False):
            rows = [s for s in self.samples if s["practice"] == practice]
            if not rows:
                continue
            heading = (
                self.t("Пробная диктовка", "Practice")
                if practice
                else self.t("Другие программы", "Other applications")
            )
            tables.addWidget(label(heading, "headline"))
            grid = QGridLayout()
            grid.setHorizontalSpacing(18)
            grid.setColumnStretch(0, 1)
            for col, title in enumerate((self.t("Этап · мс", "Stage · ms"), "n", "p50", "p95")):
                grid.addWidget(label(title, "muted"), 0, col)
            for i, (end, begin, ru, en) in enumerate(metrics, 1):
                times = [
                    s[end] - s.get(begin, 0) for s in rows if end in s and (not begin or begin in s)
                ]
                pair = [f"{t:.0f}" for t in np.percentile(times, [50, 95])] if times else ["—", "—"]
                for col, title in enumerate([self.t(ru, en), str(len(times)), *pair]):
                    grid.addWidget(label(title), i, col)
            tables.addLayout(grid)
        if not self.samples:
            tables.addWidget(
                label(
                    self.t(
                        "После первой успешной диктовки здесь появятся замеры.",
                        "Measurements appear after your first successful dictation.",
                    ),
                    "",
                    True,
                )
            )
        tables.addStretch()
        box.addWidget(
            label(
                self.t(
                    "До 200 успешных диктовок в памяти. Первый кадр измеряется в Qt. Внешний ввод измеряется до отправки текста системе. Появление в другом окне может занять больше времени.",
                    "Up to 200 successful sessions in memory. The first frame is timed in Qt. Delivery measures dispatch to Windows. Other apps may take longer to display the text.",
                ),
                "muted",
                True,
            )
        )

        def clear():
            self.samples.clear()
            if self.practice:
                self.practice_metrics.setText(self.t("Замеры сброшены", "Measurements cleared"))
            d.accept()

        reset = button(self.t("Сбросить замеры", "Reset measurements"), clear)
        reset.setEnabled(bool(self.samples))
        done = button(self.t("Готово", "Done"), d.accept, "primary")
        done.setDefault(True)
        box.addLayout(row(reset, None, done))
        d.exec()
        d.deleteLater()

    def cancel_practice(self):
        self.last_tap = None
        if self.active and getattr(self.active, "practice", False):
            self.abort()
            self.overlay.hide()
            self.overlay.clock.stop()

    def end_practice(self, *args):
        self.cancel_practice()
        self.practice.deleteLater()
        self.practice = None

    def read_retry(self, target, retry):
        card = panel()
        box = layout(card, pad=16)
        box.addLayout(row(
            (label(self.t("Локальные данные недоступны. Проверьте доступ к папке.",
                          "Local data unavailable. Check your folder permissions."), "muted", True), 1),
            button(self.t("Повторить", "Retry"), retry),
        ))
        target.addWidget(card)

    def history(self, state=None):
        self.body.addLayout(
            row(
                label(self.titles[1], "title"),
                None,
                button(self.t("Очистить", "Clear"), self.clear_history),
            )
        )
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName(self.t("Поиск по тексту диктовок", "Search dictations"))
        self.search.setPlaceholderText(self.search.accessibleName())
        self.body.addWidget(self.search)
        limit = 40
        if state is not None:
            query, cursor, anchor, focus, limit, _ = state
            self.search.setText(query)
            if anchor >= 0:
                self.search.setSelection(anchor, cursor - anchor)
            else:
                self.search.setCursorPosition(cursor)
            if focus:
                self.search.setFocus()
        self.results = layout(gap=14)
        self.body.addLayout(self.results)
        self.search_timer = QTimer(self.search)
        self.search_timer.setSingleShot(True)
        self.search_timer.setInterval(100)
        self.search_timer.timeout.connect(self.render_records)
        self.search.textChanged.connect(
            lambda query: self.search_timer.start() if query else self.render_records()
        )
        self.render_records(limit)

    def current_record(self, entry, dialog=None, *, refresh=True):
        try:
            if self.store.has_record(entry["id"], entry["at"], expected=entry):
                return True
            notice = self.t("Запись изменилась или недоступна", "Entry changed or unavailable")
        except (sqlite3.Error, OSError):
            notice = self.t("Не удалось проверить запись", "Could not verify this entry")
        if dialog is not None:
            dialog.reject()
        self.notify(notice)
        if refresh:
            self.refresh_history()
        return False

    def copy_record(self, entry, dialog=None):
        if self.current_record(entry, dialog):
            QApplication.clipboard().setText(entry["text"])

    def refresh_history(self):
        if self.record_view:
            dialog, entry = self.record_view
            if dialog.isVisible():
                self.current_record(entry, dialog, refresh=False)
        if self.current == 0:
            self.navigate(0)
        elif self.current == 1:
            self.render_records()

    def render_records(self, limit=40):
        if self.current != 1:
            return
        self.search_timer.stop()
        self.history_limit = limit
        while self.results.count():
            w = self.results.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        try:
            records = self.store.records(self.search.text(), limit + 1)
        except (sqlite3.Error, OSError):
            self.read_retry(self.results, self.render_records)
            return
        self.cards(self.results, records[:limit], False)
        if len(records) > limit:
            self.results.addWidget(
                button(self.t("Показать ещё", "Show more"), lambda: self.render_records(limit + 40))
            )

    def cards(self, box, records, compact):
        if not records:
            msg = self.t("Диктовки появятся здесь", "Your dictations will appear here")
            if not compact and self.search.text():
                msg = self.t("Совпадений нет", "No matches")
            elif not self.store.cfg["history"]:
                msg = self.t("Сохранение истории выключено", "History is off")
            w = panel()
            layout(w, pad=24).addWidget(label(msg, "muted"), 0, Qt.AlignCenter)
            box.addWidget(w)
            return
        last = None
        for entry in records:
            dt = datetime.fromtimestamp(entry["at"])
            if dt.date() != last:
                if not compact:
                    days = (date.today() - dt.date()).days
                    name = {0: self.t("Сегодня", "Today"), 1: self.t("Вчера", "Yesterday")}.get(
                        days, dt.strftime("%d.%m.%Y")
                    )
                    box.addWidget(label(name, "group"))
                frame = panel()
                rows = layout(frame, pad=12, gap=7)
                box.addWidget(frame)
                last = dt.date()
            else:
                rows.addWidget(panel("line"))
            stamp = label(
                dt.strftime("%H:%M" if dt.date() == date.today() else "%d.%m · %H:%M"), "muted"
            )
            stamp.setFixedWidth(95)
            text = entry["text"]
            short = PreviewLabel(text, 270)
            short.setTextInteractionFlags(Qt.TextSelectableByMouse)
            copy = button(
                "",
                lambda e=entry: self.copy_record(e),
                "flat",
                self.t("Копировать", "Copy"),
            )
            copy.setIcon(glyph("copy", self.dark))
            more = button(
                "•••", lambda e=entry: self.current_record(e) and self.details(e),
                "flat", self.t("Подробности", "Details")
            )
            rows.addLayout(row(stamp, (short, 1), copy, more))

    def details(self, e):
        dlg = QDialog(self)
        dlg.setWindowTitle(datetime.fromtimestamp(e["at"]).strftime("%d.%m.%Y · %H:%M"))
        height = desktop_size(self)[1]
        dlg.resize(min(640, desktop_size(self)[0]), min(490, height))
        box = layout(dlg, pad=12 if height < 400 else 22, gap=6 if height < 400 else 10)
        count = e["words"]
        unit = "слов"
        if count % 100 not in range(11, 15):
            if count % 10 == 1:
                unit = "слово"
            elif count % 10 in (2, 3, 4):
                unit = "слова"
        words = self.t(unit, "word" if count == 1 else "words")
        seconds = f"{e['duration']:.1f}"
        timing = self.t(f"{seconds.replace('.', ',')} с", f"{seconds} s")
        elapsed = self.t(f"{e['elapsed']:.0f} мс", f"{e['elapsed']:.0f} ms")
        box.addWidget(label(
            f"{e['engine']}    ·    {timing}    ·    {count} {words}    ·    {elapsed}",
            "muted", True,
        ))
        for k, title in [
            ("raw", self.t("Распознано", "Transcript")),
            ("text", self.t("Результат", "Result")),
        ]:
            box.addWidget(label(title, "headline"))
            text = QPlainTextEdit(e[k])
            if height < 360:
                text.setMinimumHeight(54)
            text.setAccessibleName(title)
            text.setTabChangesFocus(True)
            text.setReadOnly(True)
            box.addWidget(text)

        ref = e["id"], e["at"]

        def remove():
            if not self.confirm(self.t("Удалить диктовку?", "Delete dictation?")):
                return
            if ref in self.reprocessing:
                self.reprocessing[ref].set()
            try:
                deleted = self.store.delete_record(*ref, expected=e)
            except (sqlite3.Error, OSError):
                self.storage_error(dlg)
                return
            if self.last_record == ref:
                self.forget_last()
            if not deleted:
                self.notify(self.t("Запись изменилась или недоступна", "Entry changed or unavailable"))
            dlg.accept()
            self.refresh_history()

        def retry():
            if self.private or self.shutting or getattr(self, "suspended", False):
                return
            cfg = self.dictation_cfg()
            if cfg["edit"] == "openai" and not cfg["local"] and not self.confirm(
                self.t("Отправить текст этой диктовки в OpenAI для повторной обработки?",
                       "Send this dictation text to OpenAI for reprocessing?")
            ):
                return
            if (self.shutting or self.private or getattr(self, "suspended", False)
                    or ref in self.reprocessing or not self.current_record(e, dlg)):
                return
            try:
                args = (e["raw"], cfg, "", self.store.terms("dict"), self.store.terms("snippet"))
            except (sqlite3.Error, OSError):
                self.storage_error(dlg)
                return
            cancelled = HistoryJob(e, cfg["days"])
            self.reprocessing[ref] = cancelled

            def work():
                result, failed = "", True
                try:
                    if not cancelled.is_set() and not self.shutting:
                        result, failed = editing.process(*args, cancel=cancelled)
                except Exception:
                    # Do not log dictation content or exception details from an editor.
                    pass
                try:
                    self.processed.emit(*ref, result, failed)
                except RuntimeError:
                    pass  # The window was destroyed during shutdown.

            try:
                threading.Thread(target=work, daemon=True).start()
            except RuntimeError:
                self.reprocessing.pop(ref, None)
                self.notify(self.t("Редактор недоступен", "Editor unavailable"))
                return
            dlg.accept()

        edit = button(self.t("Обработать заново", "Reprocess"), retry)
        if ref in self.reprocessing:
            edit.setText(self.t("Обрабатываем…", "Processing…"))
            edit.setEnabled(False)
        elif self.private:
            edit.setEnabled(False)
            edit.setToolTip(self.t("Недоступно в режиме инкогнито", "Unavailable in incognito"))
        box.addLayout(
            row(
                button(self.t("Удалить", "Delete"), remove),
                None,
                edit,
                button(
                    self.t("Копировать", "Copy"),
                    lambda: self.copy_record(e, dlg),
                    "primary",
                ),
            )
        )
        # Enter in a read-only transcript must not default to Delete or Copy.
        for action in dlg.findChildren(QPushButton):
            action.setAutoDefault(False)
        self.record_view = (dlg, e)
        try:
            dlg.exec()
        finally:
            self.record_view = None
            dlg.deleteLater()

    def cancel_reprocessing(self, *, missing_only=False):
        for ref, job in self.reprocessing.items():
            if missing_only:
                try:
                    if self.store.has_record(*ref):
                        continue
                except (sqlite3.Error, OSError):
                    pass
            job.set()

    def after_process(self, key, at, result, failed):
        cancelled = self.reprocessing.pop((key, at), None)
        if self.shutting or (cancelled is not None and cancelled.is_set()):
            return
        if failed:
            self.notify(self.t("Редактор недоступен", "Editor unavailable"))
            return
        try:
            original = cancelled.entry if isinstance(cancelled, HistoryJob) else None
            changed = self.store.update_text(key, at, result, expected=original)
        except (sqlite3.Error, OSError):
            self.storage_error(self)
            return
        if changed:
            if self.last_record == (key, at):
                # An explicit repeat follows the corrected entry. Do not send
                # either revision via an old delayed click or modifier retry.
                self.last = result
                if not self.active:
                    self.delivery_id += 1
                    if self.click or self.repeat_pending:
                        self.stop_wait()
            self.refresh_history()

    def confirm(self, text):
        return (
            QMessageBox.question(
                self, "SayGoose", text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            == QMessageBox.Yes
        )

    def clear_history(self):
        if self.active:
            self.notify(self.t("Сначала завершите запись", "Finish dictation first"))
            return
        if self.confirm(
            self.t(
                "Удалить все диктовки и сохранённое аудио без возможности восстановления?",
                "Permanently delete all history and saved audio?",
            )
        ):
            self.forget_last()
            self.cancel_reprocessing()
            try:
                self.store.delete("history")
            except (sqlite3.Error, OSError):
                self.storage_error(self)
                return
            if self.current == 1:
                self.search.blockSignals(True)
                self.search.clear()
                self.search.blockSignals(False)
            self.refresh_history()

    def vocabulary(self, kind):
        vocab = kind == "dict"
        header = row(label(self.titles[self.current], "title"), None, gap=5 if self.narrow else 8)
        try:
            entries = self.store.terms(kind)
        except (sqlite3.Error, OSError):
            self.body.addLayout(header)
            self.read_retry(self.body, lambda: self.navigate(self.current))
            return
        if vocab:
            header.addWidget(button(self.t("Импорт", "Import"), lambda: self.exchange(True)))
            header.addWidget(button(self.t("Экспорт", "Export"), lambda: self.exchange(False)))
        if entries:
            header.addWidget(button(self.t("Добавить", "Add new"), lambda: self.entry(kind), "primary"))
        self.body.addLayout(header)
        if not entries:
            title = (
                self.t("Ваши слова и термины", "Words you use")
                if vocab
                else self.t("Одна фраза вместо абзаца", "Say less, write more")
            )
            body = (
                self.t(
                    "Укажите варианты произношения и нужное написание.",
                    "Set pronunciations and preferred spelling.",
                )
                if vocab
                else self.t(
                    "Сохраните адрес, ссылку или подпись и задайте голосовое сокращение.",
                    "Save an address, link or signature and choose a spoken shortcut.",
                )
            )
            self.body.addWidget(
                Banner(
                    title, body, self.t("Создать запись", "Create entry"), lambda: self.entry(kind)
                )
            )
            return
        frame = panel()
        box = layout(frame, pad=14)
        for i, e in enumerate(entries):
            if i:
                box.addWidget(panel("line"))
            desc = e["phrase"] + "  →  " + e["value"]
            scope = label("", "muted")
            scope.ensurePolished()
            scope.setText(scope.fontMetrics().elidedText(e["scope"], Qt.ElideMiddle, 150))
            scope.setAccessibleName(e["scope"])
            box.addLayout(
                row(
                    (PreviewLabel(desc, 230), 1),
                    scope,
                    button(
                        "•••", lambda e=e: self.entry(kind, e), "flat", self.t("Изменить", "Edit")
                    ),
                )
            )
        self.body.addWidget(frame)

    def entry(self, kind, old=None):
        if self.active:
            self.notify(self.t("Сначала завершите запись", "Finish dictation first"))
            return
        d = QDialog(self)
        d.setWindowTitle(self.titles[self.current])
        height = desktop_size(self)[1]
        d.resize(520, min(370, height))
        box = layout(d, pad=12 if height < 360 else 20, gap=6 if height < 360 else 10)
        fields = {}
        for k, name in [
            (
                "phrase",
                self.t(
                    "Произношение · варианты через |", "Pronunciation · separate variants with |"
                ),
            ),
            ("value", self.t("Текст для вставки", "Text to insert")),
            (
                "scope",
                self.t(
                    "Программы через запятую · пусто для всех",
                    "Apps separated by commas · empty for all",
                ),
            ),
        ]:
            box.addWidget(label(name))
            w = QPlainTextEdit() if k == "value" else QLineEdit()
            if isinstance(w, QLineEdit):
                # An imported alias list can exceed Qt's 32,767 UTF-16 default.
                w.setMaxLength(2**31 - 1)
            w.setAccessibleName(name)
            if k == "value":
                w.setTabChangesFocus(True)
                if height < 360:
                    w.setMinimumHeight(48)
            if old:
                if k == "value":
                    w.setPlainText(old[k])
                else:
                    w.setText(old[k])
            fields[k] = w
            box.addWidget(w)
        scope = fields["scope"]
        scope.setPlaceholderText("telegram, discord, code")
        if not self.store.cfg["context"]:
            hint = label(self.t(
                "Для этого правила включите учёт приложений в разделе «Приватность».",
                "Enable app context in Privacy to use this rule.",
            ), "muted", True)
            box.addWidget(hint)

            def scope_changed(value):
                active = bool(value.strip())
                hint.setVisible(active)
                scope.setAccessibleDescription(hint.text() if active else "")

            scope.textChanged.connect(scope_changed)
            scope_changed(scope.text())

        def save():
            data = {
                "phrase": fields["phrase"].text(),
                "value": editor_text(fields["value"], old["value"] if old else ""),
                "scope": fields["scope"].text(),
            }
            if old:
                data["id"] = old["id"]
            try:
                self.store.put(kind, [data], previous=old)
            except ValueError as e:
                QMessageBox.warning(d, "SayGoose", str(e))
                return
            except (sqlite3.Error, OSError):
                self.storage_error(d)
                return
            d.accept()

        def delete():
            if self.confirm(self.t("Удалить запись?", "Delete entry?")):
                try:
                    if not self.store.delete_term(kind, old):
                        self.notify(self.t("Запись изменилась или недоступна", "Entry changed or unavailable"))
                except (sqlite3.Error, OSError):
                    self.storage_error(d)
                    return
                d.accept()

        save_entry = button(self.t("Сохранить", "Save"), save, "primary")
        save_entry.setDefault(True)
        box.addLayout(
            row(
                button(self.t("Удалить", "Delete"), delete) if old else None,
                None,
                button(self.t("Отмена", "Cancel"), d.reject),
                save_entry,
            )
        )
        if d.exec():
            self.cancel_reprocessing()
            self.navigate(self.current)
        d.deleteLater()

    def exchange(self, load):
        if load and self.active:
            self.notify(self.t("Сначала завершите запись", "Finish dictation first"))
            return
        chooser = QFileDialog.getOpenFileName if load else QFileDialog.getSaveFileName
        path, _ = chooser(self, "SayGoose", "dictionary.json", "JSON (*.json)")
        if not path:
            return
        try:
            if load:
                items = json.loads(Path(path).read_text(encoding="utf-8-sig"))
                if not isinstance(items, list):
                    raise ValueError()
                if not self.confirm(
                    self.t(
                        "Добавить слова и заменить совпадающие записи?",
                        "Merge and replace matching entries?",
                    )
                ):
                    return
                # Exports are newest first. Insert oldest first to preserve alias priority.
                self.store.put("dict", reversed(items), merge=True)
                self.cancel_reprocessing()
                self.navigate(2)
            else:
                items = [
                    {k: r[k] for k in ("phrase", "value", "scope")}
                    for r in self.store.terms("dict")
                ]
                payload = json.dumps(items, ensure_ascii=False, indent=2).encode("utf-8")
                output = QSaveFile(path)
                if not output.open(QIODevice.WriteOnly):
                    raise OSError()
                if output.write(payload) != len(payload):
                    output.cancelWriting()
                    raise OSError()
                if not output.commit():
                    raise OSError()
        except (ValueError, RecursionError):
            QMessageBox.warning(
                self, "SayGoose",
                self.t(
                    "Проверьте формат JSON и записи словаря. Данные не изменены.",
                    "Check the JSON format and dictionary entries. No changes were made.",
                ),
            )
        except (OSError, sqlite3.Error):
            QMessageBox.warning(
                self, "SayGoose",
                self.t(
                    "Не удалось открыть или сохранить словарь. Проверьте доступ к файлу.",
                    "Could not open or save the dictionary. Check file permissions.",
                ),
            )
