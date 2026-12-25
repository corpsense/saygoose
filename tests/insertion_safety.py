"""Synthetic identity and timing regressions. Never send input to the user's desktop."""
import unittest
from types import SimpleNamespace as Node
from unittest.mock import patch

import native


class ClickContract(unittest.TestCase):
    def setUp(self):
        self.dest = native.Target((100, 100, 90), (42, 5), app="", provider=(90, 101, "a"), check_parent=True)
        self.node = Node(CurrentIsPassword=False, CurrentIsEnabled=True, CurrentProcessId=90,
                         CurrentAutomationId="a", CurrentControlType=native.uia.UIA_EditControlTypeId,
                         CurrentHasKeyboardFocus=False, CurrentNativeWindowHandle=101,
                         GetCurrentPropertyValue=lambda k: False, GetRuntimeId=lambda: (42, 5))
        self.auto = Node(ElementFromPoint=lambda pt: self.node)
        self.now = 1.
        self.result = None
        self.root = 100
        for key, value in dict(automation=self.auto, focus=lambda:self.dest.identity,
            modifiers=lambda:False, primary_press=lambda:None, point_window=lambda p:self.root,
            provider_identity=lambda n,*a,**kw:(90,101,n.CurrentAutomationId),
            target=lambda *a,**kw:self.result).items():
            self.enterContext(patch.object(native,key,value))
        self.enterContext(patch.object(native.time, "monotonic", lambda:self.now))
        self.click = native.FieldClick()

    def poll(self, t, pt=None):
        self.now = t
        with patch.object(native,"primary_press",return_value=pt):
            return self.click.poll(t)

    def start(self):
        self.poll(1.0,(4,6))
        self.poll(1.02)
        self.assertIsNone(self.poll(1.08))

    def test_slow_focus_is_bound(self):
        self.start()
        self.result = self.dest
        self.assertEqual(self.poll(1.19),self.dest)
        self.assertIsNone(self.poll(1.24))

    def test_quick_edges(self):
        self.result = self.dest
        if not hasattr(self.click, "edge"):
            self.assertEqual(self.poll(1.06), self.dest)  # intervening press and release
            return
        self.click.edge(True,(4,6),100,1.)
        self.click.edge(False,(4,6),100,1.003)
        self.assertEqual(self.poll(1.06), self.dest)
        self.assertIsNone(self.poll(1.08))

    def test_no_retarget(self):
        self.start()
        self.node.GetRuntimeId = lambda:(42,6)
        self.result = native.Target(self.dest.identity,(42,6),app="", provider=self.dest.provider,check_parent=True)
        with self.assertRaises(native.FocusChanged):
            self.poll(1.17)
        self.assertIsNone(self.poll(1.24))

    def test_no_reuse_after_popup(self):
        self.start()
        self.root = 500
        with self.assertRaises(native.FocusChanged):
            self.poll(1.15)
        self.root = 100
        self.result = self.dest
        self.assertIsNone(self.poll(1.22))

    def test_too_late(self):
        self.start()
        self.result = self.dest
        self.assertIsNone(self.poll(1.65))

    def test_password(self):
        self.node.CurrentIsPassword = True
        with self.assertRaises(native.PasswordField):
            self.start()

    def test_down_pin_survives_nested_repaint_but_not_editor_swap(self):
        self.click.edge(True, (4,6), 100, 1.)
        self.assertIsNone(self.poll(1.001))
        self.click.edge(False, (4,6), 100, 1.02)
        self.node.GetRuntimeId = lambda: (42,7)
        self.result = native.Target(self.dest.identity,(42,7),app="",provider=self.dest.provider,check_parent=True)
        with self.assertRaises(native.FocusChanged):
            self.poll(1.09)

    def test_rapid_double_click_can_only_commit_once(self):
        self.result = self.dest
        for now in (1., 1.022):
            self.click.edge(True,(4,6),100,now)
            self.click.edge(False,(4,6),100,now+.004)
        self.assertEqual(self.poll(1.075),self.dest)
        self.assertTrue(self.click.current())
        self.click.edge(True,(4,6),100,1.08)
        self.assertFalse(self.click.current())
        self.assertIsNone(self.poll(1.2))

    def test_provider_key_changed_under_same_runtime(self):
        self.start()
        self.node.CurrentAutomationId = "b"
        self.result = native.Target(self.dest.identity,self.dest.runtime,app="",provider=(90,101,"b"),check_parent=True)
        with self.assertRaises(native.FocusChanged):
            self.poll(1.19)

    def test_cancel_during_hit(self):
        self.result = self.dest
        def close(*args):
            self.click.close()
            return self.node
        self.auto.ElementFromPoint = close
        self.start()
        self.assertFalse(self.click.current())

    def test_second_click_during_uia_cannot_retarget(self):
        self.click.edge(True,(4,6),100,1.)
        self.click.edge(False,(4,6),100,1.003)
        def switch(*args, **kwargs):
            self.click.edge(True,(40,60),100,1.07)
            self.click.edge(False,(40,60),100,1.08)
            return self.dest
        with patch.object(native, "target", side_effect=switch):
            self.assertIsNone(self.poll(1.06))
        self.result = self.dest
        with self.assertRaises(native.FocusChanged):
            self.poll(1.16)

    def test_no_click_through_after_claim(self):
        self.result = self.dest
        self.click.edge(True,(4,6),100,1.)
        self.click.edge(False,(4,6),100,1.003)
        t = self.poll(1.06)
        self.assertTrue(native.still_safe(t))
        self.root = 500
        self.assertFalse(native.still_safe(t))

    def test_short_drag(self):
        self.result = self.dest
        self.click.edge(True,(4,6),100,1.)
        self.click.edge(False,(25,6),100,1.003)
        self.assertIsNone(self.poll(1.1))

    def test_popup_between_lookup_and_acceptance(self):
        self.result = self.dest
        self.click.edge(True,(4,6),100,1.)
        self.click.edge(False,(4,6),100,1.01)
        self.assertIsNone(self.poll(1.02))
        def cover(*args):
            self.root = 200
            return self.node
        self.auto.ElementFromPoint = cover
        with self.assertRaises(native.FocusChanged):
            self.poll(1.1)

    def test_drop_late_com_result(self):
        def slow(*args):
            self.now += .7
            return self.node
        self.result = self.dest
        self.auto.ElementFromPoint = slow
        self.start()
        self.assertFalse(self.click.current())

    def test_not_focused_then_two_different_editors(self):
        self.result = native.Target(self.dest.identity,(42,8),app="",provider=self.dest.provider)
        self.start()
        self.result = native.Target(self.dest.identity,(42,9),app="",provider=self.dest.provider)
        with self.assertRaises(native.FocusChanged):
            self.poll(1.19)

    def test_second_click_is_not_a_change_of_destination(self):
        for batch in (True, False):
            with self.subTest(batch=batch):
                self.click = native.FieldClick()
                self.click.edge(True,(4,6),100,1.)
                self.click.edge(False,(4,6),100,1.003)
                if not batch:
                    self.assertIsNone(self.poll(1.015))
                self.click.edge(True,(100,6),100,1.023)
                self.click.edge(False,(100,6),100,1.027)
                self.node.GetRuntimeId = lambda:(42,6)
                self.result = native.Target(self.dest.identity,(42,6),app="",provider=self.dest.provider,check_parent=True)
                with self.assertRaises(native.FocusChanged):
                    self.poll(1.088)
                self.node.GetRuntimeId = lambda:(42,5)

    def test_drop_slow_initial_hit(self):
        self.click.edge(True,(4,6),100,1.)
        self.click.edge(False,(4,6),100,1.003)
        def slow(*args):
            self.now += .8
            self.auto.ElementFromPoint = lambda pt:self.node
            return self.node
        self.result = self.dest
        self.auto.ElementFromPoint = slow
        self.assertIsNone(self.poll(1.06))
        self.assertFalse(self.click.current())


if __name__ == "__main__":
    unittest.main()
