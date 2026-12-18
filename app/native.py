"""Windows adapters. No global keyboard hook and no reading the target's text."""

import ctypes as ct
import os
import re
import sys
import time
import winreg
from ctypes import wintypes as w
from dataclasses import dataclass, field
from pathlib import Path

import win32api
import win32clipboard
import win32con as wc
import win32gui
import win32process
from comtypes.client import CreateObject, GetModule
from PySide6.QtCore import QAbstractNativeEventFilter, QMimeData, Qt, QTimer
from PySide6.QtGui import QClipboard, QGuiApplication

u = ct.WinDLL("user32", use_last_error=True)
uia = GetModule("UIAutomationCore.dll")
automation = None


class ThreadInfo(ct.Structure):
    _fields_ = [
        ("size", w.DWORD),
        ("flags", w.DWORD),
        ("active", w.HWND),
        ("focus", w.HWND),
        ("capture", w.HWND),
        ("menu", w.HWND),
        ("move", w.HWND),
        ("caret", w.HWND),
        ("rect", w.RECT),
    ]


def focus():
    hwnd = win32gui.GetForegroundWindow()
    if not hwnd:
        return None
    tid, pid = win32process.GetWindowThreadProcessId(hwnd)
    info = ThreadInfo()
    info.size = ct.sizeof(info)
    if not u.GetGUIThreadInfo(tid, ct.byref(info)) or info.menu or info.move:
        return None
    if not info.focus:
        # Conhost may expose only the top-level window. The UIA document
        # and its runtime ID still have to match this window in target().
        if win32gui.GetClassName(hwnd) != "ConsoleWindowClass":
            return None
        return hwnd, hwnd, pid
    return hwnd, info.focus, pid


@dataclass(frozen=True)
class Target:
    identity: tuple
    runtime: tuple
    app: str = field(compare=False)  # Optional editing context, never a focus identifier.
    console: bool = False


def editable(element):
    """Require evidence of a writable text field without fetching its contents."""
    if not element or element.CurrentIsPassword or not element.CurrentIsEnabled:
        return False
    if not element.CurrentHasKeyboardFocus:
        return False
    kind = element.CurrentControlType
    group = kind == uia.UIA_GroupControlTypeId
    # Chromium exposes plain contenteditable divs as groups. Static groups
    # must not pass merely because they expose a readable Text range.
    if group:
        if element.CurrentFrameworkId != "Chrome" or not element.GetCurrentPropertyValue(
            uia.UIA_IsTextEditPatternAvailablePropertyId
        ):
            return False
    elif kind not in (
        uia.UIA_EditControlTypeId,
        uia.UIA_DocumentControlTypeId,
        uia.UIA_CustomControlTypeId,
        uia.UIA_ComboBoxControlTypeId,
    ):
        return False
    prop = element.GetCurrentPropertyValue
    if prop(uia.UIA_IsValuePatternAvailablePropertyId):
        if prop(uia.UIA_ValueIsReadOnlyPropertyId):
            return False
        if not group:
            return True
    if not group and prop(uia.UIA_IsTextEditPatternAvailablePropertyId):
        return True
    if prop(uia.UIA_IsTextPatternAvailablePropertyId):
        obj = element.GetCurrentPattern(uia.UIA_TextPatternId)
        if obj:
            text = obj.QueryInterface(uia.IUIAutomationTextPattern)
            readonly = text.DocumentRange.GetAttributeValue(uia.UIA_IsReadOnlyAttributeId)
            if isinstance(readonly, (bool, int)):
                return not bool(readonly)
    # Plain Edit controls sometimes expose neither Value nor Text.
    return kind == uia.UIA_EditControlTypeId


def console_surface(element, ids: tuple, runtime: tuple) -> bool:
    """Bind the focused terminal surface to its host, not to arbitrary UIA text."""
    hwnd, field, pid = ids
    host = win32gui.GetClassName(hwnd)
    if host not in ("CASCADIA_HOSTING_WINDOW_CLASS", "ConsoleWindowClass"):
        return False
    if (
        not element.CurrentHasKeyboardFocus
        or not element.CurrentIsEnabled
        or element.CurrentIsPassword
    ):
        return False
    # Both providers prefix their UIA runtime IDs with (42, HWND).
    if len(runtime) < 3 or runtime[0] != 42:
        return False
    owner = runtime[1] & 0xFFFFFFFF
    if host == "ConsoleWindowClass":
        # The provider belongs to conhost, while the HWND can report its client PID.
        return (
            owner == hwnd
            and field == hwnd
            and element.CurrentControlType == uia.UIA_DocumentControlTypeId
            and runtime[2:] == (4, -1)
        )
    return (
        owner in (hwnd, field)
        and element.CurrentProcessId == pid
        and element.CurrentClassName == "TermControl"
        and element.CurrentControlType == uia.UIA_TextControlTypeId
    )


