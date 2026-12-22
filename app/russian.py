"""Conservative, context-bound normalization of spoken Russian dates, times and amounts."""

from __future__ import annotations

import re
from calendar import monthrange

UNITS = "ноль один два три четыре пять шесть семь восемь девять".split()
TEENS = "десять одиннадцать двенадцать тринадцать четырнадцать пятнадцать шестнадцать семнадцать восемнадцать девятнадцать".split()
TENS = "двадцать тридцать сорок пятьдесят шестьдесят семьдесят восемьдесят девяносто".split()
HUNDREDS = "сто двести триста четыреста пятьсот шестьсот семьсот восемьсот девятьсот".split()
DIGITS = {
    **{word: i for i, word in enumerate(UNITS + TEENS)},
    **{word: i * 10 for i, word in enumerate(TENS, 2)},
    **{word: i * 100 for i, word in enumerate(HUNDREDS, 1)},
    "одна": 1,
    "одно": 1,
    "две": 2,
}
SCALES = {
    form: scale
    for scale, forms in [
        (1000, "тысяча тысячи тысяч тысячу"),
        (1000000, "миллион миллиона миллионов"),
        (1000000000, "миллиард миллиарда миллиардов"),
    ]
    for form in forms.split()
}
MONTHS = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()
ORDINALS = (
    "первое второе третье четвертое пятое шестое седьмое восьмое девятое десятое "
    "одиннадцатое двенадцатое тринадцатое четырнадцатое пятнадцатое шестнадцатое "
    "семнадцатое восемнадцатое девятнадцатое двадцатое"
).split()
GENITIVES = (
    "первого второго третьего четвертого пятого шестого седьмого восьмого девятого десятого "
    "одиннадцатого двенадцатого тринадцатого четырнадцатого пятнадцатого шестнадцатого "
    "семнадцатого восемнадцатого девятнадцатого двадцатого"
).split()
DAYS = {}
for forms, thirtieth in ((ORDINALS, "тридцатое"), (GENITIVES, "тридцатого")):
    DAYS.update({word: i for i, word in enumerate(forms, 1)})
    DAYS.update({"двадцать " + word: i for i, word in enumerate(forms[:9], 21)})
    DAYS[thirtieth] = 30
    DAYS["тридцать " + forms[0]] = 31


def alternatives(words) -> str:
    return "(?:" + "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True)) + ")"


DATE = re.compile(
    r"\b(" + alternatives(DAYS).replace("е", "[её]") + r") +(" + alternatives(MONTHS) + r")\b", re.I
)
NUM = rf"(?:{alternatives(DIGITS.keys() | SCALES.keys())}|\d+(?:[.,]\d+)?)"
MONEY = re.compile(
    rf"\b{NUM}(?: +{NUM})*\b(?= +(?:рубл(?:ь|я|ей)|евро|доллар(?:а|ов)?|копе(?:йка|йки|ек)|"
    r"процент(?:а|ов)?|минут(?:а|ы|у)?|час(?:а|ов)?|килограмм(?:а|ов)?|метр(?:а|ов)?|"
    r"километр(?:а|ов)?|секунд(?:а|ы|у)?|байт(?:а|ов)?|гигабайт(?:а|ов)?)\b)",
    re.I,
)
HOUR = alternatives(UNITS + TEENS + ["двадцать один", "двадцать два", "двадцать три", "двадцать"])
MINUTE = alternatives([t + " " + u for t in TENS[:4] for u in UNITS[1:]] + TENS[:4] + TEENS + UNITS)
CLOCK = re.compile(
    rf"\b(?P<hour>{HOUR}|\d{{1,2}})(?: +час(?:а|ов)?)?"
    rf"(?: +(?P<minute>{MINUTE}|\d{{1,2}}) +минут(?:а|ы|у)?)?"
    r" +(?P<period>утра|вечера|дня|ночи)\b",
    re.I,
)
EXACT = re.compile(
    rf"\b(в|к|на|до|после) +({HOUR}|\d{{1,2}}) +час(?:а|ов)? +({MINUTE}|\d{{1,2}}) +минут(?:а|ы|у)?\b",
    re.I,
)


