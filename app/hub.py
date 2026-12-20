import json
import os
import re
import sqlite3
import threading
from datetime import date, datetime
from pathlib import Path

import psutil
from PySide6.QtCore import QEvent, QEasingCurve, QIODevice, QPropertyAnimation, QSaveFile, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QGraphicsOpacityEffect,
    QGridLayout,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QSystemTrayIcon,
    QWidget,
)

import audio
import editing
import models
import native
from engine_host import effective
from settings import Choice, Settings
from visual import brand_label, panel_is_light, tray_icon, Banner, button, glyph, label, layout, logo, panel, row, scroll, theme


def preview_label(text: str, limit: int):
    """Keep long URLs and identifiers inside the narrowest history or vocabulary row."""
    preview = label("", "", True)
    preview.ensurePolished()
    metrics = preview.fontMetrics()
    excerpt = text[:limit] + ("…" if len(text) > limit else "")
    preview.setText(
        re.sub(r"\S+", lambda m: metrics.elidedText(m[0], Qt.ElideMiddle, 350), excerpt)
    )
    return preview


class Hub(QMainWindow):
    processed = Signal(int, float, str, bool)

    def __init__(self, store):
        super().__init__()
        self.store = store
        self.setWindowTitle("SayGoose")
        self.setWindowIcon(logo())
        self.resize(1138, 750)
        self.setMinimumSize(940, 600)
        self.private = False
        self.stats_days = 0
        self.offer = None
        self.offer_state = ""
        self.dismissed_version = None
        self.home_dirty = False
        self.current = 0
        self.practice = None
        self.shortcut_error = ""
        self.samples = []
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

    def showEvent(self, event):
        super().showEvent(event)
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
        self.last = ""
        self.last_tap = None
        self.delivery_id += 1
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
        self.store.save(changes)
        self.sync_modes()
        self.samples.clear()
        self.navigate(self.current)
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
        self.tray.setIcon(tray_icon(panel_is_light()))
        if self.store.cfg["theme"] == "system":
            self.build()

    def build(self):
        cfg = self.store.cfg
        self.dark = cfg["theme"] == "dark" or (
            cfg["theme"] == "system"
            and QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        )
        QApplication.instance().setStyleSheet(theme(self.dark))
        outer = QWidget()
        self.setCentralWidget(outer)
        box = layout(outer, vertical=False, pad=8, gap=8)
        aside = QWidget()
        aside.setFixedWidth(198)
        left = layout(aside, gap=4)
        left.addSpacing(11)
        left.addLayout(row(label(" "), brand_label(self.dark), None))
        left.addSpacing(21)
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
        box.addWidget(aside)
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
        self.navigate(self.current)

    def build_update_card(self):
        self.update_card = panel("updateCard")
        box = layout(self.update_card, pad=12, gap=4)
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

    def navigate(self, i):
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
        self.surface.addWidget(area)
        self.body.setContentsMargins(30, 26, 30, 26)
        self.body.setSpacing(18)
        if i == 0:
            self.home()
        elif i == 1:
            self.history()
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
        if dlg.exec():
            self.shortcut_error = ""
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
            self.warm()
        dlg.deleteLater()

    def notify(self, msg):
        if self.tray.isVisible():
            self.tray.showMessage("SayGoose", msg, QSystemTrayIcon.Information, 3500)

    def home(self):
        self.home_dirty = False
        cfg = self.dictation_cfg()
        any_history = bool(self.store.records(limit=1))
        missing = cfg["engine"] == "local" and not models.ready(effective(cfg)["model"])
        unbound = bool(self.shortcut_error or not (cfg["hold"] or cfg["toggle"]))
        can_try = not missing and not unbound
        first_run = not any_history and not self.private
        self.body.addLayout(
            row(
                label(
                    self.t("Диктовка", "Dictation")
                    if any_history or self.private
                    else self.t("Добро пожаловать в SayGoose", "Welcome to SayGoose"),
                    "title",
                ),
                None,
                button(
                    self.t("Пробная диктовка", "Try dictating"), self.practice_window, "primary"
                ) if can_try and not first_run else None,
            )
        )
        top = layout(vertical=False, gap=20)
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
        else:
            title = self.t(
                f"Удерживайте {cfg['hold']} и говорите", f"Hold {cfg['hold']} to dictate"
            )
            desc = self.t(
                "Выберите поле до конца диктовки и отпустите клавиши для вставки.",
                "Choose a text field while dictating. Release to insert.",
            )
            if not cfg["hold"]:
                toggle = cfg["toggle"]
                title = self.t(f"Нажмите {toggle} и говорите", f"Press {toggle} to dictate")
                desc = self.t("Выберите поле и нажмите ещё раз для вставки.",
                              "Choose a field and press again to insert.")
            elif native.is_modifier_pair(cfg["hold"]):
                pair = cfg["hold"].replace("+", " + ")
                desc = self.t(
                    f"Выберите поле и отпустите для вставки. Для записи без удержания нажмите {pair} дважды, затем один раз для остановки.",
                    f"Choose a field and release to insert. Double-tap {pair} for hands-free. Press once more to finish.",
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
        try:
            dev = audio.devices()
            available = (cfg["mic"] in dev) if cfg["mic"] else audio.sd.default.device[0] >= 0
        except Exception:
            available = False
        mic = (
            (cfg["mic"].split(" · ")[0] or self.t("Системный микрофон", "Default microphone"))
            if available
            else self.t("Микрофон недоступен", "Microphone unavailable")
        )
        lines.addLayout(
            row(
                (label(mic, "", True), 1),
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
                self.body.addWidget(label(self.t(
                    "В пробном окне можно тренироваться без сохранения фраз в истории.",
                    "Try a phrase in the practice window. It won’t be saved to your history.",
                ), "muted", True))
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
        right.addWidget(
            label(self.t("По сохранённой истории", "Based on saved history"), "muted", True)
        )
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
        self.cards(self.body, self.store.records(limit=5), True)

    def refresh_stats(self):
        self.stats_days = self.period.currentData()
        for widget, value in zip(self.stat_values, self.store.stats(self.stats_days)):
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
        elif hold and "hold" not in self.practiced:
            title = self.t("Короткая фраза", "Short phrase")
            hint = self.t(
                f"Зажмите {hold}, скажите «Привет, SayGoose» и отпустите.",
                f"Hold {hold}, say “Hello, SayGoose” and release.",
            )
        elif (toggle or pair) and "toggle" not in self.practiced:
            title = self.t("Без удержания", "Hands-free")
            hint = self.t(
                f"Нажмите {toggle}, скажите ещё одну фразу и снова нажмите {toggle}.",
                f"Press {toggle}, say another phrase and press {toggle} again.",
            )
            if pair:
                hint = self.t(
                    f"Дважды быстро нажмите {pair} и говорите. Для остановки нажмите один раз.",
                    f"Double-tap {pair} and speak. Press it once to finish.",
                )
        else:
            title = (self.t("Оба режима освоены", "Both modes complete")
                     if hold and (toggle or pair)
                     else self.t("Проба завершена", "Practice complete"))
            hint = self.t(
                "Закройте пробу и выберите поле в другом приложении. Повторите диктовку там.",
                "Close practice, select a field in another app and dictate there.",
            )
        if cancel and (hold or toggle):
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
        if self.shortcut_error or not (cfg["hold"] or cfg["toggle"]):
            self.settings(4)
            return
        if cfg["engine"] == "local" and not models.ready(effective(cfg)["model"]):
            self.settings(2)
            return
        self.abort()  # Disarm pending field selection, repeat retries and double taps.
        d = QDialog(self)
        self.practice = d
        d.installEventFilter(self)
        d.resize(620, 430)
        d.setWindowTitle(self.t("Пробная диктовка", "Try dictating"))
        box = layout(d, pad=24, gap=15)
        self.practice_title = label("", "title", True)
        self.practice_hint = label("", "", True)
        box.addWidget(self.practice_title)
        box.addWidget(self.practice_hint)
        self.practiced = set()
        self.practice_step()
        self.practice_input = QPlainTextEdit()
        self.practice_input.setAccessibleName(self.t("Пробная диктовка", "Practice dictation"))
        self.practice_input.setTabChangesFocus(True)
        self.practice_input.setPlaceholderText(
            self.t("Результат появится здесь", "Your text will appear here")
        )
        box.addWidget(self.practice_input)
        self.practice_metrics = label(
            self.practice_notice(),
            "muted",
            True,
        )
        box.addWidget(self.practice_metrics)
        box.addLayout(
            row(
                button(self.t("Очистить", "Clear"), self.clear_practice),
                button(self.t("Задержки", "Latency"), self.latency_window, "flat"),
                None,
                button(self.t("Готово", "Done"), d.close, "primary"),
            )
        )
        d.finished.connect(self.end_practice)
        d.show()
        self.practice_input.setFocus()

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
        box.addLayout(row(reset, None, button(self.t("Готово", "Done"), d.accept, "primary")))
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

    def history(self):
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
        self.results = layout(gap=14)
        self.body.addLayout(self.results)
        self.search.textChanged.connect(lambda _: self.render_records())
        self.render_records()

    def render_records(self, limit=40):
        while self.results.count():
            w = self.results.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        records = self.store.records(self.search.text(), limit + 1)
        self.cards(self.results, records[:limit], False)
        if len(records) > limit:
            self.results.addWidget(
                button(self.t("Показать ещё", "Show more"), lambda: self.render_records(limit + 40))
            )

    def cards(self, box, records, compact):
        if not records:
            msg = self.t("Диктовки появятся здесь", "Your dictations will appear here")
            if not self.store.cfg["history"]:
                msg = self.t("Сохранение истории выключено", "History is off")
            elif not compact and self.search.text():
                msg = self.t("Совпадений нет", "No matches")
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
            short = preview_label(text, 270)
            short.setTextInteractionFlags(Qt.TextSelectableByMouse)
            copy = button(
                "",
                lambda t=text: QApplication.clipboard().setText(t),
                "flat",
                self.t("Копировать", "Copy"),
            )
            copy.setIcon(glyph("copy", self.dark))
            more = button(
                "•••", lambda e=entry: self.details(e), "flat", self.t("Подробности", "Details")
            )
            rows.addLayout(row(stamp, (short, 1), copy, more))

    def details(self, e):
        dlg = QDialog(self)
        dlg.setWindowTitle(datetime.fromtimestamp(e["at"]).strftime("%d.%m.%Y · %H:%M"))
        dlg.resize(640, 490)
        box = layout(dlg, pad=22)
        box.addWidget(
            label(
                f"{e['engine']}    ·    {e['duration']:.1f} s    ·    {e['words']} "
                + self.t("слов", "words")
                + f"    ·    {e['elapsed']:.0f} ms",
                "muted",
            )
        )
        for k, title in [
            ("raw", self.t("Распознано", "Transcript")),
            ("text", self.t("Результат", "Result")),
        ]:
            box.addWidget(label(title, "headline"))
            text = QPlainTextEdit(e[k])
            text.setAccessibleName(title)
            text.setTabChangesFocus(True)
            text.setReadOnly(True)
            box.addWidget(text)

        def remove():
            if self.confirm(self.t("Удалить диктовку?", "Delete dictation?")):
                self.store.delete("history", e["id"])
                if self.last == e["text"]:
                    self.last = ""
                dlg.accept()
                self.navigate(self.current)

        def retry():
            args = (
                e["raw"],
                self.dictation_cfg(),
                "",
                self.store.terms("dict"),
                self.store.terms("snippet"),
            )

            def work():
                result, failed = editing.process(*args)
                self.processed.emit(e["id"], e["at"], result, failed)

            threading.Thread(target=work, daemon=True).start()
            dlg.accept()

        box.addLayout(
            row(
                button(self.t("Удалить", "Delete"), remove),
                None,
                button(self.t("Обработать заново", "Reprocess"), retry),
                button(
                    self.t("Копировать", "Copy"),
                    lambda: QApplication.clipboard().setText(e["text"]),
                    "primary",
                ),
            )
        )
        dlg.exec()
        dlg.deleteLater()

    def after_process(self, key, at, result, failed):
        if failed:
            self.notify(self.t("Редактор недоступен", "Editor unavailable"))
        else:
            self.store.update_text(key, at, result)
        if self.current < 2:
            self.navigate(self.current)

    def confirm(self, text):
        return (
            QMessageBox.question(
                self, "SayGoose", text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            == QMessageBox.Yes
        )

    def clear_history(self):
        if self.confirm(
            self.t(
                "Удалить все диктовки и сохранённое аудио без возможности восстановления?",
                "Permanently delete all history and saved audio?",
            )
        ):
            self.store.delete("history")
            self.last = ""
            if self.current < 2:
                self.navigate(self.current)

    def vocabulary(self, kind):
        vocab = kind == "dict"
        header = row(label(self.titles[self.current], "title"), None)
        if vocab:
            header.addWidget(button(self.t("Импорт", "Import"), lambda: self.exchange(True)))
            header.addWidget(button(self.t("Экспорт", "Export"), lambda: self.exchange(False)))
        header.addWidget(button(self.t("Добавить", "Add new"), lambda: self.entry(kind), "primary"))
        self.body.addLayout(header)
        entries = self.store.terms(kind)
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
                    (preview_label(desc, 230), 1),
                    scope,
                    button(
                        "•••", lambda e=e: self.entry(kind, e), "flat", self.t("Изменить", "Edit")
                    ),
                )
            )
        self.body.addWidget(frame)

    def entry(self, kind, old=None):
        d = QDialog(self)
        d.setWindowTitle(self.titles[self.current])
        d.resize(520, 370)
        box = layout(d, pad=20)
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
            w.setAccessibleName(name)
            if k == "value":
                w.setTabChangesFocus(True)
            if old:
                if k == "value":
                    w.setPlainText(old[k])
                else:
                    w.setText(old[k])
            fields[k] = w
            box.addWidget(w)
        fields["scope"].setPlaceholderText("telegram, discord, code")

        def save():
            data = {k: (w.toPlainText() if k == "value" else w.text()) for k, w in fields.items()}
            if old:
                data["id"] = old["id"]
            try:
                self.store.put(kind, [data])
            except ValueError as e:
                QMessageBox.warning(d, "SayGoose", str(e))
                return
            d.accept()

        def delete():
            if self.confirm(self.t("Удалить запись?", "Delete entry?")):
                self.store.delete("terms", old["id"])
                d.accept()

        box.addLayout(
            row(
                button(self.t("Удалить", "Delete"), delete) if old else None,
                None,
                button(self.t("Отмена", "Cancel"), d.reject),
                button(self.t("Сохранить", "Save"), save, "primary"),
            )
        )
        if d.exec():
            self.navigate(self.current)
        d.deleteLater()

    def exchange(self, load):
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