def application(ids: tuple) -> str:
    app = ""
    handle = win32api.OpenProcess(0x1000, False, ids[2])
    try:
        buf = ct.create_unicode_buffer(32768)
        size = w.DWORD(len(buf))
        if ct.windll.kernel32.QueryFullProcessImageNameW(
            w.HANDLE(int(handle)), 0, buf, ct.byref(size)
        ):
            app = Path(buf.value).stem.casefold()
    finally:
        handle.Close()
    if app in {"chrome", "firefox", "msedge", "brave", "opera"}:
        # Keep the window title local. Only a predefined app name may leave this adapter.
        title = win32gui.GetWindowText(ids[0]).casefold()
        for marker, alias in (
            ("google docs", "docs"),
            ("google документы", "docs"),
            ("google docs –", "docs"),
            ("gmail", "gmail"),
            ("outlook", "outlook"),
            ("notion", "notion"),
            ("telegram", "telegram"),
            ("discord", "discord"),
            ("whatsapp", "whatsapp"),
            ("chatgpt", "chatgpt"),
            ("claude", "claude"),
        ):
            if marker in title:
                app = alias
                break
    return app


class FocusUnavailable(Exception):
    """The provider did not return a usable snapshot. Never authorizes input."""


def target(context=False, *, probe=False):
    global automation
    ids = focus()
    if not ids or ids[2] == os.getpid():
        return None
    field = ids[1]
    if "edit" in win32gui.GetClassName(field).casefold() and win32gui.GetWindowLong(field, -16) & (
        0x20 | 0x800
    ):
        return None
    if automation is None:
        automation = CreateObject(uia.CUIAutomation, interface=uia.IUIAutomation)
    element = automation.GetFocusedElement()
    runtime = tuple(element.GetRuntimeId() or ()) if element else ()
    if not runtime or not element.CurrentHasKeyboardFocus:
        if probe:
            raise FocusUnavailable()
        return None
    console = console_surface(element, ids, runtime)
    if not console:
        if win32gui.GetClassName(ids[0]) == "ConsoleWindowClass" or not editable(element):
            return None
        if element.CurrentProcessId != ids[2] and element.CurrentControlType not in (
            uia.UIA_EditControlTypeId,
            uia.UIA_DocumentControlTypeId,
        ):
            return None
    app = ""
    if context:
        try:
            app = application(ids)
        except (OSError, win32api.error):
            pass  # Failure to resolve an optional profile must not discard the target.
    if ids != focus():
        return None
    return Target(ids, runtime, app, console)


def still_safe(expected):
    return expected is not None and target() == expected


def primary_press():
    button = wc.VK_RBUTTON if u.GetSystemMetrics(23) else wc.VK_LBUTTON
    if u.GetAsyncKeyState(button) & 0x8000:
        return win32gui.GetCursorPos()
    return None


def point_window(point: tuple) -> int:
    return win32gui.GetAncestor(win32gui.WindowFromPoint(point), 2)  # GA_ROOT


def clicked_target(point: tuple, hwnd: int) -> Target | None:
    """A click elsewhere in the window must not feed an already focused editor."""
    if not hwnd or point_window(point) != hwnd:
        return None
    dest = target()
    if not dest or dest.identity[0] != hwnd:
        return None
    node = automation.ElementFromPoint(uia.tagPOINT(*point))
    for _ in range(12):
        if not node or node.CurrentIsPassword:
            return None
        if tuple(node.GetRuntimeId() or ()) == dest.runtime:
            return dest
        # A rich editor may expose individual paragraphs or text at the hit point.
        if node.CurrentControlType not in (
            uia.UIA_TextControlTypeId, uia.UIA_GroupControlTypeId,
            uia.UIA_PaneControlTypeId, uia.UIA_CustomControlTypeId,
        ):
            return None
        node = automation.RawViewWalker.GetParentElement(node)
    return None


