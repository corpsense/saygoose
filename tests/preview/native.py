"""Windows adapters. No global keyboard hook and no reading the target's text."""

import ctypes as ct
from array import array
import os
import re
import sys
import time
import threading
from collections import deque
import winreg
from ctypes import wintypes as w
from dataclasses import dataclass, field, replace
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
    if not u.GetGUIThreadInfo(tid, ct.byref(info)):
        return None
    if info.menu or info.move or info.flags & 0x1e:
        raise FocusChanged()  # A modal menu or move loop invalidates the old click.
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
    provider: tuple = field(default=(), repr=False)
    check_parent: bool = False
    click_point: tuple = field(default=(), compare=False, repr=False)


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
    value = prop(uia.UIA_IsValuePatternAvailablePropertyId)
    if value:
        readonly = prop(uia.UIA_ValueIsReadOnlyPropertyId)
        if not isinstance(readonly, (bool, int)) or readonly:
            return False
    if prop(uia.UIA_IsTextPatternAvailablePropertyId):
        obj = element.GetCurrentPattern(uia.UIA_TextPatternId)
        if not obj:
            return False
        text = obj.QueryInterface(uia.IUIAutomationTextPattern)
        readonly = text.DocumentRange.GetAttributeValue(uia.UIA_IsReadOnlyAttributeId)
        return isinstance(readonly, (bool, int)) and not readonly
    # A group needs a positively writable range. Plain edits can lack both patterns.
    return not group and bool(
        value or kind == uia.UIA_EditControlTypeId or prop(uia.UIA_IsTextEditPatternAvailablePropertyId)
    )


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


class FocusChanged(FocusUnavailable):
    """A different Win32 destination was observed during one lookup."""


class PasswordField(Exception):
    """Do not treat a known password as an empty destination."""


def provider_identity(node, ids, *, check_parent=False):
    """Tie the UIA provider to the focused host without decoding its opaque runtime ID."""
    root, field, owner = ids
    if not node or not node.CurrentProcessId or win32gui.GetAncestor(field, 2) != root:
        return ()
    leaf = node
    pid = node.CurrentProcessId
    key = getattr(node, "CurrentAutomationId", "")
    # Browser renderers and some WPF fields do not have a window of their own.
    # Require one HWND branch, not just another Edit in that PID.
    host = 0
    bound_parent = False
    below_focus = False
    for depth in range(96):
        if not node:
            # A local tree can end at the focused renderer. A child renderer
            # below a focused widget must instead prove its ancestry to root.
            if bound_parent and not below_focus:
                return pid, host, key if isinstance(key, str) else ""
            return ()
        if node.CurrentIsPassword:
            raise PasswordField
        handle = node.CurrentNativeWindowHandle
        if handle:
            if handle != field and not win32gui.IsChild(handle, field):
                # Chromium often gives Win32 focus to the outer widget while
                # UIA places the editable node under its child renderer.
                if (not check_parent or getattr(leaf, "CurrentFrameworkId", "") != "Chrome"
                        or not win32gui.IsChild(field, handle)
                        or win32gui.GetAncestor(handle, 2) != root
                        or win32gui.GetClassName(handle) != "Chrome_RenderWidgetHostHWND"
                        or not win32gui.IsWindowVisible(handle)
                        or win32process.GetWindowThreadProcessId(handle)[1] != owner):
                    return ()
                below_focus = True
            if host and handle != host and not win32gui.IsChild(handle, host):
                return ()
            host = host or handle
            # A host HWND can appear on an intermediate virtual child of a
            # password field. Keep the first host but still inspect its parents.
            if not check_parent or handle == root:
                return pid, host, key if isinstance(key, str) else ""
            bound_parent = bound_parent or depth > 0
        node = automation.RawViewWalker.GetParentElement(node)
    return ()  # Cycles or excessively deep trees cannot authorize input.


