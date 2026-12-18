from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFontDatabase,
    QIcon,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPixmap,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


def logo():
    pix = QPixmap(128, 128)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#171717"))
    p.drawRoundedRect(QRectF(1, 1, 126, 126), 34, 34)
    p.setBrush(QColor("#ffffff"))
    for i, (top, h) in enumerate([(48, 37), (29, 69), (55, 29), (37, 57), (24, 49)]):
        p.drawRoundedRect(QRectF(24 + 18 * i, top, 9, h), 4.5, 4.5)
    p.end()
    return QIcon(pix)


# All paths use the same 24 px grid. A transparent canvas keeps the set legible
# in the sidebar without a separate tile or a system symbol font.
PATHS = {
    "home": "M3 10 12 3l9 7v9a2 2 0 0 1-2 2h-4v-7H9v7H5a2 2 0 0 1-2-2Z",
    "history": "M3 5v5h5 M3.5 10a8.8 8.8 0 1 1 1.4 7 M12 7v5l3.5 2",
    "book": "M5 18V5a2 2 0 0 1 2-2h12v18H7a2 2 0 0 1 0-4h12 M9 3v10 M12 8h4",
    "snippets": "M4 3h7v7H4z M15 3h5v7h-5z M4 14h7v7H4z M17.5 14v7M14 17.5h7",
    "general": "M3 6h4m5 0h9 M3 12h10m5 0h3 M3 18h4m5 0h9 M7 6a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0 M13 12a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0 M7 18a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0",
    "mic": "M8.5 6a3.5 3.5 0 0 1 7 0v5a3.5 3.5 0 0 1-7 0Z M5 10.5v.5a7 7 0 0 0 14 0v-.5 M12 18v3.5 M9 21.5h6",
    "wave": "M2 10v4 M6 6v12 M10 3v18 M14 8v8 M18 5v14 M22 10v4",
    "pen": "M4 16 16.8 3.2a2 2 0 0 1 2.8 0l1.2 1.2a2 2 0 0 1 0 2.8L8 20l-5 1Z M14.5 5.5l4 4 M12 21h9",
    "keys": "M4 5h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2Z M6 9h.1 M10 9h.1 M14 9h.1 M18 9h.1 M6 12h.1 M10 12h.1 M14 12h.1 M18 12h.1 M8 15.5h8",
    "appearance": "M12 3a9 9 0 1 1 0 18 9 9 0 1 1 0-18Z M12 3v18 M15 7v10 M18 10v4",
    "privacy": "M12 2.5 20 6v5c0 5-4 8.5-8 10.5C8 19.5 4 16 4 11V6Z M9 12l2 2 4-4",
    "close": "M6 6l12 12M18 6L6 18",
    "updates": "M20 5v5h-5 M4 19v-5h5 M20 10a8.3 8.3 0 0 0-15-3 M4 14a8.3 8.3 0 0 0 15 3",
    "copy": "M9 8h10a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2v-9a2 2 0 0 1 2-2Z M3 15V5a2 2 0 0 1 2-2h10",
}


def glyph(name, dark):
    color = "#ededed" if dark else "#242424"
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{PATHS[name]}" fill="none" stroke="{color}" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    renderer = QSvgRenderer(svg.encode("utf-8"))
    icon = QIcon()
    for size in (16, 20, 22, 32, 40, 44, 64):
        pix = QPixmap(size, size)
        pix.fill(Qt.transparent)
        p = QPainter(pix)
        renderer.render(p)
        p.end()
        icon.addPixmap(pix)
    return icon


@lru_cache(maxsize=1)
def ui_family():
    font_id = QFontDatabase.addApplicationFont(str(Path(__file__).with_name("Inter.ttf")))
    return "Inter" if font_id >= 0 else "Segoe UI"


def layout(owner=None, vertical=True, pad=0, gap=10):
    box = (QVBoxLayout if vertical else QHBoxLayout)(owner)
    box.setContentsMargins(pad, pad, pad, pad)
    box.setSpacing(gap)
    return box