class FieldClick:
    """Short-lived polling only while awaiting a destination. Ignore drags and held buttons."""

    def __init__(self):
        try:
            self.down = primary_press() is not None
        except win32gui.error:
            self.down = True  # Do not accept an unobserved press.
        self.point = None
        self.hwnd = 0
        self.ready = self.until = 0.0

    def poll(self, now: float) -> Target | None:
        point = primary_press()
        if point is not None:
            if not self.down:
                self.down = True
                self.point = None
                if not modifiers():
                    self.hwnd = point_window(point)
                    self.point = point
            elif self.point and any(abs(a - b) > 6 for a, b in zip(self.point, point)):
                self.point = None
            return None
        if self.down:
            self.down = False
            self.ready = now + 0.035
            self.until = now + 0.35
        if self.point is None or now < self.ready:
            return None
        if now > self.until:
            self.point = None
            return None
        self.ready = now + 0.055
        dest = clicked_target(self.point, self.hwnd)
        if dest:
            self.point = None
        return dest


class Input(ct.Structure):
    # INPUT with KEYBDINPUT union (64-bit Windows).
    _fields_ = [
        ("kind", w.DWORD),
        ("padding", w.DWORD),
        ("vk", w.WORD),
        ("scan", w.WORD),
        ("flags", w.DWORD),
        ("time", w.DWORD),
        ("extra", ct.c_size_t),
        ("tail", ct.c_uint64),
    ]


def send(events):
    buf = (Input * len(events))(*events)
    if u.SendInput(len(events), buf, ct.sizeof(Input)) != len(events):
        raise OSError("Windows отклонила ввод")


def shortcut():
    send([Input(kind=1, vk=v, flags=f) for v, f in ((17, 0), (86, 0), (86, 2), (17, 2))])


def unicode_input(text):
    if any(ord(c) < 32 for c in text):
        raise ValueError("Нужна вставка через буфер")
    units = memoryview(text.encode("utf-16-le")).cast("H")
    send([Input(kind=1, scan=c, flags=f) for c in units for f in (4, 6)])


def modifiers():
    return any(u.GetAsyncKeyState(v) & 0x8000 for v in (16, 17, 18, 91, 92))


def replace_multiline(expected: Target, text: str) -> bool:
    """Fallback for a standard Windows Edit when the clipboard must stay intact."""
    if expected.console or "\0" in text:
        return False
    field = expected.identity[1]
    if win32gui.GetClassName(field).casefold() != "edit" or not u.IsWindowUnicode(w.HWND(field)):
        return False
    style = win32gui.GetWindowLong(field, wc.GWL_STYLE)
    # A fixed-height Edit can drop the old selection on Undo if extra lines do not fit.
    if (
        not style & wc.ES_MULTILINE
        or not style & (wc.ES_AUTOVSCROLL | wc.WS_VSCROLL)
        or style & (wc.ES_PASSWORD | wc.ES_READONLY)
    ):
        return False
    lines = re.sub(r"\r\n?|\n", "\r\n", text)
    # Bound waiting and require enough capacity without reading the document.
    counts = []
    result = ct.c_size_t()
    for message in (wc.WM_GETTEXTLENGTH, wc.EM_GETLIMITTEXT):
        if not u.SendMessageTimeoutW(
            w.HWND(field), message, 0, 0, wc.SMTO_ABORTIFHUNG, 100, ct.byref(result)
        ):
            return False
        counts.append(result.value)
    if counts[0] + len(lines.encode("utf-16-le")) // 2 > counts[1]:
        return False
    if modifiers() or not still_safe(expected):
        return False
    # EM_REPLACESEL targets the selected range and supports Undo. No keystroke.
    # Do not retry on timeout, as the receiver may have taken the message.
    return bool(
        u.SendMessageTimeoutW(
            w.HWND(field), wc.EM_REPLACESEL, w.WPARAM(1), ct.c_wchar_p(lines),
            wc.SMTO_ABORTIFHUNG, 200, ct.byref(result)
        )
    )


