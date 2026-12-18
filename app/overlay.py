from collections import deque
from math import sin
from time import perf_counter

import win32api
import win32gui
from PySide6.QtCore import QPointF, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QFont, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QApplication, QWidget

from visual import ui_family


class Overlay(QWidget):
    def __init__(self):
        super().__init__(
            None,
            Qt.Tool
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowDoesNotAcceptFocus
            | Qt.WindowTransparentForInput,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.NoFocus)
        self.setWindowTitle("Flow · Dictation")
        self.fade = QPropertyAnimation(self, b"windowOpacity")
        self.fade.setDuration(125)
        self.fade.finished.connect(self.faded)
        self.clock = QTimer(self)
        self.clock.setTimerType(Qt.PreciseTimer)
        self.clock.timeout.connect(self.tick)
        self.expiry = QTimer(self)
        self.expiry.setSingleShot(True)
        self.expiry.timeout.connect(lambda: self.animate(0))
        self.state = "idle"
        self.cfg = {}
        self.capture = None
        self.wave = deque([0] * 21, maxlen=21)
        self.reference = 0.035
        self.dest = 1
        self.monitor = None
        self.message = ""
        self.stop_key = ""
        self.font_ui = QFont(ui_family())
        self.font_ui.setPixelSize(13)
        self.font_ui.setWeight(QFont.Medium)
        self.envelope = 0.0
        self.started = 0

    def animate(self, end):
        self.fade.stop()
        self.dest = end
        if self.cfg["motion"]:
            self.fade.setStartValue(self.windowOpacity())
            self.fade.setEndValue(float(end))
            self.fade.start()
        else:
            self.setWindowOpacity(end)
            self.faded()

    def faded(self):
        if self.dest == 0:
            self.hide()
            self.state = "idle"
            self.clock.stop()
            self.capture = None

    def locate(self):
        try:
            monitor = win32api.MonitorFromWindow(win32gui.GetForegroundWindow(), 2)
            info = win32api.GetMonitorInfo(monitor)
            # Windows keeps the screen origin in physical desktop coordinates.
            # Qt may report a marketing name instead of the DISPLAY device path.
            origin = tuple(info["Monitor"][:2])
            self.monitor = next(
                s
                for s in QApplication.screens()
                if (s.geometry().x(), s.geometry().y()) == origin or s.name() == info["Device"]
            )
        except Exception:
            self.monitor = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()

    def display(self, state, cfg, message="", capture=None):
        self.expiry.stop()
        if cfg.get("game"):
            cfg = dict(cfg, motion=False)
        self.setWindowTitle("Flow · запись" if cfg.get("ui") == "ru" else "Flow · Dictation")
        self.cfg, self.state, self.message = cfg, state, message
        if state == "listening":
            self.started = perf_counter()
            self.reference = 0.035
            self.envelope = 0
        if state == "listening" or not self.isVisible():
            self.locate()
            self.wave = deque([0] * 21, maxlen=21)
        self.capture = capture
        if self.monitor not in QApplication.screens():
            self.locate()
        area = self.monitor.availableGeometry()
        scale = cfg["size"] / 100
        self.stop_key = getattr(capture, "stop_key", "").replace("+", " + ")
        metrics = QFontMetricsF(self.font_ui)
        width = 78
        if capture:
            width = 154 + (23 if cfg.get("private") else 0)
            if self.stop_key:
                width += 32 + metrics.horizontalAdvance(self.stop_key)
        elif message:
            width = max(
                100, metrics.horizontalAdvance(message) + (58 if state == "success" else 38)
            )
        self.resize(min(area.width() - 24, round(width * scale)), round(38 * scale))
        x, y = area.center().x() - self.width() // 2, area.bottom() - self.height() - 16
        if cfg["position"] != "bottom":
            y = area.center().y() - self.height() // 2
            x = area.left() + 12 if cfg["position"] == "left" else area.right() - self.width() - 12
        self.move(x, y)
        if not self.isVisible():
            self.setWindowOpacity(0.01 if cfg["motion"] else 1)
            self.show()
        self.animate(1)
        self.clock.stop()
        if capture or (state == "processing" and cfg["motion"]):
            self.clock.start(67 if cfg.get("game") else 16 if cfg["motion"] else 60)
        if state not in ("listening", "recording", "processing", "waiting"):
            self.expiry.start(500 if state in ("success", "cancelled") else 2600)
        self.update()

    def tick(self):
        if self.capture and self.capture.first and self.state in ("listening", "recording"):
            self.state = "recording"
            level = max(0, self.capture.meter - 0.0004)
            self.reference = max(0.012, self.reference * 0.976, level)
            target = min(1, (level / self.reference) ** 0.65)
            self.envelope += (target - self.envelope) * (0.58 if target > self.envelope else 0.21)
            self.wave.append(self.envelope)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        factor = self.height() / 38
        p.scale(factor, factor)
        width = self.width() / factor
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(20, 20, 20, 248))
        p.drawRoundedRect(QRectF(0, 0, width, 38), 19, 19)
        p.setBrush(QColor("#fafafa"))
        p.setFont(self.font_ui)
        if self.message:
            offset = 0
            if self.state == "success":
                p.setPen(QPen(QColor("white"), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawLine(QPointF(17, 19), QPointF(21, 23))
                p.drawLine(QPointF(21, 23), QPointF(29, 15))
                offset = 20
            p.setPen(QColor("white"))
            message = p.fontMetrics().elidedText(
                self.message, Qt.ElideRight, int(width - 24 - offset)
            )
            p.drawText(QRectF(offset, 0, width - offset, 38), Qt.AlignCenter, message)
        elif self.state == "processing":
            for i in range(3):
                dy = sin(perf_counter() * 10 - i) * 3 if self.cfg["motion"] else 0
                p.drawEllipse(QRectF(width / 2 - 13 + i * 10, 16 + dy, 5, 5))
        else:
            seconds = int(max(0, perf_counter() - self.started))
            if self.cfg.get("private"):
                p.setPen(QPen(QColor("white"), 1.6))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(QRectF(18, 12, 8, 11), 4, 4)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("white"))
                p.drawRoundedRect(QRectF(16, 18, 12, 9), 2, 2)
                p.translate(23, 0)
                width -= 23
            p.setPen(QColor("#f4f4f4"))
            p.drawText(
                QRectF(93, 0, 54, 38), Qt.AlignCenter, f"{seconds // 60:02}:{seconds % 60:02}"
            )
            p.setPen(Qt.NoPen)
            if self.stop_key:
                p.setBrush(QColor("#393939"))
                p.drawRoundedRect(QRectF(152, 6, width - 159, 26), 13, 13)
                p.setBrush(QColor("#fafafa"))
                p.drawRoundedRect(QRectF(161, 15, 8, 8), 2, 2)
                p.setPen(QColor("#fafafa"))
                p.drawText(QRectF(173, 0, width - 186, 38), Qt.AlignCenter, self.stop_key)
                p.setPen(Qt.NoPen)
            center = 52
            for i, v in enumerate(self.wave):
                shade = 190 + int(65 * v)
                p.setBrush(QColor(shade, shade, shade))
                h = 3 + 20 * v
                p.drawRoundedRect(QRectF(center - 36 + 3.5 * i, 19 - h / 2, 2.4, h), 1.2, 1.2)
        p.end()
        if self.capture is not None and getattr(self.capture, "painted", None) is None:
            self.capture.painted = perf_counter()
