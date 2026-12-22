"""Synthetic text-only integrity checks. No external service, profile or device."""
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

candidate = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(candidate))
lab = tempfile.TemporaryDirectory()
for key in list(os.environ):
    if key.endswith("_HOME"):
        del os.environ[key]
for key in ("TMP", "TEMP", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "HOME"):
    os.environ[key] = lab.name
sys.modules["win32cred"] = Mock()

import cloud, editing, russian, storage

assert storage.ROOT.parent == Path(lab.name)
assert all(Path(m.__file__).parent == candidate for m in (editing, russian, storage, cloud))


class TextIntegrity(unittest.TestCase):
    def setUp(self):
        for name in ("client", "key", "edit"):
            guard = self.enterContext(patch.object(cloud, name, side_effect=AssertionError))
            self.addCleanup(guard.assert_not_called)

    def format(self, raw, *, alias=False, **kw):
        terms = [{"phrase": "фигма", "scope": "", "value": "Studio"}] if alias else []
        return editing.process(raw, dict(storage.DEFAULTS, **kw), "", terms, [])[0]

    def test_denials_are_not_corrections(self):
        for s in ("Сегодня нет, завтра тоже нет.", "В пятницу нет, в субботу есть.",
                  "На завтра нет, на сегодня есть.", "В пять нет, в шесть тоже.",
                  "Не сегодня, нет, завтра.", "В офисе нет в наличии бумаги.",
                  "На завтра нет на складе деталей."):
            with self.subTest(s=s):
                self.assertEqual(self.format(s), s)

    def test_explicit_corrections(self):
        for raw, expected in (
            ("в пятницу, ой, нет, в субботу", "В субботу."),
            ("Перенеси встречу на завтра. Нет, на сегодня.", "Перенеси встречу на сегодня."),
            ("завтра точнее послезавтра", "Послезавтра."),
            ("в пять нет давай лучше в шесть", "В шесть."),
            ("в 12:20, вернее в 12:40", "В 12:40."),
        ):
            with self.subTest(raw=raw):
                self.assertEqual(self.format(raw), expected)

    def test_duration_not_clock(self):
        for s in ("Сегодня два дня, как я здесь.", "Завтра три дня рождения.",
                  "В два дня рождения подряд.", "Встреча раз в два дня.",
                  "За три ночи не спал.", "За четыре вечера успели.",
                  "Нас не было три ночи подряд.", "Два утра подряд.", "На два дня.",
                  "Три дня назад.", "В 12:45 дня."):
            with self.subTest(s=s):
                self.assertEqual(self.format(s), s)
        self.assertEqual(self.format("завтра в три часа дня"), "Завтра в 15:00.")
        self.assertEqual(self.format("сегодня в два дня"), "Сегодня в 14:00.")
        self.assertEqual(self.format("в пять утра"), "В 05:00.")
        self.assertEqual(self.format("в девять вечера"), "В 21:00.")

    def test_choices_and_dates(self):
        for before, after in (
            ("двадцать первое апреля", "21 апреля"),
            ("двадцать девятое февраля 2024 года", "29 февраля 2024 года"),
            ("двадцать девятое февраля 2023 года", "двадцать девятое февраля 2023 года"),
            ("тридцать второе мая", "тридцать второе мая"),
            ("два миллиона пятьсот тысяч рублей", "2500000 рублей"),
            ("12 300 рублей", "12 300 рублей"),
            ("3,5 миллиона рублей", "3,5 миллиона рублей"),
            ("один два три рубля", "один два три рубля"),
        ):
            with self.subTest(before=before):
                self.assertEqual(russian.numbers(before), after)

    def test_python_is_not_always_cli(self):
        for name in ("Python", "Git", "Node", "Docker", "PowerShell", "Python 3.11"):
            with self.subTest(name=name):
                self.assertEqual(self.format(name+" и фигма уже установлены",alias=True),
                                 name+" и Studio уже установлены.")
        self.assertEqual(self.format("Python and фигма work", alias=True), "Python and Studio work.")

    def test_commands_remain_exact(self):
        for s in ('python "file name.py"', "npm run lint", "git switch -c myBranch", "python3 -m pip --version",
                  "python hello.py", "git status", "cmd /c echo test", "echo test > Hello.txt",
                  "echo фигма >> hello.txt", "foo.bar()", "v3.0.2", "--no-cache",
                  "ssh admin@example.test", "curl https://example.test/a?x=3"):
            with self.subTest(s=s):
                self.assertEqual(self.format(s,alias=True), s)

    def test_literal_alias_and_embedded_command(self):
        for s in (r'Открой "C:\Мои файлы\фигма.txt"',
                  r'Открой "C:\Моя папка\новая строка\черновик.txt"',
                  r"Открой 'C:\Мои файлы\фигма.txt'",
                  r'Открой «\\server\Моя папка\новая строка\фигма.txt»',
                  r'Открой “/home/a b/новая строка/фигма.txt”',
                  r'Открой "./one two/фигма/новая строка.txt"',
                  'Проверь https://example.test/фигма?x=3', 'Проверь фигма@my.test',
                  'Проверь \u0060фигма новая строка\u0060'):
            with self.subTest(s=s):
                self.assertEqual(self.format(s,alias=True),s)
        self.assertEqual(self.format(r'Открой "C:\a b\фигма.txt" и фигма',alias=True),
                         r'Открой "C:\a b\фигма.txt" и Studio.')
        self.assertEqual(self.format('Скажи «фигма»', alias=True), 'Скажи «Studio»')
        raw = r'Сохрани "C:\docs. однако\новая строка\результат.txt"'
        self.assertEqual(self.format(raw,style="document"),raw)

    def test_formatting_is_explicit(self):
        self.assertEqual(self.format("привет новая строка мир"),"Привет\nМир.")
        self.assertEqual(self.format("привет новый абзац мир"),"Привет\n\nМир.")
        self.assertEqual(self.format("первое купить хлеб второе позвонить"),
                         "1. Купить хлеб.\n2. Позвонить.")
        self.assertEqual(self.format("подскажи пожалуйста где вход"),"Подскажи, пожалуйста, где вход?")
        self.assertEqual(self.format("«Привет, API!»",first_case="lower"),"«привет, API!»")
        self.assertEqual(self.format("Первая новая строка",edit="off"),"Первая новая строка")

    def test_numeric_signature(self):
        self.assertEqual(editing.numeric_literals("без цифр"), ())
        self.assertEqual(editing.numeric_literals("−15, +10% 15.06 и 15:06"),
                         ("−15", "+10%", "15.06", "15:06"))
        self.assertEqual(editing.numeric_literals("1 500,00 ₽, 02/03/2026, -2.5e-3, 42 и 42."),
                         ("1 500,00 ₽", "02/03/2026", "-2.5e-3", "42", "42"))
        for a,b in (("100", "10"), ("-15","15"), ("+42","-42"), ("15.06","15:06"),
                    ("42 43","43 42"), ("1,25","125"), ("15%", "15"), ("+ 4","4"),
                    ("1\u202f500","1500"), ("$10","€10"), ("2-4","2/4"), ("0,5","0.5")):
            with self.subTest(a=a,b=b):
                self.assertNotEqual(editing.numeric_literals(a),editing.numeric_literals(b))

    def test_cloud_rejects_changed_values(self):
        cfg = dict(storage.DEFAULTS, local=False, edit="openai")
        for a,b in (("1500 рублей", "150 рублей"), ("-15", "15"), ("+42","-42"),
                    ("15.06", "15:06"), ("1,25","125"), ("15%", "15"),
                    ("https://a.test/", "https://b.test/"), ("a@b.test","b@b.test"),
                    ("в пятницу", "в пятницу 1500")):
            raw = "Проверь " + a + "."
            with self.subTest(a=a), patch.object(cloud,"edit",return_value="Проверь " + b + "."):
                self.assertEqual(editing.process(raw,cfg,"",[],[]),(raw,True))
        with patch.object(cloud,"edit",return_value="Переведи 1500 рублей."):
            self.assertEqual(editing.process("переведи 1500 рублей",cfg,"",[],[]),
                             ("Переведи 1500 рублей.",False))

    def test_cloud_cannot_silently_drop_or_add_negatives(self):
        cfg = dict(storage.DEFAULTS, local=False, edit="openai")
        for a,b in (
            ("Не согласен с переносом.", "Согласен с переносом."),
            ("Нет, отправлять нельзя.", "Отправлять нельзя."),
            ("Не нужно, я не поеду.", "Не нужно, я поеду."),
            ("Заказ без доставки.", "Заказ с доставкой."),
            ("Завтра смогу прийти.", "Завтра не смогу прийти."),
            ("Do not post the draft.", "Post the draft."),
            ("I can’t join today.", "I can join today."),
            ("No, we cannot proceed.", "We cannot proceed."),
            ("Never close the window.", "Close the window."),
            ("Without a copy.", "With a copy."),
            ("Я не выбирал purchase.", "Я выбирал purchase."),
        ):
            with self.subTest(a=a), patch.object(cloud, "edit", return_value=b):
                self.assertEqual(editing.process(a, cfg, "", [], []), (a, True))
        for a,b in (
            ("не отправляй сейчас", "Не отправляй сейчас."),
            ("I don't know", "I don’t know."),
            ("it is not ready", "It isn't ready."),
            ("open the notebook", "Open the notebook."),
        ):
            with self.subTest(a=a), patch.object(cloud, "edit", return_value=b):
                self.assertEqual(editing.process(a, cfg, "", [], []), (b, False))

    def test_cloud_editor_skips_recognizable_literals_and_commands(self):
        cfg = dict(storage.DEFAULTS, local=False, edit="openai")
        for s in ("git switch myBranch", "npm run local", "git status", "python3 -m pip --version",
                  "PATH_VAR=foo", "test@example.test", "https://example.test/a?x=3",
                  r'"C:\Мои файлы\фигма.txt"', "foo.bar()"):
            with self.subTest(s=s), patch.object(cloud, "edit", return_value="Changed") as editor:
                self.assertEqual(editing.process(s, cfg, "", [], []), (s, False))
                editor.assert_not_called()
        with patch.object(cloud, "edit", return_value="Git is installed.") as editor:
            self.assertEqual(editing.process("Git is installed", cfg, "", [], []), ("Git is installed.", False))
            editor.assert_called_once()

    def test_cancel_and_failure(self):
        cfg = dict(storage.DEFAULTS, local=False, edit="openai")
        stop = threading.Event()
        stop.set()
        raw = "Исходный текст."
        self.assertEqual(editing.process(raw,cfg,"",[],[],cancel=stop), (raw,False))
        stop.clear()
        with patch.object(cloud,"edit",side_effect=TimeoutError) as call:
            self.assertEqual(editing.process(raw,cfg,"",[],[],cancel=stop), (raw,True))
            self.assertIs(call.call_args.kwargs["cancel"], stop)


if __name__ == "__main__":
    try:
        unittest.main(verbosity=2)
    finally:
        lab.cleanup()