def target(context=False, *, probe=False, reject_password=False):
    global automation
    ids = focus()
    if not ids:
        if probe:
            raise FocusUnavailable()
        return None
    if ids[2] == os.getpid():
        return None
    field = ids[1]
    field_class = win32gui.GetClassName(field).casefold()
    if "edit" in field_class:
        style = win32gui.GetWindowLong(field, wc.GWL_STYLE)
        if reject_password and style & wc.ES_PASSWORD:
            raise PasswordField
        if style & (wc.ES_PASSWORD | wc.ES_READONLY):
            return None
    if automation is None:
        automation = CreateObject(uia.CUIAutomation, interface=uia.IUIAutomation)
    element = automation.GetFocusedElement()
    if reject_password and element and element.CurrentIsPassword:
        raise PasswordField
    runtime = tuple(element.GetRuntimeId() or ()) if element else ()
    if not runtime or not element.CurrentHasKeyboardFocus:
        if probe:
            raise FocusUnavailable()
        return None
    # Conhost may report keyboard focus on both its window and its document.
    # Normalize only the exact Win32 host to its own independently focused
    # document. console_surface still has to verify that document's identity.
    if (field_class == "consolewindowclass" and field == ids[0]
            and element.CurrentControlType == uia.UIA_WindowControlTypeId
            and element.CurrentNativeWindowHandle == field
            and element.CurrentClassName == "ConsoleWindowClass"
            and element.CurrentIsEnabled and not element.CurrentIsPassword
            and len(runtime) == 2 and runtime[0] == 42 and runtime[1] & 0xFFFFFFFF == field):
        doc = element.FindFirst(uia.TreeScope_Children, automation.CreatePropertyCondition(
            uia.UIA_ControlTypePropertyId, uia.UIA_DocumentControlTypeId
        ))
        if not doc:
            return None
        if reject_password and doc.CurrentIsPassword:
            raise PasswordField
        element = doc
        runtime = tuple(doc.GetRuntimeId() or ())
    console = console_surface(element, ids, runtime)
    provider = ()
    if not console:
        if win32gui.GetClassName(ids[0]) == "ConsoleWindowClass":
            return None
        # During delivery a non-editor is already conclusive. At release,
        # identify protected ancestors first so they also suppress retention.
        if not reject_password and not editable(element):
            return None
        classic = field_class in {"edit", "richedit", "richedit20a", "richedit20w", "richedit50w"}
        try:
            provider = provider_identity(element, ids, check_parent=not classic)
            if classic:
                # Here the OS handle is the exact control. Browser renderers,
                # by contrast, can share one handle among many independent fields.
                direct = automation.ElementFromHandle(field)
                if direct and direct.CurrentIsPassword:
                    raise PasswordField
                if (not provider or provider[1] != field
                        or provider[0] != win32process.GetWindowThreadProcessId(field)[1]
                        or not direct or tuple(direct.GetRuntimeId() or ()) != runtime
                        or provider_identity(direct, ids) != provider):
                    provider = ()
        except PasswordField:
            if reject_password:
                raise
            return None
        if not provider:
            if probe:
                raise FocusUnavailable()
            return None
        if reject_password and not editable(element):
            if element.CurrentIsPassword:
                raise PasswordField
            return None
        # A browser can host a contenteditable Group in a separate process.
        # editable() already required Chrome, TextEdit and a writable range.
        renderer_group = (
            element.CurrentControlType == uia.UIA_GroupControlTypeId
            and win32gui.GetClassName(provider[1]).casefold() == "chrome_renderwidgethosthwnd"
        )
        if provider[0] != ids[2] and not renderer_group and element.CurrentControlType not in (
            uia.UIA_EditControlTypeId, uia.UIA_DocumentControlTypeId,
        ):
            if probe:
                raise FocusUnavailable()
            return None
    # xterm.js is a browser edit, including in Electron. Keep the provider
    # checks, but apply terminal input rules so newlines cannot run commands.
    check_parent = not console and not classic
    embedded_terminal = (
        check_parent and element.CurrentControlType == uia.UIA_EditControlTypeId
        and getattr(element, "CurrentFrameworkId", "") == "Chrome"
        and getattr(element, "CurrentClassName", "") == "xterm-helper-textarea"
    )
    app = ""
    if context:
        try:
            app = application(ids)
        except (OSError, win32api.error):
            pass  # Failure to resolve an optional profile must not discard the target.
    current = focus()
    if ids != current:
        if probe:
            if current:
                raise FocusChanged()
            raise FocusUnavailable()
        return None
    return Target(ids, runtime, app, console or embedded_terminal, provider, check_parent)


