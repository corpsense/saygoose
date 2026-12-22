"""Synthetic MIME and Windows delivery checks. No system clipboard or personal controls."""
import ctypes
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch, Mock

src = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(src))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QMimeData, QUrl
import native

assert Path(native.__file__).parent == src
app = QApplication([])
field = native.Target((100, 101, 102), (42, 101, 4), "edit")
other = native.Target(field.identity, (42, 101, 5), "edit")


class Clipboard:
    def __init__(self):
        self.payload = QMimeData()
        self.owner = False
        self.seq = 5
        self.texts = []

    def mimeData(self, mode):
        return self.payload

    def ownsClipboard(self):
        return self.owner

    def setText(self, text):
        self.texts.append(text)
        mime = QMimeData()
        mime.setText(text)
        self.setMimeData(mime)

    def setMimeData(self, data):
        self.payload = data
        self.seq += 1
        self.owner = True

    def clear(self):
        self.setMimeData(QMimeData())


class Insertion(unittest.TestCase):
    def setUp(self):
        self.clip = Clipboard()
        self.qt = self.enterContext(patch.object(native, "QGuiApplication"))
        self.qt.clipboard.return_value = self.clip
        self.enterContext(patch.object(native.win32clipboard, "GetClipboardSequenceNumber",
                                       lambda: self.clip.seq))
        self.enterContext(patch.object(native.u, "CountClipboardFormats", lambda:0))
        self.enterContext(patch.object(native, "modifiers", return_value=False))
        self.enterContext(patch.object(native, "focus", return_value=field.identity))
        self.enterContext(patch.object(native.win32gui, "GetClassName", return_value="Chrome"))
        self.selected = self.enterContext(patch.object(native, "target", return_value=field))
        self.events = []
        self.enterContext(patch.object(native.u, "SendInput", side_effect=self.send))
        self.paste = native.Paste()
        self.addCleanup(self.paste.timer.stop)

    def send(self, count, array, stride):
        assert count == len(array) and stride == 40
        self.events.append([(i.kind, i.vk, i.scan, i.flags, i.time, i.extra, i.tail) for i in array])
        return count

    def unicode(self):
        self.assertEqual(len(self.events), 1)
        events = self.events[0]
        self.assertTrue(all(entry == (1, 0, entry[2], 4 + 2*(k % 2), 0, 0, 0)
                            for k, entry in enumerate(events)))
        self.assertEqual([x[2] for x in events[::2]], [x[2] for x in events[1::2]])
        return b"".join(x[2].to_bytes(2, "little") for x in events[::2]).decode("utf-16-le")

    def test_short_and_long_utf16_unit_order(self):
        for size in (1, 2, 8, 39, 320, 511, 512, 2048, 32768):
            self.events.clear()
            text = ("Я🪿A界café\u0301#️⃣" * (size // 8 + 1))[:size]
            native.unicode_input(text)
            self.assertEqual(text, self.unicode())
        self.qt.clipboard.assert_not_called()

    def test_private_cli_no_control_keys_or_mime_access(self):
        text = "\r\nrun\té\x01🪿\u2028next\x7f\n" * 100
        for console in (True, False):
            dest = native.Target(field.identity, field.runtime, "shell", console)
            self.selected.return_value = dest
            self.events.clear()
            self.assertTrue(self.paste.insert(dest, text, private=not console))
            self.assertEqual(self.unicode(), ("run é 🪿 next " * 100).strip())
            self.qt.clipboard.assert_not_called()

    def test_rich_text_restored_after_shortcut(self):
        self.clip.payload.setText("earlier")
        self.clip.payload.setHtml("<i>earlier</i>")
        before = {k:bytes(self.clip.payload.data(k)) for k in self.clip.payload.formats()}
        self.assertTrue(self.paste.insert(field, "hello\r\nпривет 🪿"))
        self.assertEqual(self.clip.texts, ["hello\r\nпривет 🪿"])
        self.assertEqual(len(self.events), 1)
        self.assertEqual([(i[1], i[3]) for i in self.events[0]], [(17,0), (86,0), (86,2), (17,2)])
        self.paste.restore()
        self.assertEqual(before, {k:bytes(self.clip.payload.data(k)) for k in self.clip.payload.formats()})

    def test_failed_confirmation_only_restores_no_paste(self):
        self.clip.payload.setText("earlier")
        self.clip.payload.setHtml("<b>earlier</b>")
        read = self.clip.mimeData
        once = [True]

        def flaky(mode):
            if self.clip.texts and once:
                once.clear()
                raise RuntimeError("temporary read failure")
            return read(mode)

        self.clip.mimeData = flaky
        self.assertFalse(self.paste.insert(field, "two\nlines"))
        self.assertEqual(self.events, [])
        self.assertEqual(self.clip.payload.text(), "earlier")
        self.assertEqual(self.clip.payload.html(), "<b>earlier</b>")
        self.assertIsNone(self.paste.pending)

    def test_restore_survives_unknown_sequence(self):
        self.clip.payload.setText("earlier")
        self.assertTrue(self.paste.insert(field, "two\nlines"))
        with patch.object(native.win32clipboard, "GetClipboardSequenceNumber", return_value=0):
            self.paste.restore()
        self.assertIsNotNone(self.paste.pending)
        self.paste.finish()
        self.assertEqual(self.clip.payload.text(), "earlier")
        self.assertIsNone(self.paste.pending)

    def test_same_text_new_rich_copy_is_never_replaced_or_sent(self):
        self.clip.payload.setText("earlier")
        write = self.clip.setText

        def concurrent(text):
            write(text)
            other = QMimeData()
            other.setText(text)
            other.setHtml("<b>different</b>")
            self.clip.setMimeData(other)

        self.clip.setText = concurrent
        self.assertFalse(self.paste.insert(field, "two\nlines"))
        self.assertEqual(self.events, [])
        self.paste.finish()
        self.assertEqual(self.clip.payload.html(), "<b>different</b>")

    def test_user_new_copy_wins(self):
        self.clip.payload.setText("previous")
        self.assertTrue(self.paste.insert(field, "first\nsecond"))
        self.clip.setText("new copy")
        self.paste.restore()
        self.assertEqual(self.clip.payload.text(), "new copy")
        self.assertIsNone(self.paste.pending)

    def test_unrestorable_formats_stay_untouched(self):
        for kind in ("urls", "vendor", "windows", "empty"):
            with self.subTest(kind=kind):
                self.events.clear()
                self.clip = Clipboard()
                self.qt.clipboard.return_value = self.clip
                self.paste.pending = None
                mime = self.clip.payload
                if kind == "urls":
                    mime.setUrls([QUrl("https://example.invalid/")])
                elif kind == "windows":
                    mime.setData('application/x-qt-windows-mime;value="FileContents"', b"sample")
                elif kind == "vendor":
                    mime.setData("application/custom-document", b"sample")
                else:
                    mime.setData("text/plain", b"")
                self.assertFalse(self.paste.insert(field, "first\nsecond"))
                self.assertIs(mime, self.clip.payload)
                self.assertEqual(self.clip.texts, [])
                self.assertEqual(self.events, [])

    def test_files_survive_long_unicode_fallback(self):
        mime = self.clip.payload
        mime.setUrls([QUrl("https://example.invalid/")])
        text = "длинный текст 🪿 " * 1000
        self.assertTrue(self.paste.insert(field, text))
        self.assertIs(mime, self.clip.payload)
        self.assertEqual(text, self.unicode())

    def test_no_nul_or_enter(self):
        for value in ("a\0b", "\0", "a\x00\nb"):
            self.assertFalse(self.paste.insert(field, value))
        self.assertFalse(self.events)
        self.assertFalse(self.clip.texts)

    def test_changed_runtime_after_clipboard_write_rolls_back(self):
        self.clip.payload.setText("keep")
        self.selected.side_effect = lambda *a, **k: other if self.clip.texts else field
        self.assertFalse(self.paste.insert(field, "a\nb"))
        self.assertEqual(self.clip.payload.text(), "keep")
        self.assertFalse(self.events)

    def test_refused_in_app_copy_never_pastes_previous_text(self):
        self.clip.setText("earlier")
        with patch.object(self.clip, "setText", return_value=None):
            self.assertFalse(self.paste.insert(field, "new\nvalue"))
        self.assertEqual(self.clip.payload.text(), "earlier")
        self.assertIsNone(self.paste.pending)
        self.assertFalse(self.events)

    def test_pending_clipboard_does_not_redirect_or_block_private_input(self):
        self.clip.setText("earlier")
        self.assertTrue(self.paste.insert(field, "new\nvalue"))
        self.events.clear()
        before = self.paste.pending
        with patch.object(self.paste, "restore", side_effect=AssertionError):
            self.assertTrue(self.paste.insert(field, "private\nword", private=True))
            self.assertEqual(self.unicode(), "private word")
            self.assertIs(self.paste.pending, before)
            self.assertEqual(self.clip.payload.text(), "new\nvalue")
        self.paste.restore()
        self.assertEqual(self.clip.payload.text(), "earlier")

    def test_interleaved_in_app_copy_must_win(self):
        self.clip.setText("earlier")
        old_set = self.clip.setText
        def copy(text):
            old_set(text)
            old_set("user copy")
        with patch.object(self.clip, "setText", copy):
            self.assertFalse(self.paste.insert(field, "new\nvalue"))
        self.paste.restore()
        self.assertFalse(self.events)
        self.assertEqual(self.clip.payload.text(), "user copy")

    def test_clipboard_restoration_retries_with_a_fresh_copy(self):
        self.clip.setText("earlier")
        self.clip.payload.setHtml("<i>earlier</i>")
        self.assertTrue(self.paste.insert(field, "new\nvalue"))
        with patch.object(self.clip, "setMimeData", side_effect=lambda obj: obj.clear()):
            self.paste.restore()
            self.assertTrue(self.paste.timer.isActive())
            self.assertIsNotNone(self.paste.pending)
            self.assertFalse(self.paste.insert(field, "second\nvalue"))
            self.assertEqual(len(self.events), 1)
        self.paste.restore()
        self.assertEqual(self.clip.payload.text(), "earlier")
        self.assertEqual(self.clip.payload.html(), "<i>earlier</i>")
        self.assertIsNone(self.paste.pending)
        self.assertFalse(self.paste.timer.isActive())

    def test_exception_restoring_cannot_hide_partial_send(self):
        self.clip.setText("earlier")
        write = self.clip.setMimeData

        def busy_on_restore(data):
            if data.text() == "earlier":
                raise OSError("busy")
            write(data)

        with (patch.object(native, "shortcut", side_effect=native.UncertainInput(2)),
              patch.object(self.clip, "setMimeData", side_effect=busy_on_restore)):
            with self.assertRaises(native.UncertainInput):
                self.paste.insert(field, "new\nvalue")
            self.assertIsNotNone(self.paste.pending)
        self.paste.restore()
        self.assertEqual(self.clip.payload.text(), "earlier")

    def test_restore_cannot_replace_user_copy_or_retry_forever(self):
        for changed in (True, False):
            with self.subTest(changed=changed):
                self.clip.setText("earlier")
                self.assertTrue(self.paste.insert(field, "new\nvalue"))
                with patch.object(self.clip, "setMimeData", side_effect=RuntimeError("busy")) as retry:
                    self.paste.restore()
                    if changed:
                        self.clip.seq += 1
                        self.clip.payload.setText("other")
                    for _ in range(10):
                        self.paste.restore()
                self.assertLessEqual(retry.call_count, 4)
                self.assertIsNone(self.paste.pending)
                self.assertFalse(self.paste.timer.isActive())
                self.assertEqual(self.clip.payload.text(), "other" if changed else "new\nvalue")

    def test_lost_authorization_in_last_guard(self):
        for text in ("short", "multi\nline", "x"*600):
            with self.subTest(text=text):
                self.clip.setText("earlier")
                ongoing = [True]
                calls = []
                def target(*args, **kwargs):
                    calls.append(True)
                    if len(calls) == (2 if text == "short" else 3):
                        ongoing[0] = False
                    return field
                self.selected.side_effect = target
                self.assertFalse(self.paste.insert(field, text, valid=lambda: ongoing[0]))
                self.assertEqual(self.clip.payload.text(),"earlier")
                self.assertFalse(self.events)

    def test_empty_clipboard_restored(self):
        self.assertTrue(self.paste.insert(field, "hello\nworld"))
        self.paste.restore()
        self.assertFalse(self.clip.payload.formats())


if __name__ == "__main__":
    unittest.main(verbosity=2)
