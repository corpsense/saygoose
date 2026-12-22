from collections import deque
from math import ceil, cos, exp, pi, radians, sin
from time import perf_counter

import win32api
import win32gui
from PySide6.QtCore import QPointF, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QWidget

from visual import ui_family


class Bill:
    def __init__(self):
        self.open = False
        self.level = 0.0

    def advance(self, x, dt_ms, enabled=True):
        if not enabled:
            self.open, self.level = False, 0.0
            return 0.0
        x = min(1.0, max(0.0, x))
        self.open = x > (0.044 if self.open else 0.084)
        dest = ((x - 0.044) / 0.956) ** 0.68 if self.open else 0.0
        tau = 43.0 if dest > self.level else 91.0
        self.level += (dest - self.level) * (1 - exp(-min(65.0, max(1.0, dt_ms)) / tau))
        if abs(dest - self.level) < 0.002:
            self.level = dest
        return 21 * self.level


def draw_goose(
    p, x=6.0, y=7.0, size=24.0, tilt=0.0, jaw=0.0, blink=1.0, ink="#fbfaf6", accent="#ff903e"
):
    """Draw in existing logical coordinates. Does not own the painter."""
    p.save()
    try:
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.translate(x, y)
        p.scale(size / 110, size / 110)
        p.translate(5, 5)
        c, s = cos(radians(tilt)), sin(radians(tilt))

        def r(u, v):
            return QPointF(54 + c * (u - 54) - s * (v - 37), 37 + s * (u - 54) + c * (v - 37))

        z = QPainterPath(QPointF(2, 58))
        z.cubicTo(19, 62, 27, 61, 36, 55)
        z.cubicTo(QPointF(43, 50), QPointF(43, 34), r(48, 18))
        z.cubicTo(r(51, 8), r(56, 3), r(65, 3))
        z.cubicTo(r(75, 3), r(78, 8), r(83, 14))
        z.lineTo(r(78, 25))
        z.cubicTo(r(66, 23), QPointF(63, 32), QPointF(63, 42))
        z.cubicTo(63, 56, 84, 58, 84, 74)
        z.cubicTo(84, 89, 69, 95, 48, 95)
        z.cubicTo(25, 95, 10, 81, 2, 58)
        z.closeSubpath()
        z.moveTo(15, 68)
        z.cubicTo(32, 71, 45, 64, 54, 54)
        z.cubicTo(50, 69, 36, 78, 15, 68)
        z.closeSubpath()
        z.moveTo(31, 80)
        z.cubicTo(46, 80, 54, 73, 60, 65)
        z.quadTo(55, 85, 31, 80)
        z.closeSubpath()
        z.addEllipse(r(68, 14), 2.7, max(0.1, blink) * 2.7)
        z.setFillRule(Qt.OddEvenFill)
        p.fillPath(z, QColor(ink))
        p.translate(54, 37)
        p.rotate(tilt)
        p.translate(-54, -37)
        upper = QPainterPath(QPointF(81, 11))
        upper.quadTo(87, 17, 96, 20)
        upper.quadTo(99, 21, 98, 23)
        upper.lineTo(78, 22)
        p.fillPath(upper, QColor(accent))
        p.translate(78, 21)
        p.rotate(jaw)
        p.translate(-78, -21)
        lower = QPainterPath(QPointF(78, 21))
        lower.lineTo(98, 22)
        lower.quadTo(97, 27, 77, 25)
        p.fillPath(lower, QColor(accent))
    finally:
        p.restore()


def reduced_motion():
    """Use Windows' client area preference without modifying it."""
    import ctypes

    enabled = ctypes.c_int(1)
    ok = ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(enabled), 0)
    return bool(ok and not enabled.value)