def uncovered(expected):
    return not expected.click_point or point_window(expected.click_point) == expected.identity[0]


def still_safe(expected):
    return expected is not None and target() == expected and uncovered(expected)


def primary_press():
    button = wc.VK_RBUTTON if u.GetSystemMetrics(23) else wc.VK_LBUTTON
    if u.GetAsyncKeyState(button) & 0x8000:
        return win32gui.GetCursorPos()
    return None


def point_window(point: tuple) -> int:
    return win32gui.GetAncestor(win32gui.WindowFromPoint(point), 2)  # GA_ROOT


class _PendingEditor(FocusUnavailable):
    """The hit editor can be identified, but does not yet own keyboard focus."""


def _hit_path(point):
    """Only descend from inert text/containers, never through an interactive control."""
    node = automation.ElementFromPoint(uia.tagPOINT(*point))
    for _ in range(96):
        if not node:
            return
        if node.CurrentIsPassword:
            raise PasswordField
        runtime = tuple(node.GetRuntimeId() or ())
        kind = node.CurrentControlType
        editor = (kind in (uia.UIA_EditControlTypeId, uia.UIA_DocumentControlTypeId)
                  or (kind == uia.UIA_GroupControlTypeId and node.CurrentFrameworkId == "Chrome"
                      and node.GetCurrentPropertyValue(uia.UIA_IsTextEditPatternAvailablePropertyId)))
        yield node, runtime, editor
        if editor or kind not in (
            uia.UIA_TextControlTypeId, uia.UIA_GroupControlTypeId,
            uia.UIA_PaneControlTypeId, uia.UIA_CustomControlTypeId,
        ):
            return
        node = automation.RawViewWalker.GetParentElement(node)


def _editor_key(node, runtime):
    if runtime and node.CurrentIsEnabled and node.CurrentProcessId:
        return runtime, node.CurrentProcessId, getattr(node, "CurrentAutomationId", "")


def _early_hit(point, hwnd):
    global automation
    if point_window(point) != hwnd:
        raise FocusChanged()
    if automation is None:
        automation = CreateObject(uia.CUIAutomation, interface=uia.IUIAutomation)
    for node, runtime, editor in _hit_path(point):
        if editor:
            return _editor_key(node, runtime)
        if node.CurrentControlType == uia.UIA_TextControlTypeId and getattr(node, "CurrentClassName", "") == "TermControl":
            return _editor_key(node, runtime)


def clicked_target(point: tuple, hwnd: int) -> Target | None:
    """Require the same editor under the pointer and at the keyboard."""
    if not hwnd or point_window(point) != hwnd:
        return None
    try:
        dest = target(probe=True, reject_password=True)
    except FocusChanged:
        raise
    except FocusUnavailable:
        dest = None
    if not dest:
        ids = focus()
        if not ids or ids[0] != hwnd or ids[2] == os.getpid() or automation is None:
            return None
    elif dest.identity[0] != hwnd:
        return None
    for node, runtime, editor in _hit_path(point):
        if dest and runtime == dest.runtime:
            if dest.provider and provider_identity(
                node, dest.identity, check_parent=dest.check_parent
            ) != dest.provider:
                raise FocusChanged()
            return dest
        if editor:
            key = _editor_key(node, runtime)
            if key:
                raise _PendingEditor(key, dest)
    return None