def parse_cardinal(text: str) -> int | None:
    """Reject repeated magnitudes and mixed digit sequences instead of silently summing them."""
    if text.isdecimal():
        return int(text)
    total = part = 0
    scale_limit = 10**12
    allowed = 1000
    words = text.casefold().split()
    if not words:
        return None
    for word in words:
        if word in SCALES:
            factor = SCALES[word]
            if factor >= scale_limit or (not part and (total or factor > 1000)):
                return None
            total += (part or 1) * factor
            part = 0
            scale_limit = factor
            allowed = 1000
            continue
        if word.isdecimal():
            if part or len(word) > 3 or word.startswith("0"):
                return None
            part = int(word)
            allowed = 0
            continue
        value = DIGITS.get(word)
        if value is None or value >= allowed or (value == 0 and len(words) > 1):
            return None
        part += value
        allowed = 100 if value >= 100 else 10 if value >= 20 else 0
    return total + part


def date_match(m: re.Match) -> str:
    day = DAYS[m[1].casefold().replace("ё", "е")]
    month = MONTHS.index(m[2].casefold()) + 1
    # Do not silently drop a tens word in an invalid day like "тридцать второе".
    if re.search(r"\b(?:двадцать|тридцать) +$", m.string[:m.start()], re.I):
        return m[0]
    year = re.match(r" +([12][0-9]{3})\b", m.string[m.end():])
    if day > monthrange(int(year[1]) if year else 2000, month)[1]:
        return m[0]
    return f"{day} {m[2].casefold()}"


def time_match(m: re.Match) -> str:
    hour = parse_cardinal(m["hour"])
    minute = parse_cardinal(m["minute"] or "0")
    period = m["period"].casefold()
    if hour is None or minute is None or not 1 <= hour <= 12 or minute > 59:
        return m[0]
    before = m.string[: m.start()]
    if re.search(r"\d[:.,]$|\b(?:двадцать|тридцать|сорок|пятьдесят|сто) +$", before, re.I):
        return m[0]
    # Repetition, duration and birthdays take precedence over a time reading.
    if re.search(r"\bза +$", before, re.I) and not re.search(r"\bчас(?:а|ов)?\b", m[0], re.I):
        return m[0]
    if re.match(r" +(?:назад|подряд|спустя|раньше|позже|рождения)\b", m.string[m.end():], re.I):
        return m[0]
    if period == "дня":
        if re.search(
            r"\b(?:раз|раза|пауза|перерыв|срок|сроком|растянуть|уехать|нужно|заявка) +(?:на|в) +$",
            before,
            re.I,
        ):
            return m[0]
        if re.search(r"\bна +$", before, re.I) and not re.search(
            r"\b(?:назнач\w*|перен\w*|встреч\w*|созвон\w*) +на +$", before, re.I
        ):
            return m[0]
        if not re.search(
            r"\b(?:в|на|к|ровно|сейчас) +$", before, re.I
        ) and not re.search(r"\bчас(?:а|ов)?\b", m[0], re.I):
            return m[0]
        if 1 <= hour <= 5:
            hour += 12
        elif hour != 12:
            return m[0]
    if period == "вечера":
        if hour < 4 or hour == 12:
            return m[0]
        hour += 12
    if period == "ночи":
        if hour == 12:
            hour = 0
        elif hour > 5:
            return m[0]
    return f"{hour:02d}:{minute:02d}"


def exact_match(m: re.Match) -> str:
    h = parse_cardinal(m[2])
    minute = parse_cardinal(m[3])
    if h is None or minute is None or h > 23 or minute > 59:
        return m[0]
    return f"{m[1]} {h:02d}:{minute:02d}"


def numbers(text: str) -> str:
    text = DATE.sub(date_match, text)
    text = CLOCK.sub(time_match, text)
    text = EXACT.sub(exact_match, text)

    def amount(m):
        if m[0].isdecimal() or re.search(r"\d[.,]\d", m[0]):
            return m[0]
        value = parse_cardinal(m[0])
        return m[0] if value is None else str(value)

    return MONEY.sub(amount, text)