class Paste:
    def __init__(self):
        self.pending = None
        self.timer = QTimer()
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.restore)

    def restore(self):
        if self.pending:
            seq, old = self.pending
            self.pending = None
            clip = QGuiApplication.clipboard()
            if clip.ownsClipboard() and seq == win32clipboard.GetClipboardSequenceNumber():
                if old.formats():
                    clip.setMimeData(old)
                else:
                    clip.clear()

    def insert(self, expected, text, *, private=False):
        if not text or not still_safe(expected) or modifiers():
            return False
        if self.pending:
            self.restore()
            if modifiers() or not still_safe(expected):
                return False
        if expected.console or private:
            # Private sessions also use single-line input to avoid clipboard history.
            # Line breaks can execute a command. Tabs and escape/control
            # characters can also trigger actions in interactive shells.
            line = re.sub(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]+", " ", text).strip()
            if not line or modifiers() or not still_safe(expected):
                return False
            unicode_input(line)
            return True
        if len(text) < 512 and all(ord(c) >= 32 for c in text):
            if focus() != expected.identity:
                return False
            unicode_input(text)
            return True
        clip = QGuiApplication.clipboard()
        seq = win32clipboard.GetClipboardSequenceNumber()
        data = clip.mimeData(QClipboard.Mode.Clipboard)
        old = QMimeData()
        formats = data.formats() if data else []
        # Don't materialize delayed image/file data or overwrite formats Qt can't restore.
        unsupported = (
            (not formats and u.CountClipboardFormats() != 0)
            or (data and (data.hasImage() or data.hasUrls()))
            or any(
                fmt.startswith("application/x-qt-windows-mime") and "HTML Format" not in fmt
                for fmt in formats
            )
        )
        if not unsupported:
            for fmt in formats:
                old.setData(fmt, data.data(fmt))
        if unsupported or seq != win32clipboard.GetClipboardSequenceNumber():
            if any(ord(c) < 32 for c in text):
                return replace_multiline(expected, text)
            if not still_safe(expected) or modifiers():
                return False
            unicode_input(text)
            return True
        if not still_safe(expected) or modifiers() or seq != win32clipboard.GetClipboardSequenceNumber():
            return False
        clip.setText(text)
        ours = win32clipboard.GetClipboardSequenceNumber()
        if not clip.ownsClipboard():
            return False
        self.pending = (ours, old)
        try:
            if (
                not still_safe(expected)
                or modifiers()
                or not clip.ownsClipboard()
                or ours != win32clipboard.GetClipboardSequenceNumber()
            ):
                self.restore()
                return False
            shortcut()
            self.timer.start(420)
            return True
        except Exception:
            self.restore()
            raise


KEY_NAMES = {
    8: "Backspace",
    9: "Tab",
    13: "Enter",
    19: "Pause",
    20: "CapsLock",
    12: "Clear",
    44: "PrintScreen",
    93: "Menu",
    108: "NumSeparator",
    144: "NumLock",
    145: "ScrollLock",
    166: "BrowserBack",
    167: "BrowserForward",
    168: "BrowserRefresh",
    169: "BrowserStop",
    170: "BrowserSearch",
    171: "BrowserFavorites",
    172: "BrowserHome",
    173: "VolumeMute",
    174: "VolumeDown",
    175: "VolumeUp",
    176: "MediaNext",
    177: "MediaPrevious",
    178: "MediaStop",
    179: "MediaPlayPause",
    180: "LaunchMail",
    181: "LaunchMedia",
    182: "LaunchApp1",
    183: "LaunchApp2",
    226: "OEM102",
    27: "Esc",
    32: "Space",
    33: "PageUp",
    34: "PageDown",
    35: "End",
    36: "Home",
    37: "Left",
    38: "Up",
    39: "Right",
    40: "Down",
    45: "Insert",
    46: "Delete",
    **{111 + i: f"F{i}" for i in range(1, 25)},
    **{i: chr(i) for i in (*range(65, 91), *range(48, 58))},
    **{96 + i: f"Num{i}" for i in range(10)},
    106: "NumMultiply",
    107: "NumAdd",
    109: "NumSubtract",
    110: "NumDecimal",
    111: "NumDivide",
    186: "Semicolon",
    187: "Equal",
    188: "Comma",
    189: "Minus",
    190: "Period",
    191: "Slash",
    192: "Backtick",
    219: "BracketLeft",
    220: "Backslash",
    221: "BracketRight",
    222: "Quote",
}
KEYS = {name.lower(): vk for vk, name in KEY_NAMES.items()}
KEYS["escape"] = 27
MOD = {"ctrl": 2, "alt": 1, "shift": 4, "win": 8}
CTRL_WIN = (10, 0)
MENU_MASK = 0xE8  # Unassigned Win32 virtual key.
UNBOUND = (0, 0)


def mask_start_menu():
    """Mark Win as used in a chord without releasing any physical modifiers."""
    try:
        send([Input(kind=1, vk=MENU_MASK, flags=flag) for flag in (0, wc.KEYEVENTF_KEYUP)])
    except OSError:
        # Windows can refuse synthetic input into an elevated application.
        pass