class FieldClick:
    """One short-lived mouse subscription. Only UIA on the GUI thread can select an editor."""

    def __init__(self):
        try:
            self.down = primary_press() is not None
        except win32gui.error:
            self.down = True
        self.point = self.anchor = None
        self.hwnd = 0
        self.ready = self.until = 0.0
        self.edges = deque(maxlen=32)
        self.serial = 0
        self.accepted = None
        self.press_origin = None
        self.initial = None
        self.closed = self.busy = False
        self.listener = 0
        self.missed = False

    def listen(self):
        # A tap can begin and end between two Qt ticks. Keep the 12 ms poll
        # as fallback only when Windows cannot register a mouse listener.
        started = threading.Event()
        try:
            threading.Thread(target=self._listen, args=(started,), daemon=True).start()
            started.wait(.05)
        except RuntimeError:
            pass

    def close(self):
        self.closed = True
        if self.listener:
            u.PostThreadMessageW(self.listener, wc.WM_QUIT, 0, 0)
        self.edges.clear()
        self.point = self.anchor = None

    def _listen(self, started):
        # Dedicated pump. Never swallow events, call UIA, or log coordinates.
        swapped = u.GetSystemMetrics(23)
        press, release = ((wc.WM_RBUTTONDOWN, wc.WM_RBUTTONUP) if swapped
                          else (wc.WM_LBUTTONDOWN, wc.WM_LBUTTONUP))
        callback = ct.WINFUNCTYPE(ct.c_ssize_t, ct.c_int, w.WPARAM, w.LPARAM)
        api = ct.WinDLL("user32")
        api.SetWindowsHookExW.restype = w.HANDLE
        api.CallNextHookEx.restype = ct.c_ssize_t

        @callback
        def mouse(code, msg, ptr):
            try:
                if code == 0 and not self.closed:
                    if msg in (press, release):
                        p = w.POINT.from_address(ptr)
                        pt = p.x, p.y
                        self.press_origin = pt if msg == press else None
                        hwnd = 0 if modifiers() else point_window(pt)
                        self.edge(msg == press, pt, hwnd, time.monotonic())
                    elif msg == wc.WM_MOUSEMOVE and self.press_origin:
                        p = w.POINT.from_address(ptr)
                        x, y = self.press_origin
                        if abs(x - p.x) > 6 or abs(y - p.y) > 6:
                            self.press_origin = None
                            self.edge(False, None, 0, time.monotonic())
                    elif msg in (wc.WM_LBUTTONDOWN, wc.WM_RBUTTONDOWN, wc.WM_MBUTTONDOWN):
                        self.edge(False, None, 0, time.monotonic())
            except Exception:
                self.edge(False, None, 0, time.monotonic())
            return api.CallNextHookEx(None, code, w.WPARAM(msg), w.LPARAM(ptr))

        msg = w.MSG()
        api.PeekMessageW(ct.byref(msg), None, 0, 0, 0)
        hook = api.SetWindowsHookExW(14, mouse, None, 0)  # WH_MOUSE_LL
        if not hook:
            started.set()
            return
        try:
            self.listener = threading.get_native_id()
            started.set()
            while not self.closed and api.GetMessageW(ct.byref(msg), None, 0, 0) > 0:
                api.TranslateMessage(ct.byref(msg))
                api.DispatchMessageW(ct.byref(msg))
        finally:
            self.listener = 0
            api.UnhookWindowsHookEx(w.HANDLE(hook))

    def edge(self, down, point, hwnd, timestamp):
        if not self.closed:
            self.serial += 1
            self.edges.append((down, point, hwnd, timestamp))

    def _transition(self, down, point, hwnd, now):
        if down:
            if self.point:
                # A double-click may settle the same selection. A second
                # field must never inherit an unresolved first click.
                if (hwnd != self.hwnd or not point or self.down or
                        any(abs(a - b) > 4 for a, b in zip(self.point, point))):
                    self.point = None
                    raise FocusChanged()
            else:
                self.initial = self.anchor = None
                self.hwnd = hwnd
                self.point = point if hwnd else None
        elif self.down and self.point and hwnd == self.hwnd and point is not None and not any(
            abs(a-b) > 6 for a,b in zip(self.point, point)
        ):
            self.ready = now + .035
            self.until = now + .550
        else:
            self.point = self.anchor = None
        self.down = down

    def poll(self, now: float) -> Target | None:
        if self.closed or self.busy or self.accepted is not None:
            return None
        self.busy = True
        try:
            return self._poll(now)
        finally:
            self.busy = False

    def _poll(self, now):
        before = time.monotonic()
        self.missed = False
        serial = self.serial
        if self.edges or self.listener:
            while self.edges:
                self._transition(*self.edges.popleft())
            # Pin at the first GUI tick (including button-down), not after
            # focus settles. A replacement at the same pixel is not the click.
            if self.point and self.initial is None and (self.down or now <= self.until):
                point, self.point = self.point, None
                self.initial = _early_hit(point, self.hwnd)
                if self.initial is None or self.closed:
                    self.missed = True
                    return None
                self.point = point
        else:
            point = primary_press()
            if point is not None:
                if not self.down:
                    self._transition(True, point, 0 if modifiers() else point_window(point), now)
                elif self.point and any(abs(a-b)>6 for a,b in zip(self.point,point)):
                    self.point = None
            elif self.down:
                self._transition(False, self.point, self.hwnd, now)

        if self.down or self.point is None or now < self.ready:
            return None
        point, self.point = self.point, None
        if now > self.until:
            self.missed = True
            return None
        try:
            dest = clicked_target(point, self.hwnd)
        except _PendingEditor as pending:
            key, previous = pending.args
            if self.initial and key != self.initial:
                raise FocusChanged()
            if self.anchor and (key != self.anchor[0] or (previous and previous != self.anchor[1])):
                raise FocusChanged()
            if not self.closed:
                self.anchor = self.anchor or (key, previous)
                self.point = point
                self.ready = now + .025
            return None
        if self.initial or self.anchor:
            key = self.initial or self.anchor[0]
            if not dest or (not dest.provider and not dest.console):
                raise FocusChanged()
            if dest.console and not dest.provider:
                if dest.runtime != key[0]:
                    raise FocusChanged()
            elif (dest.runtime, dest.provider[0], dest.provider[2]) != key:
                raise FocusChanged()
        if self.closed:
            return None
        if self.serial != serial:
            # Keep the first hit pinned while processing edges queued by COM.
            self.point = point
            return None
        if self.initial and point_window(point) != self.hwnd:
            raise FocusChanged()
        if not dest or now + (time.monotonic() - before) > self.until:
            self.missed = True
            return None
        self.accepted = serial
        return replace(dest, click_point=point) if isinstance(dest, Target) else dest

    def current(self):
        return not self.closed and self.accepted == self.serial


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


