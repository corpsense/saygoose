import os
import sqlite3
import sys
import threading
import time
import winsound

import channel

if __name__ == "__main__":
    channel.boot()

# NumPy in the GUI only meters short audio blocks. Avoid an idle BLAS team
# per application. Respect explicit operator settings and the ASR thread budget.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

from PySide6.QtCore import QLockFile, Qt, QTimer, Signal
from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

import models
import native
import updates
from audio import Capture
from ducking import SoundGuard
from engine_host import effective
from hub import Hub
from overlay import Overlay
from pipeline import Pipeline, Session
from storage import ROOT, Store, profile_language


class Flow(Hub):
    release_result = Signal(object)
    suspending = Signal()
    stopping = Signal()
    model_issue_changed = Signal()
    TAP_SECONDS = 0.24
    DOUBLE_GAP = 0.40
    CLICK_SECONDS = 30.0
    DEVICE_TIMEOUT_MS = Capture.DEVICE_TIMEOUT_MS

    def __init__(self, store):
        self.active = None
        self.suspended = False
        self.warming_cfg = None
        self.warm_failed = False
        self.failed_model = None
        self.last_tap = None
        self.last = ""
        self.last_record = None
        self.repeat_pending = False
        self.shutting = False
        self.updating = False
        self.pending_update = None
        self.restart_after_update = False
        self.update_notice = ""
        self.cancel_update = threading.Event()
        self.delivery_id = 0
        super().__init__(store)
        self.overlay = Overlay()
        self.sound_guard = SoundGuard()
        self.ducked = False
        self.paste = native.Paste()
        self.pipe = Pipeline()
        self.pipe.warmed.connect(self.warmed)
        self.pipe.failed.connect(self.failed)
        self.pipe.done.connect(self.done)
        self.pipe.preview.connect(self.preview)
        self.keys = native.Hotkeys(self.hotkey)
        try:
            self.keys.bind(self.store.cfg, check_cancel=True)
        except ValueError as e:
            self.shortcut_error = str(e)
            self.navigate(0)
            self.notify(str(e))
        self.click_timer = QTimer(self)
        self.click_timer.setTimerType(Qt.PreciseTimer)
        self.click_timer.setInterval(12)
        self.click_timer.timeout.connect(self.poll_click)
        self.click = None
        self.click_until = 0.0
        self.device_guard = QTimer(self)
        self.device_guard.setSingleShot(True)
        self.device_guard.setTimerType(Qt.PreciseTimer)
        self.device_guard.timeout.connect(self.check_device)
        self.focus_guard = QTimer(self)
        self.focus_guard.setInterval(80)
        self.focus_guard.timeout.connect(self.check_window)
        self.cleanup = QTimer(self)
        self.cleanup.timeout.connect(self.prune_history)
        self.cleanup.start(3600000)
        self.idle = QTimer(self)
        self.idle.setSingleShot(True)
        self.idle.timeout.connect(self.sleep_engine)
        self.keys.power_changed = self.power_changed
        self.keys.hold_committed = self.hold_committed
        self.keys.watch_session(self)
        self.warm()
        self.release_result.connect(self.on_release)
        self.update_timer = QTimer(self)
        self.update_timer.timeout.connect(self.scheduled_check)
        if "--verify" not in sys.argv and store.root == ROOT:
            self.update_timer.start(24 * 60 * 60 * 1000)
            QTimer.singleShot(8000, self.scheduled_check)

    def prune_history(self):
        try:
            removed = self.store.prune()
            if removed:
                self.cancel_reprocessing(missing_only=True)
            if self.last_record and not self.store.has_record(*self.last_record):
                self.forget_last()
            if removed:
                self.refresh_history()
        except (OSError, sqlite3.Error):
            # A failed purge must not keep an expired result visible or usable.
            days = self.store.cfg["days"]
            if self.last_record and days and self.last_record[1] < time.time() - 86400 * days:
                self.forget_last()
            self.cancel_reprocessing(missing_only=True)
            self.refresh_history()
            self.notify(self.t(
                "Не удалось очистить старую историю. Проверьте место на диске и доступ к папке.",
                "Could not remove expired history. Check disk space and folder permissions.",
            ))

    def update_preferences(self, before):
        cfg = self.store.cfg
        if any(before[k] != cfg[k] for k in ("updates", "auto_apply", "update_source")):
            self.pending_update = None
            self.show_offer(None)
            self.update_notice = ""
            self.cancel_update.set()
            self.cancel_update = threading.Event()
            if cfg["updates"] and self.store.root == ROOT:
                QTimer.singleShot(500, self.scheduled_check)

    def scheduled_check(self):
        if self.store.cfg["updates"] and not self.shutting and not self.pending_update:
            self.check_release(self.store.cfg["update_source"], None)

    def check_release(self, source, dialog=None):
        if self.updating or self.shutting:
            if dialog:
                dialog.update_status.setText(self.t("Проверка уже идёт…", "Already checking…"))
            return
        if dialog:
            dialog.check_update.setEnabled(False)
            dialog.update_status.setText(
                self.t("Проверяем подпись выпуска…", "Checking release signature…")
            )
        self.updating = True
        stop = self.cancel_update

        def run():
            try:
                data = updates.latest(source, stop)
                result = ("checked", data)
            except Exception as exc:
                result = ("error", updates.failure_kind(exc))
            if not self.shutting:
                self.release_result.emit((source, dialog, stop, *result))

        try:
            threading.Thread(target=run, daemon=True).start()
        except (RuntimeError, OSError):
            self.on_release((source, dialog, stop, "error", "busy"))

    def on_release(self, result):
        from shiboken6 import isValid

        source, dialog, stop, event, data = result
        if self.shutting:
            return
        self.updating = False
        if dialog is not None and isValid(dialog) and dialog.isVisible():
            dialog.check_update.setEnabled(True)
        if stop.is_set():
            if self.store.cfg["updates"]:
                QTimer.singleShot(0, self.scheduled_check)
            return
        if dialog is not None:
            if not isValid(dialog) or not dialog.isVisible():
                return
            if source != dialog.release_source():
                return
        elif not self.store.cfg["updates"] or source != self.store.cfg["update_source"]:
            return

        def status(ru, en):
            if dialog:
                dialog.update_status.setText(self.t(ru, en))
            else:
                self.update_notice = self.t(ru, en)
                if not self.isVisible() or not self.offer:
                    self.notify(self.update_notice)

        if event in ("error", "stage_error"):
            if event == "stage_error" and not dialog and self.offer:
                self.show_offer(self.offer, "error")
            hints = {
                "busy": ("Не удалось начать обновление. Повторите позже.",
                         "Could not start the update. Try again later."),
                "space": ("Недостаточно места на диске. Освободите место и повторите.",
                          "Not enough disk space. Free some space and try again."),
                "path": ("Путь к файлам обновления слишком длинный. Текущая версия сохранена.",
                         "The update path is too long. Your current version is unchanged."),
                "access": ("Нет доступа к файлам обновления. Проверьте права и повторите.",
                           "Cannot access update files. Check folder permissions and try again."),
            }
            if dialog:
                status(*hints.get(data, (
                    "Проверьте источник, соединение и подпись выпуска.",
                    "Check the source, connection and signature.",
                )))
            elif data in hints and event == "stage_error":
                self.update_notice = self.t(*hints[data])
                if self.offer:
                    self.offer_status.setToolTip(self.update_notice)
                self.notify(self.update_notice)
            return
        if event in ("downloaded", "install_now"):
            if dialog is not None:
                if self.active:
                    status(
                        "Завершите запись и повторите проверку.",
                        "Finish dictation and check again.",
                    )
                    return
                self.pending_update = (*data, False)
                dialog.reject()
                QTimer.singleShot(0, self.shutdown)
            elif event == "install_now":
                self.apply_offer(*data)
            elif self.store.cfg["auto_apply"]:
                self.pending_update = (*data, True)
                if "format" in data[1]:
                    self.show_offer(data[1], "ready")
                version = data[1]["version"]
                status(
                    f"Доступно обновление {version}. Установка при выходе из SayGoose.",
                    f"Update {version} is ready. It will install when you quit SayGoose.",
                )
            return
        if not data:
            if dialog:
                status("Установлена последняя версия.", "SayGoose is up to date.")
            elif not self.pending_update:
                self.show_offer(None)
            return
        version = data["version"]
        if "format" in data and self.store.cfg["updates"] and source == self.store.cfg["update_source"]:
            state = "available" if updates.INSTALLED else "developer"
            if self.pending_update and self.pending_update[1] == data:
                state = "ready"
            self.show_offer(data, state)
        if not updates.INSTALLED:
            status(
                f"Доступна версия {version}. Для обновления используйте установщик с GitHub.",
                f"Version {version} available. Use the GitHub installer to update this copy.",
            )
            return
        if dialog is None:
            if not self.store.cfg["auto_apply"] or not updates.INSTALLED:
                status(
                    f"Доступна версия {version}. Откройте настройки обновлений.",
                    f"Version {version} available in Settings.",
                )
                return
        else:
            size = updates.download_size(data) / 1e6
            if (
                QMessageBox.question(
                    dialog,
                    "SayGoose",
                    self.t(
                        f"Скачать SayGoose {version} ({size:.2f} МБ) и выйти для установки?",
                        f"Download SayGoose {version} ({size:.2f} MB) and quit to install?",
                    ),
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                != QMessageBox.Yes
            ):
                return
            dialog.check_update.setEnabled(False)
            status("Загрузка и проверка файла…", "Downloading and verifying…")
        self.stage_release(source, data, stop, dialog)

    def stage_release(self, source, data, stop, dialog=None, *, install=False):
        self.updating = True
        if not dialog and "format" in data:
            self.show_offer(data, "downloading")

        def download():
            try:
                path = updates.stage(source, data, stop)
                answer = ("install_now" if install else "downloaded", (path, data))
            except Exception as exc:
                answer = ("stage_error", updates.failure_kind(exc))
            if not self.shutting:
                self.release_result.emit((source, dialog, stop, *answer))

        try:
            threading.Thread(target=download, daemon=True).start()
        except (RuntimeError, OSError):
            self.on_release((source, dialog, stop, "stage_error", "busy"))

    def can_install(self):
        if self.shutting or self.updating or self.suspended or QApplication.activeModalWidget():
            return False
        if self.active or self.click or self.practice:
            return False
        return True

    def offer_busy(self):
        if self.shutting or self.updating:
            return
        previous = self.offer_state
        if previous in ("busy", "downloading"):
            previous = "available"
        self.show_offer(self.offer, "busy")
        QTimer.singleShot(2400, self, lambda: self.show_offer(self.offer, previous)
                          if self.offer_state == "busy" else None)

    def install_offer(self):
        cfg = self.store.cfg
        if not self.offer or not cfg["updates"]:
            return
        if not self.can_install():
            self.offer_busy()
            return
        if not updates.INSTALLED:
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices

            QDesktopServices.openUrl(QUrl("https://github.com/corpsense/saygoose/releases/latest"))
            return
        if self.pending_update and self.pending_update[1] == self.offer:
            self.apply_offer(*self.pending_update[:2])
        else:
            self.stage_release(cfg["update_source"], self.offer, self.cancel_update, install=True)

    def apply_offer(self, path, data):
        if not updates.INSTALLED or "format" not in data or data != self.offer:
            return
        if not self.can_install():
            self.offer_busy()
            return
        try:
            # Recheck the signature and staged files before closing the running copy.
            updates.launch(path, data, False)
        except Exception:
            self.pending_update = None
            self.show_offer(data, "error")
            return
        self.pending_update = None
        self.restart_after_update = True
        self.shutdown()

    def restore_previous(self, dialog, version):
        if self.active or self.updating or self.shutting:
            dialog.update_status.setText(
                self.t(
                    "Дождитесь завершения записи или обновления.",
                    "Finish recording or wait for the update to finish.",
                )
            )
            return
        if (
            QMessageBox.question(
                dialog,
                "SayGoose",
                self.t(
                    f"Вернуться к SayGoose {version} и выйти? История, словарь и модели сохранятся. Автоустановка отключится. После выхода откройте SayGoose снова.",
                    f"Restore SayGoose {version} and quit? History, dictionary and models will stay. Automatic installation will turn off. Reopen SayGoose after it quits.",
                ),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        if self.active or self.updating or self.shutting:
            return
        was_enabled = self.store.cfg["auto_apply"]
        try:
            self.store.save({"auto_apply": False})
        except (OSError, sqlite3.Error, ValueError):
            dialog.update_status.setText(self.t(
                "Не удалось отключить автоустановку. Проверьте доступ к профилю.",
                "Could not disable automatic installation. Check access to your profile.",
            ))
            return
        try:
            updates.rollback(version)
        except Exception:
            if self.store.cfg["auto_apply"] != was_enabled:
                try:
                    self.store.save({"auto_apply": was_enabled})
                except (OSError, sqlite3.Error, ValueError):
                    dialog.cfg["auto_apply"] = False
                    dialog.controls["auto_apply"].setChecked(False)
                    dialog.update_status.setText(self.t(
                        "Не удалось вернуть предыдущую версию. Автоустановка осталась выключена.",
                        "Could not restore the previous version. Automatic installation is still off.",
                    ))
                    return
            dialog.update_status.setText(
                self.t(
                    "Не удалось проверить предыдущую версию. SayGoose не изменён.",
                    "Previous version could not be verified. SayGoose is unchanged.",
                )
            )
            return
        self.pending_update = None
        self.cancel_update.set()
        dialog.reject()
        self.shutdown()

    def power_changed(self, asleep: bool):
        if self.shutting:
            return
        self.suspended = asleep
        if asleep:
            self.cancel_reprocessing()
            self.abort()
            self.suspending.emit()
            self.paste.restore()
            self.overlay.hide()
            self.sleep_engine()
        elif self.store.cfg["power"] == "ready" and not self.store.cfg["game"]:
            self.warm()

    def arm_idle(self):
        mode = "eco" if self.store.cfg["game"] else self.store.cfg["power"]
        self.idle.stop()
        if mode != "ready" and not self.shutting and not self.suspended:
            self.idle.start(30000 if mode == "eco" else 300000)

    def sleep_engine(self):
        if (
            self.active
            or self.shutting
            or (not self.suspended and self.store.cfg["power"] == "ready" and not self.store.cfg["game"])
        ):
            return
        self.warming_cfg = None
        self.warm_failed = False
        self.pipe.cancel_warm()
        self.sound_guard.close()
        self.pipe.close_engine(interrupt=self.suspended)
        cfg = effective(self.dictation_cfg())
        name = models.label(cfg["model"]) if cfg["engine"] == "local" else "OpenAI"
        self.status = name + self.t("  ·  В ожидании", "  ·  Standby")
        if self.current == 0:
            self.engine_label.setText(self.status)

    def warm(self, force=False):
        if self.suspended or self.shutting:
            return
        self.arm_idle()
        if (
            not force
            and "--verify" not in sys.argv
            and (
                self.store.cfg["game"]
                or self.store.cfg["power"] == "eco"
                or (
                    self.store.cfg["power"] != "ready"
                    and "--tray" in sys.argv
                    and not self.isVisible()
                )
            )
        ):
            self.sleep_engine()
            return
        self.prepare_model()

    def prepare_model(self):
        self.status = self.t("Подготовка модели…", "Warming up…")
        if self.current == 0:
            self.engine_label.setText(self.status)
        self.warming_cfg = self.dictation_cfg()
        if self.active and "--verify" not in sys.argv:
            self.pipe.warm(self.warming_cfg, recording=True)
        else:
            self.pipe.warm(self.warming_cfg)

    def warmed(self, cfg, result):
        if cfg is not self.warming_cfg or cfg != self.dictation_cfg() or self.shutting:
            return
        self.warming_cfg = None
        self.show_engine_status(cfg, result)

    def show_engine_status(self, cfg, result):
        self.warm_failed = result not in ("CPU", "CUDA", "OpenAI")
        requested = cfg["model"]
        cfg = effective(cfg)
        model_error = result.startswith(("Model error · ", "Ошибка модели · "))
        failed = self.failed_model
        if cfg["engine"] == "local":
            if model_error:
                self.failed_model = cfg["model"]
            elif result in ("CPU", "CUDA") and failed == cfg["model"]:
                self.failed_model = None
        if model_error:
            result = models.label(cfg["model"]) + self.t(" · ошибка запуска", " · failed to start")
        if result in ("CPU", "CUDA"):
            result = models.label(cfg["model"]) + "  ·  " + result
            if cfg["model"] != requested and cfg["power"] != "eco":
                name = requested.capitalize()
                result += self.t(f"  ·  временно вместо {name}", f"  ·  temporarily replacing {name}")
            if cfg["model"] == models.GIGA and cfg["review"]:
                second = self.pipe.speech.review
                result += (
                    (" + Turbo · " + second.device)
                    if second
                    else self.t(" · Turbo недоступна", " · Turbo unavailable")
                )
        elif result == "OpenAI":
            result = cfg["cloud_model"] + "  ·  OpenAI"
        self.status = result
        if self.current == 0:
            self.engine_label.setText(result)
        if failed != self.failed_model:
            self.model_issue_changed.emit()
            if self.current == 0:
                if self.isVisible():
                    self.navigate(0)
                else:
                    self.home_dirty = True

    def signal(self):
        if self.store.cfg["sounds"]:
            winsound.PlaySound("SystemAsterisk", winsound.SND_ALIAS | winsound.SND_ASYNC)

    def hold_committed(self):
        s = self.active
        return bool(s and s.mode == "hold" and not s.capture.stop.is_set()
                    and time.perf_counter() - s.started > self.TAP_SECONDS)

    def hotkey(self, action):
        if self.suspended or self.shutting:
            return
        try:
            return self.handle(action)
        except sqlite3.Error:
            self.abort()
            self.overlay.display("error", self.store.cfg, self.t(
                "Профиль занят · повторите попытку", "Profile busy · try again"
            ))
        except Exception:
            self.abort()
            self.overlay.display("error", self.store.cfg, self.t(
                "Диктовка прервана · повторите", "Dictation interrupted · try again"
            ))

    def handle(self, action):
        cfg = self.dictation_cfg()
        s = self.active
        now = time.perf_counter()
        from_pair = action == "pair_down"
        previous = self.last_tap
        self.last_tap = None
        if action == "pair_interrupt":
            if s and s.mode == "hold" and not s.capture.stop.is_set():
                if now - s.started > self.TAP_SECONDS:
                    return True
                self.abort()
                self.overlay.animate(0)
            return
        if action == "pair_up":
            if not s or s.mode != "hold" or s.capture.stop.is_set():
                return
            if now - s.started <= self.TAP_SECONDS:
                # A tap is a gesture, never a dictation to send or save.
                self.abort()
                self.last_tap = (now, s.practice)
                self.overlay.animate(0)
                return
            action = "release"
        elif from_pair:
            action = "toggle" if s and s.mode == "toggle" else "hold"
        if s:
            if action == "cancel":
                self.abort()
                self.overlay.display("cancelled", cfg, self.t("Отменено", "Cancelled"))
            elif not s.capture.stop.is_set() and (
                (action == "release" and s.mode == "hold") or action == s.mode == "toggle"
            ):
                self.stop_dictation(s)
            return
        if (self.click or self.repeat_pending) and action != "release":
            self.delivery_id += 1
            self.stop_wait()
            if action == "cancel":
                self.overlay.display("cancelled", cfg, self.t("Отменено", "Cancelled"))
                return
        if action == "cancel":
            # A native focus query can re-enter Qt while final delivery is in progress.
            self.delivery_id += 1
            self.overlay.display("cancelled", cfg, self.t("Вставка отменена", "Paste cancelled"))
            return
        if action == "release" or QApplication.activeModalWidget():
            return
        self.delivery_id += 1
        # Never turn an unattended practice dialog into a regular recording.
        if self.practice is not None:
            if action == "repeat" or not self.practice_ready():
                self.overlay.display("error", cfg, self.t(
                    "Сначала закройте пробу", "Close practice first"
                ))
                return
            cfg["audio"] = cfg["history"] = False
        if action == "repeat":
            if self.private:
                self.overlay.display("error", cfg, self.t("Повтор отключён", "Repeat disabled"))
            elif self.last:
                token = self.delivery_id
                # A UIA provider can pump WM_HOTKEY while resolving the target.
                self.keys.register("cancel")
                self.repeat_pending = True
                try:
                    dest = native.target(cfg["context"])
                except Exception:
                    # Do not let a stale provider failure abort a newer recording.
                    if token == self.delivery_id:
                        self.stop_wait()
                        self.overlay.display("error", cfg, self.t(
                            "Поле недоступно · выберите другое", "Field unavailable · choose another"
                        ))
                    return
                self.deliver(dest, self.last, token=token)
            else:
                self.overlay.display("error", cfg, self.t("Нет текста", "No text"))
            return
        if cfg["engine"] == "local" and not models.ready(effective(cfg)["model"]):
            self.overlay.display("error", cfg, self.t("Загрузите модель", "Download a model"))
            return
        s = Session(action, cfg, self.store.terms("dict"), self.store.terms("snippet"))
        # Focus can sit on Clear or Latency after keyboard navigation. The
        # whole active practice window is private, not just its text editor.
        s.practice = self.practice is not None
        if s.practice:
            self.practice_input.setFocus()
            self.practice_metrics.setText(self.practice_notice())
        self.active = s
        self.idle.stop()
        self.keys.register("cancel")
        if (
            from_pair
            and previous
            and now - previous[0] <= self.DOUBLE_GAP
            and previous[1] == s.practice
        ):
            s.mode = "toggle"
        if s.mode == "toggle":
            s.capture.hands_free = True
            s.capture.stop_key = cfg["hold"] if from_pair else cfg["toggle"]
        self.overlay.display("listening", cfg, capture=s.capture)
        s.stamp("widget")
        self.warm_if_needed()
        s.capture.limit_start(self.DEVICE_TIMEOUT_MS)
        self.device_guard.start(self.DEVICE_TIMEOUT_MS)
        self.pipe.start(s)
        if not s.practice:
            self.signal()

    def check_device(self):
        # A driver can block before the first callback or inside its close call.
        # Release the session on the GUI thread. Never steal the device lock from
        # its owner or time out a long recording or a slow decoder.
        s = self.active
        if s is None:
            return
        expected = "closed" if s.capture.stop.is_set() else "capture"
        if expected not in s.times or s.capture.late_start() or s.capture.missing_frames():
            self.failed(s, "mic:DeviceTimeout")
        elif expected == "capture":
            # The driver itself can hang between reads, even after a good start.
            self.device_guard.start(round(1000 * s.capture.FRAME_TIMEOUT))

    def stop_dictation(self, s):
        # The user may select a destination at any time up to this point.
        s.stamp("release")
        s.destination_ready.clear()
        s.capture.finish()
        self.device_guard.start(self.DEVICE_TIMEOUT_MS)
        self.restore_volume()
        self.overlay.display("processing", s.cfg)
        if s.practice and self.practice:
            self.practice_metrics.setText(self.t("Распознаём речь…", "Transcribing…"))
            QTimer.singleShot(2500, self, lambda: self.slow_practice(s))
        self.resolve_field(s)

    def slow_practice(self, session):
        if self.active is not session or not self.practice or not session.practice:
            return
        msg = self.t("Распознавание ещё идёт.", "Still transcribing.")
        if self.pipe.speech.device == "CPU" and session.cfg["model"] in ("turbo", "large-v3"):
            msg += self.t(
                " На процессоре это может занять несколько секунд. Для скорости попробуйте Whisper Tiny.",
                " This can take several seconds on CPU. For faster dictation, try Whisper Tiny.",
            )
        self.practice_metrics.setText(msg)

    def resolve_field(self, s, initial=None, attempt=0):
        if self.active is not s:
            return
        ids = None
        try:
            if not s.practice:
                ids = native.focus()
                if attempt and not ids:
                    raise native.FocusUnavailable
                if attempt and ids != initial:
                    s.focus_lost = True
                elif ids:
                    # A late snapshot can still reveal a password. It cannot
                    # identify the original editor, even inside the same HWND.
                    candidate = native.target(s.cfg["context"], probe=True, reject_password=True)
                    if candidate and candidate.identity != ids:
                        s.focus_lost = True
                    elif not attempt and candidate:
                        s.target = candidate
                    else:
                        current = native.focus()
                        if current and current != ids:
                            s.focus_lost = True
        except native.PasswordField:
            if self.active is not s:
                return
            # A password is never an invitation to arm another field or save the words.
            self.abort()
            self.overlay.display("error", s.cfg, self.t(
                "Поле пароля · диктовка отменена", "Password field · dictation cancelled"
            ))
            return
        except native.FocusChanged:
            s.focus_lost = True
        except Exception:
            # Missing UIA data is not a confirmed change. Once retries end,
            # only a fresh verified click can select a destination.
            expected = initial or ids
            if expected:
                try:
                    current = native.focus()
                except Exception:
                    current = None
                if current and current != expected:
                    s.focus_lost = True
                elif attempt < 3:
                    # Do not lose a click while waiting for a release-time snapshot.
                    if (self.active is s and not s.cfg.get("private") and s.cfg["cancel"]):
                        self.watch_click()
                    QTimer.singleShot(40, lambda: self.resolve_field(s, expected, attempt + 1))
                    return
        s.destination_ready.set()
        if self.active is not s:
            return
        if s.focus_lost and getattr(self, "click", None):
            self.stop_wait()
        if s.target:
            self.focus_guard.start()
        elif not s.practice and not s.cfg.get("private") and not s.focus_lost and s.cfg["cancel"]:
            self.watch_click()

    def watch_click(self):
        if not self.click:
            self.click = native.FieldClick()
            self.click.listen()
            self.click_timer.start()

    def stop_wait(self):
        self.repeat_pending = False
        self.click_timer.stop()
        self.retry_target = None
        if self.click:
            self.click.close()
        self.click = None
        self.click_until = 0.0
        if not self.active:
            self.keys.remove("cancel")
        if self.overlay.state == "waiting":
            self.overlay.animate(0)

    def await_field(self):
        if self.private or not self.last or self.suspended or self.shutting or not self.store.cfg["cancel"]:
            return False
        try:
            self.keys.register("cancel")
            self.watch_click()
        except Exception:
            self.stop_wait()
            return False
        self.click_until = time.monotonic() + self.CLICK_SECONDS
        cancel = self.store.cfg["cancel"]
        hint = self.t("Нажмите в поле ввода", "Click a text field")
        if cancel:
            hint += self.t(f" · {cancel} для отмены", f" · {cancel} to cancel")
        self.overlay.display("waiting", self.store.cfg, hint)
        return True

    def field_hint(self, ru, en, state="error"):
        hint = self.t(ru, en)
        repeat = self.store.cfg.get("repeat")
        if repeat and self.last and not self.private:
            hint += self.t(f" · Повтор {repeat}", f" · Retry {repeat}")
        self.overlay.display(state, self.store.cfg, hint)

    def poll_click(self):
        # UI Automation can pump Qt events during both lookup and delivery.
        if getattr(self, "_polling", False):
            return
        self._polling = True
        try:
            self._poll_click()
        finally:
            self._polling = False

    def _poll_click(self):
        now = time.monotonic()
        session = self.active
        if not self.click:
            return
        if (self.shutting or self.suspended or self.private or self.practice
                or QApplication.activeModalWidget()
                or (not session and (not self.last or now >= self.click_until))):
            expired = not session and self.last and now >= self.click_until
            self.stop_wait()
            if expired and not (self.shutting or self.suspended or self.private):
                self.field_hint("Время выбора истекло", "Field selection timed out")
            return
        if session and not session.destination_ready.is_set():
            return
        try:
            click = self.click
            dest = click.poll(now)
        except native.PasswordField:
            if self.click is not click or self.active is not session:
                return
            self.abort()
            self.overlay.display("error", self.store.cfg, self.t(
                "Поле пароля · вставка отменена", "Password field · paste cancelled"
            ))
            return
        except native.FocusChanged:
            if self.click is click and self.active is session:
                self.stop_wait()
                if session:
                    session.focus_lost = True
                else:
                    self.field_hint("Поле изменилось", "Field changed")
            return
        except Exception:
            # Never repeat an unbound hit or extend the original deadline.
            dest = None
            click.missed = True
        if self.click is not click or self.active is not session:
            return
        if not dest:
            if click.missed is True and not session:
                cancel = self.store.cfg["cancel"]
                self.field_hint(f"Поле недоступно · выберите другое · {cancel}",
                                f"Field unavailable · choose another · {cancel}", "waiting")
            return
        bound = getattr(self, "retry_target", None)
        if native.modifiers() or not click.current() or (bound and bound != dest):
            self.stop_wait()
            if session:
                session.focus_lost = True
            else:
                self.field_hint("Ввод прерван", "Input interrupted")
            return
        if session:
            # Keep the release-time editing context unchanged while recognition runs.
            self.stop_wait()
            session.clicked = dest
            self.focus_guard.start()
        elif time.monotonic() < self.click_until:
            self.deliver(dest, self.last, clicked=True)

    def restore_volume(self):
        if self.ducked:
            self.ducked = False
            self.sound_guard.stop()

    def warm_if_needed(self):
        if self.active and self.active.cfg["duck"]:
            self.sound_guard.start(self.active.cfg)
            self.ducked = True
        proc = self.pipe.speech.process
        if not proc or proc.poll() is not None or self.t("В ожидании", "Standby") in self.status:
            self.prepare_model()

    def check_window(self):
        session = self.active
        dest = (session.target or session.clicked) if session else None
        if not dest or session.focus_lost:
            return False
        try:
            ids = native.focus()
            if ids is None:
                return None
            if ids == dest.identity:
                field = native.target(probe=True)
                if field == dest and native.uncovered(dest):
                    return True
        except native.FocusChanged:
            pass
        except Exception:
            # Unknown is not a switch. Final delivery still requires a positive match.
            return None
        session.focus_lost = True
        if self.active is session:
            self.focus_guard.stop()
        return False

    def preview(self, s, result):
        if s is self.active:
            s.preview_text = result
            if s.practice and self.practice and not s.capture.stop.is_set():
                self.practice_metrics.setText("… " + result[-100:])

    def abort(self):
        self.device_guard.stop()
        self.stop_wait()
        self.last_tap = None
        self.delivery_id += 1
        self.focus_guard.stop()
        if self.active:
            if getattr(self.active, "practice", False) and self.practice:
                self.practice_metrics.setText(self.practice_notice())
            self.active.cancel()
        self.active = None
        self.keys.remove("cancel")
        self.restore_volume()
        self.arm_idle()

    def failed(self, s, msg):
        if self.active is not s:
            return
        self.abort()
        mic = msg.startswith("mic:")
        if mic:
            hints = {
                "DeviceBusy": ("Микрофон занят · повторите", "Microphone busy · try again"),
                "DeviceTimeout": ("Микрофон не отвечает · переподключите", "Microphone not responding · reconnect it"),
                "DeviceGone": ("Выберите доступный микрофон", "Select an available microphone"),
                "NoFrames": ("Нет сигнала · проверьте микрофон", "No signal · check the microphone"),
                "CaptureOverflow": ("Потеря звука · повторите фразу", "Audio dropped · try again"),
                "DeviceStopped": ("Микрофон отключён · подключите снова", "Microphone disconnected · reconnect it"),
            }
            msg = self.t(*hints.get(msg[4:], (
                "Проверьте доступ к микрофону", "Check microphone access"
            )))
        if s.practice and self.practice:
            if mic:
                msg_long = msg + self.t(
                    ". Проверьте доступ в Windows или выберите другое устройство в настройках звука.",
                    ". Check Windows permissions or choose another device in Sound settings.",
                )
                self.practice_metrics.setText(msg_long)
            else:
                self.practice_metrics.setText(msg)
        self.overlay.display("unavailable" if mic else "error", s.cfg, msg)

    def done(self, s, data, modifier_deadline=None):
        if self.active is not s or s.capture.cancel.is_set():
            return
        if getattr(self, "_polling", False) is True:
            QTimer.singleShot(15, lambda: self.done(s, data, modifier_deadline))
            return
        dest = s.target or s.clicked
        if dest and not s.focus_lost:
            if native.modifiers():
                # Slow CPU recognition must not consume the wait for key release.
                now = time.perf_counter()
                if modifier_deadline is None:
                    modifier_deadline = now + 3.0
                if now < modifier_deadline:
                    QTimer.singleShot(25, lambda: self.done(s, data, modifier_deadline))
                    return
                confirmed = False
            else:
                confirmed = self.check_window()
            if confirmed is None and s.focus_retries < 4:
                s.focus_retries += 1
                QTimer.singleShot(40, lambda: self.done(s, data, modifier_deadline))
                return
            if not confirmed:
                s.focus_lost = True
                dest = None
        # A COM provider can pump messages. Respect cancellation, a replacement
        # session and power changes that arrived during the last focus check.
        if self.active is not s or s.capture.cancel.is_set() or self.suspended or self.shutting:
            return
        token = self.delivery_id
        self.device_guard.stop()
        self.focus_guard.stop()
        self.active = None
        # Keep cancel registered through the last UIA check before native input.
        if s.practice:
            self.keys.remove("cancel")
        self.arm_idle()
        if self.warm_failed and self.warming_cfg is None:
            # The first real request can recover from a failed background warmup.
            host = self.pipe.speech
            cfg = self.dictation_cfg()
            if host.is_ready(effective(cfg)) and host.loaded == host.target(effective(s.cfg)):
                self.show_engine_status(cfg, host.device)
        if not s.practice and not s.cfg.get("private"):
            self.last = data["text"]
            self.last_record = None
        if data.pop("fallback"):
            self.notify(
                self.t(
                    "Редактор недоступен. Использован исходный текст.",
                    "Editor unavailable. Using raw transcript.",
                )
            )
        data["elapsed"] = 1000 * (time.perf_counter() - s.capture.released)
        if s.practice:
            if self.practice_ready() and self.practice_input.hasFocus():
                self.practice_input.insertPlainText(data["text"])
                self.practice_step(s.mode)
                s.stamp("insert")
                self.measure(s)
                self.overlay.display("success", self.store.cfg, self.t("Готово", "Done"))
            else:
                if self.practice:
                    self.practice_metrics.setText(self.t(
                        "Фокус изменился. Вернитесь в поле и повторите фразу.",
                        "Focus changed. Return to the practice field and try again.",
                    ))
                self.overlay.display("error", s.cfg, self.t("Поле изменилось", "Focus changed"))
            return
        saved = False
        if s.cfg["history"] and self.store.cfg["history"]:
            try:
                self.last_record = self.store.add(**data)
                saved = self.last_record is not None
            except Exception:
                self.notify(self.t("Не удалось сохранить историю", "Could not save history"))
        self.deliver(None if s.focus_lost else dest, data["text"], s, token=token, saved=saved)
        if saved and self.current == 0:
            if self.isVisible():
                self.navigate(0)
            else:
                self.home_dirty = True
        elif saved and self.current == 1:
            self.render_records()
        self.signal()

    def deliver(self, target, text, s=None, attempt=0, token=None, saved=False, *, clicked=False):
        try:
            self._deliver(target, text, s, attempt, token, saved, clicked)
        finally:
            # Nested messages may have started a new owner of the shortcut.
            if not (self.active or self.click or self.repeat_pending):
                self.keys.remove("cancel")

    def _deliver(self, target, text, s, attempt, token, saved, clicked):
        if token is None:
            token = self.delivery_id

        selection = self.click if clicked else None

        def owner():
            return (not self.active and not self.suspended and not self.shutting
                    and token == self.delivery_id and not (s and s.capture.cancel.is_set()))

        def valid():
            return owner() and (not clicked or (
                selection is not None and selection is self.click and selection.current()
                and time.monotonic() < self.click_until and self.last == text
            ))

        if not valid():
            return
        if s is None and not clicked:
            if self.repeat_pending and native._cancel_while_held(self.keys, action="repeat"):
                self.hotkey("cancel")
                return
            if native.modifiers() and attempt < 25:
                if not self.repeat_pending:
                    self.keys.register("cancel")
                    self.repeat_pending = True
                QTimer.singleShot(20, self, lambda: self.deliver(target, text, s, attempt + 1, token))
                return
            self.repeat_pending = False
        if s is None and self.last_record:
            # A tray change or another settings save can also prune the row.
            # Check its exact identity just before a delayed click or repeat.
            try:
                retained = self.store.has_record(*self.last_record, expected={"text": text})
            except (OSError, sqlite3.Error):
                retained = False
            if not retained:
                self.forget_last()
                self.overlay.display("error", self.store.cfg, self.t(
                    "Текст недоступен", "Text unavailable"
                ))
                return
        private = bool(s and s.cfg.get("private"))
        # A previously selected field is binding. A failed safety check must
        # never redirect its text to an unrelated future click.
        can_wait = target is None
        try:
            if private:
                sent = target is not None and self.paste.insert(target, text, private=True, valid=valid)
            else:
                sent = target is not None and self.paste.insert(target, text, valid=valid)
        except native.InputRejected:
            sent = can_wait = False
            # A zero-event refusal can permit one new click in that same
            # field only. Do not retry a clicked or uncertain dispatch.
            if s and not private and not s.clicked and target is not None:
                try:
                    can_wait = native.still_safe(target)
                except Exception:
                    pass
        except native.UncertainInput:
            if not owner():
                return
            # A partial SendInput or timed-out edit may already have reached the field.
            # Do not silently repeat that text on the next unrelated click.
            self.stop_wait()
            self.overlay.display("error", self.store.cfg, self.t(
                "Проверьте текст в поле", "Check the text in the field"
            ))
            return
        except Exception:
            sent = False
        if not owner():
            return
        if self.click and (sent or not can_wait):
            self.stop_wait()
        if sent:
            self.overlay.display("success", self.store.cfg, self.t("Готово", "Done"))
            if s:
                s.stamp("insert")
        elif private:
            self.overlay.display(
                "error",
                s.cfg,
                self.t("Не вставлено · без сохранения", "Not inserted · discarded"),
            )
        elif can_wait and s and not s.focus_lost and self.await_field():
            self.retry_target = target
            if target:
                self.field_hint("Windows отклонила ввод · нажмите в то же поле",
                                "Windows blocked input · click the same field", "waiting")
            return
        elif s and s.focus_lost:
            self.field_hint("Поле изменилось или недоступно", "Field changed or unavailable",
                            "saved" if saved else "error")
        else:
            self.field_hint("Вставка недоступна", "Paste blocked", "saved" if saved else "error")
        if s:
            self.measure(s)

    def measure(self, s):
        if s.capture.painted:
            s.stamp("paint", s.capture.painted)
        m = s.times
        self.last_metrics = m.copy()
        if "insert" not in m:
            return
        self.samples.append({**m, "practice": s.practice})
        self.samples = self.samples[-200:]
        if s.practice and self.practice is not None:
            elapsed = max(0, round(m["insert"] - m["release"]))
            timing = self.t(f"После отпускания {elapsed} мс", f"{elapsed} ms after release")
            self.practice_metrics.setText(timing + "  ·  " + self.practice_notice())

    def closeEvent(self, event):
        if not self.shutting and self.store.cfg["background"]:
            if QSystemTrayIcon.isSystemTrayAvailable():
                self.hide()
            else:
                # Remain reachable while Explorer is restarting, even during dictation.
                self.showMinimized()
            event.ignore()
        else:
            event.accept()
            self.shutdown()

    def shutdown(self, *, quitting=False):
        if self.shutting:
            return
        self.shutting = True
        self.pipe.cancel_warm()
        self.stopping.emit()
        self.cancel_reprocessing()
        self.cancel_update.set()
        self.abort()
        self.keys.unwatch_session()
        self.keys.clear()
        self.sound_guard.close()
        self.paste.finish()
        self.tray.hide()
        self.overlay.hide()
        self.pipe.close_engine(interrupt=True)
        self.pipe.worker.shutdown(wait=False)
        if quitting:
            # The event loop is already ending (e.g. Windows logoff).
            # Do not start a helper or enter a new modal loop here.
            return
        if self.pending_update and (
            not self.pending_update[2]
            or (self.store.cfg["updates"] and self.store.cfg["auto_apply"])
        ):
            try:
                updates.launch(*self.pending_update)
            except Exception:
                QMessageBox.warning(
                    self,
                    "SayGoose",
                    self.t("Не удалось запустить обновление", "Could not start update"),
                )
        QApplication.quit()


def profile_error():
    if "--verify" not in sys.argv:
        english = profile_language(ROOT) == "en"
        QMessageBox.warning(
            None, "SayGoose",
            "Cannot open the local profile. Check free disk space and folder permissions. "
            "Do not delete the database."
            if english else
            "Не удалось открыть профиль. Проверьте место на диске и права на папку. "
            "Не удаляйте базу данных.",
        )
    return 1


def open_profile():
    new_profile = not (ROOT / "flow.sqlite").exists()
    store = Store()
    try:
        if new_profile and (channel.BASE / "setup-ru").is_file():
            store.save({"ui": "ru"})
        models.apply_setup(store, channel.BASE, new_profile)
        # Discover a local model for a fresh profile only. Missing files must never
        # overwrite the installed user's choice (e.g. while a drive is offline).
        if new_profile and store.cfg["engine"] == "local" and not models.ready(store.cfg["model"]):
            for candidate in ("turbo", "small", "tiny", "large-v3", models.GIGA):
                if models.ready(candidate):
                    store.save({"model": candidate})
                    break
        return store
    except Exception:
        store.db.close()
        raise


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("SayGoose")
    app.setQuitOnLastWindowClosed(False)
    try:
        ROOT.mkdir(parents=True, exist_ok=True)
    except OSError:
        return profile_error()
    lock = QLockFile(str(ROOT / "flow.lock"))
    if not lock.tryLock(100):
        english = profile_language(ROOT) == "en"
        if lock.error() == QLockFile.LockError.LockFailedError:
            message = (
                "SayGoose is already running. Open it from the system tray."
                if english
                else "SayGoose уже работает. Откройте приложение из трея."
            )
            QMessageBox.information(None, "SayGoose", message)
        else:
            message = (
                "Cannot lock the SayGoose profile. Check folder permissions and free space."
                if english
                else "Не удалось заблокировать профиль SayGoose. Проверьте права на папку и место на диске."
            )
            QMessageBox.warning(None, "SayGoose", message)
            return 1
        return
    try:
        store = open_profile()
    except (OSError, sqlite3.Error, ValueError):
        lock.unlock()
        return profile_error()
    try:
        code, window = run_window(app, store)
    finally:
        try:
            store.db.close()
        finally:
            lock.unlock()
    if window.restart_after_update:
        try:
            updates.restart()
        except OSError:
            QMessageBox.warning(
                None, "SayGoose", window.t("Обновление установлено. Откройте SayGoose снова.",
                                       "Update installed. Open SayGoose again.")
            )
    return code


def run_window(app, store):
    if "--verify" in sys.argv:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

        from ducking import outputs

        Ed25519PublicKey.from_public_bytes(bytes.fromhex(updates.PUBLIC.read_text().strip()))
        list(outputs())
        store.cfg.update(
            power="ready",
            hold="F22",
            toggle="F23",
            repeat="F24",
            cancel="Ctrl+F22",
            engine="local",
            local=True,
            device="auto",
        )
    window = Flow(store)
    if store.invalid_prefs and "--verify" not in sys.argv:
        window.notify(window.t(
            "Некоторые настройки повреждены. Проверьте параметры диктовки и приватности.",
            "Some preferences could not be loaded. Check dictation and privacy settings.",
        ))
    if "--verify" in sys.argv:
        results = {}

        def check(cfg, state):
            results[cfg["model"]] = state
            ok = state in ("CPU", "CUDA")
            for model in ("tiny", "turbo", models.GIGA):
                if ok and models.ready(model) and model not in results:
                    window.pipe.warm(dict(cfg, model=model))
                    return
            import json

            (ROOT / "verified.txt").write_text(
                json.dumps(results, ensure_ascii=False), encoding="utf-8"
            )
            window.shutdown()
            app.exit(0 if ok else 1)

        window.pipe.warmed.connect(check)
        QTimer.singleShot(90000, lambda: app.exit(3))
    elif "--tray" not in sys.argv or not QSystemTrayIcon.isSystemTrayAvailable():
        window.show()
    app.aboutToQuit.connect(lambda: window.shutdown(quitting=True))
    try:
        return app.exec(), window
    finally:
        window.shutdown(quitting=True)


if __name__ == "__main__":
    sys.exit(main())