def panel(name="card"):
    w = QFrame()
    w.setObjectName(name)
    return w


def label(text, name="", wrap=False):
    w = QLabel(str(text))
    w.setTextFormat(Qt.PlainText)
    w.setWordWrap(wrap)
    w.setObjectName(name)
    if wrap:
        w.setMinimumWidth(30)
    return w


def button(text, action, name="", tip=""):
    w = QPushButton(text)
    w.setObjectName(name)
    w.setCursor(Qt.PointingHandCursor)
    w.clicked.connect(lambda checked=False: action())
    if tip:
        w.setToolTip(tip)
        w.setAccessibleName(tip)
    return w


def row(*widgets, gap=8):
    box = layout(vertical=False, gap=gap)
    for w in widgets:
        if w is None:
            box.addStretch()
        elif isinstance(w, tuple):
            box.addWidget(*w)
        else:
            box.addWidget(w)
    return box


def scroll():
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    body = QWidget()
    area.setWidget(body)
    return area, layout(body)


class Banner(QWidget):
    def __init__(self, title, body, action, callback):
        super().__init__()
        art = QImage(str(Path(__file__).with_name("studio.png")))
        self.art = QPixmap.fromImage(art.convertToFormat(QImage.Format_Grayscale8))
        box = layout(self, pad=22, gap=7)
        box.addStretch()
        box.addWidget(label(title, "bannerTitle", True))
        text = label(body, "bannerText", True)
        text.setMaximumWidth(360)
        box.addWidget(text)
        box.addSpacing(5)
        box.addWidget(button(action, callback, "white"), 0, Qt.AlignLeft)
        box.addStretch()
        self.setMinimumHeight(174)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), 16, 16)
        p.setClipPath(path)
        p.fillRect(self.rect(), QColor("#171717"))
        if not self.art.isNull():
            art = self.art.scaled(
                self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
            )
            p.drawPixmap(
                (self.width() - art.width()) // 2, (self.height() - art.height()) // 2, art
            )
            tint = QLinearGradient(0, 0, self.width(), 0)
            tint.setColorAt(0, QColor(14, 14, 14, 245))
            tint.setColorAt(0.55, QColor(18, 18, 18, 176))
            tint.setColorAt(1, QColor(18, 18, 18, 18))
            p.fillRect(self.rect(), tint)
        p.end()


