import re
from functools import lru_cache
from html import escape
from math import ceil
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QRectF, Qt, QTranslator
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


class DialogTranslator(QTranslator):
    """Minimal confirmation labels for old runtimes without qtbase_ru.qm."""

    def isEmpty(self):
        return False

    def translate(self, context, source, disambiguation=None, n=-1):
        if context in ("QPlatformTheme", "QMessageBox", "QDialogButtonBox"):
            return {"&Yes": "&Да", "&No": "&Нет", "Yes": "Да", "No": "Нет",
                    "Cancel": "Отмена"}.get(source)
        return None


def russian_qt(parent):
    tr = QTranslator()
    if not tr.load("qtbase_ru.qm", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        tr = DialogTranslator()
    tr.setParent(parent)
    return tr


def logo():
    return QIcon(str(Path(__file__).with_name("flow.ico")))


@lru_cache(maxsize=4)
def artwork(name):
    import base64
    import zlib
    return zlib.decompress(base64.b64decode(_ART[name]))


def brand_label(dark):
    w = label("")
    w.setAccessibleName("SayGoose")
    px = QPixmap(146 * 3, 27 * 3)
    px.fill(Qt.transparent)
    p = QPainter(px)
    QSvgRenderer(artwork("dark" if dark else "light")).render(p)
    p.end()
    px.setDevicePixelRatio(3)
    w.setPixmap(px)
    return w


def panel_is_light():
    import winreg
    try:
        path = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            return bool(winreg.QueryValueEx(key, "SystemUsesLightTheme")[0])
    except OSError:
        return False


@lru_cache(maxsize=2)
def tray_icon(light):
    import struct
    raw = artwork("black" if light else "white")
    icon = QIcon()
    for i in range(int.from_bytes(raw[4:6],"little")):
        size, start = struct.unpack_from("<II", raw, 6 + 16*i + 8)
        frame = QPixmap()
        if frame.loadFromData(raw[start:start+size], "PNG"):
            icon.addPixmap(frame)
    return icon if not icon.isNull() else logo()


# All paths use the same 24 px grid. A transparent canvas keeps the set legible
# in the sidebar without a separate tile or a system symbol font.
PATHS = {
    "collapsed": "M9 6l6 6-6 6",
    "expanded": "M6 9l6 6 6-6",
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


@lru_cache(maxsize=40)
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


def desktop_size(owner):
    """Leave room for the Windows title bar and frame in logical pixels."""
    area = owner.screen().availableGeometry()
    return max(628, area.width() - 24), max(286, area.height() - 48)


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
    w = QLabel()
    w.setTextFormat(Qt.PlainText)
    w.setText(str(text))
    w.setWordWrap(wrap)
    w.setObjectName(name)
    if wrap:
        w.setMinimumWidth(30)
    return w


def editor_text(editor, original=""):
    """Keep NBSP and line separators that Qt normalizes in toPlainText()."""
    raw = editor.document().toRawText()
    # The document internally represents every paragraph boundary as U+2029.
    # Preserve the source byte-for-byte when no text in this field was edited.
    if raw == original.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\u2029"):
        return original
    return raw.replace("\u2029", "\n")


def safe_tip(text):
    # Qt cannot wrap long device IDs. Keep the actual value and accessible name intact.
    if len(text) > 24:
        text = re.sub(r"[\w./:@+\\-]{24}(?=[\w./:@+\\-])", lambda m: m[0] + "\u200b", text)
    # Qt detects rich text in tooltips. A device name can contain literal tags.
    return "<qt>" + escape(text) + "</qt>" if "<" in text else text


class DeviceLabel(QLabel):
    def __init__(self, name, full):
        super().__init__()
        self.setTextFormat(Qt.PlainText)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.name = name
        self.setText(name)
        self.setAccessibleName(full)
        self.setToolTip(safe_tip(full))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        width = self.contentsRect().width()
        self.setText(self.fontMetrics().elidedText(self.name, Qt.ElideMiddle, width))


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


@lru_cache(maxsize=1)
def studio():
    # Keep one grayscale source instead of decoding a large PNG on each dictation.
    return QImage(str(Path(__file__).with_name("studio.png"))).convertToFormat(
        QImage.Format_Grayscale8
    )


class Banner(QWidget):
    def __init__(self, title, body, action, callback):
        super().__init__()
        box = layout(self, pad=22, gap=7)
        box.addStretch()
        box.addWidget(label(title, "bannerTitle", True))
        text = label(body, "bannerText", True)
        text.setMaximumWidth(360)
        text.ensurePolished()
        # The parent can be wider than this label. Reserve its wrapped height.
        text.setMinimumHeight(text.heightForWidth(text.maximumWidth()))
        box.addWidget(text)
        box.addSpacing(5)
        box.addWidget(button(action, callback, "white"), 0, Qt.AlignLeft)
        box.addStretch()
        self.setMinimumHeight(174)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

    def paintEvent(self, event):
        p = QPainter(self)
        p.drawImage(0, 0, studio_frame(self.width(), self.height(), self.devicePixelRatioF()))
        p.end()


@lru_cache(maxsize=1)
def studio_frame(width, height, dpr):
    # Reuse the most recent rendering when repainting without a size or DPI change.
    frame = QImage(ceil(width * dpr), ceil(height * dpr), QImage.Format_ARGB32_Premultiplied)
    if frame.isNull():
        return frame
    frame.setDevicePixelRatio(dpr)
    frame.fill(Qt.transparent)
    rect = QRectF(0, 0, width, height)
    p = QPainter(frame)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    path = QPainterPath()
    path.addRoundedRect(rect, 16, 16)
    p.setClipPath(path)
    p.fillRect(rect, QColor("#171717"))
    art = studio()
    if not art.isNull():
        scale = min(art.width() / width, art.height() / height)
        source = QRectF(0, 0, width * scale, height * scale)
        source.moveCenter(QRectF(art.rect()).center())
        p.drawImage(rect, art, source)
        tint = QLinearGradient(0, 0, width, 0)
        tint.setColorAt(0, QColor(14, 14, 14, 245))
        tint.setColorAt(0.55, QColor(18, 18, 18, 176))
        # A long line can reach bright highlights on the right of a narrow banner.
        edge = min(22 + 360, width - 22) / width
        if edge > 0.55:
            tint.setColorAt(edge, QColor(18, 18, 18, 162))
        tint.setColorAt(1, QColor(18, 18, 18, 18))
        p.fillRect(rect, tint)
    p.end()
    return frame


def theme(dark):
    shell, sheet, ink, muted, edge, active, hover = (
        ("#1a1a1a", "#242424", "#fafafa", "#b5b5b5", "#3b3b3b", "#414141", "#343434")
        if dark
        else ("#f5f5f5", "#ffffff", "#171717", "#646464", "#e5e5e5", "#e9e9e9", "#f1f1f1")
    )
    ring = "#bdbdbd" if dark else "#5a5a5a"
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
    QPushButton#link {{color:{ink};border:1px solid transparent;background:transparent}}
    QLineEdit,QComboBox,QSpinBox {{background:{shell};border-radius:8px}}
    QSpinBox {{padding:7px 3px}}
    QComboBox::down-arrow {{image:none;border:none}}
    QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {{background:transparent}}
    QComboBox {{padding-right:25px}}
    QMenu {{background:{sheet};border:1px solid {edge};padding:4px}}
    QPushButton#primary:hover {{background:{"#dadada" if dark else "#383838"};color:{sheet}}}
    QPushButton#white {{background:#ffffff;color:#171717;font-size:13px;border:1px solid transparent;padding:5px 11px}}
    QPushButton#white:hover {{background:#ededed}}
    QPushButton:disabled,QCheckBox:disabled {{color:{muted}}}
    QComboBox:disabled,QLineEdit:disabled,QPlainTextEdit:disabled {{color:{muted};background:{shell}}}
    QComboBox::drop-down {{border:0;width:24px}}
    QPushButton:focus,QPushButton#nav:focus,QPushButton#flat:focus,QPushButton#link:focus,
    QLineEdit:focus,QPlainTextEdit:focus,QComboBox:focus,QSpinBox:focus {{border-color:{ring}}}
    QPushButton#white:focus,QPushButton#primary:focus {{border-color:#808080}}
    QPushButton#white:pressed {{background:#d0d0d0}}
    QPushButton#primary:pressed {{background:{"#c0c0c0" if dark else "#555555"}}}
    QComboBox QAbstractItemView {{padding:4px;selection-background-color:{active};selection-color:{ink}}}
    QScrollBar:vertical {{width:7px;background:transparent}}
    QScrollBar::handle:vertical {{background:{edge};border-radius:3px;min-height:35px}}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0}}
    QProgressBar {{border:1px solid {edge};border-radius:5px;max-height:12px}}
    QProgressBar::chunk {{background:{ink};border-radius:4px}}
    """

# Generated from approved SayGoose dist/application and dist/github. Keep the v1 file set.
_ART = {
    "light": (
        b"eNqVmUuPFUcShf9KqWdjL1xkZkS+RsaLYdMLs6gNC3ZowICEjQUM+OfPdyKrLmBpRmrZ3L55s/IVcU7EyaifP35+vf31+7s/"
        b"Pj6+e/Pp05//fPToy5cv+xfb3394/aiklB7xxN325e3LT28e39VWyt325tXb128+Pb7LydPd9vntqy//ev/X47u0pU0PbPH7"
        b"Lz+/3j59ePHHx9/ef/j98V18fffi06sfeOzH7eO/X7x79UNOP/Lcny8+vdl+e/vu3eO7f+SeR2530fzpw3/evXp89+rzqz/e"
        b"v3x5t718fPe0bHU8yXNrZSt9a3mzttW6uW016dN887GnLeujZj7iS+PD+Nfq+aXfvozzmaFW9j39Gj8VHnjSNK7EQKYu+vT4"
        b"rG0bzlb02V2fgz3NbbKVoc9S9ZmZNm/a8/OnuW5tPGGSnjfnO8P1/xP2zUCO0ccWzzzfnlreRnriLJL0VLetae8HJx11i97n"
        b"TzmLxYZflL1v+sf++a/uvv39t5/ix+d3j/7mlQ/vPy2XsIr1vzvjtxc9lfq/ncHZcj5G33LfZttKOubcSt7mwGiYcSvl/yyp"
        b"/vzQJWPQr1qgHLMLA53PGss8ev313//AXk4Tt48b/h4KP8P9vYyjtLnb1FdO3XZ5NdW99SO77UVetN3k/wxafPdx1LF3IYan"
        b"Nm/7AK9993afh+8lH3n6HpCwvcuGc+8Au/k+21Hcd+BVR9uzc+S5V7zMgDEOAwD82JLtIoMQ387WYSNrE2efp8l6jKv7tMOt"
        b"74C4jrEXNlT5kS1xqpkP7+wYVmU9cTZKYkNnj092DhPYnf4MYDYOr67pvQ3tx61pk65THw4ZNZNPrWXT9kyXM2we1pMM6VZ1"
        b"ROOkeNUt7bNyNk7KXAUWwiI2rnH8iEkY1ngwMxfmgvI4xjno8KPox1jG4MdIWtvg9DC8MzSVsXP1weyqkFH4A3T3BAl0UBF6"
        b"bwAa66R5sFYRyOAQXFwNjNns7MmVoWUb/ZpU/kyuc/GbQxIrMi+r5nrkhl3ZOkfcMpYMl+6zHIWniA04dPKTXEEkwaaHgZTC"
        b"1vSDeRxc3w9PgwgQP3sjSA1NlPpRc98JEzXtWcGxYJSNhYpASI+CRvh00sNRcsPY9862Jr6q7IWNgdOssMrJOCChxufh2IYf"
        b"s+OrgoE5B0fD0bixMVfj8F2IszKEjNVi+1VmPvsKzHCGAU2DRplt0SKU4WHAP9fm5lHweiWVVMA7YpOJPtAF+UQ1FmOmadvZ"
        b"Eg2JCVeLxXKJYU34CA/rx86POqIHaBjNjE0bYeIR3MKHBWuBBbmfTVoBt9g5cXosr5wAoFgOinkqGmdALtVAfVKisEUjiwGm"
        b"Ft6oMc7xwDwqT7IH4/y4oLYFUphkchI4waWaGtazF81sMkrLSf4T87DG2VIgGeXqq5zEehC7r0f8qOy5EwiAghIl3sEoDUp4"
        b"PXwCKAPWWL0HKyNFYUw/jBiTIuBtZ+CLOPuQgDkwnuIkBi1HFyev1tY5NeDvoLW0o+NvujgLcaNja2zWgGuvRyPqTNIuOGhQ"
        b"Dfg3I2zR4RGBGjxwDrRaMoD3q6/mAGsDwaDJgUzBjKNFRKwKamynRKzCxMSxXlcsyYrRA6sAa8eKgHwQEQuxStQm4aWsVVfr"
        b"fg42No71h3BTZNSJiQlnBtJGPmbTpkGHi2GTJABCLUMEP2YJGgt4DB/MUs7GMXCeRMTZ5RExLAlbx8CS6A3DAIB+SAxIHgBi"
        b"+rAhKsmIpVC4Ez21MVad/b61oF9rPZisI5BDWNUUjLCDH11wasFJOUl/RCsiJjZCPbmCYMAjloWOM3g7AFkjLgylLlSRBcGj"
        b"RcJOkiyri9zIeszJcHcCZgvDRxCQhCQ6FRlhKl3lnBe1lKgIH2czCFee9ZLu5yTxoAxm8L/hKiLk7Fk2kL8JuZNoxpEQGLSO"
        b"mRTcgd9Q38BVbFtYwOTKVPnC6bcQfv50VIWNVnB+OQaroclWa5toRslDQoMOy1bLjCiLFuwCJq5TngF1JPos7J0Nskm1Z44F"
        b"e70fCkkypIm060fUaY/sN+X0FJl2RjodKc6m8IL1O6vh5gqqSCVdGhWXjeUyIpviDpHtaqGLR7v1YQKAMiJWRHKgS1aFb9CS"
        b"vDlEVQWVkCyDuXTcdfhv7fLgKJEdsOLtSRrJ5ciGdQiBq0nmgLZDlKk6SlZqgL4TvwhpuYfWGOSjUn6lt2hsJ4ORO7PSdhI3"
        b"ksCdCwca8iljmhYq4X2JEfKcyZ/zbKIW+gL42VsxNX4ccG8C2AqciDC9hS65mm3y0LPWpON4BntMDwBGaqezWIQ3kgDzp4h2"
        b"xCiSN4lPsQCkkViZ33MR53okSFJDie/sGVf3pT1zIYamtSjxOotLPNZaBPOcYR+hRvERQGIo0y4qwPKwWzSl37w/49n7mLoB"
        b"xKqwd5xNnsgCFc2pkwqticWM/WEsQUoJfYmpKi2E6cxiC5WhmIwE35QnJT4dNht5VkDShIx1cKWrTzQ5OBGvfu2ca5kVQnKF"
        b"r22lTIyQlcyQDhWnQw2cELndl3y5NV0nXkdsTUHgWQMWRLmziTFFHwmd0KGdbU8c1PAIwWiQbgizWdkUkR6xAkdUqQXCSg7t"
        b"wFZCXkwUWpVvm+LuBeHvAP5gfqBqhoRu+H+StgSiiKsgVPkQH1Z402d4qFnol9xxBkaqVQKM3jNwLFRfTWs14Hw2y/A4TffI"
        b"ikXm1sxAConCIXVkVHVXYJXKlccGW1LYqRG6J2ooQrdEPBK3KtKt/JZqECDka5F2LP3syVOKWoO4Z8DwUMw1wmtRgtLiKXZa"
        b"lMSEDOZSvjJpgqyncM499M8ib9E1QBdUSWypXGAkSEhLaG2o5+G0XYtjMMlXEbDSyUJFilWBH2EZqiVa6MulUFZfVk5vQWwN"
        b"zApJ4rnUJJ0SvmyQfIMFh25jTdvdpV21Prl2BB8GR3BdPrLoe2syTSq3Xt2KyEpMlCIVDOUH1gRZRCdB3ZSEieXrJkcOydIj"
        b"unmwhRRXVR13tTgmBHa/dWbJoaprJl2MS+28EJL2gXCV5sKsFvcTxUIIQ7OHCoKO1u5L4qHmz3SPy3ZPp4LvMyP8obFXaxOh"
        b"YUYxO9cg7ej2Q1jV3VUH6Jq46CIWUk17Zeeezwv3jQwPJ1Jbl9ZTkJY6An1npi+1LDqRcy1z71aJhUikG5tuEShEXegVvUGJ"
        b"KI3UqPBdd5fV0v2p5lunEWM9r6GgRiHTNW+LqxAiBWCxao2H8roGKtIpeusPDymVjHE2ufgSy0hgV+9IujMETQFSGfhBd5sa"
        b"1iqSX1JN2cKIEijSnH1dMc+m14jnV1PKRFcnjZW2QeZy0WHmHEhSANOycS2Toapu48tplxm/M/JzGR02hy7SVUvKsp8tqc0p"
        b"mqow0tUJGnRbYoah3hHYrJaC01KxRQWIFhe5q1mDJ7emdGW5jTUVWOptZoOqKhl03Kb7GHssmhnFBLmU8SyMrh2vlm6pIQuu"
        b"ThViFMTOoaGi+m3iKOFkLUsX+1YFQxkCq13Nc79XU3dzWwPRxdV0y9C0fTG5RpTToj7DTmSma0uXFb+18INJYYGe2y0NtIwQ"
        b"icublqQL7SKFSbaDrYsUc6jmcCPFRDr0cpHibF2kOJsXKTQU8bVIYUn5J1+kYNUZd4xFithTtQv2Fj/7RQrT5ejGEa48eITA"
        b"dpICMVkvRhCYulT/yQhu41Ni8WTE1TwZcTVPRsTYli9GmK6ImGkxgjV7xKvFCNO95UaB7XsLP5fFdUe4KGEFuPerydNQT2WB"
        b"xQmzEDcXJ8ws0t/JCRPu7KLE1VoIu1qLENfAkxDXtCduWdTjlAvVbKlGcl6YvzZ8MsJyC+199SJvpOeusRmGT7vNnPAOGUqM"
        b"4KbqKoAuQlytc7dna9GBUfr1ogNzZvn0pEOsWOtFh2s/NwN+a96H86GTe6LusfjQ4mZ782WThpFqV9kr4LkppKk4p9AdLwKk"
        b"+g9TCRVZ0XoEk1qiuNQUeICeMuiIm5WKArrNdQmeocRpzaKKaHoY9NYeVblYWiKb+bn9W0wsQLqUReyTOUKlHqYajkyiQoaJ"
        b"c3HPXU16q0piX3u5myrxZV+9I3QCxIzOKBmHNdEGNqT/62I8exrL1nVKUNFLCg3sRtnh1iSJCRlX01edUGOzhXYRyaUqFfJK"
        b"kMX6kmzS9tyHrKOolRpyi2DcpTbpjVsIvUrOM3SJENB151GRnfswY9tYhZwZt3xT8JJqUSl6qHgZkVeKSq9i4igILN3Xp7zY"
        b"Yqw0rnothL2KoRMPqcAknsglvt2aXpaTV1PRQOm/apM9iruyVa2rxqKbYxV6ckRAlaAFrbzHS5W8KoWQSYVZFVR0niDHFfAE"
        b"zXnTCOG+b3pVJUozZuqyco97pUKSMKs6lt6k6M7HeaZJPrPjFJaaFjVmvbGo9/grKpThqLkKnR7FdVt1JAFD2Jp6+bTeaLA3"
        b"UyRcTcEyhXA8e3VzlSqeLd5m6CJzVn3ABQBPEa2l/9Wryq3CTVx6aa6ok6P0hoVKFLxKlLFuTUnR9rUXZ+rUMmcXo6ImE8TS"
        b"zD0KHPyaF3oDOjVSRFRqTHVSvTPQy4gu1MV0qtWq1Nt7lMFVmJ+yUrzzIf3EUYfecYAbixVV5TFVHUkm9MV8mzKMsscs4UBV"
        b"9WtZTsiK8Wn14ip0jsr8ep1ytlqKOHk2dXs27XPdw3WR5RoHSn3VfqPIZrqTKIBANOFGda/8NZqJ6Hq/KRL0HvH2ioHfRcgH"
        b"B1iXuL/NdrhuHummwj1KfxKXJt57Oo/QQrAhrD3ea4hSeGB2vfTZVH2R2DubSilcea+m/Bq12hR1AcMjeteRVLqoAX3+sK6v"
        b"K++MwrjuhvWmw9lzvGI5OebK0clvvWbhzhILHI6zNbYgqbUbl9npRSrgI3fkMuRSLUr40OVJ4PNGV2/xrkc0DzzUeD+nsq06"
        b"XdyUPBHo9IKh6z4PKdVZol44YilXbQkmKZu2ee/rSsuhwGRRvWQKAJ5LvL9QiOtyhN4K6i1l4A6B4xGPxUYZJCpskSSgDgaJ"
        b"ILqaGESiq3/tRTXaiNrTwB4prYJPUd4H9CHQFGhNvYLDWFnutCXLC9HkQs4+4ymvESoacStMU4KjqthYk8WrbLOgrDnCtR0I"
        b"dzBURpTNL4R9h7/nT11vZfTeMa1XmWqqrN7D4643OAKRq0vvwKR0igKgK4xJWqmWnFlGNWw5NnKRqyShm3U0Zb8kZ169GXaH"
        b"hhqSMGH7eHkUEsL1HtGWOhNUsw6yxQ1aESWF2Fz7/fru++Pn17/8F7ez/fU="
    ),
    "dark": (
        b"eNqVmUuPHbcRhf9KY7KxF26RrOIrsLyINrOwFr3RQjslehmQLUNSLP/8fKfYfSUlcICBrTuXl81X1TlVh9U/fvzjzfbnr+9+"
        b"+/j47u2nT7///dGjz58/759tf//hzaOSUnrEE3fb519efnr7+K62Uu62t69+efP20+O7nDzdbX/88urzP97/+fgubWnTA1v8"
        b"/tOPb7ZPH1789vH1+w+/Pr6Lr+9efHr1HY99v33814t3r77L6Xue+/3Fp7fb61/evXt897fX/3z94nW7i+YPH/797tXju1d/"
        b"vPrt/cuXd9vLx3dPy1bHkzy3VrbSt5Y3a1utm9tWkz7NNx972rI+auYjvjQ+jH+tnl/67cs4nxlqZd/Tz/FT4YEnTeNKDGTq"
        b"ok+Pz9q24WxFn931OdjT3CZbGfosVZ+ZafOmPT9/muvWxhMm6XlzvjNc/z9h3wzkGH1s8czz7anlbaQnziJJT3XbmvZ+cNJR"
        b"t+h9/pSzWGz4Rdn7pn/sn//q7tt///ZD/Pj87tF/eeXD+0/LJaxi/X+c8Xome/XXzuBsOR+jb7lvs20lHXNuJW9zYDTMuJXy"
        b"f5ZUf37okjHoZy1QjtmFgc5njWUevfny7y+wl9PE7eOGv4fCz3B/L+Mobe429ZVTt11eTXVv/chue5EXbTf5P4MW330cdexd"
        b"iOGpzds+wGvfvd3n4XvJR56+ByRs77Lh3DvAbr7PdhT3HXjV0fbsHHnuFS8zYIzDAAA/tmS7yCDEt7N12MjaxNnnabIe4+o+"
        b"7XDrOyCuY+yFDVV+ZEucaubDOzuGVVlPnI2S2NDZ45OdwwR2pz8DmI3Dq2t6b0P7cWvapOvUh0NGzeRTa9m0PdPlDJuH9SRD"
        b"ulUd0TgpXnVL+6ycjZMyV4GFsIiNaxw/YhKGNR7MzIW5oDyOcQ46/Cj6MZYx+DGS1jY4PQzvDE1l7Fx9MLsqZBT+AN09QQId"
        b"VITeG4DGOmkerFUEMjgEF1cDYzY7e3JlaNlGvyaVP5PrXPzmkMSKzMuquR65YVe2zhG3jCXDpfssR+EpYgMOnfwkVxBJsOlh"
        b"IKWwNf1gHgfX98PTIALEz94IUkMTpX7U3HfCRE17VnAsGGVjoSIQ0qOgET6d9HCU3DD2vbOtia8qe2Fj4DQrrHIyDkio8Xk4"
        b"tuHH7PiqYGDOwdFwNG5szNU4fBfirAwhY7XYfpWZz74CM5xhQNOgUWZbtAhleBjwz7W5eRS8XkklFfCO2GSiD3RBPlGNxZhp"
        b"2na2RENiwtVisVxiWBM+wsP6sfOjjugBGkYzY9NGmHgEt/BhwVpgQe5nk1bALXZOnB7LKycAKJaDYp6KxhmQSzVQn5QobNHI"
        b"YoCphTdqjHM8MI/Kk+zBOD8uqG2BFCaZnAROcKmmhvXsRTObjNJykv/EPKxxthRIRrn6KiexHsTu6xE/KnvuBAKgoESJdzBK"
        b"gxJeD58AyoA1Vu/BykhRGNMPI8akCHjbGfgizj4kYA6MpziJQcvRxcmrtXVODfg7aC3t6PibLs5C3OjYGps14Nrr0Yg6k7QL"
        b"DhpUA/7NCFt0eESgBg+cA62WDOD96qs5wNpAMGhyIFMw42gREauCGtspEaswMXGs1xVLsmL0wCrA2rEiIB9ExEKsErVJeClr"
        b"1dW6n4ONjWP9IdwUGXViYsKZgbSRj9m0adDhYtgkCYBQyxDBj1mCxgIewwezlLNxDJwnEXF2eUQMS8LWMbAkesMwAKAfEgOS"
        b"B4CYPmyISjJiKRTuRE9tjFVnv28t6NdaDybrCOQQVjUFI+zgRxecWnBSTtIf0YqIiY1QT64gGPCIZaHjDN4OQNaIC0OpC1Vk"
        b"QfBokbCTJMvqIjeyHnMy3J2A2cLwEQQkIYlORUaYSlc550UtJSrCx9kMwpVnvaT7OUk8KIMZ/G+4igg5e5YN5G9C7iSacaQO"
        b"sWo/ZlJwB35DfQNXsW1hAZMrU+ULp19D+PnTURU2WsH55RishiZbrW2iGSUPCQ06LFstM6IsWrALmLhOeQbUkeizsHc2yCbV"
        b"njkW7PV+KCTJkCbSrh9Rpz2y35TTU2TaGel0pDibwgvW76yGmyuoIpV0aVRcNpbLiGyKO0S2q4UuHu3WhwkAyohYEcmBLlkV"
        b"vkFL8uYQVRVUQrIM5tJx1+G/tsuDo0R2wIq3J2kklyMb1iEEriaZA9oOUabqKFmpAfpO/CKk5R5aY5CPSvmZ3qKxnQxG7sxK"
        b"20ncSAJ3LhxoyKeMaVqohPclRshzJn/Os4la6AvgZ2/F1PhxwL0JYCtwIsL0FrrkarbJQ89ak47jGewxPQAYqZ3OYhHeSALM"
        b"nyLaEaNI3iQ+xQKQRmJlfs9FnOuRIEkNJb6zZ1zdl/bMhRia1qLE6ywu8VhrEcxzhn2EGsVHAImhTLuoAMvDbtGUfvP+jGfv"
        b"Y+oGEKvC3nE2eSILVDSnTiq0JhYz9oexBCkl9CWmqrQQpjOLLVSGYjISfFOelPh02GzkWQFJEzLWwZWuPtHk4ES8+qVzrmVW"
        b"CMkVvraVMjFCVjJDOlScDjVwQuR2X/Ll1nSdeB2xNQWBZw1YEOXOJsYUfSR0Qod2tj1xUMMjBKNBuiHMZmVTRHrEChxRpRYI"
        b"Kzm0A1sJeTFRaFW+bYq7F4S/AfiD+YGqGRK64f9J2hKIIq6CUOVDfFjhTZ/hoWahX3LHGRipVgkwes/AsVB9Na3VgPPZLMPj"
        b"NN0jKxaZWzMDKSQKh9SRUdVdgVUqVx4bbElhp0bonqihCN0S8Ujcqki38luqQYCQr0XasfSzJ08pag3ingHDQzHXCK9FCUqL"
        b"p9hpURITMphL+cqkCbKewjn30D+LvEXXAF1QJbGlcoGRICEtobWhnofTdi2OwSRfRcBKJwsVKVYFfoRlqJZooS+XQll9WTm9"
        b"BbE1MCskiedSk3RK+LJB8g0WHLqNNW13l3bV+uTaEXwYHMF1+cii763JNKncenUrIisxUYpUMJQfWBNkEZ0EdVMSJpavmxw5"
        b"JEuP6ObBFlJcVXXc1eKYENj91pklh6qumXQxLrXzQkjaB8JVmguzWtxPFAshDM0eKgg6WrsviYeaP9M9Lts9nQq+z4zwh8Ze"
        b"rU2EhhnF7FyDtKPbD2FVd1cdoGviootYSDXtlZ17Pi/cNzI8nEhtXVpPQVrqCPSdmb7UsuhEzrXMvVslFiKRbmy6RaAQdaFX"
        b"9AYlojRSo8J33V1WS/enmm+dRoz1vIaCGoVM17wtrkKIFIDFqjUeyusaqEin6K0/PKRUMsbZ5OJLLCOBXb0j6c4QNAVIZeAH"
        b"3W1qWKtIfkk1ZQsjSqBIc/Z1xTybXiOeX00pE12dNFbaBpnLRYeZcyBJAUzLxrVMhqq6jS+nXWb8xsjPZXTYHLpIVy0py362"
        b"pDanaKrCSFcnaNBtiRmGekdgs1oKTkvFFhUgWlzkrmYNntya0pXlNtZUYKm3mQ2qqmTQcZvuY+yxaGYUE+RSxrMwuna8Wrql"
        b"hiy4OlWIURA7h4aK6reJo4STtSxd7FsVDGUIrHY1z/1eTd3NbQ1EF1fTLUPT9sXkGlFOi/oMO5GZri1dVvzawg8mhQV6brc0"
        b"0DJCJC5vWpIutIsUJtkOti5SzKGaw40UE+nQy0WKs3WR4mxepNBQxNcihSXln3yRglVn3DEWKWJP1S7YW/zsFylMl6MbR7jy"
        b"4BEC20kKxGS9GEFg6lL9JyO4jU+JxZMRV/NkxNU8GRFjW74YYboiYqbFCNbsEa8WI0z3lhsFtm8t/FwW1x3hooQV4N6vJk9D"
        b"PZUFFifMQtxcnDCzSH8nJ0y4s4sSV2sh7GotQlwDT0Jc0564ZVGPUy5Us6UayXlh/trwyQjLLbT31Yu8kZ67xmYYPu02c8I7"
        b"ZCgxgpuqqwC6CHG1zt2erUUHRunXiw7MmeXTkw6xYq0XHa793Az4tXkfzodO7om6x+JDi5vtzZdNGkaqXWWvgOemkKbinEJ3"
        b"vAiQ6j9MJVRkResRTGqJ4lJT4AF6yqAjblYqCug21yV4hhKnNYsqoulh0Ft7VOViaYls5uf2bzGxAOlSFrFP5giVephqODKJ"
        b"ChkmzsU9dzXprSqJfenlbqrEl331jtAJEDM6o2Qc1kQb2JD+r4vx7GksW9cpQUUvKTSwG2WHW5MkJmRcTV91Qo3NFtpFJJeq"
        b"VMgrQRbrS7JJ23Mfso6iVmrILYJxl9qkN24h9Co5z9AlQkDXnUdFdu7DjG1jFXJm3PJNwUuqRaXooeJlRF4pKr2KiaMgsHRf"
        b"n/Jii7HSuOq1EPYqhk48pAKTeCKX+HZrellOXk1FA6X/qk32KO7KVrWuGotujlXoyREBVYIWtPIeL1XyqhRCJhVmVVDReYIc"
        b"V8ATNOdNI4T7vupVlSjNmKnLyj3ulQpJwqzqWHqTojsf55km+cyOU1hqWtSY9cai3uOvqFCGo+YqdHoU123VkQQMYWvq5dN6"
        b"o8HeTJFwNQXLFMLx7NXNVap4tniboYvMWfUBFwA8RbSW/levKrcKN3HppbmiTo7SGxYqUfAqUca6NSVF25denKlTy5xdjIqa"
        b"TBBLM/cocPBrXugN6NRIEVGpMdVJ9c5ALyO6UBfTqVarUm/vUQZXYX7KSvHOh/QTRx16xwFuLFZUlcdUdSSZ0Bfzbcowyh6z"
        b"hANV1a9lOSErxqfVi6vQOSrz63XK2Wop4uTZ1O3ZtM91D9dFlmscKPVV+40im+lOogAC0YQb1b3yl2gmouv9pkjQe8TbKwZ+"
        b"EyEfHGBd4v422+G6eaSbCvco/Ulcmnjv6TxCC8GGsPZ4ryFK4YHZ9dJnU/VFYu9sKqVw5b2a8mvUalPUBQyP6F1HUumiBvT5"
        b"w7q+rrwzCuO6G9abDmfP8Yrl5JgrRye/9ZqFO0sscDjO1tiCpNZuXGanF6mAj9yRy5BLtSjhQ5cngc8bXb3Fux7RPPBQ4/2c"
        b"yrbqdHFT8kSg0wuGrvs8pFRniXrhiKVctSWYpGza5r2vKy2HApNF9ZIpAHgu8f5CIa7LEXorqLeUgTsEjkc8FhtlkKiwRZKA"
        b"OhgkguhqYhCJrv6lF9VoI2pPA3uktAo+RXkf0IdAU6A19QoOY2W505YsL0STCzn7jKe8RqhoxK0wTQmOqmJjTRavss2CsuYI"
        b"13Yg3MFQGVE2vxD2Df6eP3W9ldF7x7ReZaqpsnoPj7ve4AhEri69A5PSKQqArjAmaaVacmYZ1bDl2MhFrpKEbtbRlP2SnHn1"
        b"ZtgdGmpIwoTt4+VRSAjXe0Rb6kxQzTrIFjdoRZQUYnPt98u7749/vPnpP3cVBv8="
    ),
    "white": (
        b"eNqEunVQHNsXLdwzDG6DBYfBNTgECwwugQR3D+4WXAYJFggaJIHg7k6CuwVPcJmgIcGdYI97b33fX6/eb6r29FmnT+863Xvt"
        b"vVdXNQCAACwACgUejzDgIwgAigAAICb+D589YjgYAMjI/sP/jAUgAACD/Yf3HrEnGgCwsv6Hj1EAwAwTAHh4/sNRj2vVcR99"
        b"wP/DTx7XLhA8rjH7D89iAMAhKQAgEP9hI2wA6H/0/c/vH+z0eI6OEwCi1V4q4GJRYD1O4yopymo8HqH/GMajP4D29MH8cbm5"
        b"kqyUlk9mnMaYdg8cujo8uo1J1RCuF5JSo4OgJmMn4KiBWKDXgpHr/Sh+52AvRCRjHRHfeFXfLRx8utrhuL3zyaVDXzfTXP9J"
        b"/AlVANtP1JzmqgGkVu3sMSEEZxRM1mrCzXmfVbWuUiylztne4SQfWlSS/Gza7wp93rxFlX6cTHBZMoBrL+7X1D4YRudcRh3V"
        b"RwoEuiN/eKHbrIwgWM/5C7T7G5G8WvzVH7rx3tpPLlCNOpAk9n+tFtF7J92SDETtogR/DzFFpkRV2be0xLFUDDDRvkh0xwLC"
        b"O22Ou9nosM+1zJ/4rZoZgc3K9Gr18xdCn0GVFrDVi0fBNY7YzVSflgi+9VdE1j6j4nFMUV9ys32b/g0vJm7rC3uVFzbhcqsK"
        b"MjNDZa9C9Kf6oin5/mAjDifDhD+6AmQdh/9r+pQ9kBojFmWEOZd5tKzx18lC44JEi6yhU3bVF6314QNJnuA+6W1CQq6wQLTC"
        b"P9FRknspWyVtFvp/iQzxP/ZvZOKiqR+DD2r9LzJZWivq/0RG1R32s9sTRg3H3IWLIgjTa4HjFfQKeCW8sksNpAayRelByRlO"
        b"fJNmpoJM6HNhTrY8PFhqdwmmYgXRnzTcO440azTm2sWjoub2vtFVKGerRzsJNy1ne2v+xzRcveEC8xcN0M6o4SMTHhHx6w1R"
        b"ZZUyEWH/yppLunaZs8zqOoy5Bbd3SzFzRPQJXcofJVn96b1ge3Q/caUWVdmGe54qUBt/t8Dpw14mMmzMeouSi8+T2IvAof7u"
        b"bXI4cX6wmezepyEIS3KPnzFF7P7rmwfGlG8ZfTYD720NY9Tw1Dgb0+q5kp4p531W2VH7YyUm4jJGveNY5/A0u//PHfFJapRZ"
        b"16LxoW+7+g8/SQd3WFNbATbGvMOsLsUHlJGdKuHvcdQ1nKDLNwli/W9H3yrvyLaYjVmLHYIWeZqcnpnxfhk7w4hd7HpX9rWU"
        b"n8O8EP0LTbKxa4Pm8Z7WcoiT4ev3OQzPsQcR1+yKHKk3brEIVVZcgxLllVE5VrWRD9F8IXUJllYJhPTrRmzlTz/C3Zb3bRaE"
        b"qZryWYtonvm/8BxD7auHJgjXp9beYcVxZ3yjeGbSJP7+J2Vo7dJ4XkM8z/+IOdk/9m/Mkd7PrwAAjP5fzCu1x3wX4dCsRO8t"
        b"ILIgjJVEmCkKb1lKEbUorCWsBWUDy5EdYOcphZ3Q2WygJNW3Tlmi4SSmkCimrl1iFvwYb3smJomVgzKUPjF4AZkklNW3VBXd"
        b"eEfV4u8wGz9QUR39S8YG7GbhFDTafNypfRuCYHCYyYgvIAlpXIjKIom3yu0N4nyoO3C8GE0/y7MNmwQHEF+SgLuplAmUChIg"
        b"UWnseysCzAlH+j8ZGkDdWoIrf5ZPp2IW/jIOD9ufIhIEmBHi8aCpHbcyaSqGC8JsfQ9w3/zGnVI23jh+RmMJvehNMO7a3I9g"
        b"DvDObAVh+/v7+Z0DArX3pG8O3fNcIvOElbvi+COUs0i7feNb3nXOEX7H5cwQ4Xvd4qw8oBExrchESEMybslQDfh2y88FPPU+"
        b"H8WjV99e6DQbTmsz305s0MiJJIsYJexukpmRZQfbd4Xjc56y49zoXnj7jV6+ic46daRIxdiMjLfo+d0ZhQVOPxBLtH3LUqNl"
        b"79q8kva+XEHn7fRV6bxny3my3Pj0RLtFjhK0a0Wpihb+J3ywjzxt9ApxEmpxOyLjrEEP3XMHGYcIf//6bO35waiWXgYSTTTk"
        b"c4qfrrJ7KX6PK0/ST9RqsBg6NUPH5oQCbLL4zgOTqIDx0+taNxM29e5u/HFm7hQFPiVTv42Nl08/xdQXggWPRZxlj55cYc9N"
        b"nAZjuX3Z+B/8+afmw/7lj4ef39kjf+r/40+/7gv3GTh0f5b7npPwJcIF6gFOITJ7Ca23/ukKzkRRm6dsCifqM0IIs8AX6jBd"
        b"wa1YS7C44l1yMdhSfjxT+UmZUer2jN/MQy0y8WcXCC7LIn17cBw24eIE4ABue8KNdPQvpy/oUyBvzQ3hnr15L3HqiRqQHzYE"
        b"FNRQQYEntkEu91fBembtTe2L6KdGmLJTATV3buCvr63T/gbjYp4YE493Qp8aoDN1/fav5ZfncY//GHhOS1l1fKgi60kbUR/v"
        b"Rv9Wtaau/eorPx4xzICBfkGqy2s9KIdjzqmNTQWGs0Padv08pdfJnKgmJlAYwNoBgYVVNWkJbuHhBApdz+qQLArfuAUPvp67"
        b"2YFHoudzDaJP4dlt+dak7jkJmKkvFl5+8u6mhr8knkHISjqZIPkEefvVJzF3xd8YKNOW0cP6KpI/+Im0nml9jGDHmCScqNel"
        b"m4uSo3U34wZPZetnv5ob/tJGKoct6aDuDM689jPaWGNWWaNQUDL5hKVGVaLJvs4rWY62zrUKP8L87DHgoJQnwUKSDyM5NYCm"
        b"q+bbh+0IZksRgiqZ8yhZI3I3Zm9E/EJz/whyqRClKsexO/XQTP4hmEhR66b4FhtDHDwpgTCieL1ebE0uoP1b/p2Jn0JcKn3V"
        b"W+abfmZGcsGcP8NfG/+OVw/+OebF7tDCx1sgOmsz898Y8TwRHdx9CBGMkAcb5ODVjs2IC5DmUHtaMdMh2Z5RGnt95drDtmqq"
        b"tG/pjloqRKBmS8uZRQbWrRS5bIKqLFYsaVkjtYNr/BXmYTmO+4g/ulI9dWMvW5Ixy2Hd1qptmWSatcw/hQz23mbnEtuW9cwe"
        b"/9ZNUOR6AWleI5AtQzno6xEIxDdVbiGlKggUfhYirLXnMW6bX3W+fMogvolAtDuGCkGaVshsjBWxiUrAwSDtKw5DU9cSyv/B"
        b"ddZ/7F+ux963OAEASst/XB/Ta9dYeuyPgklRWfRcM+afYQUTOHnKH8hXgR1Mi89AsTKmOGgbE+MVgi3pySlEuHRajqsmzHPW"
        b"WjeV2lBRVEliYvOTecKhTvnhxcVhFdqDCOc8LEVShD7nedDyOzQMcelfS153hATt9KJQIeDk7jnq7xTaFRxM/FwvR5FzGluz"
        b"TBiBIEqweyTG0yxOcND3xIoQc0j3FWcclcv58wexV7HGNbdp4oHyTxUF7EoRNNPbnDWreRs44ODlneybF5p0D4HNe38jBToF"
        b"7KW2Ive/iWiwEApgunvgHfY9Xb8mIWvMeRAIYl3394WFmuPWjnb4snXGEcQyXOKNmPfgyO/FVmdzFJimvm5/loqOoub89sds"
        b"htHzQKxOkLBkHIHsemaxjY/zwpC6Ce04el6XxsNyT97TV6F2uaQ4dEe0wfVfrYuAKRv/GytS5R6M7rYzvk+RtONe+agkZoxj"
        b"KsU/TVbFFS50SzAYIHZY1xAQuhqBdShkauzTNp41Bok5e8yluYye/7sws/XfltBeZq2+vxKKniUkmKfGMHyH4gyL8zTxUee9"
        b"J/t5abWpqF9ubEkd8GqG60jVQB8wlT3g0M/W395/xqWj+nu/8dZzWQ38AcPdLJMVw3lamdJ7OC1T96/doZuEowd6oGYEo7xN"
        b"lNm31C7QzVBXncly8TVW8mI2KqSx3r4qoX7f4Fn1Xn/SZ9SLbnfNBNQXQzW7Cx+QKjFFWMxGV4OJhOnagHdR8raD8g0y6pUd"
        b"9ZLdmZ4ufmPtoMSwWJdzHhO5XYw7+RSuVtey/bQ027nPENtWWd+SwQuu1JFdiyHr5RCLgoMF5butVedZ9eq/VpyX8vlVE6mS"
        b"AHX35u8tx67w6mu6EwUL3ahAz5q9/PVe5bvrPvyV8ANDZmHLUIWc7tu+tBdqCe6MxBw4fQZ6+RLqYxvvvQtc/yqPzFVIF0Bw"
        b"uxu3zBRQfxo7E7VCI18P2mVKsV//+OCZhE7LTLpSyZPxvmT9WpGBgIuRULi5mTILaRfQL9eiJtqd2VCfhN7/rY6iJMKQ2bPr"
        b"/ntiOGc0OQ5SP++9yphhgb/6ok9iMqpbzR4fbxr+SzF1p+1wHCaEYU78+o94heHWbJKQWlM/N2jDujkpe4h802mdfowZQVJR"
        b"Aiks9JsBZ2lfEyUXo3OBinRSAM2XKHRihBYFVqmuQOIfKQbw3u8hTGXBiumHt1CvMudWyBPwOSdz0xSHmUjJKxTXjAoOqR5a"
        b"Z6ZKyjQROjqQ4HxdbmfAljox5Zd8IcwN3a6iY9Im8ChGVPoW2f9I+H/EE8+/Ca8Lvo4EAMir/xL+h76q+4wy9CBVEMvrSctv"
        b"akQbUZtr6K/90p5MwAP8DZOHBUNE6hsmBktU2+vIx9HHPHb9ProktZmncn3vn9oNfHQjMdVmj/7O//vz/eExkjsSXwyt/9gc"
        b"vEtAfzFqE7VQMbOrer3ARAY2V4AOaCrGX0/UhIZmDEZXfz1UgSxEA6inwyLBVWuK2AKaOSbm0G9wlHFU2FcRxeS9d3inlw5m"
        b"VaEHmtSqPkgypaS48oxiju0L6uy/c1vFUa4JjM+yZ852+G0RmrjExa9I1a7dArbQV5SoqUGxoTneGo2Rmrg8mvlfL2XPjIJY"
        b"MHHLbK/C11ia38WrLFX7HOId769LfwNVILj0KW2UfakKv56elPKDDnq2SV2Biwwltih+ImU2cjh2zXYQ8RfzrR3/ezxXvb+x"
        b"rSqxZKG8wuwk71qplB9K+aDRBp/RNzIJqeiiSQsUlHQxVkvyabKeDt6J8xX+uc/XemZwvxYNUPXKbCPbMpKqAraoucQK2TKv"
        b"gMg2GWpRkWuhb9hUIm71gOPGGmO01IsWAsRRSSIaGxi7hgthqZK1+daoJgRVDz/fCGG3IOljAnlithZexxlO3RNEv8Qe4oRP"
        b"+nJ5rwv84mMdO/yjyZ85ySi/UKGuMuAMOxJtMzexi6RGR/lXGv4lz25guZkcCuFNdN3rXivv9sP1trKlaSkHUIE9MXOLfPX7"
        b"B0h2mcnwVwF9I0UUiKGZAyj8WLhD4sNA3ntfu2XM0m7ZGm6PfIEO8lA6d1rk4vN15p+8DyIyZ9u3Ykk7Rv6v0si3/95Ga300"
        b"Qgtvq+sGfRGRckHe8FR/UqmotE+XdiSGM9qAXnbTFInTU0V51KUyV7xNM4sgIjmTFw0PzlMjNB11POFtQKQM0ay3cCYzqWhE"
        b"0Jpjp/DnM39lou2SX2dXjGenxbnwQ99S6GdjCxOsjEn46P85ZkFo6ufdwPcdWx7TH6ECC6wys/lWaMK3Y9co0mKaWBM0Xtr9"
        b"w9inDgz9bB5ew6aBeH7SARihd3S/MGCKztWDVJlrEvOW2yGXHflmi9/vt4Y58+c+URk19Gnu5O5WRAXmCi1UtS1XvCVhlqX0"
        b"LWCnJEzaZnplyVNiZ+le/HKj/9dPkGC37pXLSnel0tzAsVBo8YS9S3DbmwKZ24efrFbkDtHfLi8n+i5ynhdJXL16e72c2932"
        b"fbJb/oZQc/0Etj50QkuG5KKQ+3Yl66x3cCGSqg5zxGSg1TMvankS89s97CqcB0dOkPz6+xfl47TJF1YjBFERzM/4KXmsQD2i"
        b"oQa7nuGumGe/3qZ7Uqs68bJYI8OwDiOrWsOuzIlOwZURzPjVx2Oyz0CNcp/5tbgbvIZZKEvbVxEc/c/EJgeiuU5FXMyipCmT"
        b"EswsZ571WQpLvfxtcc/c8DuaScSqa4NAWoLXx6JBuNOiP4rft0/lVdP+u0rB8623slNHWsusXgiPMO/dm3hrJ4rrD89/ckee"
        b"fvKbu8KlVKKraE2hwfkfdQj+j/1bh8rs3FYBAHXlvzq0Zaiqs6QIvVdWxEP2u4YdZ8IsRTj6MAf0xwh3IOYiYpmPihv40oUj"
        b"IrVH1JcJTGCGks5HM2lpMi3gkD14Np9vXF6t8vv1VOp4v3mj/SbQCr+aisZEJMCRbn34KjzjEwwPJJp+85Uju4N2EnVqFaAM"
        b"rZGLynMbwjQlzDU/AzYWq/cDYXliwhYOEFj5qsURU0W3t0To67Iff127dDC6Ak/4W7Bz3UE88ZRuKQGGNXNO/u6E0lsmsJik"
        b"puFNORmJsF/C7VwQalmqu6dem9x6ORq4QzrZLnPNvZ2Nz27iFu4s3ddYJpe28NMpB5UFYYaBDEenYn+trByk+WPkTX35RPoo"
        b"tMpAU5v3rceradofSNrH11EE4j4TtAInoh2d/rUqlOxEcKq1ZyK5wWpY1qFdO9fI0rqnsGR8dQrZ0fQle5e+IKOy/YxAzSyg"
        b"S6EEsBA3zIDJF/uZRgOeqJYwB1ytxIT2h2ITDoIumXCoCHwl38hPZwLhIntFG7p4f+hnOmzHI0WYlH/3A84Kn8yIv+oTo+o7"
        b"jv9gQALxX7l+0F5H7YMG1q+BxYlfrBoJRKuqfQWmP8QMrJljnly1H85VJ/Irr4H/fPfE9JNTMVHvIFBJgjbB7PNhKdxAHS7C"
        b"J/2yIzgGaxnW2ejw6mUGjWYKO4IT0qgSwOOtDlMm6eqV0bA7a8bYsu9CqUCFi7F6Yqf8QRu+hwztiRS3qap5UZkFghmFNjGo"
        b"1BefTEIwqLoyBdRgykTwpC5VIFzycSiGrbf1sI3sDd4Zua2QYaNIKO0UOyZgkFCQYpUD8u5t5nHMz0474sBqLYDAZeqLv+9+"
        b"qYjIbsZKo+agPGF4XdKRdKQ3J42hRfBLYTOqBwKjWslg2yi348oNmtWwxCKwVdBcGsL84g+qPFBkRHcx2EzYvgJXO/UQjD+f"
        b"ww+921CNYSC2YywpY48eYXjupxw5ffzZuEhbaZyMJbPm5BaXj4TjtHjxk5+YoKtl8xN73XVbT47btWNmrqQ6tzZLO+2eE8Lc"
        b"lJKb+fSkoKQEFdff04QSxD+eC3DZXXde0vna2n3kGCV477yyYqns3+6t+lE85vnH2K+uUT+oJ09R7MeERX1dFLgoKYXGzrGZ"
        b"glBf+LwSbZHOTdCewIg+cjuZEpbFS37lr+DuLB05sbEwkOyqjTNCcbBCOLIKvRqp3vf+TMFJ7Rj76892Ie/EqiCGvf+hI86G"
        b"x7OhXzDSqFc2AVMkcyPv4ThZY5v1fGRNTQf279bZdu1uv9WT2qDZHWlge/J4JjeGGFybZgcsfMLzg9lcgsSrW0dgVm9ALUa8"
        b"vr74xhnoatx+Ladhd2sqjci3h8PSc0zcc+xx1Oo2nfeoTb0ar/h/nmr/oBb1Pd7P5VEwECboIRDinJbeEbsWofhWeUJ19XJ5"
        b"rRG9ujUs65NVkJ72c+kARu4ppUi9kIXNEFr0JqkpsFFUreAiFjYqUqcjyTlZCzrjNF3jo2e0YaL5Q2c5bz4ibvf0sx9lcgT2"
        b"BLj0bxRBGMn0c+rfg/YnhLjWVYkHRbxBUYS1ZzyMUnIOBgg1Yr+Pu+r4uc9mXntgX3cJC5iwA8aJiIBi8VX3I1ed44yqr/N4"
        b"5+J+7p7Nf9+ZvD6Q1i3qf4NwV7suGMZoibMUbsQOrP22UpzqazB1rL58YPe5O6EnQoVXNHR4lbhThYXn7eQCBZGivDfPpWr6"
        b"vdUdHYR2+/kxTg/z3O+BOwoChkaDdiZpRC2UkTZhtumkTB6VqeBpvn65up6D9C4yVzYE97K+i6KEeWgLbIiZIR46KSRjmUWk"
        b"wsBZucQ9K2cgQ8RZeG/B2LiefEyCVVQ1+15GxhbydK4h3UNHOI5ode+ZNqWZfmUG/tnQU5F+gzvXjUwzrl4lfIkpuyl5jebP"
        b"LM5eLPPtqwIMFUMrpLu1ug4hjVQ6JSuu56XTJQr6dr+VVaZwkd6nzErYNpE24IzjWz6CSmIXTrvVOZ7UoRdhrGtr+zu1I+U1"
        b"2p1UleDq+8GZahPgAUQwUu3oHPxX5390BbN/7N+usJ7uLQwAGFn/dYX9LFWvJSEoAp24+/tJ3jhmHk1O9TjmN5qcOP9QVpYo"
        b"j8e/GvfQkj9cFp1z7VtEsr4rnqQ7kETSVAr1dU+0AsuFKXwlgDH3yp+bu5Zekx6NDGc7nkZcje0fwweXkNF6UfW5ccQcZcAx"
        b"pMwwYHg6bQ6K1fjwqI74OA8CCAorJkhMmThOhuJu7mwC6h6KoSvAtwKz7UAd3SsA8oZ/pdyLglShrrDwS+WRdgk9i2IIIgpd"
        b"XeArFIbXDfNsJw2qmUPB3vvG7Ohw9KMRtFZYPiIsxoCwEwhyeX2UJhzdserZxSNGhxi2fHzbgyxhHPuJkjd3w8YPQY7WL/Ov"
        b"eu1P+U61q3Yvg7/9df7p23l9jx8cBso0BakTe8fgSexeSAZ+udRDu0F/1BdEUpZX7cL3DidvzrgPxXKiZzhgGXdXmFjwpvsd"
        b"pHp94+2ip59HbK1P9jUF4kFx946rb5WEuG+XBB5mOj9LGopneAk/i0hAWTwLtj4vxgtEdTNC/enBilGJYLnUxrgz6oqhP4/0"
        b"6ba2J/iwWQHoGf9ybGsAG1hOtb0WLKp6Ri5JmmNEKicSzbyxXN698NyM78tuIhZrG5hzhgWzc3i9x1UHmNrcfvd5Vx/LEPVn"
        b"Ada0tiRTD80CNp++5JT58VbZ8x4lUEIpWajMUZBMWdGLgyTuAlHSm/d/JV2hn9UDNJGcwmeFlykT+OOVwOfnzvgSDHhFM5s0"
        b"mURdnOzdu9Yk7t4Yx38CXntxMVPJUMUQCrC0sh9kpcbD4198tV3D/2hM17fet2+iRtOfmHU86AARToa1/gk9GblMKcPDOmmG"
        b"bswOvPCjQb+O/BR6+9KpR3S8eYw0wgNLpCnNxlpfuBH9m3VtXNSc4XWJr1E/kv8lZlfL3St+UzTV/T1MaqP6UJwqoM26EYVk"
        b"Y5G5wiGaEw7NKvs+zjdeAWSqxI4H1fX6q6FkEsAhM1Cc7m1ramvJjUkaxIAOAt2E1j70hX8Xt1lUBKNkoKrrNkyeVxcik7Cr"
        b"/+nGSxp115K6AkloH04EZk2trDmwUHs35v2e4RPPRwGpF+VBw6GUYDP8X+81/EGusKU7jHk/e27EgiNxD57mjQfCgRzq6wZH"
        b"7ebniS5Jgzs8BcTIobZ7sk6hBtiwmCOyWAa8b3465yVfsKQ5hpsJZD/Id6eWVnIPGQAS/WnrLFkjTzS/e6H+0uq0pItZ/1ao"
        b"KFRaCCRxWjR8vJkQ7Bf6HXSq8QKkku9WnHLmgf2m80sn+DtOk1oRzx3AZFFP2idk3whO6o7nyrFsIZXV5sgVArdQ3+aVKZDo"
        b"kx4c9koj1zFZM0ZQc75mqsgXRy+ySVxJDCXI16JSJLDbK5gqHKpqddk8fMP6+ZUNND+1f5qDZjrCwQUCo7jmM2OeyJFXjj7h"
        b"yKnYEJngovHRtoZMCvJeiavV/5J87YwtpK5PTfFervq6gng6GOWvmZfW+e4E3Gfepe+kvlQf/swjnKx5FyVOS3ia84610Ftc"
        b"cmyxjLLeie4ppEsHcJEtXw1XovpwU2w8hUODRZeiFpBdrugcf2oH6iV6Y05AW9ARYKJPl741neb/LuVEdW0F4rlvAt3rBLA5"
        b"IV1l3Sl4jZjgNqxQa+/rRr4yZidM81r0I8f1exE1Tb0t11fZN2ETB+F8FgOOdAs8mofpuQUWfmpiWvtPxv7e9d7cJC4yDmcB"
        b"TLnfvg+XYKNdD+AU4v8K6xYPUF1NqjLNGMzOpB2gLRtK5/nC68/BtRqmnEv0dJ3yYs7jenKxe+fJhwx0SUOOum9r0HVNzcjG"
        b"D+i8i9+rfm1/hkfXvL/s+iO0iU/pcelxiS4nXNy62c3XWkYwvpm/TZszrAyaF/rzZBI5aZbtRHnWv6TNcCDsETx5rd+tYzkm"
        b"q+VUyWFxw95Fl9Oi9SXVW+O5cLzHFPhEiEifqX8dLmA2aesT1mYqbleCflhHu56keYJjHdnETGQYZ0nVIBXWCB76itUy08Ii"
        b"G2l9/CWujvZNyyckW+AMVVWEISkqOcneKl43lnBK9/3rSbN8fq41E4RMVfv6CS1Rj9maFmTqhdAdjPRFWHZDTTOFKbI++n2r"
        b"dT4g4JIzgS8LS4OUZ8YvaeG5VNUv/IpaIW046bEIzHFBzw6uE7uZeWXkxjfRO7Cs5lwqfe/WRB9TgF53JC0LmiHz5UkKunX1"
        b"tpp0QB+5IYszl6CN8ZRRp+Qaugg4mnnOABnFUPXwdHCvoo1KtiOOTMhvPhHVGbNnqLRJSkV5Z01pJ7k7nW8oN09B8PpHt/aW"
        b"2gvCZ/131pSWXts1qQIEftnJbIylnlS0tr8hzemJqz+ffZ7qM38irQ+zJ6fMeN2j9Bq7XuFvqFFZqqn97NrKvO/RqaHqj6Qv"
        b"8LA0YX25waaxr9oF+73jQ5t/Kvmu5w3ybZdKt1hsKwZmyr9OtKOczLD/SqsQf7VFExBDU0HpyayKDMRE+5yuRRx0jxjPKE7A"
        b"tMhz4f8UN8Koakz8e1RtqB4U190UhpuRPuEqX8Y8tzsvHoBPVQzgYi0hPCWEOXwk9OgDQ6nHPFuy5O7EDuHiBeReCUJDYhWy"
        b"YxVSl9AB4ifw308OijOI1+g8f6eOpVaNFrpaUwXXpKh6UQaEHxKEV2Hu5OvYrydB7Sm/NYcoQye1nnvEFjLP3oZgoX35czTT"
        b"r+fOhc4srIcr9h447LMcLzneNNoaHNzVX+C1ukEK4nfsCsht7O6Ki1nWDBblndscp8olETPLUIrk6czMzJToTLhpvnFyTsJU"
        b"LsVHXrnHzrupPDVOouwr6TCVK0WlsMvpxD0fbrtBeyxNZ6JWJG66GnTJ25ee0wagfcVP96QjadmWSSOjWjN1370oorgdqtVe"
        b"1SOpmNbWJMOwSo2zXNeXdja5LAcNOXAXd4hj/SSOjLzxtb6z985wluU0jYnO5urEpq9E9866mdWvZwJecVk+RW2j4hg5FjQQ"
        b"Nd4HlCfxjNJ6OJ+e/Q9Vg/jH/lU1vRLmowCAzfD/qxr3JVHCQUriUnGOd8dGZvIeoT5N9dEBoVdZsBFQ0V4m7OOY44bWmNfI"
        b"OOa6N3h0qbnWPfRXFnJBm9udU3lvDjepyfHFEyYwDH6k+yHm9ilmMBB3IO8N4JoQwcPmBMBHmfJADLzPOPPlZRcvRMARgu+O"
        b"Uz8HzkUH+589Oai6NQnnbe9mIOYhlo7Ns90Bc+YTwEE+XhPWknig5PwdtLYul6952ZK4DMdKUVm8enAGhE0CCu1aQI7CnTtK"
        b"56Y3ymd59Z3nlTi6anRxgE4C1/lxNJDrZjrIAeG1bRbLzqGnAHGaC7XvzuA8B8kc2U86dwagk0xiIAmK0CUj75nJo7MCZwyl"
        b"GRCo1vWH6OlR3GoE2lE5BHC0w2v+qAltSn9KSfxeelsqKXL+9MAKvyNyIdHdTXNHEnsIXKWYSHQt+fUgjd/MrjeDV9SlIbCu"
        b"6v2EJY3dRtIXCCYCj9cNop9dHdagNlDcdqJWPkR7+UM+HpkAAjMvd+OCsGNynt/yU+/+xXoYoD2rf8BbEivOAVWjJvj9ZV7T"
        b"Ggv6fK3ub+OSAXrWnhXbbIxJRtgtRk1/tIiWPtxuujI9EZKtPevfweSIfcPsOY8aRBkCxuuGCiAK38qXw7NlXUv59vYqgfmN"
        b"4tt5liNBF454yaeSkeuCrHAaomFTKRZSpvVzHUCAFT2Hqnuql/sdfYLXwNl2eBOCi1Vmb9rLg+oVy05ATAihjx3E2nx1TYqS"
        b"7yCbesX1VXNYqYrtwguQFsnRFHb0S8ig+dVMsWo4shBYXxombz95pvbCna5rh15fIQjLTFTqCBTOb4A7PhR85Puj2YcFUSbT"
        b"8aNGlHSqVRPADcJvk6HIVagn65z6fel2zHGPCfz5ekm6zdpxJzEkeaQMBFjr+NN4E4MeRmgjkASn82XpwYIYVx+274JP8dsJ"
        b"4WClVz6UQL+DKAlVpPqOz9Qr5AegQHL1/XGwu1zseGFwfvEFvtoE6n5gb82dK9KjjQD+8TrMuAQYJ4L9pFaA4s1ZXfYdqx7e"
        b"77i+4kRLC2/YTpMDK5yN6V6uPYk1nKQgGWY8sX5eMXD3bg4cymC8IM5+ZIOaIEWeH3zoQIyK3mQENn77CuzjNAKooHfOlP9d"
        b"tyFoWwCrXD9kj2I3EHBTSb2L+OAsC/tbhSOxEcnCo+RnBrzEjM/LohMOZxFC8FgASVPPgMEjC9ScsQeSX2g/SZee3lt9NwEy"
        b"H2zoAUYDHyy8Rzn1bSeZhiznx2+cbqnfneBv3X33wT+TtjoV7+Lg5jCUqNCnSFYaspCSNQAnlE5YuRI1YfXjlOk5A445znsN"
        b"h8eroxNPO98Ndmb6VQPyOPA2tMjSZgLbHqCtFeUX8xtJVNYvScY29q2oLXqtnVj2reBv5qsYOUCjMUgYlYpiVmNNE5GXxPmm"
        b"OBVsW4UgKU4VQixwmKEZjVGU7mLl5APf2fucF6RVtTVeUcJzpu7Wtl4UNxIBugCv8cXKXkx+6iImTKnr1gzDZ+O3kBoHaOhW"
        b"sqQIrEjFguKaYIBpRvPA03G74yriQ7oy0UgI+D7EkgSboF2SG+lwzFvbMwAd90w4xoC+3OyhDYCnnk0CHKPMd5sbRC/j2tMB"
        b"Sx8l3OiwdGWRt+euhn/vnsrofiL9INwOrunuj0iLC5toqSEU5gBErh7r/JefkUfYrOFy0NEnZ17rBcD8enzxs7Qy9OwXra5v"
        b"nNRw1xGUEgs+sp7KwC3ayLh+1E7Zxp2vMa1xhuzyUbQu55IsMpZgSDUJgoQPBnXqfWf7HPRgXK0aoksneyPaGuIces4BkKu7"
        b"FDcnuywzKo12TX7Oxu9IfWnxCtrKn268aEG1WgnUJRCuUxIga35gdej4rigJvfl4J9wHuRHVbKVp9t3iMjKbzXalahQ7zJWm"
        b"cQQ13LrZRHcW0P4kySGThrl04PQmUNL/IULFF0X1WB2a/zpJOx0YID/B3CWSjhZi+LWtvKyjCwVE7OguXpDBv+3XcJsuSRAh"
        b"GbhyhlqDYoN3qmvUnXxPfrbBzb1GsfayIx26Om0DEc5zsu3EIhCHwn9rfzLumeW8GDU80Ub6BL4BfdLeMuT4dIcN6xEm/DlR"
        b"FNfLUoyoM66qRD2WnHqXFmZlWmZ2aBpyTdQzo4kwc2iVKChc7L8v627mSOhjCb9atrQYTiaBOZWLkq9RhlUleQ3pCR6diFni"
        b"h2xON+mFKn1CDmN1BRPnGlXflP3cMCZ783UCX2KQMIk7VZ5ApLZP0aW38P2j0vpsbRQOvU+euPhjjf/FSlInS6ohYtXC/5lx"
        b"hSdqsrkAhAWLEylYrce5mBeE5efkuOP4QXJI6K0SQwZq5Qyr0T7WEwvgCUOcWN2eb+krm4Da7p10sKPYlWcsxLyJ2ezjYU68"
        b"TZhUUyWYz2j0Mz9BlhM/h3DSkLrIPFabdW1iyO1Ywwr84Dq796jwSeueL0hrD5bI/17MItGDLaZvoanK1rcuYzXT8XA3vzuy"
        b"5BnR6UrMajxdP86FFIpDb/enSjDrKygIQhqlRMqWIMNf5X/54zvRFbv/7Qcabgr7uvMF5qcTMV30RTnTShk5GjTPWF+LpUQE"
        b"klN8VK8g7dIp7/rttVWkeEfOR/IHQzkBP2iblrfjlvsoWidEo9qK3OEUxPfDuEte3FY3aJw3UDODZ/f6fltGVM8eLZt2omCw"
        b"RjQb5P0cBZd4BIOdlvHr63SahfCTA4pbqmELiQLSgs0gZLJr7YVK7nn41Liptj86dnF46erD/IrSQ9xJzUkR3ZZ4JqfHldqZ"
        b"FvN7cZpb+6/vuaTCqNX0AGYLCBVhYQgVd4A95Asr1P9EspLOqu0J6Iw03ujJ3t2lLRT+k15df3w5cTwjYWz9oKd4Hgi8ev7x"
        b"RM+qV4GAOuro5y7DcwkDQm7FpTVcKTpKprfWo+sRaLkorhas3jcBnmcpuesxdeEqtW46PNT7f6vSFDsVBghWFbhF0eP38Zt4"
        b"IXoeG3qUlNiISm9I6wZEbkhmYN9rRwkcO0b6Urv+RztwXcTWIWOTgC1UpPM2tpImALc9uqmDTPoCvlZbCccT953xK+e0u/D7"
        b"y3fqoZzxHYta1mDI4tLGsplKcsdHY0toFjda95qg5Iy7YUApKRE1I4IuvFgOrDytijtcu1//2ZTUyXDkjrbwndzpVML6XjuY"
        b"VDkleRs9irdGN/FC4YT5fYwPUb1Pt+Ff1L25X6HMa6EWKbIKtPl7H5Ix5H1LdJmmxciiNKVGRaxNepzazO0qzORBJMtLEmwF"
        b"op6FEWxEcJ3a1yUyEPx7vDEvkT9hLM8SIqQZW6O6V3uS162yJA9CemuezgRN7YaipVQFFskiqSeW7dnfnYxVE4QYWMaGrnz/"
        b"yBXNyg3tfpWCzWV5HYDLhBlO9quNrmDs1kkHzGRUs4ElkFcpi1OeOlG55xEZEfezUDLWq0GBvnEOI4lJbygqJAK3649iODoz"
        b"VyTFKaJgoX8446b5/ZvkVSkebYauEuyKWuxZc68j8nyr9YN9sI9pdgGh4FEpW2xo+8iLvnTpJzbp67zPjELRnqZJxKj5Eocv"
        b"tTF54M3N1nBN+bV87lb/oC1TiRnmpiciRXUFg0is14YNRpiAZ/ulHLjCsbu9mZ/a05s7wYxWf/cXmMp9DlGOsWbSfnueAdXH"
        b"XAirCK8gQnv9+YPs4Gd+at2v2utGEzA7AXf/+TOJnKdLENNUcqu3TQpC42fawisC7OXsHWkmGYT+rDXlo8MpT7de67Nk1KcY"
        b"8NgzTc2nfn1YWm8AdNxYcJgXKlAw1nQG3mKXNXH/tCotBChiNFsvjnE/TWF0eVCAfF4yABN2EKRIMPg9LMpwmguM+v/W1qB/"
        b"P879V1sbuZdYAwCpwP+nrZX8iPTrIzYK+Ik48aseSFL0uwKVBVte92GpVeb0YTnqIPRB1qhRJGY6Zr6oUQtZuQagiy4hVk3f"
        b"+yiV4UrO8uFtgbUbce0D0HDMoaw3PRgM+LyAA4BLCAAgeaEAII4GBhCDjzNHZBgAQENECODmN66qzpgGS5wHmis+sDc+p1ej"
        b"iAFKMJ/TNLMIXGsmO59GOlXavWJbzD8nSyjix/quVurY0kgSEClcgQcBtCIy95I35xyClpgKxW7dlwqVp2w+/hLOMashmWKD"
        b"/LSDATme08c/JANGLq9W8ARH4Ym/XeQmOtkLxzHEATCgbE4xePhH5VLI9Q9HGGoprVy3vw+qdwiAiCOP574k2e39bXw7FgJd"
        b"RgUDs8xKVaIB68F8x32msRIMJFRvf57Gd0SiQYEavi+t2UbtG974QxYtWLwaIX5EcksoJ8QYgB5mZfVFEuNNz3Cj0JdQjUhO"
        b"8OGwDAwws+vbYskKrKWbNSUZx8XJLzkfaU4AKrvM2Foa5jY2HvrkNkj78pUGdNcK9KPFwTSADyFvkASdZCLpr/qEPF3295Gb"
        b"oCOgS/qWL0hqvyglaPQ5DT4CHaApjLru378kwsNeDT/2yqZCowHSX9Bg72BKBhNMDL55BTw6Qny/Tt486SvVWEMrgT9QR4gN"
        b"bsIeXaHMX0l2XblMkge6N4oC+MAynSr3V1FNk9b7U7d60UeuzCmmmX60XDOqPHeJeTcmjQHqEtzVC0YcS75c5ez7QuCOgQEM"
        b"Db8IivkKeUJPz0NjKjxDGgIFNmODTe9rDg1cPGzzmk+EYppuhCIhRwAC50yYZ+3q/AuZMVkpqfqyxokpmdODwsc3DUXBpdZX"
        b"m7ewByVFmJVmHbEP8Flzeb/z1txzr3rXgczl8klWw17qpT7OfS7aUHIYcXttrTSA3+WhIXGH++o2S37CYKV4eU94NVEMO7sU"
        b"xMidoOFu8boaEAfieR/O5nbMiRt0M9YGv8QSRPIHqzH84pfrNvx0gN+FckQ2fnupInFnNfAw0itGQq3+usR46QAfDgTIz0iQ"
        b"q0AnR+4uCd6i2JMRhFgGXIdwAmAk2/SJg9+26R+zrZOPUtEtYZuXW6QzHBAo8Goqg+/vmTdYzni4dlNVJwIMOoLuXhdvz3k9"
        b"j54u92fdJqfc0WuQSEzoknV59ENnl1eZvjNRe/b7TaC+rD0zOp/nd4EQafJJmQr7G+3fP+reicUsxf5Fz5hQJ25eTQI9bhaH"
        b"MinYe3IhzW6o7mrphE1+NpZHjCyeO5ZMCg90FMtZvz+QvfiBHPWdkc31RyeGbzEH3Vo0c63MHigYIHEGctPbhvPxzrPl005j"
        b"57WtQgmhTCEWLOqWgUxvKM0jb/Yrv0GB+K4W7vpEq8IQjcg3WCBpIL5m4u4Se3isJm0mjdFJtKNsy5rh8aHWLNxdpoDKe27Y"
        b"59J6UY7C6aPRNppjxxuifxWU3YMwENzpSzCUz8ykYDZqZVs16x8AHYJl6B36qMSylDuqMmr2M1x8GEBjph5JpUdQSjWEA3kS"
        b"OvEHh0UOAwlSAl+uaRe4dxVfqX80ukv5M2j0O7B9ZEIGEIe5pIIO8hX/ir8vjG1xjKR7JACSs44ZSfdXRZSl1/bm7vVPkDgw"
        b"mHggCf6clBaI/2SfCwEI47WGU4NN6m2L6SBdbi1GZ0mIyyiMb61BOCBXMraH3At86wJRXyheBCTTKgl2g+9MAAm7yQ4FhFXk"
        b"9RVyJ1E2j1juHty+Uyw/gKWBtCms487LX6cJPQ/vNrIesi61MRD5m8edqvUP8N2hxbOEvPE8KzYooCB1U30ZELu+f6H5KSkB"
        b"xfXJinx+selQdLXiZa/wL+5WLRIwkp3woffeQxh0YWwnmBdQUiIu+NtRSE8rAVfWwMa/H933MjN2o87KZ4TN8B7Od+vW9veH"
        b"WZssVd/ln84v3clJbgaDf1bTJrJ7G4ZyiWciiysbfhfVJ70yGq6/lRLkCVSxsdhTRmWotNUaKOHxAfDWbe5Ms+s/UJEcuDjI"
        b"UvK9yVWYwUcfvf3mNNVyc20IPplfa5brvVlK6D26ds0Suy8HQK7Qzt8P/L0u1NpOnK/cXgk488NkQoCW4exN9GJz4rNUVZ+Q"
        b"SBg6ksx9X7OoN2HjMc15s/9ChMA0iNcqzGnUzW+yjINIPDewbLZuIJAu3rPwxYPFzoZGeWqSp87OoFEUkCvu1m8gofR4kOee"
        b"Twqvi9co62FQO+6ZedsKixp7CzYSesrcIRwye2h+++NxN1GYqplEwC7i3ed9KsISCAZCRhEFKiIvqx4Pt4Jh/npSJQgEyk5X"
        b"GyRAPDGaCRGZ5/EG/qrNl1/xpAGFEvvggNe29m3Na+gwoCrhC/HD6W680JoBHK+LfDnjYcLtG+/LBz8EOhJjMRcCs7l3+zsH"
        b"SULgIadx4RkOpJIO+wQlqOEAXkJR57IdoBE+0ykPBbcgZDC7onpAIYuPFAuhxOwKqBCkCLZHBSOBcUbgAw20hAQDsdXSAObM"
        b"iVxykGqEA5w2fMOZSoCz3PbLiTf/nNxk6MqEZ7/+6nKXg2MrNh4LaCreCz5WrD9TzoyAICFCFQDVkCkBJ8N2o4Sjb4c6xMCN"
        b"KI8zaYSIur0k+P6jx4EsCEw9XI42DsGYMybcigJ8RxUHyt0YQKzJwZgCYEiXRqYyQBgRLIAqDbzIYPxOp2CGbyabQwADUnvk"
        b"N1TAanZawEcwHaKwBmhjBIQgNIhC1sgIROg2At2MrmofmEwHlsmgAKWbPTqigR9Jr6YJg9QQtjzkUCFB81HSYGgKCqSL78xn"
        b"2asQhCGALw2Mpk9CDiRZcX2A1MREQ0z4JCcUWJoc+XJlWopDpyrzuOWeQgJks5tdVYgTDN2MgMsYAFs/lnH6hlljd8IzQQFU"
        b"SBczVeWDQ+EDbBIDCrxw/XIf/051DASqCddief/1AbXK2LUOFQPBZCtXPWxF1Yq0xI5BHCtec6ue4buTVdoRSzq0w9Q4jgBO"
        b"mJLR2P0a7A5X7jPKd0xIF3he1cMECE+ZpgkxkMIwEza6WVNNLs/eRP3LGWvATcwM+YEmDvRmMHa2Cd9hf68yjW/2RYLIxn0C"
        b"jseKRUWSQs7B+F1mJ6OSnwWHFfl4rgPdFHOewAC03sJOlBMCuZukG5iaCBTIn3pISCtZ8Qw4j4ZvwQGct7g5O+d7knIrAu1w"
        b"6RqLBIhAyvHhKC0X3oMebgpqORoNImRoF3+DNOUMHkCnRg4FUIYbghTM5FnITWkI/qG5+VCjXuY9/jy3O32OYwIKD07fPbba"
        b"b21iJ3yMlMcNhyWgkZE9gD0vUJ+hjaLSIOiuXHc6qVr44FMcJIPzrEbgIwAnJI42jvtF9weQ8ksk5j8RA4r0D/BCmEIwUlCl"
        b"ERGJe03Mmfd/QlzNNGEALj2LnvLuMzBlrmI75sa+RMgHKYxJ6NtjFhZL1L9GLw35iI9zJllqaKAItARSB7eTJdcFhexyhF/R"
        b"g6EcZGADO1yDAwwqyWD84mfz6lv1hMjAgWXGIgM2Ui0n7bbjNlQf/Jj4JZhu1yJLwT2oDzJ1oT1XTN3WP7Qs5FYYv4gndmCB"
        b"X4UymvVvagbOmN5ckHW4vr69eMkk/9aMHAnSijLa+0caOQoGXQ+tsrVPcyQEybi78kIRWNBLTQv1oJ2+qtX71oHs4IGTWktF"
        b"PC40Onh0VOu34x10JfnEN994gyIPWGqg/6gurJm3B2D8HAhWb6dfGnOapBFvEB21zXN3CHk110+yxchDML4ZijNhwEJIJYr4"
        b"teUtjfr3T2mcHh5CIRKaxG1yO2bdRqAEuwoDdMl825uULpQTMsnh1QXfxbUEyuDvv795vGMKYRPBcU/LZ3VuZ5rIoAT/wmy8"
        b"TpNEfm1MXXxzsFpEWh3oUoOMPZFMWk5umffasHlJy39PdblDSJNj94sA30z9RMGr+Rgfl01tnQ/P6JLwBI1G+eKdNdmz7bPT"
        b"4QeR995+8UEr+S+U5dx5rgxL9wl8h/JFAIlr9Nttpqch4tHK5VMqxD1H196G9ZXu9I/lmPtNkSinl/GcBdLKedxtoWJibWdK"
        b"hz74UwQNCWLssHR0v9YIGvFx3kHN3raMxzXqNAm387mT735C8i8PDanL0tyP9++ZT/lFrkoA4qc5aQz3qQ+5J+TEwa0UR2se"
        b"zOswWh3ql5tVlR+HNnbVipY4VZxoI1yfDHfktMZ++rO2G0y6Zo3NyYkidGnRckGDpcdqK9cwbtl4QdN55R1oWBsYH5+5L6G3"
        b"Tfl86JY7UiMygKydBV+PFfCRmldxi5fE8X6fdhd920RvTbR91D21I7tL6Z7JQhky0MktElQsiaHXy871gBN1JxMADWExDCGR"
        b"xITsSf25vM1zqra4TTqcIkdLXlXwe27UqXhWAIS7TbKYibv/jiS+J3m+JFJAojSYhj6vKEA7J2dW2gqUn0EQaEjNYOreiWDi"
        b"5Oi0nh+uZiIgeIAte7F5gd8nz9rj3YuxU/bh6RY9eqPfojUC8baqD4Q8kOGjx6bcNrfQd2XFQBAb7GtEJdlxJo5AOORDVJCv"
        b"yRovdNgOx2ScA04+BYI5ctlukNMqIYU7IK1lcozPcK4jV7vDmtgXHHKtLtbDJuDTBGw39ba7NOyZt6kXwAl6+W4UfCVT2cvU"
        b"+fDD61u+dtYb8IYpbWm6KytS1sqsMNGMFXN2hK1z2mTLLSi6+XsRPzbBpUtM3kH6aLGlCAcmIhO+HkNYguMbJFL/II3zUPrJ"
        b"v5z+fM8aLWPIWepSrWBtoQNhuZWbo9yNzUobKMF/W2d0d8PYyY1H+dHC02/HIk2TdfzdworUl1k1NQG0D2Geh6jEVE5yE/Hl"
        b"KqxOEkvmzws8qfrLNv4GgNiGnQ0+2MU0DoSeKk2z1DDPzHQo7jUW1hYob+wIv+kstSpIxGpN7rtbersgG1jzpglpAIZxGwig"
        b"VUqbn8mdjo87H2zP8QSVRV1/Kl1WnFv2bM4pLO9PLS7Bms+AGvlzwzWdC59ugkvPYBi/WjAva76Er41NqvuTvqsKk8DOn8Ve"
        b"8kMRMsAJNep6LhD4IwaN4G1YEZrKy7nkLAG932IfsCLaNpbocqNXB9xGy0wyxiBdGy+kk7oYyOPHyZ0z7PS8hp2pY9YUPFQl"
        b"LknjroRM1UQhGzaVpJYElNVo5ePYkzYVJYP2qQ5q1+kH7V+LiaI5JoJ3FJ8U2gaZvyqmxFf1OGdcmNNqMz1y7TTj67jaNR7M"
        b"FXAhdyXjHN0Gq30hzZloGXcnjjjz1aHNPtjkMFrm/GMUzMLy2hLKWjme8DDZkxNmBnORbn9j3Zt5tUvm4lYv9p0MP07SlDut"
        b"lHuTkgrt8f1mllHihT6egS4XPIJPljjwzC2kV9zSipKji07wW5uoz8nNSbqpcfWwjDC6xdj0ijskZ9sI4Uj/UWgy4NxtrVV8"
        b"zcBG/uxsgjLp56F7IvgTRdjsb5SWCYHtUieFnLajfkrF5FFajYMR1CGUTbft/FZ9R1XBIDqlOpmTdE6GTmkgdzcG3tGg5TaW"
        b"1TNR9RZjZken6dxrCErDH7T2Kri7yB5eWhvDZkVL2gcz1fh465flFuuy2LcqV38cYPpUiCG26eG1jI9BGZAuIljCyuI+bmYm"
        b"M46o36nufyvwhvqafmNwNxj7xUhIoQ2HlSL4IZd2SO1Ee7sALbOE3NEJde3TKnZw4LTmLO+PXzbigiSkxQ9Phch+mLB8SOFw"
        b"NGBJjcSeRocqKpgKLY/kBZfjUFrmWEqzpak0Mh4veqns+PpNwF4+oHO2pzQqsRMApAbhxZ/Bkfgf+znJVCWftzwEml/dikki"
        b"23cXjx1Sip7bqXxd1TDy5D1IfCPueJKB/nip0Vo0T8YIxZMAZ4jbW6u0WL+l82ZABL7us8PNlzkCMRP184viXU/N2+UYvGkv"
        b"Tiqa6TvEVyEPisKlDikUAI8xSAryyC+/PIHolLeq9DOqVvFYLFuw67K+x2VKvU9GoP5TY70XTj7skmQX1XajlNzSRu3Xz7pS"
        b"yC+tWN0wHvkHUlTLIMh9L9KNlcER9KdYu061tp7XzKXhhLFhHohFYqxcRGJFo0nbsG+YEAgf+YRA7rnus775wX1N2gFTgsaV"
        b"9yvhixAYLYGqHu+qQD9a3uyqaC+H+e2B+icAY4Y0i2TkF6z4WfmgTicUdcM72QAVnpBOlAuvXHYkN9lY15SwDsiMJz8k0KNR"
        b"1VEpKzMGNuVKWHnuk8JRjCjvv85p2IihDeVIMV7kVKbLqLcCGNf2vBXk1eELq92qc+92mp98MuaxEGzmSiBXzbfCSkEbpVsz"
        b"hn+lHZAKnrlGm3ljwheEY7KIFoWxxBNXpg7i8QhNeLpZ2PZawu6vlern4WJcm7/JWXOpqtLZo4R6dYgECtm6qT17r0mNr5xv"
        b"p0Z7piorZ3Mqjq3nijtm0Uc+Rl8w51dkyCyUABjrzIUb5c/mBW5ZNYSo614sVPcUbu7c0170vHfNr5ZtoElgEuACQhlRRWgn"
        b"u2XJueLtBYf4h6R4SuxLNj0D5iQ6WZb8vSnfQ7JknBIFaRDqnb7BSaHT6Imt0TJeuwr9Peq+hvsIDZH9BaR/eJ1J4TwfoRFP"
        b"D0o6XXlh8vGPydSQvGaca4m5UXkbyrdbd6KxtxLXjcaCvmPDz0X2LzG0YlLMnQx0bTIPdZf5X6EJaaNZo8iKlIuofZQ3mIpa"
        b"uVw0/FxsmNwf9vsIPcvihMfiRrTWjjvHzPLIJh/j2+uvubaehmSbp7mromuMuWmDR3Y/mWqnmj1k5srCToxn5jXvP5k7XgyS"
        b"EOiFdL82rfEuaPHWq8VGCskXBxvPcwO33akHnUsC7qRm+gU4zH9KMICZqbMfA3INOsSILwE/ZPKhPOQZjZNnn4ff8Cw+3lGc"
        b"9BEEUUpcKHkTa1pThorzGeDBD+RimHUsu1sbwMI3kz/AdM0iIXqL4LUVrftxhcrxqes5JwEYhS21uKrpVbdARTsqmAAYo68K"
        b"nmwSvMg218ZwpWT7orjHxK4CfI/FKrFpPcaexULAqtJazKAgNX5ap9+XpuFEpN3FMw7xPK8ArTgqIbe2jW85WuXPEeTrmJvY"
        b"3CcmIC0MuOC3pKBN6Hhc6PCgvub0YIO5GjOX5e3Oz03OkluT26uyifgDQVANXRVFJ1IWwzVbXOSq4scH3BZIF1qL423o6Qzs"
        b"NAFePHgRS46C5vaYa8a6caau0ygtcWfYssdNlk6ShMBo3vmNRW5Z6wC3jyA+Bab0kYCRnIZUc1niXtHPNnRXymO0ggjDTTQ1"
        b"Loh3oo/pon8gb1D3Uhx0ZossMOiSCTSR+JbTk/hRZjBOHAUxqXw08ayPFpVOmtQUCMR9/QYpbfogasZCPPYXjQv/akG4a19a"
        b"cki3DL1sJ7lVEh+j6ykMIoGs/ndIBYNwaZAFkTVXfEZqCkERqHCMPQWjO3ipDDmLAhIERTCxVlGanl9BROB1k3gFBaRqrpBe"
        b"UxyImZylYeKsPn49+jeGV3ts/2dWfMorX/2YeTVelOPArAPaBqy16zr7mht470/UtC1lYtRolF7fsOuE6JWDV15oSuQAa/iJ"
        b"V6LlORxOeiRPPCfCzVT6UHJK+5EvXp811y9Kli7/MJOLZYFT12n3zPb7rx8yXcp6wubvNe0wX+GpcHaWBWoq6QaedaXGp6z+"
        b"JEo3FTSrvPd4ybhfpj3nhfP93Z9fsTBdUJhkvcCHxfEk79FtrxUPm3jbPypv/1PhnvQm8UdNx+W9lsC+1URzuaX7bylxRV2U"
        b"q+aszjGpnsZ5eOWf/tgfgsffKG89emxds/GcV2lMwL7hn19FWkkT3r7i3Oq5MvZfye9nr59yHzXhs9/9tTDvyvX7AizMlcJt"
        b"RbMWv8tTFmDgP+Hca/kghA00KH1s9cQEhobd8GFpZkaGA8kKDAwVPCwMDP04xq4/x6dEJZ2xXPpyL/JgOwDvqVFT"
    ),
    "black": (
        b"eNqEumVQHGsXLdwzuLtDGNw1uFtwd3d3h6CDuzvBggQIAYIHtyAJTiC4e3AIbpdzzvf9u3XfqVrVs7r7kam999rrqRoAAAHI"
        b"ACYm8HqFAOUgAPgEAAAu7n+cGQwASq8gJPyPG71+fw8LABDIf5wTBgB+wwMAPf1/nPf1GSIyALCz/8dLXrkoOgCIif3HFV7f"
        b"3cQGAFPT/zg3EgCwEAEAFPofp0IFAHNK4N/PPzz1dd0IVgCIUVWWQUMmfp0ZQJOTlVJ/vWL+A8TX+QDyyxez19ed5aTENX3z"
        b"EtSF1ftUMVeVssUJCauHYXJ9wfwSR0dn8H1y33F8YTfRvoHm53WLqhPqoO9VB4ikXSF6NxHU1EQ48/YvXafHQQ+efL36LCUG"
        b"1bPOf5ruzZv0W38Qv4EhGRvERRRAgP7OUl9U+4IXEoHZidiRPLLOAQ6mzx10aF85OUJCMeGVFptR2sV0k5Syobj9qCkFhdVJ"
        b"jwd18z2brit8g2owEq5tu43B3ur9jMg4ZsqFzCoingQrwVFOGwmUOlMvq4EpiG9gLa0uBYMFuZQuKXMknd9gbvJjR1CZJ/Xu"
        b"rkb4oE1ex7yxAKAsO/WFEEz8OG7lunrTaHbGLKZr64aCwXA3o/bdCS4kbdVEAQwbI2ty1yl1+7e9e/c3Nnlwp2MtlGzfQmuy"
        b"nH1Wvft437hioU4BE3TDb58Vz9+BsWwaFj7UiGMoc/x+V51JqcpTyCYj9ExTe54O86TdJN9qz5+49ebWXXFl+bLj1jLFVu8B"
        b"BgY1KlSlUDrvn1DJvVOWqpEwDf2/hAn3H/wbpoQYMrTXMF3+F6YMTWGNPjHMFRo1KmoquBL6iLppZcElz0x7GzrR3mllA5s8"
        b"teCQxYXK/Hxdvdjunn1Uya9Y1pRSEu4nWCLj1LK+Sies/i5rx53CRLTQmkO9Ibffd/P1X8q/EYaHD+9dvot8JmIfhieZSqd+"
        b"36JemT7Ax0CR09vTXfZxmsrfpseT/FFYaVag2Un0xkIjGTGoTnTzJ3PVp0s2HYUYZQL8PRPf6fVgyggUF8MUWcbxqENX4cxk"
        b"E6kRu6CBJ8nvGOp3PHn9+UKRGIvHn7AowKUkg8VaTaNn3XXcfwmJp7SEaJey3c4tkFJ6vX0TKJaI8F7YzEyzbM9j3AvnvCn7"
        b"TGHaUVl4wSJFiXYrg8dpmZm7PlxKRmOWjQGsWQ70sfWVnw+KD1t5DS0Lo49cJdZYOMo/WU82dytQfjx6YHAeVyjIPKLIs6+Q"
        b"z/yEOuFB5VWSTMWoEMNqK7Z4RUE0VyoxQSEZRN1AYCxfViQknM/aWlPlI3QDtwn1Nan6Df/Dj9tSR5ykzoo4Te1cVm16r7Rr"
        b"+d7u2CfgBks6pE6UldAT+coiR3bOzJ3L/rcNTymmqTetE+YTkyKiuifrOMKETqexzz6DX1E0Xm6NODbEOLmtXzWUvi1S2lvM"
        b"qB5rRmsZevrYt+9ad5y1f8eIi0xSsGf1zj++jy25rQ+yJcJN/D9yhfAf/Jsr6z7CtwAApv4vV6q1lNQ3VTFPgmi1GFAcrAeS"
        b"mGk9wMISHSG8hLuwm+P5q1CqaDpM5aICMaEQsxB4Xglx8YrpxhW5olRMCIc3XnhH0OnD/Z5/QihYu3YuyedYfNhu1n4WtsgB"
        b"XC8RjoXtiWrxstx8rObeHUpqnbvrInHqDcd6G64CO5nNZu2zySb1VXeUROwrIwpYhG98MrX8S3vcXZF6Vd67iW1GtTLtoHjs"
        b"cOqbqfg+7g/dtaRDrT8UIQcTKwuC2xzfazK9ag/bBPFwoH04NwMuPDeD44rAut4BdN6qhzarX9ljDyI2ksTgvLVxeOa5VDnK"
        b"SFlakr5jYjc9quTqqyuys64R8o134O2ZkNDSUdmIk94RdcUs41jpuMWZ2KfDcf0Pj/6cX2nTYtI8h0cZMq4Nln/HZUtaIu5f"
        b"1NrODCGUhT17ChzTuCWHEMOucpMfsVyNWMtbOnywoj5D23ny+XpCaicvSoQKz4FtRSgdVWhBBFKPPbOghT4gnxvuolcxdJIz"
        b"h05MJP0WqDVJdP+gcM5G2mnUB8GhJmaA68zK4kXqO42SaaxbBRXdk3R6UohnKGwKy+AvyZshqB0etjk34CbxXdBiOmVYyp4V"
        b"Ii1yhCZT778TtwjFof1m0lVryfhl1BtmwHFUOIGX/36TzwWNyPhMydVJpSU1+IMDgVJkVimRLOeHH8YgFXmuMyeOAxQM5LfZ"
        b"pc8rtw3xmeL+331kNPQF0fhwelXmCTyWtvpWAhhb/kdyQf7Bv8nl4ef39zW57v5LrgGddvUlMdzOdk4p9mtTYtGi6As4PjIy"
        b"8wsQhZFAHmt+Plv0JcIkjdY6ikQXoFHe02jnygmTImdhLTQPWzrWmonzqPuj2RHNBl57dU64/Wa1oT31DRFSLgzziLyPAC8N"
        b"pRnTR2SJGOKUz7m7F0Gdxi6RCXhcVL/n5lBuVlc4GOQdrF2IQ1cNjY3J4BJ4beHPfr4srxXYJzywZxTPVVr+8amavZe+pDXN"
        b"jSNXc0TXRBbobw6SaI01aXXOKCL4YYkdXImDSeQaU0pUBNtJWoMTm0i697lv5yVIPid2ppnyVChrJGB8x/03zFr0/v1qpyCZ"
        b"HaamxRakBWYON3Sw/wwU+tdom/msw99gCSiJNdWNSJLxqPtlJxqnDB3+xA/hBDleSs9TwsWQu/ZjcW20m1UU1jDpG57yKXtZ"
        b"g0mlEOnjwAm/Pm5xxXKBKK1C0o0pvqyw41/bTrfSgw1pjia955Q08mAx+9s3jguU3LB0DUaOwmVdCBC7sEe4BsSBpW7BZhzE"
        b"ZpclvFxAIx8ueQo5tgXHe03xbtEE45DrHN3ycgH74rmzBo0/uLhKp+9huvZBgPrizpEoagD52zrYrODKBMLuiwJHq4r3t+7v"
        b"4EFywMoKsZWYHW1I7Z44LGz8PGaGRSyY4jqrgFlrsYV372NITFCCSUJ9jVw9V73jNJf3lEny8q6cGx5T0ghy3hCNcUWmWO2Q"
        b"uMlKUxB+2+4xD3Vn6Ki+4vKacKBhvCumfDvMygOw59juoTG0F2vC8Pn2JaQbrd/W2NBwJhLBO6EheKi6CwNtT94W6RbHmpGq"
        b"6sCIlU/s/LDwQ4HEQWxAwa900xa0wkiY+Po7RTSmxaLsr5astegmvxA8IRQEsbikMG9DYHRupAkhPV3KhCjepNSlMwgb0diD"
        b"4uAujIA827JsuR4TfNhtprFIB1GnfBhkal74gCfvlXbO4qAoPzsB/Ec+NXe20TPJOYaeVraz2++tQAKBb/g9cVHbwedcdXUn"
        b"N7dWgRNx4hwx0luUy1K66pT5Hyv/o2Lo/8G/FRP//M0JAGCe/6uYMV1hj1+KmKsZGQQ0tWgMFxTDqNGJ6L+mNjQ1URkOUoOh"
        b"B/vs3dDJqRRNMbhHgPYTFH+PAJL9Q+qTeAEHNabcSI1jmEWhCHMhUUFfvWdV+96192lBBuiFTzGbwnFplbqUEVtzpwAzoItr"
        b"b2L0tK3mcO8Axgxe18CgKtLsLBpqX/RmVobz5H1BS9qsDhJXv1veQFpaob9iTa65dZ0oL+POz3LnlqXQbrnJ+md/CaCpDj48"
        b"UCyg96Xm5b0siQ2TVdXS0zVtpWi1wijHHqYUuZaTtd3JYm+v+EizzoejFRJJJSzKjpZx5mX1gTJtjMwRFC/V9yq6wEJHKX5a"
        b"VRJXTBprpLhruWHNbcf2Q0nCYs/q3TAsaTb4VXRdwnBsW3xqkVJbxX0vzFJ9MM+jowUe5944wPxV9Dj51BzIHhtKrIhIyzuR"
        b"9d6KalrwF5foIVU2pn85wsCQ7LexkT30N3Lm5wNEy1nyNCapBzdMRUhVezpd4F5zdUGMv5OXXVymErYU2c2df+F7VQrmvIsA"
        b"1EmgP3paGY0/zERc3Damlz5UM5TUp3JIj7jRN5lhhhPVkB6R5Q0pf1ujuT2Ge+hMvSOfNMFHyCfa4VBPqhHa0lFM2e8zsHos"
        b"a+PNxUpTMaqABtb2zspPGnRfGNF7t7+4yEVfl7HdMMVvUc29hCITN+8y5O+Cbezs7qpPH4aScSKEbJeYMEL3LVW8Gs+nGkds"
        b"nDWu3jAdV5eQr93Q6jnjbm1tnSYh1tGQfLbSe2C0Ghl5X5KF2ZjhuTu43WNbSuYfKLnGtfs76p14vZ3Q7U/0CWePRhyKPN2c"
        b"fGmE3gqFjE9HDsipTzQ83oP68wrvh2Pmsg21ho2+fa1PiTPsDkbCidmJf/Y3bT3h/KiQjKD+EcQT1WT0pUJmS/0IseaTT4SS"
        b"tsDhj+PA4aN+RGP0zv165PcJUm5C9UI3lQQl1RuEx0NnRteGFpbrLUe0vEkyCHgmjOIhxdS4cZm+VeGT8ZR/9c69+9iFbAgb"
        b"CVMrbN9NQy6+f1UmDJTFqYMhjL5Bx1ha+tysYf5Rk/PQIkLl0Sjis+InVl5Qu95kN/2n+KSlqOP7P3ezWe+HByQxaRbzFxEG"
        b"xjhJ6AE9deVML4qhnMd0mTGhkktTx5JEozGF9KviYd+6NCSOuhHSfe6ggEodkn58RaAfqn3Bhyy7fpm4pjgqlqiQyGGSKnbt"
        b"9z7do1vz46/rrlI8A3vL1JnwRlgs6lg4/smsrMxCBDNIxJVXNsgybU/9b1CkEo/f5xxvd5fthf2ve8R2BSSmxW18v4MJZ+NY"
        b"/fN0hdRG9OcLDujWn/diiQnymoJS+SxWdyyUsWP8kGj0Fkmft1MI3t5JV+Pk/tlc2CDYzaw7q3fDkfgfssH+D/6VDR3wXRQA"
        b"wNr/Jxuz+krKS6qYBW6ybqoGyYwp6cyuLsBIjexNhrzKpGvoLjwaHaAs1naI7gfOM/LJxllnLULSKpNixIS9PownQ0n7PjER"
        b"Y1IahM1XNxT01uV5iGNddAg8SjRr77XVGzwvQaFd7BEZMt5gU9Z82CY8jBjOH0J00xElDCqGT+On2K3T0mc+tsayZAWHtwcF"
        b"g8Ha6jFYeXAl3zzc3Dag4EYU1UpN5pDnSuxLSUiRQ26ZEp4SYRFZkEZfQKG3axafSFwh9dsGeB9e0c+zF/6yIdposO0Yz/zU"
        b"rM5HngL5menodVNPs8KyfpHaaIi4CemH5LfR9M1pMd+D7rzuhuu/xOjPfAm54P8Asw2KVadfz74OyGrcFSn4HQ658L0pLwJ9"
        b"92TClvqA9H71iWcUkHrE2Y6cJ89/GJuDFRO+IErIIXToVV+YxDiRYkaiME4wxp26pLfHw8x9VPsANM5nUjJEqJeY5e66CZ14"
        b"WBaHccsrWlsMdTucg/Q7pBlF1CBWu7ybyjl4+gHQvs1IbLLjR+bRt43ZmAsunwFN1sdtavi3Ehq4EnAPBDzb0GW49fjK7A7D"
        b"YVDrh0lTdtX64EVBEncoPPmZA7uM7RlI2fRS8gRcQfc1gCujCnBwqCL6Q645NqO+zQil+1ojPzIWyBNCR9WiTil5h2lg2Hmj"
        b"JMFKjGgueu+fjJXH5nzqrJzaxoI3ygzoJIzCuqWRvmB10xmXPOw/ezhDTZEVWYC3xpVf3sAnRIS/d162Q6bjxcrVP1uOLtCL"
        b"iu9JzqlXQrvmvMoTUnQvYZYb0BYcZyf7/U7X7neFuYKHGGtGzmCGEu0gf6oKBTZshWucNyJ/SF6D0njr2Licvr0a+RXDEswZ"
        b"NNy2oppbqrX+p71xJFEPDeeTi7QVZ5TcRBRVNnhqlD7hZAoBUyOGpio/AsW72nbKNJtp3TUvPUIRweD7pKNG5ptQyYXj9cGI"
        b"cn2IoDSd8RtUIojAhvrlMWLIUImR1tfL0cdh2RQlhbNw8XAYFrjdLm8BnSvcXJnkTp4fxt3xqnz08YH3M8oOL6GWkZuXUgh0"
        b"LFMzrQVe2jPHhnJpx2lxSPrRGoJ1sjuRdIG5IlvI+WvK9paU5W9QnYktSNLBnGO89Qkkac74Qwq6UFpbnTE7KjKkM2fPdOwh"
        b"Xcr2jg4B66Uwot72LlV6Z87Lo8lf6cSM2dkxSh6VHAINOuA1SQ4hyw4DJvw4VpvDnpO3HevRks0PG6lIhOg2Tsk78JbBYoLM"
        b"eKjtqvR/hScMdq0jnkIptQL1B/uHLD7wSihThaRiEquxr1N9aIyX1h89j+PhjCJGjaq5hH0wI76Mn7FPj6DPUchspB4n2VYI"
        b"IWcsKpKYObyCnwuu7e4MOO9QcXtkyecUJ6BHTMfP+vPZSH83MzVthZ3iHH1nl8Rsn0ffTs2mL/AXlaOYr1DoDEac13CkyHGz"
        b"Eo8jG2um/q/rgfc8V/hkzG+q4+ZPIZvsqK4Ba/tTI6g2mdIiia1P2hIEu2efjNmeQdKVR8KMpST3/0OixP7BvxL12c5tFQDg"
        b"sf+TqB0DUQ0DGcw1/1Dxvj5aNESN7R0c3ZNU5Fb5tmEt+ZHCnm0cXVYNPU2GlKp07Z+aw2/t1ClEQBfsmDGD07pQwsn2x2th"
        b"YRno8/LKQzlHNxEF9Ypg58rS0tPKyc9if/S4E358W/SUkR1jWYo4qXqxVG0ZURzqP+qqkrJ1v+ybcnExQ3cRMTuAjz40cgYH"
        b"YAr7nLLREeuGBQrJ0QQwJEAutUGhDXNG7yt+IRk5Oe8w4PERsNgIhFWV2ESGnjXjjj8fv5plSZpSejPLhhE8oUBRB1LtP/mQ"
        b"Qx3xVAIWUWtZ4q6toSiMhpyJwoln2nfU9qCTP2kefA6kQi9D2lVOD7VzvL+Jv2bTpbGp+iQiXQLlX/hUE7vEEAO4AhuZjQ0L"
        b"Tp2cnXft4LGbgC/bdDudSVoR69xZ5LK7iIxzqjKyn0t/jQimfaHggBMK6tAm5ftbsNmjisV+69PyQ8PcwBTyLmQT/AXVv2L0"
        b"mTbLYMlqbSs4vQgj2SAdKELcJY0iITlcehTAgvvGBLH7FBaLnVhqcsvPgEKvirh+Fj2EMBaH3kNn3GxwTH5rJVEuXi4WaSqR"
        b"Ls+i7fxWZKlZ5+HpWbMqFOZLUg5bEOTxmMQxhFW7hk85GhJtBOpQJ3i6VCmNSX83oaKs7IDLaX4Dahj1JPUtlKEQogKRm9a/"
        b"vMuhlACriX0AvPpXb0pex6xfqHgO9j8mcAp/jtYCSYJLc26TvWIx6xh76vOkFtb4vv+BJZMpfNbHDxQ26OkBSdhluv00gKvT"
        b"h3IJghZxKcwbAGVoMhbpB0opR+SeZ151wL1HVCM8Wgk0GLo+WZq6zPWOGdl1TFRsw4L9W5ACFkVm37D7dS+5788U/qOMI5ip"
        b"w/xZBkupGmC8U06OBjmxT957x6J2DiWDQOozULvPEKxDujpAJRwYzWytU5/fsLogiotNqQFMT9RSBLyzYi5vPbOJmWn+oTKP"
        b"ztPcX4gLlphAdPNB0P78ZXF7HVlFW69M2vewT9ra7k4veRfRhfhCES/FTwG5t5oOLa+7ibPa+GNvyHpx6fLKRuDdB+3DRlSH"
        b"EPA+9wGlqUc4L5xSxbRfIF/+1FaFVcygWCpLqackMW6mzA+GWqq/mEbbt/J5u+4e4Vl7UYNm0yz+ehNKabQmzWKsLcZZHJoO"
        b"HUJd9HfcbVcJV8ix+bX0EL65JP6q0hgsSurPuCxtq0rNKF1nzhqaiH1vS11Xc9kHSZRdhVsG0XewIhBrVtevP9Or6UiT4a8d"
        b"NXk0EXzj3t314f51MKpBNuRLhUrZ4UrKqurqqTbxgsL0TKLd8R215tfB3ycMGyRR1DiesW04n68C37raZszieZlNdRttp52Y"
        b"XMkS+M6ienUCHl5kgpyUL7x8da/s0H8coyQ3CrrtqLU3fCUjYxi7FT3B2zgX1GL61g+T3ab86E5hzyA+m5bWzIN03tbLftp4"
        b"go6Y9IHt7wPBKY1PDLFEeSxXJiIFJZeMzvtRrWU3ta1Z5TJ1hLTNrzZ/5gwIDfIYJgk2HqoWS/fHDc3Ln1z8Dez2v/EmLOp0"
        b"OG0y9f2mktqEydNJGcP/uYZSf/8cQOo0M6gMbHqg7RLb8Vj7wrCSbL+0BkYI8tFDPHHZOShS9X6md2Dio93SEqjHqQRurFi8"
        b"jXB33D1K4+QuyMaz9vj+htUYo+aaQQiK2tpV8kcGubZu4xGP1CVHAlzRxomRnYtvswffEGDhqXo+ubP4plZWfvi+wuYabogf"
        b"mq9laxn9UUNRTQBdEkmLfgOOAZyW6Uai5P6+l/5x+hs9hHq33zKEar/ZoPznJSOe9FcVBVVwJaN4G7Lrp6RkXKSigDLqeIyd"
        b"L+xMvQrGo9xtAbuTrWJMNPCJRpLKJyTqti4qgJFURt/UlJrGHmVJ+vxZi/BspSOHdTaPGhGeNF94SOuOOL+knCI8mJ7rEukX"
        b"7eceuamP3OlWj53dowyMIimc72z1zERuUeF1lgQ2pmHfCOLteAoYoeRiXe+iEPVr/w0luMQ6DXtAUq6ZqdM5zGxSxUgFvYka"
        b"Fnwng2uOsdbX8HUo4SoI6yfXbyo13R1pwiohNI+rkSlq19NgocBTvDNyi4+xhlIu+V7/o5WY/oN/W8lmtg8fACA+/tdKjvNF"
        b"PYhlcHvW3tjCoucOv00M3+67hbGMF/QZtIr9vo1D6HNAnVUZ2u6ZKRrimt9nS/tWjnFDxVTIbppoTBc8o0uskMkcs9Th4wMR"
        b"e2xtX+lcGrgf+y4RDbS4+KwVBp7mw819j33FzybAnBbprTLPhzG3QfKtfjDABkQNMLGZu/bwVW2tOcR8X/59cuJMRhnaGx8K"
        b"Y9IDekr4VYQQDnJwhSc5tn6gobemhfvaUf8I5jNBUCOcIWopaNKvJqY3/wSbPLKDr9IVsDroRIuBbWYq/I5CUwyElI2lidaF"
        b"wmaNzxk3JDP0ArW0lgYqZx5NbrdAFVu9Ersk3p6ehjAxo+GAtnbmnNrCM/gPA7MlvndiYmKpntzgITA32riWyMX25BH9Enh4"
        b"M/AD9sHNp+WJTtYUnpSjndT7zO26U77cedmx5ZogLab1YR3ZnJGM5Hm4hvlJxg8BlsMPjq+B/OgGE9x45aNf7V3z0jo7W0aJ"
        b"fuJwhvZAsLZH15hMjIldogP4faNsDrK4RVpqRodgPvovPhuWs5FGuog/IoXvjZ/h9xFiOPdtXkdVuX7I62Y3SK0DFx1LSJ0X"
        b"z6YL3rnXyy0RPiWKFs4TtkG/Fu0F+vlh+3ITVsHUL5QhI2DqgX6Kdar2Bxc+IJkRMkF3MsqSQj+Vuz8i9smCYFu0N8tIjJQm"
        b"yk24iRNA71xK0fddtYEwSGCYgPnW9t9LmWUBf78odne41w59mh/HibcHDLepPIe5MfV4daG+CeibNeL3s93E1wQa+L9fRsgY"
        b"DTiu53w1giIWqcL9fT/y7c+bUOA2yGV/lD+jrW6qNhoNF/CX7f8I5OWoDkjeJbhFXRRcjL7v3lQR5L1jYRHaViFVFNjmlUeK"
        b"g12j7ZvHz40uM8PhQI7XB2Va7U09Z6FYsC2NNd+CgmTj1fumj4Pz7tzQRczSgexlmBvJRW+IdfxiqBRLShDz4E+3ozudLgTC"
        b"vuOllrLx57s7Tziunmw80yUCuGTYnA8Co0F9hCDXcZoaoAo+13QUP3xj2R+SRGwbypE47+4tl/uw5Hzs4LEi/QVI+RJmtpwd"
        b"L0JIAVVdQLboqVZE2VkaQKRh1gC9HaeqCjoPo5DPlvPo8ZT0B6nWp53TmeJMBqEICD4YQomkH/BM9eGlVBsJAGkx8jDNv9gV"
        b"v8GqKaBeoqwDNZSSJmDymS3UkY9ZPvEL8scmwLHu72Wdp8BeXUHoVYkTs+wCqAMB5rBG1iqOudEIFDrLJrK69puyVWeEU8u9"
        b"i1Vg78MtO9yf4c8VD2ixmeBslYmXxJ/1wJ8U4xsS3GNPQI+e72FNIrziCI4DrVob+vb2+o6nYsVPuifOrRrWKd3V5aw/i4xM"
        b"PZMkHJalRomxABodYwSUulZ+/7XgDQsvmpPN1GO16Uh/NtoQvrbTFI/s2/39M8yZ+dxZ/Qhkfi8EPtjZuUacRgwCA39Vyn3D"
        b"FfvbqhMPM8P/ZOyWm/FtcRsDUZgKjJefHyObY2/vArpVwbukkhZwpk7mn9vem4pG7AmlQyR47sFUwXprkDFqgf0CTcAp5TA9"
        b"m9VZolvV/JW11mxCZXOyH7gHxJhCSXz5WSAyQg4TbTx7zmzSrHwt/waZ8GTSYmQzjqxxh+Ejj+JWxw+T3E65sukBZ++l76es"
        b"O5dF0/bHonBwf2HXGx9Tm6IYv5sf6TUsrO4Hs8Z+ltOS2L8DISAglO/nrg1ELYbbI/SwINw8kF9f584+l095MpdcUYo6BmYI"
        b"JaqgSxIYQFJAMsxpej00YwpFBFF8h8FO3DcKhSKB9lcvIenU44/0TjcB1hQel7f7ty7J36HAJI4jsyVnkthkQSa8gPbBTMJm"
        b"FEZ704YoP6g9zsN+hsCrOxqBs3MXK5GwSqxDtWnTI3ZO426yguvCOe4n8NBVq20Z1Kt6jaI3vigrg5qhD8N2gi4V46DtXKpe"
        b"+SoyIQ9hnM0DeZ/kLz47dNxUb8LeEcESUQFN1is75b/Wv/5pFD99MObfgwzcrLd3hX5O4yYqt7eQxNLQCUnb/rn6rTUzq/LN"
        b"7cvkesBh1zYnTo4gGqPvSn2R85K28D6Bj/6M6zzq+nd+Y/fyXz+qchVnvLCUfmEjsosDz9qgq77e4BG+uBbN9Cff471KIh9M"
        b"jQaC4p6YRpYlrKOQtM8ry91IYEXUQbhpuHHUKMaMl2FM+IFPAvmX3LGqEuz38IWjmv4kuBJP0u/6uDVgMZ/By95GHdZ6qC2k"
        b"186LmZI/r46Ots2ibpwbMQcpjtBEnoo9r/3jL0bD2LlJE1JGGFmD+Q9ClBVj0L6gLhvjl3kK0aks5DJ5IYh+bra25Cx5Qy8p"
        b"+8laZgta7d8w7OOyU/ctpHVj7zuRfbO4X0n/Mb3w9qSiMJbHoj2HNrzwR/aBt41DcWECUQh1meE9+18n924FUj2v+fKsinC2"
        b"JaEZ3cRERouanacYAWjjEfFoazZ9xhYolayBhMMtRZkmXIdReO2CtyHVn3TPjSgkFUhvfhfbNzjjzoigkrXaT8trS+cEJDZF"
        b"nhONbyGWxWmtIIikl7drzZOSUQ1MKu6Nb9zui9MJ0Tkp/SRLk5C4Icc8fy9h9U72YOnou928OK/UhogdN3aMVGCuRUNb2yPh"
        b"U4S62KmuiC/aPhJKddukHYP6I8wpuvfyOUbbT0dXuS3Uia21PJEPt21CroHKR1L57JSNQMdX1wROhvXDbcyWwjzbYRpPa9JA"
        b"V79n6ZBMioCI9dGVZKwAXHmlI+SQvvoz7pC0ROKvobClZbR/AiThfqDCPkqlZOYpIOCkv4N/i2681Taap1a5MJXeJ3PuVnt6"
        b"8cWtglJJzS8Efudkue3KaKfYIwW+6cY7Hp2X4cu8I0/ZDoxRV5NER3Fc7NQnxh3asfKMK8KEUhHoeFYlOuRCkwBEj5sqS112"
        b"clMiSichJJ5eurcv+527stpd891ynebwN7sjb95K7cdSpXTonZy6KLH54CwOAc0pRATbaKrzA9wO/fHxsQ6FdGMVzqd5ES85"
        b"T5KrujwfW3JNdlvOtnfUWSFdBz4N0TAlJ0Xi3+4k8kM8dMkQfrMNIpn+zg4RtP8w9mpCdvUBjktRt6cn505lSeP/YZqg/+Bf"
        b"09QvYjYCACh//n/T1KlDsoDXc0pi9rbPXGncTeyLCnaZgs00v51QTX2+W9a4exYtQrO8gMOHxhHtBc11xoP4F/C2+y/dk2mK"
        b"zS24ZWZSlGS03Jab8fgzyF+O1FX/y9WOu/wwNGyIwWnXw8lc+1wIaZUbZMjeHfQ1zxCAVavUxD9Z7WwHR/ZCbJhtU9ge4xBu"
        b"KxF6hNe/su/7E32ltZnsUTmMbxjs7e1lmow3BLDF2ttXRIz6BwzJm9epzFzDgx0/sgdE9U3Cog3DmSI2ntmQTxRsKNcqN50F"
        b"9vAGjXjtdTnzfJBJpoQbPkCpvFchIDdZ76vdzGKNtnkN8nPWdEBl4LTAHUidcg4IpM8a0UJ/pqUPbXxd7qE8GdwK/C3yO2cT"
        b"t6jjE7xRvUpJRhGLZ+s2NDy+PQNPU8JRDMNBKD1Px32kSPwtSnQRL8RUpco9zp3+xKm46tq1TKTbfTQEknd2yryUxcmUioIV"
        b"WjsqvqPXraJJldT2Eb3wInpesYO/IcQLDyWRn11aBdhij9VfDAQc6LS4sD2+9EdhIECQDp2AZTsD0nUkRPDa5N7+tBZcl3Rc"
        b"yKVOPKlzCOwXfCj7tE8b05+j8vzTtoGMIHjD1o4ZqdlnkmxM3NByzvAeexJg6+GQEk1U/hG1fvW81SkbHKs0/BXlCz5gmM6t"
        b"CrsVYC/eb1Ha1thxq2+5uKAPKoou9G1JEi2yKLuZOuO4BqSgzpQDTJmZWeGItU1gaOYLYzQ8XGzA7TdMKaIBJaEXJggytuE4"
        b"72TNPAUb/KceeSp23fTrAxUIyuiDBggxMDa0mVKwh0vJfuEnH/SwLXiwDKsWZM4WQp6xLynN2JoFaRIyadtZbb0c4ZWRkTku"
        b"FbUtA5Zzu7X6u4MQFkJhxw6RJSq5uufsm6TtYZmSoGUXlAgkpo4kScVO8eRC5LcspkSV5QG/TGVZir2MxaLeYjhS/SVm39g5"
        b"LX64dXpkOHSE3qkfFALEpYG/tkQWEb/MClT+ItC2g0Iu6abJeXHH58nbCyegRr6m/PF1L8WwjyUPTVY80NOQTtKSgZcEQYNH"
        b"HOLQq5OwTDsgdqj8FGS+eKtViBA8xv/CgkgbwGI8JLsh3S37kRuMWfASBKcO/QNLGIY2lFPZ7X9Tw3Hkf752YPRMGpnynjku"
        b"2uYG3G+pejqhSkzckFA34JUbIfGR408T4gcuKMIf8abDL0kaw1g6E7Jk1BYJgJQckRe7b/+3hs8jNJPiupaw7hx3t9TrmwQ2"
        b"e0IrBIVf9xD3Pbx/QipQ8lj87NbulWLxiCHOuj+itJT0Avqw0YoGXzAU+moJ3RYtIuDFbuTUTt+Uw0eaRQBFpwEYlv3zCjjx"
        b"XcacbIDmSzklSNM0AAWV+pKnp1yl/A39+u5YqwCh7C5cz81OezCuC++PiySLELSiYnD0XK/q6xhCcKYLEKqBIPmjEYBtsZ7x"
        b"fLIN/WipD5AO6Wy+fNh/9vrRiFXRB0gl9ppyOsMM8wJTMIR6nh/f5vwGDK2Q51U5q0CKRyuF8DmzQL4yHQEU1vIW8WsbrBAH"
        b"EQ9YL+iZDpIGTjYBKShrJwEYuB9pZ5iTFO0BBrQi+C5CZsWlCgYlTnsY+psXYfb0USTAC1BbuTaqHMRS3IUFtl7+EIRdynx6"
        b"A5ODDS16TuqlkoXrhodPZQDZtiz9nA0msEdwMb/l1wD35NR+ufMQZX28HAvqDPWifQvGNHxR93xxgdzev8qHvSlmzgG2NuNK"
        b"sfE9nmzhw6VZljLVH1jOj6C/JPdS/WQ/tdiBLW6AyJhs9eNKbTHDJeGZFg5XyBRYDF6Ha70VrF/cjUnIBEz1lJNtRJJbsInb"
        b"0rlhhxpM2ud3gNE4puEhcd0rIv4sQeeVtRhL8L2m8UXSMIWenlgJ2IAfzEGCFJWDjG+X6J9DqqrUaHiRlMFpJcR4OwJydLlN"
        b"boaULtvzg9C96YtNFfWSGNRE6zwSjLS/Zxoh18TA7FOa+3u7rEjqH3oB1/Xtt+60MVfQ7pdXldMn4D1Xh5lsjbUbk4GD91qz"
        b"cZnuOJGyr38V0pJIBU6Fdr+hjmlc1rJz2EEe9BuM7kjcVndY5gyCg8SH432iXE41mzze4qVaf84ISsO/1yWQlvGdvTl/mTp4"
        b"EsAJRRXNYmlgYfNX4z2KIRaUWjKRCBnuTx0tLK95v8NUzWEX0Y0oJqyrQL6/OILKotefzdvApZbihHOJiPWrCHGYpI9Rdoi9"
        b"eKCidx8vkWhpeNhqyb/No1TSOsI3uig53Qz1JMwy41q/qeJBr30P+qXc+hvvT0bSXmD1msfPiWfx0nUKw0twRTW/ZXSRliAf"
        b"BgJLl3YM9QXm4yVZRgTNHJcYl3YTkpHFpKGtxOBgUQRdKAr1aHC+Nt6UGO4i7BwX0Enf5dbX/5GR4qZmf1wrkiVIV3S/e9L5"
        b"HKkxzRaRm77IhbNCM3fobXRtmJlqe3NOX8LQwwPCWlJu4WEbr13Ask4RW8atL68eKipciZkmb2lvn1tFXZ7+NB9cWwCh1jbO"
        b"LEaq0sdpWemQ507FEldZ+uxZMQuJLfSuGM1Ar/gBkw+e5z8SNFdwkpGVxCkl08QX7UJ6kqKOJTYGr6nbKUepJfBot7LD0d76"
        b"tX8+jgyFSQp+PO/EbXf8fmw6DRbqBOS+raMN6ob9wj16+iExZXY+vEBbKDTtE/95vl+Vu9XmZ4L06FjyYColQPWr18IuBIJN"
        b"mDdUCyGdiiT/Mh0oEAu7GteVFcuWKCI6RxaYGbCth91nRxHgkVuqzuvCnnDMzmLGLPnIHgsLZhfP9hz+5q4l1f5MpDQWybDP"
        b"GqQZ2vwhd2l43iebH/ckJ+ELkmOT/tir0lLE63io4LXd/Mj4Xng1WR0u6HNylOA+JiWGEsG6ujYuuPfSO3BhirxJJPmYHxzF"
        b"tSINfyJ3uG0CyZbCE9egi2E1iZ9Vm3UpscYUMaIaZS2o3TglcBf9ymvE3KlOD7INf5bw9GR3k8s+u2TjuwwZv6MtyxhSYvD5"
        b"9cMMjfxSCj/xbyVexbQVhiwRkbeYOUg1haoonf67gItJfgxJc2BGnrqIdFYVsU+ruuiDxTAm9LtScXFuq1eOIMXiQMY8zJuk"
        b"QKwXBS5c3b6AR/vaG/GTEpG70CLzVnQwURV9+oz52tTep1fpnGOp+csqUharUYWt/h3WaVMXr4WiU+1TeVyMRVTd4vPzRhNx"
        b"dM/Z1USh+CBRO3PeFx+/Xz2ubQxbFHHdJVafddlxVlAQVxvP0PPdJrHwtRCv8s+rbjbjCpW4zgeSNx3rkOGVRm47zqJWIQq5"
        b"xQXNR4+sGkZoOHiQ1HfJ7RgwKiT9YJXivsF6fiFftkfGtZlu1SzIDxrx8YJZm7ycamokmja/wZzuj081Qy9zG8/+G+dJlR/e"
        b"pTlEv/d2mYnAZgiPWzlaNe6zNaeS4+JYPFdhx5ZzS4j9Mh8qW1xRebuGEtqj+x6GWvEAvSSMK3thIYxenk+Oi5nrhPVN0dcv"
        b"imq4qcT18v3hSGK4nNVhR2rH8d4SPnNDbn8S+wkCCk0+y43Pg0/y8PKJZZXAC5y2HdpiYIkEZCsJU6J+Z26luMlnwPMZ3ogn"
        b"tIFfBrbxwcjHGYaaokNcihW22Iw7hze8tCn6R1LYwcd1PLgaMcpp/e/JM6lr8hw+w0QfVK8Iymwoy25e80y5+SAWh1BImwau"
        b"AvWpqsVljUec82db+LvZAU27tAiuesVQQcTPfrD0h9jSvSTy3buDG6rprCIfG7WYMyIKG5W7Xsy7POOnvolCvdEKNMJZf0K3"
        b"jk9PXzBwU/VLhr/yw1w9bzGM3U4hymWJYHdylaImvL8MbE4Z6JIqgfDWqmbrqTQ4VPBUm/eP53RYh0GS42RABavaXnZFRrXr"
        b"zCgSumpjzZ66t6yLPHHoLlf3s5p/UGFTGxkZWBpP8d80JRsl6A/nmrFLa8lx+YsNZjin2LIBneHSVAlRaCcw9m6KyfblDo5w"
        b"g4ddp1yeywdh7MrAptSiWUSNottgxZ7rO+0LBq7lCkqGo7QjvpnWbWmNrK6XNPNGAHWzwRRzSxlwy8VsL/rcjlyYqYgspuzO"
        b"ySsiYiP0n9FmpiMARn7A9bgHwevQ2N4lj15f/7+PCKB//wD+7xHB0L3CGgAI9f6/I8KKoI/mUCbCmZFMnyfKDx3jkd8w4JYG"
        b"OetWslF9H8pcR9rifKXIW9hoFegwraQlr+S4NaXU9g9bEZDSbjzt+ud35lfuCvbJ9zNHgeNYfk36T3xJfo/BDnrS4PgQjYej"
        b"Ra0mJghwpi0GrLPAAkASBQD4ooKAHgtEAHgjCQBn88wg3C/qlczXfp2FMrcfyRePveMg3LGAu/veeL5999qLHpORVu7nx7JY"
        b"WqOPSPTqaNW2KnYrqOBZVMkr9F6zAEQgOWd7LKgQISBfdk72F6UVAzJi49jbJfjga3jQht/r47aMjAwEofW5RtR7sFxmD3mL"
        b"fNl0lXZVk4wrEhgopQxaIhfalLF3mm4UUXgscnGzPsPV632PCLA37cxavbn1o7rEFYVDhN2jAHq+883WnvcEm22SBFd80/6q"
        b"xzgmfBNo/3r4skjzfDm73MCZ9stnHuQOxQ8OGF4QCxPilgQs1luCdipednyUbw4tu98xaLOOrhU7+7ygvUckAuIV1YOq+7J4"
        b"Rq+GPlXodfH7TLQwgJrB/bK+Zx5eogHH2+sEuZ87VzcMFr5IvRGHB+bk4V9QLkAEiDZhJDciQY/z1BgQGOjHDuLH0Ld5W89T"
        b"BneBaQiqsOFM7zyCNvm7szwDzYI2JFuWvARwxABoiCUrqfqLz7N1TMdOEObrDQXL/JeRc5vKa51h/7bnFheXzofD2ifRYfEK"
        b"UA9N52rv29ikQ/Chg9/Gnz+ANmg9b6kl689TslD+DcbG/h8ADATQtD82Iq8JtP8WZUHgRTFDBkzsygrNzjB6fxX3TyDU/qBA"
        b"BDBjlK/tjvuenx3dMHX19NytTWC1QRBO0WCFVUffh6RP98d9ATZmZs+na8Ev/eT+/v7C9bicQNHs7I4XyvhfH3DZGybkoEWn"
        b"YPULlVauG7LgZ9WUezF+lKYg2pfhdLFMpR/q9GA/VpGl4LPV/dZu9dqfvCMO/bEueZkudsUImrCs6BfIvZIkOojJIN/Eucc5"
        b"pTePj97BDe0NBt01F6vOwfpbLQsumrA1KKRRMrVOy0xQ1B4L/I4nwbxNnaGDtZb6+uXNg9EkzfCKWd2z7JfglmHsYUDo+u5y"
        b"I3fBJXjxTcv7cvVGuXcbogr8/Ha/5CRggSQ7paRhU3FIVkD8g4c1iSY7EnikamRiGIwIFKSydH/See5nJ/QfyueI4Kue40fs"
        b"4AqMAEA9GmYV8UEPguKHbTO6m9cH1hLAmWrjXve6Q7u05kcOIt75zbYehxzs7Gw0COAry2Rwf3dYN3e1FSeL9l0DbCdgrw/t"
        b"4yyK8q086mRpuTvjXO9UYzuJfvvhTDhHuXJsJX9lyBKwBArqPt76ZC5LQmAe2sjpDrw8bULQisEbqVgsw1iAEE5k5so+lYct"
        b"HrpS/s5DsUUbjxdH6kqY2s1GGd273/DscGeo3e+fG69HuymNNzUM5KtsK5P2HjjXj0UHSU8hhnuVyicGOa/zhHqbWCuwMq0M"
        b"v8U0RV7HOpwOnpB1iozLNlAv3bFTYqUjSQH5fv/zd00yD4vrdusXcy2bDHAm5T6SpPF0FJBiBenB7cEZdE4OcfhRM+bLu5H6"
        b"JVJI1mMWIILSbW/0WpGfrIe0D5yern0aQ8YEhEzH0PkJP3whtX33YefDzhptay2gAWDQl76Mx3p72Xe+nxe81UgkX+vqDAjO"
        b"K0xC7YF5NHW8lOT8HQa6jr3B2a9Wtzu589IDgaEImTqZXCHBuMc/xuUK3gh1Mv6zeb6FJ5l1uoXLj1f3X9tRMAHSubnP0ust"
        b"FD7ElACfyhoNgA4OSySnAviYBWSSmoJl/z7IZH0Ka4BlrcLq0RHf2tTBBPLwfyNC93UZrmT89y5qxBVBeZ/YX6LGj0YTgh1O"
        b"j54Pi06lAFfN6ft2iXWWVp58hGCneSsGRCCx79pkguGqQ5NRp7adAYkbkLGrVnu6ie84t0Jh755r8e1aI97ZgwB8Crsv8yBS"
        b"tb+Joo3pv6eWklHM/QXsmHMrXHsbKdcm5VmkCVJ1p/ljEJ5Inl+cZCOCU0t6+VDWIadJL4MwXR8bFwv+dgS4E4jT3E8wGO3E"
        b"MyIh7nlry+fvyPyEeSm4vWnIQr3GDy7LkI6CWALOn1OCBR55lkjpnsgiEXTiXmblRZziLzzG4RMaxhGSe0OhuQQukqwZ8mNy"
        b"47dJMETQMG3tzGa+u4myqi+g4hATxjEna2Fdw3DUHnH9qQkRxRctrhcthx9LxLSvRcfhfqTR1p+89Vrvp0dHztiKcERQi64A"
        b"/oqUJb4djD+CggtXP2+QwFCLvsmDX8H5h97Nvb5fcSb5x3mA3vUJgBMYspUhgboudif2FopYAuhEM+cDcIaVmQ51zYjqUcB6"
        b"clD3qTGg+rdm5blRPBnpNQ6bxjDJC+uDxOLWySA+6kVgG7uswGK1kMUSYHWrAtmWBzR0iCczWAKJr6pVmSJpGSx6fW2DQQR9"
        b"m5f74rPtiiG++zpOgmlH8X7C5cWp4+kyBFhHLFthAMZHl3uWROn40PaBLGWAUf21o60gi7OqwriK1c550D3phLcEJ75mxroy"
        b"iB3RmgS2VRytB1SDC9A8DQ0WBlAAfD354CLPjgghCkB3vJqph3XNGGVBAvhqiBnO6vTihLmN/E5shH8G/CXspOtOEt5UmFcf"
        b"6gbCHOgGQwBdZaYEMEQRFdRjPqWlmWlo/r5zv0twmAgMHSBlApoR3aMoiwYM22AgCR+czQKGgS+7R2RAMg4sEMevAWj+TSzC"
        b"RAQy3SuBikaJy6TQInjTWmJ+yRZE5BDUHvW8Zws44FMkao++8yoI8e51RxkGPoCYODvc12QPH4AeFxQXitoj77wCquBGB+O9"
        b"BjDidSUgNuL1Jj0gIZAM0t0dzxfU8lEGJKZeyae1U6qnqJnXTQ9VgyG4KBrAIf3e7os4prm8Bubrjr7Ngh/TFQLRHMMYoEb2"
        b"sMmUlgD+lPzcD/H5OVVSS0DbzevJ5EVWFdESyHT1eyJH+IAcBpjGBL0M//j7Eu6AkOcYApgiVe+L8KM9kMRCAdOQ0pfCLbt6"
        b"P7FkQVgAhV6m6sXmx3NkxTio9fWnQH9vBwCYQxvnxOI1uCFTjBk/N81O11UuQoo7L8ZaC/Wr8QVgd2CJoBt+nQUELi+IbB5+"
        b"Vw/cABi60YhMnqLzFyd0eRSTkOnzc9qzy8XIZt8jy+zxCS8iZxRqj6n+gddFsvZfWXty2BxJgD332sMpzwEUVYhhgmmJDupR"
        b"zXuufb/yoHJ4f7ykQI9ojToCjdTX0ws6Nb9MqjPVY/cYBlCpXYJPEbqjM+EwTLAt4asA+NzCbhoM4VjTup+PfY8+DytPL1Sy"
        b"ZJxA/3CdbscT2+S9miZOyAwFQChTci8M/XQG5wdfigHqgTAxKZD4PpgoVZ3RKKN+QqkCIqMNgqJOkSK3MkJei6EziVx0U3oD"
        b"FwLDDq/+knL2s8fN9y9xjpgAJoD6taOt40dlcIIpFyK4she3yPQ8Nzi65YWanSybGCwWso3mvSzqp8CO966337u98x07jyMs"
        b"oyzXLX/CjkvmcADZGythzusXrTmCXQIRz3YjS7CFBFoRkHot4xIkiP7gaQ3mfDZV71AxRdKo5KAAtuPJp+nwx+4EG97y2utX"
        b"IeuJ4VS7iV/R+CHFo4MgdKkXtV+Yu3ejPMOOMNGCGL7qzWboHt5v7IXNufHSfEOPhRKltajV+pwNF4ewdaEHObRjW0SYUg8D"
        b"nNT+c/6d/S3N6EF33xdZO+t1oIfMfFJcpGAxeOqn9Fb6iSsTg+aWl+X1pIWVTNSB3g12OFm11BPRNHPchb3pdZ8/AaHF1ne7"
        b"y8KeBAIYRGLIlusKXoVxKqdGRI91rgmGHysZf3E4kotgEPXgduHf4lYbLPVoTAmyZlajMWbyL2Qlx4XJIyTVebDzsAOyvL/Z"
        b"UZ+3RUt5YbO+Kyhu4CisXZe/+j59Q5J0/KH8mL65bcYyHh8fb/K0PWuEQA7Uyp/BdyqvbeqWSA1tvJBYvCh3LUAjaOuSNBZh"
        b"AKba0+hw8t579vHm/pNng2H3/emvc6a2RuM9CaeygIbHyT0bP1N49i+3/RjKcRqrn6ZzNQaLNvwyIR6DQS+y049tTIH3d2xP"
        b"Ld4Pvxa11k5nKcr29dCDdva+vXvTVg/fc9kNP/FyMm37gocO/9kLG/fVQAsalHwePewO4O9YmtPUyP1TMxYiw88/BDfGUrB6"
        b"68GUMvQhMhIWyjBRKTOAPzuj5lqUGbA009PTPdeet6iTBjKh4vXyPZt7f8Yb+QRxMUh7r0/awQlQG4gZPI51q/3prpjBC3e2"
        b"LSsWoyi0Es6P/nUn8hLUR/zSxrleZcy1sW1OLrp8pTZteLr6THD728B0n9PUDEMyVTgvSJzXNgDvGUPrdqyL3qFnm6mswKPJ"
        b"v9QgMr/2MSkaYQB+TrYgFaEGCfCFMOPnb73siYo6Jd3jbP6K3Vei9zV9Nam+sont3lSYorgsQfRB1F+HCBlekGAfRgIQwXPN"
        b"sB9ey07BhBvMdCb54NnydNDdtnIyPKBdeUNKTv6k/C3prPhP32O1fEv7Sywpd58e1DSuJ6C+zGd3kO1xcLGI48oP4fBbii37"
        b"wvHBhV1fyjg4vokOcKdzeZKD7xKz2Zz6JkBGWMl09vgoEWexQRyiZinIxmaw4tDiI8P614iL1yRzJjhiXUCLQBAjKYAYc0Cs"
        b"JN5og1zKmTq1qgVJendRJITjHlSBFrp53hbUyqWT4302EqOC+nxuhyfiUVneM0wklikIs+HnDo3aupImjtIuPu5ibNwxBm8N"
        b"h3xTr3yMQylHlOkisnVxqR1SoHR/q5gA4eWc2PvzXCsoeBwc39Dog4e0LfPE1n25XoupaH/+LfiR7R/loRlJWMBGVQh9z6+x"
        b"XlX2Xl7JD9+vk1uARX9ORydLZtHcqb7OIPQuSJfawe7TPcEPP29xo3iB7c0ZDhHx27ixTlhaW+RYZggMGdHt4+CLHLGXJdct"
        b"byzhoxttybKQDfmsauPsh3Bae+TYBHGGmJsjl0z5smNmFHmNG+9sTIxHjMe6Xb9gkHHqk9eiVk6x4jy+oROWIqPf0kjzykq+"
        b"ipaexrj72aX+S0kxK1V+Tk7Gagy3uyHhZ5tmY1kBNSA5iifxhL3YdnLkg3nLk53a9KPQoso7//mm1VLwcGTOvrlaWbVLkR8Z"
        b"vwzFHsOwBM4aiqqmvl0cn5g8r9UiK6Uw89f1m6aDiiaCOOVQlNCdDx6iC828pp/jxFVRvolV6uSpnxcVOuHOmnISexZiGBM0"
        b"zdC9E9VrS3d5uE5FTPfraGgwkB3krtTLjXXE+B3EkxKN7DujKc/dpD12mOu0K57rd7YerDePLvr8NqUdXrkb8/cwlX6aY3Uz"
        b"I6AYyK1rrSfWOCifKkDXBK+1hZHRgUFN05SYWXopNH/jubzyzU7/M91AV/HuQ4zCDQprLevTwZL3lu+l9jlbmJpSDig6vh4I"
        b"ci3mdyRFvO3VNpkb2hK885OL9T9h0UiRLuL6tF2cZimGgHbH9/Ztg41k4e1tLueTxKGE/50R8aP7fAX5vc9vaFyBOqpjMo16"
        b"KylXrT6Uyyo7p/V8eQiFFD6FJIZf1lm1F746zEO6fozoR+AFZu3fUs6ai2R1YLj1o2VAfppj0fudrU7nqcIW5IT5X6L7AR0t"
        b"WXHUjouEXBvSRZeW41SzJj8VPD/KfBuAq72pX6aBCRWCdE988/K5XZzpJUfhHbYwk/19FCjLosXQVu3pbndw7cj+8MFBI5yv"
        b"54CO9uqo2/7s4fma4IL5Qn1fxTJEc4/xUx6uJwUhdYRygeQh2i+Ba3SHuIhfxXXudieCJJ/KK+EBqnb4QCPleGcWni5r14fr"
        b"iyf2GS+NWipykdvza1GzEXfTP7PydqmY9k/xingmVqvZajOIklc1+w3L5S5+rV9nRsWDN9sis30fCnM/afkXcOrVfK0Mc+U0"
        b"Sg4ExiCqSmXWopb8TtH3Z1FDPndzVRe1Bk2lghNNRtHn192m8Qp6cel90kXiM7ksBuEld02ZZJGap1GPKYm2760Y9Ow1hYwm"
        b"WWK9wbG+aZN6QtW+Pp6emjG1ZKLlfS5XyPnOyqlG8Rlbz2oXhwUB7KtlSiJhd0Z33bJ6094sDWgoIi6wboPRWfG07c/G2Hmb"
        b"BMMn4+Umw66VRzCE4WsFqc+eiEelM1WvRmfRK8zEnjBQiQ8/KIWGSMwaJPaG1GrhB330O17U06PfMnocB1foJrmG38I3ONca"
        b"OjraZrYRtm3AJJ7fpk3Ive5+3uIVhi640kIaUNe/O7paJPT41mcY1JCSeJ2N2MPDdz9xYgDqwpnpqT2aZAeWVEYBgwvUXqRv"
        b"zFZPoaMw0GgeKdd3OT30P44lZ92WdAfGpN3ak1HckQDKHGRTrR5Uk7X7rZNw5vqFCiV3YTLBiGUwVBHu9uMShD7d8yij9Zl6"
        b"jInjdiXNAMC8mFzAJjJKK32YmrVII43uW/fRkDYIiYppRhppVr9hjeNSJXWdHSyl+7XZLx/FpvTnnSlM9XCsslarNUC5CsEl"
        b"DJbt87apJSi0PhshgyF83Errt7IMWX7dYS1+msNXCie6G3Tlt2cRXy4J3vdGP4Xi6xVN5svP02QnbhPXs7S2BS4+w58bvJwh"
        b"2SUwOyFjhzvtS2vZAuz1YcnC233/J/cECPvR7WTQNygFSe/BF6a1ILNQRy6BJQsUUAQ8JdVoTjVrx/2jtwSjiAa9XDj6zTdz"
        b"jbTam5289bUO8dZPAWdk1vShLDQACEmT+M3zEDcNDybFPOlYNBvMbmWRUvKf/QOe62/iRF+adIMsUXgAEFIU5HXmGvrJUYeU"
        b"asQV5KCRVVPJqH2X0o/4QV3jt/6iJZ2JrMEZmjUZgFHHFT0qCnYkTZQ3Oy/DtOTCUf5aK+sGpfK2jwY9lvUyZUtLcGFEBnBC"
        b"OtD0eodNWxqKUjKQL37x7GWjJzcKJ9+V+SC/SJbz+v2j+7IBS8c9CiFDsgxr03V1xjUsiLrm9o8aZNPKwGkD0Uay/isDPfct"
        b"z0mL8Z/jG5NVjdP8Kub2+bLpXkBhZMcSK4PAANJynKKOwqeBQb4+MzPTmaagF18JTlGWJINcWoxHAx7Ld0WzZvnvhLEti1wJ"
        b"AqPiYNEY8t0VDG4LWHIXwFlG9ywr+sJRgHHYsvvvrELOAowqvnY8eEgAplPqlY0X0c6Q4brdbnNhfkH2utcJwFD8ovpPflat"
        b"qf6fMDoDOBGfHkQmAGaSpb+iL5mdlPEZwAlkAmCoTrk09x97e3s9spAVGcAJyQRknZXQXBQMIbdf2bTx5yKrAoCQTRZyWy0h"
        b"CEDRFL0rleasvv7O+KuLruLbPgEwjlyjVrV17n/CugzghCy5SHtrXDgCReCp6Jrtg19YGwCEzL3kABGCAORKqec27fcfxppV"
        b"gKtI9fWH73/4n/7x0Sp/igaWkC1+2ezufHJmJcr6ACAkCHS7+9vJMuE9/lKJANLGg18yTluX/Aaxtgh4lag4GB5todswpCoZ"
        b"/DYv+Q1idQ1gkKg4GNUF1CsCSIOjg184lwGctbq6vB5q/YwAJuXw4BdOBwARt8Q63raozRgYQjoyl0rluquDXzhRBBzmr7/+"
        b"an///Q9bx/3jMn/6dwIYAb8Zn8pNyi4V/AZxPgM4CwVCGIHs8Ktn1ZLdNM5nAGdJNrDf3f/HtwvzHU3074TlQjiL5/s8+OVS"
        b"Vesae0zKqwzgrLixpt7i2sBdAt/JlWubnPJvkGe8DQAnbt9eqoeh2kSR0FO8XKy0WndhX/8kvA8AIu6nf7DO0wLp6IrThR6I"
        b"r1RXa77M9a+CAHAGAoEXvE33B0EAGACBwEnRwJcGHi6v648LAWAIBAL7Jan+hrSTI7gEAWAEEgg+fz5c05rWUSy0hCzp6WAT"
        b"A384BIAxyW1FROEaZwUPCIwib3utaJur+pu+VvXHhQAwIWQFxpC5/XYQ0LYrXXryhACQgjNZgXSKQa0ge9GgJwoapVJpG0W9"
        b"ySEApEw2FvW1qilNdWQGKYrm9LQ9M3Nj28Y7+EyFAJAhOXwUhse1kPQaDiCNKWr0qho8n2/iLZ8dBICcxEuKPZ4ihDUuVFUR"
        b"EE7FS3W6oZRqah7wvu/OyxMCQIGS2gEHBFXl9Lbq+pQhHujU4gDYDOTf8du9ibd7cRAADJJkCVUJCvIp//VU5N82BQbpohN/"
        b"S7f4Q4ur880wDPbwVjcTAoAl4uPLVAmCcDEMOVtQalGyhjM/JP1AERXe1Jm3czyoTz8PGsk3Wlh3txMCgAfiqcZleCsDAgCA"
        b"x5y7FwAARocAAOAxBAAAjyEAAHgMAQDAYwgAAB5DAADwGAIAgMcQAAA8hgAA4DEEAACP/T+2YfezbTs+/QAAAABJRU5ErkJg"
        b"gr6Gjbk="
    ),
}
