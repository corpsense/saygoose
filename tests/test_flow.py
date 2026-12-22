import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx2 as http
import numpy as np

import audio
import cloud
import editing
import native
from benchmark import distance, norm
from speech import reviewed_text, split_at_pause
from storage import DEFAULTS, Store


class DeliverySafety(unittest.TestCase):
    def test_slow_recognition_does_not_spend_modifier_grace_period(self):
        from unittest.mock import Mock
        from main import Flow
        from pipeline import Session

        session = Session("hold", DEFAULTS.copy(), [], [])
        session.target = native.Target((100, 101, 90), (42, 101, 4), "chrome")
        session.capture.released = time.perf_counter() - 8
        window = Mock(active=session)
        window.store.cfg = DEFAULTS.copy()
        with patch.object(native, "modifiers", return_value=True), patch("main.QTimer") as timer:
            Flow.done(window, session, {"text": "Test", "fallback": False})
            timer.singleShot.assert_called_once()
            window.check_window.assert_not_called()
            window.deliver.assert_not_called()
            self.assertIs(window.active, session)

    def test_temporary_uia_failure_does_not_disarm_same_field(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from main import Flow

        field = native.Target((100, 101, 90), (42, 101, 4), "chrome")
        session = SimpleNamespace(target=field, focus_lost=False)
        owner = SimpleNamespace(active=session, focus_guard=Mock())
        with (
            patch.object(native, "focus", return_value=field.identity),
            patch.object(native, "target", side_effect=[OSError(), field]),
        ):
            Flow.check_window(owner)
            Flow.check_window(owner)
            self.assertFalse(session.focus_lost)
            owner.focus_guard.stop.assert_not_called()

    def test_empty_provider_snapshot_is_distinct_from_a_protected_control(self):
        from unittest.mock import Mock

        auto = Mock()
        node = auto.GetFocusedElement.return_value
        node.GetRuntimeId.return_value = (42, 102, 4)
        node.CurrentHasKeyboardFocus = False
        with (
            patch.object(native, "automation", auto),
            patch.object(native, "focus", return_value=(101, 102, 90)),
            patch.object(native.win32gui, "GetClassName", return_value="Chrome_WidgetWin_1"),
        ):
            with self.assertRaises(native.FocusUnavailable):
                native.target(probe=True)
            node.CurrentHasKeyboardFocus = True
            node.CurrentIsPassword = True
            self.assertIsNone(native.target(probe=True))

    def test_delayed_lookup_is_bound_to_original_window_and_session(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from main import Flow

        ids = (100, 101, 90)
        session = SimpleNamespace(practice=False, cfg={"context": False}, target=None,
                                  destination_ready=Mock())
        owner = SimpleNamespace(active=session, watch_click=Mock())
        with (
            patch.object(native, "focus", return_value=(102, 105, 91)),
            patch.object(native, "target") as lookup,
        ):
            Flow.resolve_field(owner, session, ids, 1)
            owner.watch_click.assert_not_called()
            self.assertTrue(session.focus_lost)
            self.assertIsNone(session.target)
            owner.active = None
            Flow.resolve_field(owner, session, ids, 1)
            lookup.assert_not_called()
            session.destination_ready.set.assert_called_once()

    def test_context_alias_is_not_field_identity(self):
        field = native.Target((100, 101, 90), (42, 101, 4), "chatgpt")
        same = native.Target(field.identity, field.runtime, "chrome")
        with patch.object(native, "target", return_value=same):
            self.assertTrue(native.still_safe(field))

    def test_hit_test_requires_clicked_field_or_its_text_child(self):
        from unittest.mock import Mock

        field = native.Target((100, 101, 90), (42, 101, 4), "", provider=(90, 101, ""))
        auto = Mock()
        node = auto.ElementFromPoint.return_value
        node.GetRuntimeId.return_value = (42, 101, 7)
        node.CurrentIsPassword = False
        node.CurrentControlType = native.uia.UIA_TextControlTypeId
        parent = auto.RawViewWalker.GetParentElement.return_value
        parent.CurrentIsPassword = False
        parent.CurrentNativeWindowHandle = 101
        parent.CurrentProcessId = 90
        parent.GetRuntimeId.return_value = field.runtime
        with (
            patch.object(native, "target", return_value=field),
            patch.object(native, "automation", auto),
            patch.object(native, "point_window", return_value=100),
            patch.object(native.win32gui, "GetAncestor", return_value=100),
        ):
            self.assertEqual(native.clicked_target((50, 50), 100), field)
            node.CurrentIsPassword = True
            with self.assertRaises(native.PasswordField):
                native.clicked_target((50, 50), 100)
            node.CurrentIsPassword = False
            node.CurrentControlType = native.uia.UIA_ButtonControlTypeId
            self.assertIsNone(native.clicked_target((50, 50), 100))
            self.assertIsNone(native.clicked_target((50, 50), 999))

    def test_only_a_fresh_click_triggers_selection(self):
        with (
            patch.object(native, "primary_press", side_effect=[
                (1, 1), None, (2, 2), (25, 30), None, (5, 6), None, None, None,
            ]),
            patch.object(native, "point_window", return_value=100),
            patch.object(native, "modifiers", return_value=False),
            patch.object(native, "clicked_target", return_value="selected") as hit,
        ):
            click = native.FieldClick()
            for now in range(6):
                self.assertIsNone(click.poll(now))
            hit.assert_not_called()
            self.assertEqual(click.poll(5.06), "selected")
            self.assertIsNone(click.poll(7))
            hit.assert_called_once_with((5, 6), 100)


class TargetBinding(unittest.TestCase):
    """Two consistent identities are required. No foreground or field text access."""

    def setUp(self):
        from types import SimpleNamespace as Node

        self.ids = (100, 101, 90)
        self.kind = "Edit"
        self.host = Node(CurrentNativeWindowHandle=101, CurrentIsPassword=False, parent=None)
        self.node = Node(
            CurrentProcessId=90, CurrentAutomationId="entry", CurrentNativeWindowHandle=101,
            CurrentHasKeyboardFocus=True, CurrentIsEnabled=True, CurrentIsPassword=False,
            CurrentControlType=native.uia.UIA_EditControlTypeId,
            GetRuntimeId=lambda: (3, 5), GetCurrentPropertyValue=lambda k: False,
            parent=self.host,
        )
        self.hit = self.direct = self.node
        ui = Node(
            GetFocusedElement=lambda: self.node, ElementFromHandle=lambda h: self.direct,
            ElementFromPoint=lambda pt: self.hit, RawViewWalker=Node(GetParentElement=lambda n: n.parent),
        )
        gui = Node(GetAncestor=lambda h, k: 100, IsChild=lambda a, b: (a, b) == (100, 101),
                   GetClassName=lambda h: self.kind if h == 101 else "Window", GetWindowLong=lambda h, k: 0)
        self.enterContext(patch.object(native, "os", Node(getpid=lambda: 400)))
        self.enterContext(patch.object(native, "win32gui", gui))
        self.enterContext(patch.object(native, "win32process", Node(GetWindowThreadProcessId=lambda h: (1, 90))))
        self.enterContext(patch.object(native, "automation", ui))
        self.enterContext(patch.object(native, "point_window", return_value=100))
        self.enterContext(patch.object(native, "focus", lambda: self.ids))

    def browser_root(self, depth=2):
        """Win32 focus is the outer widget. UIA reports its child renderer."""
        from types import SimpleNamespace as Node
        self.ids = (100, 100, 90)
        self.node.CurrentNativeWindowHandle = 0
        self.node.CurrentFrameworkId = "Chrome"
        self.host.parent = Node(CurrentNativeWindowHandle=100, CurrentIsPassword=False, parent=None)
        for _ in range(depth):
            self.node.parent = Node(CurrentNativeWindowHandle=0, CurrentIsPassword=False,
                                    parent=self.node.parent)
        gui = native.win32gui
        gui.GetClassName = lambda h: "Chrome_WidgetWin_1" if h == 100 else "Chrome_RenderWidgetHostHWND"
        gui.IsWindowVisible = lambda h: h == 101

    def test_browser_widget_focus_binds_only_its_renderer(self):
        for depth in (2, 45):
            with self.subTest(depth=depth):
                self.browser_root(depth)
                selected = native.target(probe=True, reject_password=True)
                self.assertEqual(selected.provider, (90, 101, "entry"))
                self.assertEqual(native.clicked_target((1, 1), 100), selected)
                self.assertTrue(native.still_safe(selected))
                self.node.GetRuntimeId = lambda: (3, 6)
                self.assertFalse(native.still_safe(selected))
                self.node.GetRuntimeId = lambda: (3, 5)
                self.host.CurrentNativeWindowHandle = 999
                self.assertFalse(native.still_safe(selected))
                self.host.CurrentNativeWindowHandle = 101

    def test_descendant_requires_visible_related_host_and_complete_binding(self):
        self.browser_root()
        gui = native.win32gui
        self.assertIsNotNone(native.target())
        with patch.object(gui, "IsWindowVisible", return_value=False):
            self.assertIsNone(native.target())
        with patch.object(native.win32process, "GetWindowThreadProcessId", return_value=(1, 404)):
            self.assertIsNone(native.target())
        with patch.object(gui, "GetAncestor", side_effect=lambda h, k: 100 if h == 100 else 404):
            self.assertIsNone(native.target())
        self.host.parent.CurrentIsPassword = True
        with self.assertRaises(native.PasswordField):
            native.target(probe=True, reject_password=True)
        self.host.parent = None
        self.assertIsNone(native.target())

    def test_deep_password_is_checked_before_authorizing_input(self):
        self.browser_root(40)
        self.host.CurrentIsPassword = True
        with self.assertRaises(native.PasswordField):
            native.target(probe=True, reject_password=True)
        self.assertIsNone(native.target())

    def test_switch_during_snapshot_is_definite_loss(self):
        with patch.object(native, "focus", side_effect=[self.ids, (200, 201, 202)]):
            with self.assertRaises(native.FocusChanged):
                native.target(probe=True)

    def test_generic_child_window_cannot_impersonate_renderer(self):
        self.browser_root()
        gui = native.win32gui
        for pid in (90, 404):
            with self.subTest(pid=pid):
                self.node.CurrentProcessId = pid
                with (patch.object(gui, "GetClassName", side_effect=lambda h: "Edit" if h == 101 else "Window"),
                      patch.object(native.win32process, "GetWindowThreadProcessId", return_value=(1, pid))):
                    self.assertIsNone(native.target())
                with patch.object(native.win32process, "GetWindowThreadProcessId", return_value=(1, pid)):
                    self.assertEqual(native.target() is not None, pid == 90)
        self.node.CurrentProcessId = 90
        self.node.CurrentFrameworkId = "Win32"
        self.assertIsNone(native.target())

    def test_embedded_terminal_keeps_verified_editor_and_single_line(self):
        self.browser_root()
        self.node.CurrentClassName = "xterm-helper-textarea"
        selected = native.target(probe=True, reject_password=True)
        self.assertTrue(selected.console)
        self.assertTrue(selected.check_parent)
        self.assertEqual(native.clicked_target((1, 1), 100), selected)
        with (patch.object(native, "modifiers", return_value=False),
              patch.object(native, "unicode_input") as send):
            self.assertTrue(native.Paste().insert(selected, "one\r\ntwo\tthree"))
            send.assert_called_once_with("one two three")
        self.node.CurrentClassName = "message"
        self.assertFalse(native.still_safe(selected))
        self.assertFalse(native.target().console)

    def test_native_must_match_control_and_process(self):
        for self.kind in ("Edit", "RichEdit50W"):
            for handle, pid, ok in ((101, 90, True), (102, 90, False), (101, 91, False)):
                self.node.CurrentNativeWindowHandle, self.node.CurrentProcessId = handle, pid
                with self.subTest(self.kind, handle=handle, pid=pid):
                    self.assertEqual(native.target() is not None, ok)

    def test_password_via_handle(self):
        from types import SimpleNamespace
        self.direct = SimpleNamespace(CurrentIsPassword=True)
        for self.kind in ("Edit", "RichEdit50W"):
            with self.assertRaises(native.PasswordField):
                native.target(probe=True, reject_password=True)
            self.assertIsNone(native.target())

    def test_foreign_renderer_needs_a_bound_host_and_stable_provider(self):
        self.kind = "Chrome_RenderWidgetHostHWND"
        self.node.CurrentProcessId = 702
        self.node.CurrentNativeWindowHandle = 0
        dest = native.target(probe=True)
        self.assertIsNotNone(dest)
        self.assertTrue(native.still_safe(dest))
        self.node.CurrentAutomationId = "different"
        self.assertFalse(native.still_safe(dest))
        self.node.CurrentAutomationId = "entry"
        self.node.CurrentProcessId = 703
        self.assertFalse(native.still_safe(dest))
        self.host.CurrentNativeWindowHandle = 102
        self.assertIsNone(native.target())

    def test_noneditable_password_child_does_not_arm_waiting(self):
        self.kind = "Chrome_RenderWidgetHostHWND"
        self.node.CurrentControlType = native.uia.UIA_TextControlTypeId
        self.host.CurrentIsPassword = True
        for self.node.CurrentNativeWindowHandle in (0, 101):
            with self.assertRaises(native.PasswordField):
                native.target(probe=True, reject_password=True)

    def test_password_above_embedded_browser_handle(self):
        from types import SimpleNamespace as Node
        self.kind = "Chrome_RenderWidgetHostHWND"
        self.node.CurrentNativeWindowHandle = 0
        self.host.parent = Node(CurrentNativeWindowHandle=0, CurrentIsPassword=False,
                                parent=Node(CurrentNativeWindowHandle=100, CurrentIsPassword=False))
        target = native.target(probe=True)
        self.assertEqual(target.provider, (90, 101, "entry"))
        self.host.parent.CurrentIsPassword = True
        with self.assertRaises(native.PasswordField):
            native.target(probe=True, reject_password=True)
        self.assertFalse(native.still_safe(target))
        self.assertIsNone(native.target())

    def test_nested_password_in_hit_tree_with_same_runtime(self):
        from types import SimpleNamespace as Node
        self.kind = "Chrome_RenderWidgetHostHWND"
        self.node.CurrentNativeWindowHandle = 0
        self.hit = Node(**vars(self.node))
        self.hit.parent = Node(CurrentNativeWindowHandle=101, CurrentIsPassword=False,
                               parent=Node(CurrentNativeWindowHandle=0, CurrentIsPassword=True))
        self.assertIsNotNone(native.target(probe=True))
        with self.assertRaises(native.PasswordField):
            native.clicked_target((1, 1), 100)

    def test_bound_provider_cycle_cannot_authorize_insertion(self):
        self.kind = "Chrome_RenderWidgetHostHWND"
        self.node.CurrentNativeWindowHandle = 0
        self.host.parent = self.host
        self.assertIsNone(native.target())

    def test_click_on_password_with_button_focused(self):
        from types import SimpleNamespace
        self.kind = "Button"
        self.node.CurrentControlType = native.uia.UIA_ButtonControlTypeId
        self.hit = SimpleNamespace(CurrentIsPassword=True)
        with self.assertRaises(native.PasswordField):
            native.clicked_target((1, 1), 100)

    def test_failing_second_snapshot_is_not_a_blank_destination(self):
        self.ids = None
        with self.assertRaises(native.FocusUnavailable):
            native.target(probe=True)
        self.assertIsNone(native.target())

    def test_one_click_cannot_be_reused_after_popup_changes(self):
        with (
            patch.object(native, "primary_press", side_effect=[None, (1, 2), None, None, None]),
            patch.object(native, "modifiers", return_value=False),
            patch.object(native, "clicked_target", side_effect=[None, "other"]) as check,
        ):
            click = native.FieldClick()
            for now in (1, 1.01, 1.06, 1.15):
                self.assertIsNone(click.poll(now))
            check.assert_called_once_with((1, 2), 100)


class FieldSelection(unittest.TestCase):
    def test_windows_controls(self):
        # Query only hidden test controls owned by this thread. They never take
        # foreground focus. Provide that bit separately to test the field policy.
        import win32api
        import win32con as wc
        import win32gui

        auto = native.CreateObject(native.uia.CUIAutomation, interface=native.uia.IUIAutomation)

        class Focused:
            CurrentHasKeyboardFocus = True

            def __init__(self, control):
                self.control = control

            def __getattr__(self, key):
                return getattr(self.control, key)

        for cls, flags, expected in [
            ("EDIT", 0, True),
            ("EDIT", wc.ES_READONLY, False),
            ("EDIT", wc.ES_PASSWORD, False),
            ("BUTTON", 0, False),
        ]:
            with self.subTest(cls=cls, flags=flags):
                hwnd = win32gui.CreateWindowEx(
                    0,
                    cls,
                    "",
                    wc.WS_POPUP | flags,
                    0,
                    0,
                    120,
                    25,
                    0,
                    0,
                    win32api.GetModuleHandle(None),
                    None,
                )
                try:
                    e = auto.ElementFromHandle(hwnd)
                    self.assertFalse(native.editable(e))
                    self.assertEqual(native.editable(Focused(e)), expected)
                finally:
                    win32gui.DestroyWindow(hwnd)

    def test_chromium_group_requires_edit_pattern_and_writable_range(self):
        from unittest.mock import MagicMock

        element = MagicMock(
            CurrentHasKeyboardFocus=True,
            CurrentIsPassword=False,
            CurrentIsEnabled=True,
            CurrentControlType=native.uia.UIA_GroupControlTypeId,
            CurrentFrameworkId="Chrome",
        )
        patterns = {native.uia.UIA_IsTextPatternAvailablePropertyId}
        element.GetCurrentPropertyValue.side_effect = patterns.__contains__
        doc = element.GetCurrentPattern.return_value.QueryInterface.return_value.DocumentRange
        doc.GetAttributeValue.return_value = False
        self.assertFalse(native.editable(element))
        patterns.add(native.uia.UIA_IsTextEditPatternAvailablePropertyId)
        self.assertTrue(native.editable(element))
        for value in (True, None, object()):
            doc.GetAttributeValue.return_value = value
            self.assertFalse(native.editable(element))
        doc.GetAttributeValue.return_value = False
        element.CurrentIsPassword = True
        self.assertFalse(native.editable(element))
        element.CurrentIsPassword = False
        element.CurrentFrameworkId = "Other"
        self.assertFalse(native.editable(element))

    def test_text_range_and_unknown_document(self):
        from unittest.mock import MagicMock

        element = MagicMock(
            CurrentHasKeyboardFocus=True,
            CurrentIsPassword=False,
            CurrentIsEnabled=True,
            CurrentControlType=native.uia.UIA_DocumentControlTypeId,
        )
        element.GetCurrentPropertyValue.return_value = False
        self.assertFalse(native.editable(element))
        element.GetCurrentPropertyValue.side_effect = lambda p: (
            p == native.uia.UIA_IsTextPatternAvailablePropertyId
        )
        document = element.GetCurrentPattern.return_value.QueryInterface.return_value.DocumentRange
        for readonly in (True, False):
            document.GetAttributeValue.return_value = readonly
            self.assertEqual(native.editable(element), not readonly)
        element.CurrentHasKeyboardFocus = False
        self.assertFalse(native.editable(element))


class ConsoleInput(unittest.TestCase):
    def terminal(self, host, field, kind, runtime, *, password=False, enabled=True, active=True):
        from types import SimpleNamespace
        from unittest.mock import Mock

        element = SimpleNamespace(
            CurrentControlType=kind,
            CurrentClassName=field,
            CurrentIsPassword=password,
            CurrentIsEnabled=enabled,
            CurrentHasKeyboardFocus=active,
            CurrentProcessId=91,
            GetRuntimeId=lambda: runtime,
        )
        automation = Mock()
        automation.GetFocusedElement.return_value = element
        classic = host == "ConsoleWindowClass"
        ids = (101, 101 if classic else 102, 90 if classic else 91)
        with (
            patch.object(native, "focus", return_value=ids),
            patch.object(native, "automation", automation),
            patch.object(
                native.win32gui,
                "GetClassName",
                side_effect=lambda h: (
                    host if h == 101 else "Windows.UI.Input.InputSite.WindowClass"
                ),
            ),
        ):
            return native.target()

    def test_terminal_surface_and_pane_identity(self):
        def pane(index, **kwargs):
            return self.terminal(
                "CASCADIA_HOSTING_WINDOW_CLASS",
                "TermControl",
                native.uia.UIA_TextControlTypeId,
                (42, 102, 4, index),
                **kwargs,
            )

        first = pane(7)
        self.assertIsNotNone(first)
        self.assertNotEqual(first, pane(8))
        self.assertFalse(first.app)
        self.assertIsNone(pane(7, password=True))
        self.assertIsNone(pane(7, enabled=False))
        self.assertIsNone(pane(7, active=False))

    def test_terminal_host_rejects_other_text(self):
        for host, field, handle in [
            ("Chrome_WidgetWin_1", "TermControl", 102),
            ("CASCADIA_HOSTING_WINDOW_CLASS", "TextBlock", 102),
            ("CASCADIA_HOSTING_WINDOW_CLASS", "TermControl", 103),
        ]:
            self.assertIsNone(
                self.terminal(host, field, native.uia.UIA_TextControlTypeId, (42, handle, 4, 8))
            )

    def test_classic_console_focused_window_resolves_only_its_focused_document(self):
        from unittest.mock import Mock
        ui = native.uia
        root = Mock(CurrentNativeWindowHandle=101, CurrentClassName="ConsoleWindowClass",
                    CurrentControlType=ui.UIA_WindowControlTypeId, CurrentHasKeyboardFocus=True,
                    CurrentIsEnabled=True, CurrentIsPassword=False)
        root.GetRuntimeId.return_value = (42, 101)
        doc = root.FindFirst.return_value
        doc.CurrentControlType = ui.UIA_DocumentControlTypeId
        doc.CurrentHasKeyboardFocus = doc.CurrentIsEnabled = True
        doc.CurrentIsPassword = False
        doc.GetRuntimeId.return_value = (42, 101, 4, -1)
        auto = Mock()
        auto.GetFocusedElement.return_value = root
        auto.ElementFromPoint.return_value = doc
        with (patch.object(native, "automation", auto),
              patch.object(native, "focus", return_value=(101, 101, 90)),
              patch.object(native, "point_window", return_value=101),
              patch.object(native.win32gui, "GetClassName", return_value="ConsoleWindowClass")):
            dest = native.target(probe=True, reject_password=True)
            self.assertTrue(dest.console)
            self.assertEqual(dest.runtime, (42, 101, 4, -1))
            self.assertEqual(native.clicked_target((1, 1), 101), dest)
            auto.GetFocusedElement.return_value = doc
            self.assertTrue(native.still_safe(dest))
            auto.GetFocusedElement.return_value = root
            for obj, attr, value in ((root, "CurrentNativeWindowHandle", 102),
                                     (root, "CurrentIsEnabled", False),
                                     (doc, "CurrentHasKeyboardFocus", False),
                                     (doc, "CurrentIsPassword", True)):
                with self.subTest(attr=attr), patch.object(obj, attr, value):
                    self.assertIsNone(native.target())
            with patch.object(doc, "CurrentIsPassword", True), self.assertRaises(native.PasswordField):
                native.target(probe=True, reject_password=True)
            doc.GetRuntimeId.return_value = (42, 102, 4, -1)
            self.assertIsNone(native.target())

    def test_classic_console_focus_without_child_handle(self):
        with (
            patch.object(native.win32gui, "GetForegroundWindow", return_value=101),
            patch.object(native.win32process, "GetWindowThreadProcessId", return_value=(90, 91)),
            patch.object(native.u, "GetGUIThreadInfo", return_value=1),
            patch.object(native.win32gui, "GetClassName", return_value="ConsoleWindowClass"),
        ):
            self.assertEqual(native.focus(), (101, 101, 91))

    def test_tab_switch_disarms_pending_delivery(self):
        from types import SimpleNamespace
        from unittest.mock import Mock

        from main import Flow

        ids = (101, 102, 91)
        first = native.Target(ids, (42, 102, 4, 6), "", True)
        second = native.Target(ids, (42, 102, 4, 7), "", True)
        pending = SimpleNamespace(target=first, focus_lost=False)
        window = SimpleNamespace(active=pending, focus_guard=Mock())
        with (
            patch.object(native, "focus", return_value=ids),
            patch.object(native, "target", return_value=second) as selected,
        ):
            Flow.check_window(window)
            selected.return_value = first
            self.assertTrue(pending.focus_lost)

    def test_return_to_original_field_does_not_rearm_paste(self):
        from types import SimpleNamespace
        from unittest.mock import Mock

        from main import Flow

        ids = (101, 102, 91)
        first = native.Target(ids, (42, 102, 4), "")
        other = native.Target(ids, (42, 102, 5), "")
        session = SimpleNamespace(target=first, focus_lost=False)
        owner = SimpleNamespace(active=session, focus_guard=Mock())
        with (
            patch.object(native, "focus", return_value=ids),
            patch.object(native, "target", return_value=other) as selected,
        ):
            Flow.check_window(owner)
            selected.return_value = first
            Flow.check_window(owner)
            self.assertTrue(session.focus_lost)
            owner.focus_guard.stop.assert_called_once()

    def test_restore_cannot_redirect_quick_unicode_input(self):
        from unittest.mock import Mock

        field = native.Target((1, 2, 3), (42, 2, 5), "")
        with (
            patch.object(native, "modifiers", return_value=False),
            patch.object(native, "focus", return_value=field.identity),
            patch.object(native, "still_safe", side_effect=[True, False]),
            patch.object(native, "unicode_input") as direct,
        ):
            self.assertFalse(native.Paste.insert(Mock(), field, "single"))
            direct.assert_not_called()

    def test_clipboard_taken_over_before_shortcut(self):
        from unittest.mock import Mock

        from PySide6.QtCore import QMimeData

        field = native.Target((1, 2, 3), (42, 2, 5), "")
        clipboard = Mock()
        item = QMimeData()
        item.setText("before")
        clipboard.mimeData.return_value = item
        clipboard.ownsClipboard.side_effect = [True, False, False]
        paste = native.Paste.__new__(native.Paste)
        paste.pending = None
        paste.timer = Mock()
        with (
            patch.object(native, "modifiers", return_value=False),
            patch.object(native, "focus", return_value=field.identity),
            patch.object(native, "still_safe", return_value=True),
            patch.object(native, "QGuiApplication") as app,
            patch.object(native, "shortcut") as shortcut,
            patch.object(native.win32clipboard, "GetClipboardSequenceNumber", return_value=5),
        ):
            app.clipboard.return_value = clipboard
            self.assertFalse(paste.insert(field, "two\nlines"))
            self.assertIsNone(paste.pending)
            shortcut.assert_not_called()
            clipboard.setMimeData.assert_not_called()

    def test_classic_edit_insertion(self):
        import win32api
        import win32con as wc
        import win32gui

        editable = wc.ES_MULTILINE | wc.ES_AUTOVSCROLL
        for style, allowed in [
            (editable, True),
            (wc.ES_MULTILINE, False),
            (editable | wc.ES_READONLY, False),
            (editable | wc.ES_PASSWORD, False),
            (0, False),
        ]:
            with self.subTest(style=style):
                hwnd = win32gui.CreateWindowEx(
                    0, "EDIT", "abc", wc.WS_POPUP | style, 0, 0, 220, 100,
                    0, 0, win32api.GetModuleHandle(None), None,
                )
                try:
                    win32gui.SendMessage(hwnd, wc.EM_SETSEL, 1, 2)
                    field = native.Target((hwnd, hwnd, 1), (42, hwnd), "")
                    with (
                        patch.object(native, "still_safe", return_value=True),
                        patch.object(native, "modifiers", return_value=False),
                    ):
                        win32gui.SendMessage(hwnd, wc.EM_LIMITTEXT, 4, 0)
                        self.assertFalse(native.replace_multiline(field, "ё\nx"))
                        win32gui.SendMessage(hwnd, wc.EM_LIMITTEXT, 100, 0)
                        self.assertEqual(native.replace_multiline(field, "ё\nx"), allowed)
                    self.assertEqual(win32gui.GetWindowText(hwnd), "aё\r\nxc" if allowed else "abc")
                    if allowed:
                        win32gui.SendMessage(hwnd, wc.EM_UNDO, 0, 0)
                        self.assertEqual(win32gui.GetWindowText(hwnd), "abc")
                finally:
                    win32gui.DestroyWindow(hwnd)

    def test_classic_console_requires_its_focused_document(self):
        def console(hwnd, **flags):
            return self.terminal(
                "ConsoleWindowClass",
                "",
                native.uia.UIA_DocumentControlTypeId,
                (42, hwnd, 4, -1),
                **flags,
            )

        self.assertTrue(console(101).console)
        self.assertIsNone(console(102))
        self.assertIsNone(console(101, password=True))
        self.assertIsNone(console(101, active=False))

    def test_multiline_terminal_input_stays_on_one_line(self):
        from unittest.mock import Mock

        expected = self.terminal(
            "CASCADIA_HOSTING_WINDOW_CLASS",
            "TermControl",
            native.uia.UIA_TextControlTypeId,
            (42, 102, 4, 7),
        )
        self.assertIsNotNone(expected)
        with (
            patch.object(native, "target", return_value=expected) as selected,
            patch.object(native, "focus", return_value=expected.identity),
            patch.object(native, "modifiers", return_value=False),
            patch.object(native, "unicode_input") as direct,
        ):
            self.assertTrue(
                native.Paste.insert(Mock(), expected, "Привет\r\nFlow\tEnglish\x1b\x03test\u2028OK")
            )
            direct.assert_called_once_with("Привет Flow English test OK")
            selected.return_value = None
            self.assertFalse(native.Paste.insert(Mock(), expected, "Lost focus"))
            self.assertEqual(direct.call_count, 1)


class LocalRepairs(unittest.TestCase):
    def test_literal_dictionary_spelling(self):
        terms = [
            {"phrase": "студия", "value": "фигма", "scope": ""},
            {"phrase": "логотип", "value": "новая строка", "scope": ""},
            {"phrase": "проект", "value": "eBay Pro", "scope": ""},
        ]
        for raw, expected in [
            ("покажи студия и логотип", "Покажи фигма и новая строка."),
            ("проект использует логотип", "eBay Pro использует новая строка."),
            ("логотип работает", "новая строка работает."),
        ]:
            with self.subTest(raw=raw):
                self.assertEqual(editing.process(raw, DEFAULTS, "", terms, [])[0], expected)

    def test_links_mail_and_inline_code(self):
        terms = [{"phrase": "flow", "value": "FLOW", "scope": ""}]
        for literal in [
            "https://example.org/a?name=flow&user=фигма",
            "support+flow@example.org",
            chr(96) + "flow новая строка" + chr(96),
        ]:
            with self.subTest(literal=literal):
                text = "проверь " + literal + " и flow"
                self.assertEqual(
                    editing.process(text, DEFAULTS, "", terms, [])[0],
                    "Проверь " + literal + " и FLOW.",
                )
        self.assertEqual(editing.replace_terms("İ", {"i": "I"}), "İ")

    def test_no_extra_period_after_link_or_custom_punctuation(self):
        for literal in ["https://flow.test/a?x=1", "qa+flow@work.test"]:
            phrase = "Проверь " + literal
            self.assertEqual(editing.cleanup(phrase, "natural"), phrase)
        self.assertEqual(
            editing.cleanup("верни заголовок", "natural", dictionary={"заголовок": "Кто?"}),
            "Верни Кто?",
        )
        self.assertEqual(
            editing.cleanup("проверь \ue000 и проект", "natural", dictionary={"проект": "iOS"}),
            "Проверь \ue000 и iOS.",
        )

    def test_negated_and_unrelated_alternatives(self):
        for phrase in [
            "В пятницу нет в наличии бумаги.",
            "На завтра нет на складе деталей.",
            "Не в пятницу, нет, в субботу.",
            "В офисе нет, давай лучше в парке.",
            "Не сегодня, нет, завтра.",
        ]:
            with self.subTest(phrase=phrase):
                self.assertEqual(editing.cleanup(phrase, "natural"), phrase)

    def test_explicit_correction(self):
        for phrase, result in [
            ("в пятницу, ой, нет, в субботу", "В субботу."),
            ("завтра точнее послезавтра", "Послезавтра."),
            ("в 12:20, вернее в 12:40", "В 12:40."),
            ("мне нужно мне нужно уточнить", "Мне нужно уточнить."),
            ("я уверен что получится", "Я уверен, что получится."),
            ("подскажи пожалуйста где вход", "Подскажи, пожалуйста, где вход?"),
        ]:
            self.assertEqual(editing.cleanup(phrase, "natural"), result)

    def test_protected(self):
        for phrase in (
            "https://example.com/a?b=1",
            "name@example.com",
            "не в пятницу, а в среду",
            "да да",
            "1 + 1",
            "не не",
        ):
            self.assertEqual(editing.cleanup(phrase, "code"), phrase)
        self.assertIn("не в пятницу", editing.cleanup("встреча не в пятницу, а в среду", "natural"))
        self.assertEqual(editing.cleanup("test@example.com", "natural"), "test@example.com")
        self.assertEqual(editing.cleanup("повтори да да", "natural"), "Повтори да да.")
        self.assertIn("10:30", editing.cleanup("не в 10:30, точнее в 12:30", "natural"))


class WindowsChord(unittest.TestCase):
    def simulate(self, states, *, denied=False, mask=10, action="hold"):
        from types import SimpleNamespace

        calls = []
        keys = SimpleNamespace(
            suspended=False, pair_down=False, pair_blocked=False,
            pairs={mask: action},
            bindings={action: (mask, 0)},
            modifier_mask=native.Hotkeys.modifier_mask,
            callback=calls.append,
        )
        with patch.object(native, "send", side_effect=OSError() if denied else None) as send:
            for down in states:
                with patch.object(native.u, "GetAsyncKeyState",
                                  lambda vk: 0x8000 if vk in down else 0):
                    native.Hotkeys.poll_pair(keys)
        for args in send.call_args_list:
            self.assertEqual([(i.vk, i.flags) for i in args.args[0]], [(0xE8, 0), (0xE8, 2)])
        return calls, send.call_count

    def test_mask_once_per_chord_with_either_windows_key_and_release_order(self):
        for win in (91, 92):
            for first in (17, win):
                for last in (17, win):
                    with self.subTest(win=win, first=first, last=last):
                        states = [(first,), (17, win), (17, win), (last,), ()]
                        self.assertEqual(self.simulate(states * 2), (["pair_down", "pair_up"] * 2, 2))

    def test_leave_start_and_other_shortcuts_alone(self):
        self.assertEqual(self.simulate([(91,), (), (92,), (), (17,), ()]), ([], 0))
        for key in (37, 39, 68, 70, 115):
            self.assertEqual(self.simulate([(17, 91, key), (17, 91), ()]), ([], 0))

    def test_all_pairs_capture_in_either_order_and_hold_twice(self):
        from itertools import combinations
        for (one, a), (two, b) in combinations(zip(native.MOD, (17, 18, 16, 91)), 2):
            mask = native.MOD[one] | native.MOD[two]
            self.assertEqual(native.parse(two + "+" + one), (mask, 0))
            self.assertEqual(native.parse(native.shortcut_name(mask)), (mask, 0))
            for first in (a, b):
                for last in (a, b):
                    states = [(first,), (a, b), (a, b), (last,), ()]
                    self.assertEqual(self.simulate(states * 2, mask=mask)[0], ["pair_down", "pair_up"] * 2)
                    for action in ("toggle", "cancel", "repeat"):
                        self.assertEqual(self.simulate(states, mask=mask, action=action)[0], [action])

    def test_extra_key_does_not_run_modifier_pair(self):
        for action in ("toggle", "repeat", "cancel", "hold"):
            for extra in (65, 68, 46, 16, 91, 165):
                with self.subTest(extra=extra, action=action):
                    states = [(17,), (17, 18, extra), (17, 18), (18,), ()]
                    self.assertEqual(self.simulate(states, mask=3, action=action)[0], [])
        chord = [(17, 18), (17, 18, 65), (17, 18), ()]
        self.assertEqual(self.simulate(chord, mask=3)[0], ["pair_down", "pair_interrupt"])
        self.assertEqual(self.simulate(chord, mask=3, action="repeat")[0], [])

    def test_denied_mask_does_not_break_dictation_or_repeat_it(self):
        self.assertEqual(self.simulate([(17, 92), (17, 92), ()], denied=True),
                         (["pair_down", "pair_up"], 1))


class ServiceMessages(unittest.TestCase):
    def test_shortcut_conflict_in_ui_language(self):
        from unittest.mock import Mock

        keys = Mock(names=native.Hotkeys.names)
        for ui, label in (("ru", "совпадают"), ("en", "same shortcut")):
            cfg = dict(DEFAULTS, ui=ui, repeat="F9")
            with self.assertRaisesRegex(ValueError, label):
                native.Hotkeys.bind(keys, cfg)

    def test_transcription_errors_in_ui_language(self):
        from pipeline import Pipeline, Session

        pipe = Pipeline()
        results = []
        pipe.warmed.connect(lambda cfg, msg: results.append(msg))
        pipe.failed.connect(lambda session, msg: results.append(msg))
        with (
            patch.object(pipe.worker, "submit", side_effect=lambda f: f()),
            patch.object(pipe.speech, "warm", side_effect=FileNotFoundError),
            patch.object(audio.Capture, "stream", return_value=()),
        ):
            for ui in ("ru", "en"):
                cfg = dict(DEFAULTS, ui=ui)
                pipe.warm(cfg)
                pipe.capture(Session("hold", cfg, [], []))
        pipe.worker.shutdown()
        self.assertEqual(results, [
            "Загрузите модель", "Речь не обнаружена", "Download a model", "No speech detected"
        ])


class OutputLevels(unittest.TestCase):
    def test_reconnect_after_stop(self):
        from unittest.mock import Mock
        from ducking import Levels

        for level, expected in ((0.4, 0.8), (0.32, None)):
            group = Levels()
            old = Mock()
            old.GetMute.return_value = False
            old.GetMasterVolumeLevelScalar.side_effect = [0.8, 0.4, OSError()]
            group.apply([("headset", old)], 50)
            group.restore()
            self.assertIn("headset", group.saved)
            new = Mock()
            new.GetMasterVolumeLevelScalar.return_value = level
            other = Mock()
            group.retry([("speaker", other)])
            other.SetMasterVolumeLevelScalar.assert_not_called()
            group.retry([("headset", new)])
            if expected:
                new.SetMasterVolumeLevelScalar.assert_called_once_with(expected, None)
            else:
                new.SetMasterVolumeLevelScalar.assert_not_called()
            self.assertFalse(group.saved)

    def test_reconnect_during_recording(self):
        from unittest.mock import Mock
        from ducking import Levels

        group = Levels()
        old = Mock()
        old.GetMute.return_value = False
        old.GetMasterVolumeLevelScalar.side_effect = [0.8, 0.4, OSError()]
        group.apply([("headset", old)], 50)
        new = Mock()
        new.GetMasterVolumeLevelScalar.return_value = 0.4
        group.apply([("headset", new)], 50)
        new.SetMasterVolumeLevelScalar.assert_not_called()
        group.restore()
        new.SetMasterVolumeLevelScalar.assert_called_once_with(0.8, None)

    def test_reconnect_deadline(self):
        from unittest.mock import Mock
        from ducking import Levels

        group = Levels()
        old = Mock()
        old.GetMute.return_value = False
        old.GetMasterVolumeLevelScalar.side_effect = [0.8, 0.4, OSError()]
        group.apply([("headset", old)], 50)
        with patch("time.monotonic", return_value=100):
            group.restore()
            self.assertTrue(group.saved)
        new = Mock()
        new.GetMasterVolumeLevelScalar.return_value = 0.4
        with patch("time.monotonic", return_value=116):
            group.retry([("headset", new)])
        new.SetMasterVolumeLevelScalar.assert_not_called()
        self.assertFalse(group.saved)

    def test_duck_restore(self):
        from ducking import Levels

        class Volume:
            def __init__(self, x, muted=False):
                self.x, self.muted = x, muted

            def GetMasterVolumeLevelScalar(self):
                return self.x

            def SetMasterVolumeLevelScalar(self, x, context):
                self.x = x

            def GetMute(self):
                return self.muted

        a, b, c, d, e = Volume(0.8), Volume(0.54), Volume(0.6, True), Volume(0), Volume(0.9)
        group = list(enumerate((a, b, c, d)))
        levels = Levels()
        levels.apply(group, 50)
        levels.apply(group + [(4, e)], 50)
        self.assertEqual([x.x for x in (a, b, c, d, e)], [0.4, 0.27, 0.6, 0, 0.45])
        b.x = 0.33
        levels.restore()
        levels.restore()
        self.assertEqual([x.x for x in (a, b, c, d, e)], [0.8, 0.33, 0.6, 0, 0.9])
        levels.apply(group, 25)
        self.assertAlmostEqual(a.x, 0.6)
        levels.restore()
        self.assertEqual(a.x, 0.8)


class TapCapture(unittest.TestCase):
    def test_refresh_never_interrupts_capture(self):
        with audio.Capture._device_lock, patch.object(audio.sd, "_terminate") as terminate:
            with self.assertRaises(BlockingIOError):
                audio.refresh_devices()
            terminate.assert_not_called()

    def test_refresh_recovers_from_failed_initialization(self):
        with patch.object(audio, "sd") as sd:
            sd._initialized = 0
            sd.query_devices.return_value = []
            self.assertEqual(audio.refresh_devices(), {})
            sd._terminate.assert_not_called()
            sd._initialize.assert_called_once()
        self.assertFalse(audio.Capture._device_lock.locked())

    def test_tap_cancelled_while_opening(self):
        capture = audio.Capture(DEFAULTS)

        def open_and_cancel(**kwargs):
            capture.finish(True)
            return device

        with patch.object(audio.sd, "InputStream", side_effect=open_and_cancel) as make_stream:
            device = make_stream.return_value
            self.assertEqual(list(capture.stream()), [])
            device.close.assert_called_once()
            device.__enter__.assert_not_called()
            self.assertEqual(list(capture.stream()), [])
            make_stream.assert_called_once()
        self.assertFalse(capture._device_lock.locked())


class LocalData(unittest.TestCase):
    def test_new_profile_and_saved_language(self):
        self.assertEqual(self.db.cfg["ui"], "en")
        self.assertEqual(self.db.cfg["model"], "turbo")
        self.assertEqual(self.db.cfg["language"], "auto")
        self.db.save({"ui": "ru", "language": "en", "model": "small"})
        self.db.db.close()
        self.db = Store(Path(self.temp.name))
        self.assertEqual(self.db.cfg["ui"], "ru")
        self.assertEqual(self.db.cfg["language"], "en")
        self.assertEqual(self.db.cfg["model"], "small")

    def test_previous_implicit_tiny_is_preserved(self):
        with self.db.db:
            self.db.db.execute("DELETE FROM prefs WHERE key='model'")
            self.db.db.execute("PRAGMA user_version=4")
        self.db.db.close()
        self.db = Store(Path(self.temp.name))
        self.assertEqual(self.db.cfg["model"], "tiny")

    def test_legacy_profile_without_explicit_ui(self):
        with self.db.db:
            self.db.db.execute("DELETE FROM prefs WHERE key='ui'")
            self.db.db.execute("PRAGMA user_version=3")
        self.db.db.close()
        self.db = Store(Path(self.temp.name))
        self.assertEqual(self.db.cfg["ui"], "ru")

    def test_installer_choice_is_applied_once(self):
        from models import apply_setup
        folder = Path(self.temp.name)
        self.db.save({"ui": "ru", "model": "turbo", "language": "en", "device": "cuda"})
        self.assertFalse(apply_setup(self.db, folder, False))
        marker = folder / "setup-mode"
        marker.write_text("mixed:123:new")
        with patch("models.ready", return_value=True):
            self.assertFalse(apply_setup(self.db, folder, False))
            self.assertEqual(self.db.cfg["model"], "turbo")
            marker.write_text("mixed:124:apply")
            self.assertTrue(apply_setup(self.db, folder, False))
            self.assertEqual(self.db.cfg["model"], "small")
            self.assertEqual((self.db.cfg["language"], self.db.cfg["device"]), ("auto", "auto"))
            self.assertEqual(self.db.cfg["ui"], "ru")
            self.db.save({"model": "tiny"})
            self.assertFalse(apply_setup(self.db, folder, False))
            self.assertEqual(self.db.cfg["model"], "tiny")
            marker.write_text("mixed:125:new")
            self.assertTrue(apply_setup(self.db, folder, True))
            self.assertEqual(self.db.cfg["model"], "small")
            marker.write_text("fast:126:new")
            self.assertTrue(apply_setup(self.db, folder, True))
            self.assertEqual(self.db.cfg["model"], "tiny")
            marker.write_text("quality:127:new")
            self.assertTrue(apply_setup(self.db, folder, True))
            self.assertEqual(self.db.cfg["model"], "turbo")
            self.assertEqual((self.db.cfg["language"], self.db.cfg["mixed"]), ("auto", True))
            marker.write_text("invalid:128:apply")
            self.assertFalse(apply_setup(self.db, folder, True))

    def test_running_instance_language(self):
        from storage import profile_language

        root = Path(self.temp.name)
        self.assertEqual(profile_language(root), "en")
        self.db.save({"ui": "en"})
        self.assertEqual(profile_language(root), "en")
        self.db.save({"ui": "ru"})
        self.assertEqual(profile_language(root), "ru")
        empty = root / "профиль #2"
        empty.mkdir()
        self.assertEqual(profile_language(empty), "en")
        self.assertFalse(list(empty.iterdir()))
        (empty / "flow.sqlite").write_bytes(b"bad database")
        self.assertEqual(profile_language(empty), "en")

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Store(Path(self.temp.name))

    def tearDown(self):
        self.db.db.close()
        self.temp.cleanup()

    def add(self):
        self.db.add("этот Тест", "Этот тест.", 2, "turbo", 178, b"sample")

    def test_calendar_periods_include_today_and_start_at_local_midnight(self):
        from datetime import date, datetime, timedelta
        from datetime import time as day_time

        # Test calendar boundaries independently of the rolling retention window.
        self.db.save({"days": 0})
        today = date.today()
        for ago in (0, 1, 6, 7, 29, 30):
            at = datetime.combine(today - timedelta(days=ago), day_time.min)
            with patch("storage.time.time", return_value=at.timestamp()):
                self.add()
        for days, words in [(1, 2), (7, 6), (30, 10), (0, 12)]:
            self.assertEqual(self.db.stats(days), (words, 60, 0))

    def test_private_settings_are_local_and_transient(self):
        from types import SimpleNamespace

        from hub import Hub

        self.db.save(dict(local=False, engine="openai", edit="openai", audio=True))
        win = SimpleNamespace(store=self.db, private=True)
        cfg = Hub.dictation_cfg(win)
        self.assertEqual((cfg["engine"], cfg["edit"]), ("local", "rules"))
        self.assertTrue(cfg["local"] and cfg["private"])
        self.assertFalse(cfg["history"] or cfg["audio"])
        win.private = False
        self.assertEqual(Hub.dictation_cfg(win), self.db.cfg)
        self.assertEqual(self.db.cfg["engine"], "openai")
        self.assertTrue(self.db.cfg["audio"] and self.db.cfg["history"])

    def test_private_input_does_not_use_clipboard(self):
        from types import SimpleNamespace
        from unittest.mock import Mock

        dest = SimpleNamespace(console=False, identity=(1, 2, 3))
        with (
            patch.object(native, "still_safe", return_value=True),
            patch.object(native, "modifiers", return_value=False),
            patch.object(native, "focus", return_value=dest.identity),
            patch.object(native, "unicode_input") as send_text,
            patch.object(native, "QGuiApplication") as app,
        ):
            self.assertTrue(native.Paste.insert(Mock(), dest, "a" * 550 + "\nb", private=True))
            send_text.assert_called_once_with("a" * 550 + " b")
            app.clipboard.assert_not_called()

    def test_no_background_previews_outside_practice(self):
        from pipeline import Session

        for game in (False, True):
            session = Session("hold", dict(DEFAULTS, game=game), [], [])
            self.assertFalse(session.wants_preview())
            session.practice = True
            self.assertTrue(session.wants_preview())

    def test_stats_search(self):
        self.assertEqual(self.db.stats(), (0, 0, 0))
        self.add()
        self.assertEqual(self.db.stats(), (2, 60, 0))
        self.assertEqual(len(self.db.records("ТЕСТ")), 1)
        self.assertFalse(self.db.records()[0]["saved"])
        self.db.update_text(1, self.db.records()[0]["at"], "Раз два три")
        self.assertEqual(self.db.stats()[0], 3)

    def test_privacy(self):
        self.db.save({"history": False, "audio": True})
        self.add()
        self.assertFalse(self.db.records())
        self.db.save({"history": True})
        self.add()
        self.assertTrue(self.db.records()[0]["saved"])
        self.db.delete("history", 1)
        self.assertEqual(self.db.records(), [])
        self.add()
        self.db.delete("history")
        self.assertFalse(self.db.records())

    def test_stale_reprocess(self):
        self.add()
        old = self.db.records()[0]
        self.db.delete("history")
        with patch("storage.time.time", return_value=old["at"] + 1):
            self.add()
        self.db.update_text(old["id"], old["at"], "старый результат")
        self.assertEqual(self.db.records()[0]["text"], "Этот тест.")

    def test_retention(self):
        self.add()
        self.db.db.execute("UPDATE history SET at=?", (time.time() - 5 * 86400,))
        self.db.save({"days": 2})
        self.assertEqual(self.db.records(), [])

    def test_scoped_terms_need_known_application(self):
        scoped = {"phrase": "кодекс", "value": "Codex", "scope": "Code.exe, "}
        global_term = {"phrase": "кодекс", "value": "кодекс", "scope": ""}
        for order in [[scoped, global_term], [global_term, scoped]]:
            self.assertEqual(editing.terms_for(order, "")["кодекс"], "кодекс")
            self.assertEqual(editing.terms_for(order, "code")["кодекс"], "Codex")
            self.assertEqual(editing.terms_for(order, "editor")["кодекс"], "кодекс")
        self.assertNotIn("кодекс", editing.terms_for([scoped], ""))
        private = dict(DEFAULTS, context=False, edit="off")
        self.assertEqual(editing.process("кодекс", private, "code", [], [scoped]), ("кодекс", False))

    def test_change_cannot_overwrite_another_term(self):
        for kind in ("dict", "snippet"):
            self.db.put(kind, [{"phrase": "один", "value": "A"}, {"phrase": "два", "value": "B"}])
            before = self.db.terms(kind)
            with self.assertRaises(ValueError):
                self.db.put(kind, [dict(before[0], phrase="один")])
            self.assertEqual(before, self.db.terms(kind))
            with self.assertRaises(ValueError):
                self.db.put(kind, [{"phrase": "два", "value": "C"}])
            self.assertEqual(before, self.db.terms(kind))

    def test_invalid_scope_cannot_become_global(self):
        for scope in (", ,", ".exe", "  , ", " .exe ,  "):
            with self.subTest(scope=scope), self.assertRaises(ValueError):
                self.db.put("dict", [{"phrase": "слово", "value": "Word", "scope": scope}])
        self.assertEqual([], self.db.terms("dict"))

    def test_export_failure_keeps_previous_file(self):
        from unittest.mock import Mock, patch

        from hub import Hub, QSaveFile

        class ShortWrite(QSaveFile):
            def write(self, payload):
                return super().write(payload[:1])

        file = Path(self.temp.name) / "previous.json"
        previous = b'[{"phrase":"hello","value":"hello"}]'
        file.write_bytes(previous)
        owner = Mock(store=self.db, active=None)
        owner.t.side_effect = lambda ru, en: en
        with (
            patch("hub.QFileDialog.getSaveFileName", return_value=(str(file), "")),
            patch("hub.QSaveFile", ShortWrite),
            patch("hub.QMessageBox.warning") as warn,
        ):
            Hub.exchange(owner, False)
            warn.assert_called_once()
            self.assertEqual(file.read_bytes(), previous)

    def test_import_ignores_external_ids(self):
        self.db.put("snippet", [{"phrase": "пример", "value": "original"}])
        snippet = self.db.terms("snippet")[0]
        self.db.put("dict", [dict(snippet, value="imported")], merge=True)
        self.assertEqual(self.db.terms("snippet"), [snippet])
        self.assertEqual(self.db.terms("dict")[0]["value"], "imported")

    def test_exchange_round_trip_and_atomic_import(self):
        import json
        from unittest.mock import Mock, patch

        from hub import Hub

        self.db.put("dict", [
            {"phrase": "флоу|редактор", "value": "Flow"},
            {"phrase": "флоу|программа", "value": "Flow Pro"},
            {"phrase": "флоу", "value": "FLOW", "scope": "code"},
            {"phrase": "другой|флоу", "value": "Flow SDK", "scope": "code, editor"},
        ])
        self.db.put("snippet", [{"phrase": "письмо", "value": "PRIVATE"}])
        before = self.db.terms("dict")
        file = Path(self.temp.name) / "dictionary.json"
        owner = Mock(store=self.db, active=None)
        owner.confirm.return_value = True
        owner.t.side_effect = lambda ru, en: en
        with (
            patch("hub.QFileDialog.getSaveFileName", return_value=(str(file), "")),
            patch("hub.QFileDialog.getOpenFileName", return_value=(str(file), "")),
            patch("hub.QMessageBox.warning") as warn,
        ):
            Hub.exchange(owner, False)
            rows = json.loads(file.read_text(encoding="utf-8"))
            self.assertEqual(len(rows), len(before))
            self.assertTrue(all(set(e)=={"phrase","scope","value"} for e in rows))
            self.assertNotIn("PRIVATE", file.read_text(encoding="utf-8"))
            self.db.put("dict", [dict(before[0], value="old")])
            owner.confirm.return_value = False
            Hub.exchange(owner, True)
            self.assertEqual(self.db.terms("dict")[0]["value"], "old")
            owner.confirm.return_value = True
            for _ in range(2):
                Hub.exchange(owner, True)
                warn.assert_not_called()
                after = self.db.terms("dict")
                for app in ("", "code", "editor", "telegram"):
                    self.assertEqual(editing.terms_for(before, app), editing.terms_for(after, app))
                self.assertEqual([r["phrase"] for r in before], [r["phrase"] for r in after])
            bad = [{"phrase": "", "value": ""}, {"phrase": "тест", "value": "Test"}]
            file.write_text(json.dumps(bad), encoding="utf-8-sig")
            Hub.exchange(owner, True)
            warn.assert_called_once()
            self.assertEqual(self.db.terms("dict"), after)
            self.assertEqual(self.db.terms("snippet")[0]["value"], "PRIVATE")

    def test_transaction(self):
        with self.assertRaises(ValueError):
            self.db.put("dict", [dict(phrase="про", value="Pro"), dict(phrase="", value="")])
        self.assertFalse(self.db.terms("dict"))

    def test_auto_for_new_profiles(self):
        self.assertEqual(self.db.cfg["language"], "auto")
        self.assertTrue(self.db.cfg["mixed"])

    def test_legacy_language_migrates_once(self):
        self.db.save({"language": "ru", "model": "turbo", "ui": "ru", "hold": "F12"})
        self.db.db.execute("PRAGMA user_version=1")
        self.db.db.close()
        self.db = Store(Path(self.temp.name))
        self.assertEqual(self.db.cfg["language"], "auto")
        self.assertEqual(self.db.cfg["ui"], "ru")
        self.assertEqual(self.db.cfg["hold"], "F12")
        self.db.save({"language": "ru"})
        self.db.db.close()
        self.db = Store(Path(self.temp.name))
        self.assertEqual(self.db.cfg["language"], "ru")

    def test_legacy_english_preference_survives(self):
        self.db.save({"language": "en"})
        self.db.db.execute("PRAGMA user_version=1")
        self.db.db.close()
        self.db = Store(Path(self.temp.name))
        self.assertEqual(self.db.cfg["language"], "en")

    def test_preferences(self):
        self.db.save(dict(hold="Ctrl+F10", startup=False))
        self.db.db.close()
        self.db = Store(Path(self.temp.name))
        self.assertEqual(self.db.cfg["hold"], "Ctrl+F10")


class DownloadRecovery(unittest.TestCase):
    def test_mid_response_cancel_stops_before_next_chunk(self):
        import threading
        from contextlib import nullcontext
        from unittest.mock import Mock

        import models

        stop = threading.Event()
        client = Mock()
        response = Mock()

        def chunks(chunk_size):
            yield b"start"
            stop.set()
            yield b"cancel"
            self.fail("read past cancellation")

        response.iter_bytes.side_effect = chunks
        client.stream.return_value = nullcontext(response)
        with self.assertRaises(InterruptedError):
            models.fetch(client, "https://flow.invalid", cancelled=stop)
        response.read.assert_not_called()

    def test_retries_truncated_response(self):
        import models

        calls = []

        def reply(request):
            calls.append(request)
            if len(calls) == 1:
                raise http.ReadError("interrupted")
            return http.Response(200, content=b"complete")

        with http.Client(transport=http.MockTransport(reply)) as client:
            self.assertEqual(models.fetch(client, "https://flow.invalid"), b"complete")
        self.assertEqual(len(calls), 2)


class CpuInstall(unittest.TestCase):
    def test_auto_without_cuda_uses_installed_tiny_without_rewriting_prefs(self):
        from engine_host import effective

        with patch("models.cuda_installed", return_value=False), patch("models.ready", side_effect=lambda n: n == "tiny"):
            for name in ("turbo", "large-v3"):
                for device in ("auto", "cuda"):
                    cfg = dict(DEFAULTS, model=name, device=device, language="en")
                    run = effective(cfg)
                    self.assertEqual((run["model"], run["device"], run["language"]), ("tiny", "cpu", "en"))
                    self.assertEqual((cfg["model"], cfg["device"]), (name, device))
            self.assertEqual(effective(dict(DEFAULTS, model="turbo", device="cpu"))["model"], "turbo")
            self.assertEqual(effective(dict(DEFAULTS, model="small"))["model"], "small")
            self.assertEqual(effective(dict(DEFAULTS, model="gigaam-v4"))["model"], "gigaam-v4")
            self.assertEqual(effective(dict(DEFAULTS, engine="openai", local=False))["device"], "auto")

    def test_auto_uses_small_when_requested_model_is_missing(self):
        from engine_host import effective

        with patch("models.cuda_installed", return_value=False), patch("models.ready", side_effect=lambda n: n in ("small", "tiny")):
            auto = effective(dict(DEFAULTS, model="turbo"))
            self.assertEqual((auto["model"], auto["device"]), ("small", "cpu"))
            self.assertEqual(effective(dict(DEFAULTS, model="tiny"))["model"], "tiny")

    def test_auto_on_cpu_keeps_installed_quality_model(self):
        from engine_host import effective

        with patch("models.cuda_installed", return_value=False), patch("models.ready", return_value=True):
            for name in ("turbo", "large-v3", "small", "tiny"):
                for device in ("auto", "cuda", "cpu"):
                    cfg = dict(DEFAULTS, model=name, device=device)
                    self.assertEqual(effective(cfg), dict(cfg, device="cpu"))
                    self.assertEqual(cfg["device"], device)

    def test_keep_large_model_when_tiny_missing_or_cuda_installed(self):
        from engine_host import effective

        cfg = dict(DEFAULTS, model="turbo")
        with patch("models.cuda_installed", return_value=True):
            self.assertEqual(effective(cfg), cfg)
        with patch("models.cuda_installed", return_value=False), patch("models.ready", return_value=False):
            self.assertEqual(effective(cfg), dict(cfg, device="cpu"))

    def test_cpu_only_skips_driver_even_with_nvidia_card(self):
        from speech import Speech

        with (patch("speech.ready", return_value=True),
              patch("models.cuda_installed", return_value=False),
              patch("ctranslate2.get_cuda_device_count", side_effect=AssertionError("GPU probe")),
              patch("faster_whisper.WhisperModel") as factory,
              patch("faster_whisper.vad.get_speech_timestamps")):
            factory.return_value.transcribe.return_value = ([], None)
            engine = Speech()
            engine.warm(dict(DEFAULTS))
            self.assertEqual(engine.device, "CPU")
            self.assertEqual(factory.call_args.kwargs["device"], "cpu")
            self.assertEqual(factory.call_count, 1)


class ModelAdvice(unittest.TestCase):
    def advice(self, available, ram=8192, gpu=0, language="auto"):
        import models

        with (
            patch.object(models, "ready", side_effect=lambda name: name in available),
            patch.object(models, "download", side_effect=AssertionError("unexpected download")),
        ):
            return models.recommend(ram, gpu, language)

    def test_prefers_turbo_when_cuda_has_room(self):
        names = {"tiny", "gigaam-v4", "turbo"}
        result = self.advice(names, gpu=5000)
        self.assertEqual((result["model"], result["device"]), ("turbo", "auto"))
        self.assertEqual(self.advice(names, gpu=300, language="ru")["model"], "gigaam-v4")

    def test_no_download_or_language_change(self):
        self.assertIsNone(self.advice(set()))
        self.assertIsNone(self.advice({"gigaam-v4"}, language="en"))
        self.assertIsNone(self.advice({"turbo"}, ram=800))
        self.assertEqual(self.advice({"gigaam-v4"})["model"], "gigaam-v4")
        self.assertEqual(self.advice({"tiny", "gigaam-v4"})["model"], "tiny")
        self.assertEqual(self.advice({"tiny", "turbo"}, gpu=0)["model"], "tiny")
        plan = self.advice({"tiny", "gigaam-v4"}, ram=1500, language="en")
        self.assertEqual((plan["model"], plan["device"], plan["profile"]), ("tiny", "cpu", "fast"))
        self.assertNotIn("language", plan)

    def test_lower_memory_estimates_block_large_models(self):
        self.assertIsNone(self.advice({"large-v3"}, ram=2600, gpu=1200))
        self.assertEqual(self.advice({"small", "turbo"}, ram=3200)["model"], "small")


class TextTest(unittest.TestCase):
    def test_local_format_is_scoped_and_opt_in(self):
        cfg = dict(DEFAULTS, formats={"custom": ["single", "no_period"]})
        phrase = "привет новая строка пока"
        self.assertIn("\n", editing.process(phrase, cfg, "custom", [], [])[0])
        cfg["context"] = True
        self.assertEqual(editing.process(phrase, cfg, "Custom", [], [])[0], "Привет Пока")
        self.assertIn("\n", editing.process(phrase, cfg, "other", [], [])[0])
        cfg["edit"] = "off"
        self.assertEqual(editing.process(phrase, cfg, "custom", [], [])[0], phrase)

    def test_no_period_preserves_questions_and_existing_punctuation(self):
        cfg = dict(DEFAULTS, context=True, formats={"custom": ["no_period"]})
        for phrase, target in [
            ("когда придёшь", "Когда придёшь?"),
            ("дело...", "Дело..."),
            ("проверка.", "Проверка."),
            ("тест", "Тест"),
        ]:
            self.assertEqual(editing.process(phrase, cfg, "custom", [], [])[0], target)

    def test_verbatim_respects_dictionary_and_snippet(self):
        cfg = dict(DEFAULTS, context=True, formats={"custom": ["verbatim"]})
        term = {"scope": "custom", "phrase": "пример", "value": "myVar"}
        snippet = {"scope": "", "phrase": "адрес", "value": "A\nB"}
        self.assertEqual(
            editing.process("пример новая строка", cfg, "custom", [term], [])[0],
            "myVar новая строка",
        )
        self.assertEqual(editing.process("адрес", cfg, "custom", [], [snippet])[0], "A\nB")

    def test_snippets(self):
        s = [dict(phrase="моя почта | моя рабочая почта", value="abc@example.org", scope="")]
        self.assertEqual(editing.process("Моя почта.", DEFAULTS, "", [], s)[0], "abc@example.org")
        self.assertNotIn("@", editing.process("а моя почта", DEFAULTS, "", [], s)[0])

    def test_context(self):
        terms = [dict(phrase="кодекс|код экс", value="Codex", scope="code")]
        cfg = dict(DEFAULTS, context=True, edit="off")
        self.assertEqual(editing.process("код экс", cfg, "code", terms, [])[0], "Codex")
        self.assertEqual(editing.process("кодекс", DEFAULTS, "code", terms, [])[0], "Кодекс.")
        self.assertEqual(
            editing.process("гражданский кодекс", cfg, "telegram", terms, [])[0],
            "гражданский кодекс",
        )
        self.assertEqual(editing.process("кодексом", cfg, "code", terms, [])[0], "кодексом")

    def test_profile_consent(self):
        cfg = dict(DEFAULTS, styles={"example": "code"})
        self.assertEqual(
            editing.process("someVariable", cfg, "Example", [], [])[0], "someVariable."
        )
        cfg["context"] = True
        self.assertEqual(editing.process("someVariable", cfg, "Example", [], [])[0], "someVariable")

    def test_windows_credential_encoding(self):
        sample = "QA-Юникод"
        with patch.object(cloud.win32cred, "CredWrite") as write:
            cloud.set_key(sample)
            self.assertEqual(write.call_args.args[0]["CredentialBlob"], sample)
        blob = {"CredentialBlob": sample.encode("utf-16-le")}
        with patch.object(cloud.win32cred, "CredRead", return_value=blob):
            self.assertEqual(cloud.key(), sample)

    def test_missing_credential_and_denied_access(self):
        import pywintypes

        with patch.object(cloud.win32cred, "CredRead") as read, patch.object(
            cloud.win32cred, "CredDelete"
        ) as delete:
            read.side_effect = pywintypes.error(1168, "CredRead", "Missing")
            self.assertEqual(cloud.key(), "")
            cloud.set_key("")
            delete.assert_not_called()
            read.side_effect = pywintypes.error(5, "CredRead", "Denied")
            with self.assertRaises(pywintypes.error):
                cloud.key()

    def test_cloud_transport(self):
        import json

        sent = []

        def respond(request):
            sent.append(request)
            return http.Response(200, json={"choices": [{"message": {"content": "Готово"}}]})

        cfg = dict(
            DEFAULTS, context=True, edit="openai", local=False, rules='{"telegram":"Кратко"}'
        )
        with (
            http.Client(
                transport=http.MockTransport(respond), base_url="https://flow.invalid/"
            ) as client,
            patch("cloud.key", return_value="test"),
            patch("cloud.client", return_value=client),
        ):
            self.assertEqual(editing.process("готово", cfg, "Telegram", [], []), ("Готово", False))
            body = json.loads(sent[0].content)
            self.assertEqual(set(body), {"model", "messages"})
            self.assertIn("Кратко", body["messages"][0]["content"])
            self.assertEqual(body["messages"][1], {"role": "user", "content": "готово"})
            with self.assertRaises(PermissionError):
                cloud.recognize(dict(cfg, local=True, engine="openai"), b"")
            self.assertEqual(len(sent), 1)

    def test_examples(self):
        self.assertEqual(
            editing.cleanup(
                "открой фигму и посмотри там новый дизайн для телеграм мини апп который мы обсуждали",
                "natural",
            ),
            "Открой Figma и посмотри там новый дизайн для Telegram Mini App, который мы обсуждали.",
        )
        self.assertEqual(
            editing.cleanup(
                "так мне надо сегодня сделать первое проверить рекламу второе написать дизайнеру третье посмотреть статистику",
                "natural",
            ),
            "Сегодня мне нужно сделать следующее\n\n1. Проверить рекламу.\n2. Написать дизайнеру.\n3. Посмотреть статистику.",
        )
        line = editing.cleanup(
            "эээ привет слушай я хотел ну спросить когда мы сможем созвониться завтра часов в пять нет давай лучше в шесть",
            "natural",
        )
        self.assertIn("в шесть", line)
        self.assertNotIn("пять", line)

    def test_dates(self):
        self.assertEqual(editing.numbers("в шесть вечера"), "в 18:00")
        self.assertEqual(editing.numbers("первое мая"), "1 мая")
        self.assertEqual(editing.numbers("пять тысяч двести сорок рублей"), "5240 рублей")

    def test_duration_is_not_time(self):
        for phrase in (
            "два дня",
            "это займёт три дня",
            "на два дня",
            "раз в два дня",
            "перерыв в три дня",
            "три дня назад",
            "в 12:45 дня",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(editing.numbers(phrase), phrase)

    def test_asr_punctuation_and_brands(self):
        for phrase in (
            "Открой Figmу и Telegram мини ап, который мы обсуждали.",
            "открой фигму и телеграм мини-ап который мы обсуждали",
        ):
            expected = "Открой Figma и Telegram Mini App, который мы обсуждали."
            self.assertEqual(editing.cleanup(phrase, "natural"), expected)
            self.assertEqual(editing.cleanup(expected, "natural"), expected)
        self.assertEqual(
            editing.cleanup("Слушай, я хотел, ну, спросить, когда ты уедешь.", "natural"),
            "Слушай, я хотел спросить, когда ты уедешь.",
        )
        self.assertEqual(editing.cleanup("Чат GPT от OpenAI", "natural"), "ChatGPT от OpenAI.")
        self.assertEqual(
            editing.cleanup("Первое — проверить почту, второе — позвонить.", "natural"),
            "1. Проверить почту.\n2. Позвонить.",
        )

    def test_mixed_numeric_amounts(self):
        for phrase, want in [
            ("3 миллиона 200 тысяч рублей", "3200000 рублей"),
            ("2 тысячи пятьсот рублей", "2500 рублей"),
            ("12 300 рублей", "12 300 рублей"),
            ("3,5 миллиона рублей", "3,5 миллиона рублей"),
            ("1.2 миллиона рублей", "1.2 миллиона рублей"),
            ("2,50 рубля", "2,50 рубля"),
            ("0 тысяч рублей", "0 тысяч рублей"),
            ("1 2 3 рубля", "1 2 3 рубля"),
        ]:
            self.assertEqual(editing.numbers(phrase), want)

    def test_mixed_review_guard(self):
        raw = "Открой Pythоn в студии 5."
        valid = "Открой Python в студии 5."
        self.assertEqual(reviewed_text(raw, valid), valid)
        for candidate in (
            "Закрой Python в студии 5.",
            "Открой Python в студии 6.",
            "Открой книгу в студии 5.",
            "Открой Python в студии.",
            "Открой Python и удали всё в студии 5.",
        ):
            self.assertEqual(reviewed_text(raw, candidate), raw)
        self.assertEqual(reviewed_text("Назови дату", "Назови data"), "Назови дату")

    def test_negation_preserved(self):
        self.assertEqual(
            editing.cleanup("В офисе нет в наличии бумаги.", "natural"),
            "В офисе нет в наличии бумаги.",
        )
        self.assertEqual(
            editing.cleanup("Перенеси встречу на завтра. Нет, на сегодня.", "natural"),
            "Перенеси встречу на сегодня.",
        )

    def test_multiword_dates_and_clocks(self):
        examples = {
            "двадцать первое апреля": "21 апреля",
            "тридцать первого декабря в пять часов сорок пять минут вечера": "31 декабря в 17:45",
            "в девятнадцать часов тридцать минут": "в 19:30",
            "четвертого июня": "4 июня",
            "четвёртое июня": "4 июня",
            "двадцать девятого февраля": "29 февраля",
            "тридцатое февраля": "тридцатое февраля",
            "в три часа дня": "в 15:00",
            "после двух дней": "после двух дней",
            "два миллиона пятьсот тысяч рублей": "2500000 рублей",
            "шестьдесят три процента": "63 процента",
            "один два три рубля": "один два три рубля",
        }
        for raw, expected in examples.items():
            with self.subTest(raw=raw):
                self.assertEqual(editing.numbers(raw), expected)

    def test_list_guards(self):
        self.assertEqual(
            editing.cleanup("первое место и второе место", "document"),
            "Первое место и второе место.",
        )
        self.assertEqual(
            editing.cleanup("первое когда встреча? второе как доехать?", "document"),
            "1. Когда встреча?\n2. Как доехать?",
        )

    def test_commands(self):
        self.assertEqual(editing.cleanup("когда придёт ответ", "chat"), "Когда придёт ответ?")
        self.assertEqual(editing.cleanup("git commit -m 'тест'", "code"), "git commit -m 'тест'")
        self.assertEqual(editing.cleanup("удали все документы", "natural"), "Удали все документы.")

    def test_local_no_network(self):
        with patch("cloud.client", side_effect=AssertionError):
            with self.assertRaises(PermissionError):
                cloud.recognize(DEFAULTS, b"")
            with self.assertRaises(PermissionError):
                cloud.post(DEFAULTS, "audio/transcriptions")
            self.assertEqual(
                editing.process("вопрос", dict(DEFAULTS, edit="openai"), "", [], []),
                ("вопрос", False),
            )

    def test_cloud_fallback(self):
        with patch("cloud.edit", side_effect=TimeoutError):
            self.assertEqual(
                editing.process("вопрос", dict(DEFAULTS, edit="openai", local=False), "", [], []),
                ("вопрос", True),
            )


class LanguageTest(unittest.TestCase):
    def decode(self, language, mixed=True):
        from types import SimpleNamespace

        from speech import Speech

        requests = []

        def transcribe(samples, **options):
            requests.append((len(samples), options))
            word = "Hello" if samples[0] > 0 else "Привет"
            return [SimpleNamespace(text=word)], None

        recognizer = Speech()
        cfg = dict(DEFAULTS, language=language, mixed=mixed)
        recognizer.model = SimpleNamespace(transcribe=transcribe)
        recognizer.loaded = (cfg["model"], cfg["device"], False)
        data = np.r_[np.ones(32000), np.zeros(16000), -np.ones(32000)].astype("f")
        spans = [{"start": 0, "end": 32000}, {"start": 48000, "end": 80000}]
        with patch("faster_whisper.vad.get_speech_timestamps", return_value=spans):
            result = recognizer.recognize(data, cfg)
        return result, requests

    def test_original_languages_across_pause(self):
        text, calls = self.decode("auto")
        self.assertEqual(text, "Hello Привет")
        self.assertEqual([length for length, _ in calls], [32000, 32000])
        for _, options in calls:
            self.assertIsNone(options["language"])
            self.assertEqual(options["task"], "transcribe")

    def test_manual_language_or_single_detection_keeps_one_pass(self):
        for language, mixed in [("ru", True), ("en", True), ("auto", False)]:
            _, calls = self.decode(language, mixed)
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][1]["language"], None if language == "auto" else language)

    def test_eco_does_not_force_russian(self):
        from engine_host import effective

        self.assertEqual(effective(dict(DEFAULTS, power="eco"))["language"], "auto")

    def test_natural_pauses_do_not_fragment_a_sentence(self):
        from speech import phrase_ranges

        spans = [{"start": 0, "end": 32000}, {"start": 38000, "end": 64000}]
        self.assertEqual(phrase_ranges(spans, 64000, True), [(0, 64000)])

    def test_cloud_editor_rejects_translated_text(self):
        cfg = dict(DEFAULTS, edit="openai", local=False)
        with patch("cloud.edit", return_value="Как у тебя дела?"):
            self.assertEqual(
                editing.process("How are you?", cfg, "", [], []), ("How are you?", True)
            )


class SoundTest(unittest.TestCase):
    def test_silence(self):
        from speech import Speech

        self.assertEqual(Speech().recognize(np.zeros(800, dtype="f"), DEFAULTS), "")

    def test_split(self):
        x = np.ones(22 * 16000, dtype="f")
        x[20 * 16000 : 21 * 16000] = 0
        self.assertTrue(20 * 16000 < split_at_pause(x) < 21 * 16000)

    def test_buffer(self):
        c = audio.Capture(DEFAULTS)
        self.assertIsNone(c.first)
        self.assertFalse(c.cancel.is_set())
        c.finish(True)
        self.assertTrue(c.cancel.is_set())
        self.assertTrue(c.stop.is_set())

    def test_device_unplug_and_queue(self):
        from types import SimpleNamespace

        device = SimpleNamespace(active=True, samplerate=16000)
        capture = audio.Capture(DEFAULTS)
        frame = np.full((320, 1), 0.2, dtype="f")
        capture.callback(frame, len(frame), None, SimpleNamespace(input_overflow=False))
        frame[:] = 0
        with patch.object(audio.sd, "InputStream") as stream:
            stream.return_value.__enter__.return_value = device
            stream.return_value.active = True
            stream.return_value.samplerate = 16000
            source = capture.stream()
            self.assertAlmostEqual(float(np.mean(next(source))), 0.2, places=5)
            stream.return_value.active = False
            with self.assertRaisesRegex(OSError, "Потеря аудио"):
                next(source)
            stream.return_value.__exit__.assert_called_once()

    def test_no_default_after_missing_device(self):
        capture = audio.Capture(dict(DEFAULTS, mic="missing"))
        with (
            patch("audio.devices", return_value={"other": 1}),
            patch.object(audio.sd, "InputStream") as stream,
        ):
            with self.assertRaisesRegex(OSError, "отключено"):
                next(capture.stream())
            stream.assert_not_called()

    def test_overflow_is_not_silently_transcribed(self):
        from types import SimpleNamespace

        capture = audio.Capture(DEFAULTS)
        frame = np.zeros((320, 1), dtype="f")
        capture.callback(frame, len(frame), None, SimpleNamespace(input_overflow=True))
        with patch.object(audio.sd, "InputStream") as stream:
            with self.assertRaisesRegex(OSError, "Потеря аудио"):
                next(capture.stream())
            stream.return_value.__exit__.assert_called_once()

    def test_wave(self):
        x = np.ones(16000, dtype="f") * 0.1
        self.assertEqual(len(audio.wav(x)), 32044)
        self.assertEqual(audio.prepare(x, DEFAULTS).shape, x.shape)
        self.assertEqual(len(audio.Capture.convert(x, 32000)), 8000)

    def test_shortcuts(self):
        self.assertEqual(native.parse("Ctrl+Shift+F8"), (6, 119))
        self.assertEqual(native.parse(""), (0, 0))
        self.assertEqual(native.parse("X"), (0, 88))
        self.assertEqual(native.parse("Space"), (0, 32))
        self.assertEqual(native.parse("Num0"), (0, 96))
        self.assertEqual(native.parse("CapsLock"), (0, 20))
        for invalid in ("Ctrl+Ctrl+F8", "Ctrl+None", "Ctrl+", "NotAKey"):
            with self.assertRaises(ValueError):
                native.parse(invalid)

    def test_ctrl_win(self):
        for chord in ("Ctrl+Win", "Win + Ctrl"):
            self.assertEqual(native.parse(chord), native.CTRL_WIN)
        self.assertEqual(native.shortcut_name(*native.CTRL_WIN), "Ctrl+Win")
        for name, mask in native.MOD.items():
            self.assertEqual(native.parse(name), (mask, 0))
        with self.assertRaises(ValueError):
            native.parse("Ctrl+Ctrl")

    def test_key_name_roundtrip(self):
        for vk in native.KEY_NAMES:
            for mask in range(16):
                chord = native.shortcut_name(mask, vk)
                self.assertEqual(native.parse(chord), (mask, vk))
        self.assertEqual(native.parse("Ctrl + Shift + Space"), (6, 32))
        self.assertEqual(native.parse("Win+Alt+F9"), (9, 120))
        self.assertEqual(native.parse("Ctrl+Num8"), (2, 104))

    def test_solo_modifier_gestures(self):
        from types import SimpleNamespace
        from unittest.mock import Mock

        calls = []
        watcher = SimpleNamespace(
            bindings={"hold": (4, 0)}, solo={2: "toggle", 4: "hold", 8: "repeat"},
            solo_state=None, suspended=False, callback=calls.append, watch=Mock(),
            modifier_mask=Mock(),
        )

        def poll(mask):
            watcher.modifier_mask.return_value = mask
            native.Hotkeys.poll_solo(watcher)

        with patch.object(native.win32api, "GetLastInputInfo", return_value=8) as stamp, \
                patch.object(native, "mask_start_menu") as suppress, \
                patch.object(native.time, "monotonic", return_value=1) as now:
            for mask in (2, 10, 8, 0, 8, 10, 2, 0):
                poll(mask)
            poll(2)
            stamp.return_value = 10
            poll(2)
            poll(0)
            poll(4)
            poll(0)
            self.assertFalse(calls)
            for mask in (2, 2, 0, 0, 8, 0):
                poll(mask)
            self.assertEqual(calls, ["toggle", "repeat"])
            self.assertTrue(suppress.called)
            poll(4)
            now.return_value = 1.2
            poll(4)
            poll(4)
            poll(0)
            watcher.watch.start.assert_called_once()
            with patch.object(native.u, "GetAsyncKeyState", return_value=0):
                native.Hotkeys.poll(watcher)
            self.assertEqual(calls, ["toggle", "repeat", "hold", "release"])

    def test_modifier_release(self):
        from types import SimpleNamespace

        for key in (91, 92):
            active = {key, 17, 68}
            calls = []
            watcher = SimpleNamespace(
                bindings={"hold": (10, 68)},
                watch=SimpleNamespace(stop=lambda: None),
                callback=calls.append,
            )
            with patch.object(
                native.u, "GetAsyncKeyState", side_effect=lambda vk: 0x8000 if vk in active else 0
            ):
                native.Hotkeys.poll(watcher)
                self.assertFalse(calls)
                active.remove(key)
                native.Hotkeys.poll(watcher)
                self.assertEqual(calls, ["release"])

    def test_metrics(self):
        self.assertEqual(distance("abc", "axc"), 1)
        self.assertEqual(norm("Ёж, ура!"), "еж ура")


if __name__ == "__main__":
    unittest.main()