class InputRejected(OSError):
    """SendInput reported zero events. A fresh explicit click may still be offered."""


class UncertainInput(OSError):
    """The target may already contain part or all of this dictation."""


def send(events):
    buf = events if isinstance(events, ct.Array) else (Input * len(events))(*events)
    sent = u.SendInput(len(events), buf, ct.sizeof(Input))
    if not sent:
        raise InputRejected("Windows отклонила ввод")
    if sent != len(events):
        raise UncertainInput(sent)


def shortcut():
    events = [Input(kind=1, vk=v, flags=f) for v, f in ((17, 0), (86, 0), (86, 2), (17, 2))]
    try:
        send(events)
    except UncertainInput as error:
        # SendInput inserts a serial prefix. Only complete key-ups for the
        # injected Ctrl+V pair. Never send a second paste or release other keys.
        written = error.args[0]
        if written in (1, 2, 3):
            try:
                send(events[2 if written == 2 else 3:])
            except OSError:
                pass
        raise


def unicode_input(text):
    if any(ord(c) < 32 for c in text):
        raise ValueError("Нужна вставка через буфер")
    units = memoryview(text.encode("utf-16-le")).cast("H")
    if not units:
        return
    # Prepare a single zeroed INPUT array. Interleave key-down and key-up
    # per UTF-16 code unit without creating Python objects for every event.
    buf = (Input * (2 * len(units)))()
    words = memoryview(buf).cast("B").cast("H")
    stride = ct.sizeof(Input) // words.itemsize
    words[Input.kind.offset // 2 :: stride] = array("H", [1]) * len(buf)
    for skip, flag in ((0, 4), (stride, 6)):
        words[skip + Input.scan.offset // 2 :: 2 * stride] = units
        words[skip + Input.flags.offset // 2 :: 2 * stride] = array("H", [flag]) * len(units)
    send(buf)


def modifiers():
    return any(u.GetAsyncKeyState(v) & 0x8000 for v in (16, 17, 18, 91, 92))


def _always():
    return True


def replace_multiline(expected: Target, text: str, *, valid=_always) -> bool:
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
    if modifiers() or not still_safe(expected) or not valid():
        return False
    # EM_REPLACESEL targets the selected range and supports Undo. No keystroke.
    # Do not retry on timeout, as the receiver may have taken the message.
    if not u.SendMessageTimeoutW(
        w.HWND(field), wc.EM_REPLACESEL, w.WPARAM(1), ct.c_wchar_p(lines),
        wc.SMTO_ABORTIFHUNG, 200, ct.byref(result)
    ):
        raise UncertainInput
    return True


class Paste:
    def __init__(self):
        self.pending = None
        self.timer = QTimer()
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.restore)

    def finish(self):
        """Qt timers will not run after quit. Retry only while the same copy is ours."""
        for delay in (0, 0.02, 0.04, 0.08):
            if not self.pending:
                break
            if delay:
                time.sleep(delay)
            self.restore()

    def restore(self):
        if not self.pending:
            return
        seq, old, attempts = self.pending
        self.pending = None
        self.timer.stop()

        def ours():
            number = win32clipboard.GetClipboardSequenceNumber()
            if not number:
                raise OSError("Clipboard sequence unavailable")
            return number == seq and clip.ownsClipboard()

        try:
            clip = QGuiApplication.clipboard()
            if not ours():
                return  # A newer copy always wins, including one made by SayGoose.
            if old.formats():
                # Qt takes ownership. Keep an independent snapshot for a busy
                # clipboard even if Qt discards the replacement synchronously.
                copy = QMimeData()
                for fmt in old.formats():
                    copy.setData(fmt, old.data(fmt))
                if not ours():
                    return
                clip.setMimeData(copy)
            else:
                clip.clear()
            if not ours():
                return
        except (OSError, RuntimeError, win32api.error):
            # A transient restore error must not mask a partial SendInput.
            pass
        if attempts < 3 and not self.pending:
            self.pending = (seq, old, attempts + 1)
            self.timer.start(70 * (2 ** attempts))

    def insert(self, expected, text, *, private=False, valid=_always):
        if not text or "\0" in text or not still_safe(expected) or modifiers() or not valid():
            return False
        if expected.console or private:
            # Private sessions also use single-line input to avoid clipboard history.
            # Line breaks can execute a command. Tabs and escape/control
            # characters can also trigger actions in interactive shells.
            line = re.sub(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]+", " ", text).strip()
            if not line or modifiers() or not still_safe(expected) or not valid():
                return False
            unicode_input(line)
            return True
        if len(text) < 512 and all(ord(c) >= 32 for c in text):
            # Several Chromium editors can share a single HWND. Recheck the UIA
            # identity as well as modifiers just before sending.
            if focus() != expected.identity or not still_safe(expected) or modifiers() or not valid():
                return False
            unicode_input(text)
            return True
        # A previous clipboard paste must finish restoring before another
        # clipboard write. Direct Unicode and private input never need a write.
        if self.pending:
            self.restore()
            if self.pending or modifiers() or not still_safe(expected) or not valid():
                return False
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
                fmt not in ("text/plain", "text/html", "text/rtf",
                            'application/x-qt-windows-mime;value="HTML Format"')
                for fmt in formats
            )
        )
        if not unsupported:
            for fmt in formats:
                content = data.data(fmt)
                if not content:
                    unsupported = True
                    break
                old.setData(fmt, content)
        if unsupported or not seq or seq != win32clipboard.GetClipboardSequenceNumber():
            if any(ord(c) < 32 for c in text):
                return replace_multiline(expected, text, valid=valid)
            if not still_safe(expected) or modifiers() or not valid():
                return False
            unicode_input(text)
            return True
        if (not still_safe(expected) or modifiers()
                or seq != win32clipboard.GetClipboardSequenceNumber() or not valid()):
            return False
        def confirmed(number):
            # setText has no success result. Ownership alone is not proof of
            # a write if the previous copy was also made by SayGoose.
            if not number or number == seq or not clip.ownsClipboard():
                return False
            current = clip.mimeData(QClipboard.Mode.Clipboard)
            return (current is not None and current.text() == text
                    and list(current.formats()) == ["text/plain"]
                    and number == win32clipboard.GetClipboardSequenceNumber()
                    and clip.ownsClipboard())

        ours = 0
        try:
            clip.setText(text)
            ours = win32clipboard.GetClipboardSequenceNumber()
            written = confirmed(ours)
        except (OSError, RuntimeError, win32api.error):
            written = False
        if not written:
            # Qt may have committed the copy before the verification failed.
            # Retry reads only to restore a proven write. Never paste on this path.
            try:
                retry = win32clipboard.GetClipboardSequenceNumber()
                if (not ours or ours == retry) and confirmed(retry) and not self.pending:
                    self.pending = (retry, old, 0)
                    self.restore()
            except (OSError, RuntimeError, win32api.error):
                pass  # Leave a potentially newer user copy intact.
            return False
        self.pending = (ours, old, 0)
        try:
            if (
                not still_safe(expected)
                or modifiers()
                or not clip.ownsClipboard()
                or ours != win32clipboard.GetClipboardSequenceNumber()
                or not valid()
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


def _cancel_while_held(keys, mask=None, *, action="hold"):
    """RegisterHotKey matches an exact modifier set. Extra held modifiers hide Esc."""
    registered = getattr(keys, "registered", None)
    if not isinstance(registered, dict) or "cancel" not in registered:
        return False
    hold, trigger = keys.bindings[action]
    required, vk = keys.bindings["cancel"]
    if not vk or vk == trigger or not u.GetAsyncKeyState(vk) & 0x8000:
        return False
    if mask is None:
        mask = keys.modifier_mask()
    if action == "repeat":
        # The trigger may already be up, with only some modifiers remaining.
        return mask & required == required and not mask & ~(hold | required)
    return mask == hold | required


class Hotkeys(QAbstractNativeEventFilter):
    names = ["hold", "toggle", "repeat", "cancel"]

    def __init__(self, callback):
        super().__init__()
        self.callback = callback
        self.suspended = False
        self.asleep = self.locked = self.disconnected = False
        self.session_hwnd = None
        self.power_changed = None
        self.hold_committed = None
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
        try:
            bindings = {k: parse(cfg[k]) for k in self.names}
        except ValueError:
            raise ValueError(
                "Invalid shortcut. Choose another in Settings." if english
                else "Неверное сочетание клавиш. Измените его в настройках."
            ) from None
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
        if (previous and self.pairs.get(previous) == "hold"
                and _cancel_while_held(self, mask)):
            self.pair_blocked = True
            self.pair_down = 0
            self.callback("cancel")
            return
        # After the gesture is committed only modifiers and the assigned cancel
        # key are checked. Navigation must not interrupt a sustained hold.
        if (previous and self.pairs.get(previous) == "hold"
                and getattr(self, "hold_committed", None) and self.hold_committed()):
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
        if _cancel_while_held(self):
            self.watch.stop()
            self.callback("cancel")
            return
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

    def watch_session(self, widget):
        if self.session_hwnd or QGuiApplication.platformName() != "windows":
            return
        hwnd = int(widget.winId())
        try:
            api = ct.WinDLL("wtsapi32")
            if api.WTSRegisterSessionNotification(w.HWND(hwnd), 0):  # Current session only.
                self.session_hwnd = hwnd
                self.session_api = api
        except (OSError, AttributeError):
            pass  # Power events remain available without Terminal Services.

    def unwatch_session(self):
        if self.session_hwnd:
            self.session_api.WTSUnRegisterSessionNotification(w.HWND(self.session_hwnd))
            self.session_hwnd = None

    def sync_power(self):
        # A resume event is not an unlock. Ignore duplicate broadcasts.
        blocked = self.asleep or self.locked or self.disconnected
        if blocked == self.suspended:
            return
        self.suspended = blocked
        self.watch.stop()
        self.pair_down = 0
        mask = 0 if blocked else self.modifier_mask()
        self.pair_blocked = blocked or mask.bit_count() >= 2
        self.solo_state = (None, 0, 0, 0) if blocked or mask else None
        if self.power_changed:
            self.power_changed(blocked)

    def nativeEventFilter(self, event, message):
        msg = w.MSG.from_address(int(message))
        if msg.message == 0x218 and msg.wParam in (4, 7, 0x12):  # WM_POWERBROADCAST
            self.asleep = msg.wParam == 4
            self.sync_power()
            return False, 0
        if msg.message == 0x2B1 and self.session_hwnd and msg.hWnd == self.session_hwnd:
            # WM_WTSSESSION_CHANGE: lock/unlock, local and remote connect/disconnect.
            if msg.wParam in (7, 8):
                self.locked = msg.wParam == 7
            elif msg.wParam in (1, 2, 3, 4):
                self.disconnected = msg.wParam in (2, 4)
            self.sync_power()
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
    """Update only a recognized entry. Return a compensating action for a failed commit."""
    import channel

    path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    name = "FlowVoice"
    exe = Path(sys.executable).with_name("pythonw.exe")
    command = f'"{exe}" "{channel.BASE / "main.py"}" --tray'
    known = {
        command.casefold(),
        f'"{channel.BASE / "Flow.exe"}" --tray'.casefold(),
        f'"{channel.BASE / ".tools/py/pythonw.exe"}" "{channel.BASE / "main.py"}" --tray'.casefold(),
    }

    def get(reg):
        try:
            return winreg.QueryValueEx(reg, name)
        except FileNotFoundError:
            return None

    def put(reg, entry):
        if entry is None:
            winreg.DeleteValue(reg, name)
        else:
            winreg.SetValueEx(reg, name, 0, entry[1], entry[0])

    def open_run():
        return winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE
        )

    try:
        handle = open_run()
    except FileNotFoundError:
        if not enabled:
            return None
        handle = winreg.CreateKey(winreg.HKEY_CURRENT_USER, path)
    new = (command, winreg.REG_SZ) if enabled else None
    with handle as reg:
        old = get(reg)
        if old is not None and (
            old[1] != winreg.REG_SZ or not isinstance(old[0], str)
            or old[0].strip().casefold() not in known
        ):
            raise FileExistsError("Unrecognized startup entry")
        if old == new:
            return None
        put(reg, new)

    def restore():
        with open_run() as reg:
            if get(reg) != new:
                raise OSError("Startup preference changed elsewhere")
            put(reg, old)

    return restore