def shortcut_name(mask: int, vk: int = 0) -> str:
    parts = [name.title() for name, bit in MOD.items() if mask & bit]
    if vk:
        parts.append(KEY_NAMES[vk])
    return "+".join(parts)


def parse(value):
    keys = value.lower().replace(" ", "").split("+")
    if keys == [""]:
        return UNBOUND
    if len(set(keys)) != len(keys):
        raise ValueError(value)
    if len(keys) <= 2 and all(k in MOD for k in keys):
        return sum(MOD[k] for k in keys), 0
    try:
        mask = sum(MOD[k] for k in keys[:-1])
        code = KEYS[keys[-1]]
    except KeyError:
        raise ValueError(value)
    return mask, code


def is_modifier_pair(value: str) -> bool:
    mask, vk = parse(value)
    return not vk and mask.bit_count() == 2


class Hotkeys(QAbstractNativeEventFilter):
    names = ["hold", "toggle", "repeat", "cancel"]

    def __init__(self, callback):
        super().__init__()
        self.callback = callback
        self.suspended = False
        self.power_changed = None
        self.registered = {}
        self.pair_timer = QTimer()
        self.pair_timer.setTimerType(Qt.PreciseTimer)
        self.pair_timer.setInterval(10)
        self.pair_timer.timeout.connect(self.poll_pair)
        self.pairs = {}
        self.pair_down = 0
        self.pair_blocked = False
        self.watch = QTimer()
        self.watch.setInterval(10)
        self.watch.timeout.connect(self.poll)
        self.solo = {}
        self.solo_timer = QTimer()
        self.solo_timer.setInterval(12)
        self.solo_timer.timeout.connect(self.poll_solo)
        self.solo_state = None
        QGuiApplication.instance().installNativeEventFilter(self)

    def bind(self, cfg, *, check_cancel=False):
        english = cfg.get("ui") == "en"
        bindings = {k: parse(cfg[k]) for k in self.names}
        assigned = [v for v in bindings.values() if v != UNBOUND]
        if len(set(assigned)) != len(assigned):
            raise ValueError("Two actions use the same shortcut" if english else "Комбинации совпадают")
        self.clear()
        self.english = english
        self.bindings = bindings
        try:
            for k in self.names[:3]:
                self.register(k)
            if check_cancel:
                self.register("cancel")
                self.remove("cancel")
        except Exception:
            self.clear()
            raise

    @staticmethod
    def modifier_mask():
        mask = 0
        for bit, key in ((1, 18), (2, 17), (4, 16), (8, 91), (8, 92)):
            if u.GetAsyncKeyState(key) & 0x8000:
                mask |= bit
        return mask

    def poll_solo(self):
        # Only installed for explicit single modifiers. Do not intercept normal
        # shortcuts. Last-input time detects intervening input without reading keys.
        if self.suspended:
            return
        mask = self.modifier_mask()
        if self.solo_state is None:
            if not mask:
                return
            name = self.solo.get(mask)
            self.solo_state = name, mask, win32api.GetLastInputInfo(), time.monotonic()
            if name and mask == 8:
                mask_start_menu()
                self.solo_state = name, mask, win32api.GetLastInputInfo(), time.monotonic()
            return
        name, initial, stamp, start = self.solo_state
        if not mask:
            self.solo_state = None
            if name and name != "hold" and self.solo.get(initial) == name:
                self.callback(name)
        elif name and (mask != initial or stamp != win32api.GetLastInputInfo()):
            self.solo_state = None, 0, 0, 0  # Wait for all modifiers to be up.
        elif name == "hold" and time.monotonic() - start >= 0.16:
            self.solo_state = None, 0, 0, 0
            self.watch.start()
            self.callback("hold")

    def register(self, name):
        if name in self.registered:
            return
        mask, vk = self.bindings[name]
        if (mask, vk) == UNBOUND:
            return
        if not vk and mask in MOD.values():
            if not self.solo:
                self.solo_state = (None, 0, 0, 0) if self.modifier_mask() else None
                self.solo_timer.start()
            self.solo[mask] = name
            self.registered[name] = None
            return
        num = 3000 + self.names.index(name)
        if not u.RegisterHotKey(None, num, mask | 0x4000, vk):
            raise ValueError(
                ("Shortcut unavailable or reserved by Windows · " if self.english
                 else "Сочетание занято или зарезервировано Windows · ") + shortcut_name(mask, vk)
            )
        self.registered[name] = num
        if not vk:
            self.pairs[mask] = name
            if not self.pair_timer.isActive():
                # Do not fire a shortcut still held after recording or rebinding.
                self.pair_down = 0
                self.pair_blocked = self.modifier_mask().bit_count() >= 2
                self.pair_timer.start()

    def poll_pair(self):
        # VK=0 reserves each pair. The edges come from physical key state so
        # either release order works, including repeated taps with Ctrl held.
        if self.suspended:
            return
        mask = self.modifier_mask()
        previous = self.pair_down
        if previous and mask & previous != previous:
            self.pair_down = 0
            self.pair_blocked = mask.bit_count() >= 2
            action = self.pairs.get(previous)
            if action == "hold":
                self.callback("pair_up")
            elif action and not self.pair_blocked:
                self.callback(action)
            return
        if mask.bit_count() < 2:
            self.pair_blocked = False
            return
        if self.pair_blocked:
            return
        # Never turn AltGr (right Alt with Windows' synthetic Ctrl), a third
        # modifier or a longer shortcut into a new two-key gesture.
        if (mask not in self.pairs
                or (mask == 3 and u.GetAsyncKeyState(165) & 0x8000)
                or any(u.GetAsyncKeyState(key) & 0x8000 for key in KEY_NAMES)):
            if previous and self.pairs.get(previous) == "hold" and self.callback("pair_interrupt"):
                return  # A sustained hold can outlive workspace or tab navigation.
            self.pair_blocked = True
            self.pair_down = 0
            return
        if not previous:
            self.pair_down = mask
            if mask & 8:
                mask_start_menu()
            if self.pairs[mask] == "hold":
                self.callback("pair_down")

    def remove(self, name):
        if name in self.registered:
            mask, vk = self.bindings[name]
            if not vk and mask in self.pairs:
                del self.pairs[mask]
                if self.pair_down == mask:
                    self.pair_down = 0
                if not self.pairs:
                    self.pair_timer.stop()
            num = self.registered.pop(name)
            if num is not None:
                u.UnregisterHotKey(None, num)
            else:
                del self.solo[self.bindings[name][0]]
                if not self.solo:
                    self.solo_timer.stop()
                    self.solo_state = None

    def clear(self):
        self.watch.stop()
        for name in list(self.registered):
            self.remove(name)

    def poll(self):
        mask, vk = self.bindings["hold"]
        win_released = mask & 8 and not any(u.GetAsyncKeyState(k) & 0x8000 for k in (91, 92))
        if (
            win_released
            or (vk and not u.GetAsyncKeyState(vk) & 0x8000)
            or any(
                mask & flag and not u.GetAsyncKeyState(key) & 0x8000
                for flag, key in [(1, 18), (2, 17), (4, 16)]
            )
        ):
            self.watch.stop()
            self.callback("release")

    def nativeEventFilter(self, event, message):
        msg = w.MSG.from_address(int(message))
        # Windows broadcasts to multiple top-level windows. Handle each edge once.
        if msg.message == 0x218 and msg.wParam in (4, 7, 0x12):
            asleep = msg.wParam == 4
            if asleep != self.suspended:
                self.suspended = asleep
                self.watch.stop()
                self.pair_down = 0
                self.pair_blocked = asleep or self.modifier_mask().bit_count() >= 2
                self.solo_state = (None, 0, 0, 0) if asleep or self.modifier_mask() else None
                if self.power_changed:
                    self.power_changed(asleep)
            return False, 0
        if not self.suspended and msg.message == 0x312 and msg.wParam in self.registered.values():
            name = self.names[msg.wParam - 3000]
            # Discard stale messages posted before a settings change.
            mask, vk = self.bindings[name]
            if ((msg.lParam >> 16) & 65535) != vk or (msg.lParam & 15) != mask:
                return False, 0
            if not vk and mask in self.pairs:
                # Take the earliest opportunity to mask Win, including quick double taps.
                self.poll_pair()
                return True, 0
            if name == "hold":
                self.watch.start()
            self.callback(name)
            return True, 0
        return False, 0


def autostart(enabled):
    path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as reg:
        if enabled:
            import channel

            exe = Path(sys.executable).with_name("pythonw.exe")
            winreg.SetValueEx(
                reg,
                "FlowVoice",
                0,
                winreg.REG_SZ,
                f'"{exe}" "{channel.BASE / "main.py"}" --tray',
            )
        else:
            try:
                winreg.DeleteValue(reg, "FlowVoice")
            except FileNotFoundError:
                pass