class Gesture:
    def __init__(self):
        self.bill = Bill()
        self.tilt = self.jaw = 0.0
        self.blink = 1.0
        self.state = "idle"
        self.last = self.since = perf_counter()

    def enter(self, state, now):
        self.state = state
        self.since = now
        if state != "speaking":
            self.bill.advance(0, 0, False)
            self.jaw = 0.0
        self.blink = 1.0

    def advance(self, now, level=0.0):
        dt = min(65, max(1, (now - self.last) * 1000))
        self.last = now
        age = (now - self.since) * 1000
        state = self.state
        goal = {"hover": -5, "listening": -9, "speaking": -6, "processing": 2}.get(state, 0)
        if state == "success":
            goal = 10 if age < 140 else 0
        elif state == "error":
            goal = -12 if age < 310 else -3
        self.tilt += (goal - self.tilt) * (1 - exp(-dt / 66))
        if abs(goal - self.tilt) < 0.025:
            self.tilt = goal
        if state in ("processing", "hover"):
            self.blink = 1 - 0.89 * sin(pi * min(1, max(0, (age - 95) / 165))) ** 2
        if state == "speaking":
            self.jaw = self.bill.advance(level, dt)
        return (
            self.tilt != goal
            or (state == "success" and age < 140)
            or (state == "error" and age < 310)
            or (state in ("hover", "processing") and age < 260)
        )

    def paint(self, p, x=6, y=7, size=24):
        draw_goose(p, x, y, size, self.tilt, self.jaw, self.blink)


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
        self.setWindowTitle("SayGoose · Dictation")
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
        self.goose = Gesture()
        self.show_goose = self.moving = False

    def animate(self, end):
        self.fade.stop()
        self.dest = end
        if not end and self.moving:
            self.goose.enter("returning", perf_counter())
            self.clock.start(16)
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
        if cfg.get("game") or reduced_motion():
            cfg = dict(cfg, motion=False)
        status = {
            "listening": ("Запись", "Recording"),
            "recording": ("Запись", "Recording"),
            "processing": ("Распознавание", "Transcribing"),
        }.get(state, ("Диктовка", "Dictation"))
        self.setWindowTitle("SayGoose · " + status[0 if cfg.get("ui") == "ru" else 1])
        self.setAccessibleName(message or self.windowTitle())
        self.cfg, self.state, self.message = cfg, state, message
        if state == "listening":
            self.started = perf_counter()
            self.reference = 0.035
            self.envelope = 0
        if state == "listening" or not self.isVisible():
            self.locate()
            self.wave = deque([0] * 21, maxlen=21)
        self.capture = capture
        self.show_goose = cfg.get("goose", True)
        self.moving = self.show_goose and cfg.get("goose_motion", True) and cfg["motion"]
        if not self.moving or state == "listening":
            self.goose = Gesture()
        pose = {
            "unavailable": "error",
            "cancelled": "returning",
            "saved": "returning",
            "waiting": "returning",
            "recording": "speaking",
        }.get(state, state)
        if self.moving:
            self.goose.enter(pose, perf_counter())
        if self.monitor not in QApplication.screens():
            self.locate()
        area = self.monitor.availableGeometry()
        height = round(38 * cfg["size"] / 100)
        available = max(1, area.width() - 24)
        self.stop_key = getattr(capture, "stop_key", "").replace("+", " + ")
        metrics = QFontMetricsF(self.font_ui)
        width = 78
        if capture:
            width = 154 + (23 if cfg.get("private") else 0)
            if self.stop_key:
                # Paint uses the rounded height as scale. Reserve room for the
                # entire stop shortcut even at fractional sizes and high DPI.
                if (width + 36 + metrics.horizontalAdvance(self.stop_key)) * height / 38 > available:
                    self.stop_key = self.stop_key.replace(" + ", "+")
                width += 36 + metrics.horizontalAdvance(self.stop_key)
        elif message:
            width = max(
                100, metrics.horizontalAdvance(message) + (58 if state == "success" else 38)
            )
        if message and self.show_goose:
            if (state not in ("success", "error", "unavailable")
                    or (width + 26) * height / 38 > available):
                self.show_goose = self.moving = False
            else:
                width += 26
        # Fit narrow work areas before eliding a message or stop key. Never
        # shrink below the smallest supported widget size (70%).
        height = min(height, max(27, int(38 * available / width)))
        self.resize(min(available, ceil(width * height / 38)), height)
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
        if capture or self.moving or (state == "processing" and cfg["motion"]):
            interval = 67 if cfg.get("game") else 60
            if cfg["motion"]:
                # Preserve the live meter cadence. The slow processing dots
                # need fewer wake-ups while the speech engine is busy.
                interval = 33 if state == "processing" else 16
            self.clock.start(interval)
        if state not in ("listening", "recording", "processing", "waiting"):
            self.expiry.start(500 if state in ("success", "cancelled") else 2600)
        self.update()

    def tick(self):
        now = perf_counter()
        target = 0.0
        source = self.capture
        if source and source.first and self.state in ("listening", "recording") and self.dest:
            self.state = "recording"
            fresh = now - getattr(source, "meter_at", now) <= 0.135
            level = max(0, source.meter - 0.0004) if fresh else 0.0
            self.reference = max(0.012, self.reference * 0.976, level)
            target = min(1, (level / self.reference) ** 0.65)
            self.envelope += (target - self.envelope) * (0.58 if target > self.envelope else 0.21)
            self.wave.append(self.envelope)
            if self.moving and self.goose.state in ("listening", "speaking"):
                if not fresh:
                    self.goose.enter("listening", now)
                elif target > 0.084 and self.goose.state != "speaking":
                    self.goose.enter("speaking", now)
                elif target <= 0.044 and self.goose.state == "speaking" and self.goose.jaw == 0:
                    self.goose.enter("listening", now)
        if self.moving:
            if source is None and self.goose.state == "speaking":
                self.goose.enter("returning", now)
            active = self.goose.advance(now, target)
            if not active and not source and self.state != "processing":
                self.clock.stop()
        self.update()

    def hideEvent(self, event):
        self.fade.stop()
        self.state = "idle"
        self.dest = 0
        self.moving = False
        self.clock.stop()
        self.expiry.stop()
        self.capture = None
        self.goose = Gesture()
        super().hideEvent(event)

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
            if self.show_goose:
                self.goose.paint(p)
                p.translate(24, 0)
                width -= 24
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
            if self.show_goose:
                self.goose.paint(p)
            for i in range(3):
                dy = sin(perf_counter() * 10 - i) * 3 if self.cfg["motion"] else 0
                p.drawEllipse(
                    QRectF((50 if self.show_goose else width / 2) - 13 + i * 10, 16 + dy, 5, 5)
                )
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
            if self.stop_key and width > 186:
                p.setBrush(QColor("#393939"))
                p.drawRoundedRect(QRectF(152, 6, width - 159, 26), 13, 13)
                p.setBrush(QColor("#fafafa"))
                p.drawRoundedRect(QRectF(161, 15, 8, 8), 2, 2)
                p.setPen(QColor("#fafafa"))
                keys = p.fontMetrics().elidedText(self.stop_key, Qt.ElideMiddle, int(width - 186))
                p.drawText(QRectF(173, 0, width - 186, 38), Qt.AlignCenter, keys)
                p.setPen(Qt.NoPen)
            if self.show_goose:
                self.goose.paint(p)
            center = 52
            for i, v in enumerate(self.wave):
                if self.show_goose and i < 5:
                    continue
                shade = 190 + int(65 * v)
                p.setBrush(QColor(shade, shade, shade))
                h = 3 + 20 * v
                p.drawRoundedRect(QRectF(center - 36 + 3.5 * i, 19 - h / 2, 2.4, h), 1.2, 1.2)
        p.end()
        if self.capture is not None and getattr(self.capture, "painted", None) is None:
            self.capture.painted = perf_counter()