def theme(dark):
    shell, sheet, ink, muted, edge, active, hover = (
        ("#1a1a1a", "#242424", "#fafafa", "#b5b5b5", "#3b3b3b", "#414141", "#343434")
        if dark
        else ("#f5f5f5", "#ffffff", "#171717", "#646464", "#e5e5e5", "#e9e9e9", "#f1f1f1")
    )
    return f"""
    QWidget {{font:500 14px '{ui_family()}'; color:{ink};background:transparent;selection-background-color:#474747;selection-color:white}}
    QMainWindow,QDialog,QMessageBox,QMenu,QComboBox QAbstractItemView {{background:{shell}}}
    QMenu::item {{padding:8px 18px}}
    QMenu::item:selected {{background:{active}}}
    QToolTip {{background:{ink};color:{sheet};padding:4px}}
    QFrame#sheet {{background:{sheet};border:1px solid {edge};border-radius:21px}}
    QFrame#card {{background:{sheet};border:1px solid {edge};border-radius:14px}}
    QFrame#stats {{background:{shell};border:1px solid {edge};border-radius:15px}}
    QFrame#line {{background:{edge};max-height:1px;min-height:1px}}
    QLabel#brand {{font:700 21px '{ui_family()}';letter-spacing:-1px}}
    QLabel#title {{font:600 22px '{ui_family()}'}}
    QLabel#headline {{font:600 16px '{ui_family()}'}}
    QLabel#value {{font:28px "Georgia"}}
    QLabel#bannerTitle {{font:600 23px "{ui_family()}";color:white}}
    QLabel#bannerText {{color:#eeeeee;font-size:13px}}
    QLabel#muted {{color:{muted};font-size:13px}}
    QLabel#section {{color:{muted};font:600 11px '{ui_family()}';letter-spacing:1px}}
    QPushButton,QLineEdit,QComboBox,QSpinBox,QPlainTextEdit {{background:{sheet};border:1px solid {edge};border-radius:7px;padding:7px 11px}}
    QPushButton {{font-weight:500;min-height:17px}}
    QPushButton#nav {{border:1px solid transparent;text-align:left;background:transparent;padding:8px 10px;border-radius:9px}}
    QPushButton#flat {{border:1px solid transparent;background:transparent;padding:5px 8px}}
    QPushButton:hover,QPushButton#nav:hover,QPushButton#flat:hover {{background:{hover}}}
    QPushButton:pressed,QPushButton#nav:checked,QPushButton#flat:checked {{background:{active}}}
    QPushButton#primary {{background:{ink};color:{sheet};border-color:{ink};padding:7px 18px}}
    QPushButton#modeChoice:checked {{background:{ink};color:{sheet};border-color:{ink};font-weight:600}}
    QPushButton#nav:checked {{color:{ink};font-weight:600}}
    QFrame#rail {{background:{sheet};border-right:1px solid {edge}}}
    QFrame#footer {{background:{sheet};border-top:1px solid {edge}}}
    QLabel#group {{font:600 13px "{ui_family()}";color:{muted};padding-left:4px;padding-top:4px}}
    QFrame#updateCard {{background:{sheet};border:1px solid {edge};border-radius:13px}}
    QLabel#offerTitle {{font:600 14px "{ui_family()}"}}
    QLabel#offerStatus {{font:500 12px "{ui_family()}";color:{muted}}}
    QPushButton#clearBinding,QPushButton#dismissOffer {{border:0;background:transparent;padding:0;border-radius:6px}}
    QPushButton#clearBinding:hover,QPushButton#dismissOffer:hover {{background:{hover}}}
    QPushButton#installOffer {{border:none;background:{ink};color:{sheet};padding:6px;font-size:13px;font-weight:600;border-radius:8px}}
    QPushButton#installOffer:hover {{background:{"#dedede" if dark else "#393939"}}}
    QPushButton#installOffer:disabled {{background:{hover};color:{muted}}}
    QPushButton#installOffer:focus,QPushButton#clearBinding:focus,QPushButton#dismissOffer:focus {{border:1px solid #888888}}
    QLabel#metric {{font:500 12px "{ui_family()}"; color:{muted}}}
    QPushButton#link {{color:{ink};border:0;background:transparent}}
    QLineEdit,QComboBox,QSpinBox {{background:{shell};border-radius:8px}}
    QSpinBox {{padding:7px 3px}}
    QComboBox::down-arrow {{image:none;border:none}}
    QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {{background:transparent}}
    QComboBox {{padding-right:25px}}
    QMenu {{background:{sheet};border:1px solid {edge};padding:4px}}
    QPushButton#primary:hover {{background:{"#dadada" if dark else "#383838"};color:{sheet}}}
    QPushButton#white {{background:#ffffff;color:#171717;font-size:13px;border:none;padding:6px 12px}}
    QPushButton#white:hover {{background:#ededed}}
    QPushButton:disabled,QCheckBox:disabled {{color:{muted}}}
    QComboBox:disabled,QLineEdit:disabled,QPlainTextEdit:disabled {{color:{muted};background:{shell}}}
    QComboBox::drop-down {{border:0;width:24px}}
    QPushButton:focus,QLineEdit:focus,QPlainTextEdit:focus,QComboBox:focus,QSpinBox:focus {{border:1px solid #888888}}
    QComboBox QAbstractItemView {{padding:4px;selection-background-color:{active};selection-color:{ink}}}
    QScrollBar:vertical {{width:7px;background:transparent}}
    QScrollBar::handle:vertical {{background:{edge};border-radius:3px;min-height:35px}}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0}}
    QProgressBar {{border:1px solid {edge};border-radius:5px;max-height:12px}}
    QProgressBar::chunk {{background:{ink};border-radius:4px}}
    """
