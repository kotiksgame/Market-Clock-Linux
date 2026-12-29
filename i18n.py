"""Русский и английский текст интерфейса биржевых часов."""

from __future__ import annotations

import json
import locale
import os
import sys
from pathlib import Path

LANGS = ("ru", "en")
_lang = "ru"

STRINGS = {
    "ru": {
        "app": "Биржевые часы",
        "forex": "Форекс",
        "stocks": "Биржи",
        "stocks_closed": "Биржи · сейчас закрыты",
        "stocks_open": "Биржи · {status}",
        "open_1": "открыта {n} биржа",
        "open_2": "открыто {n} биржи",
        "open_5": "открыто {n} бирж",
        "above": "Поверх всех окон",
        "language": "Язык",
        "local_tz": "местное",
        "note": (
            "Золотая дуга — Лондон и Нью-Йорк вместе. "
            "Светло-зелёный сектор — первые и последние 45 минут каждой основной сессии, только пока они идут. "
            "Дуги в сутках UTC, с летним временем и выходными. Праздники бирж не учтены."
        ),
        "open.main": "открыта",
        "open.pre": "премаркет",
        "open.post": "постмаркет",
        "open.morning": "утренняя",
        "open.evening": "вечерняя",
        "open.auction": "аукцион",
        "kind.main": "основная",
        "kind.pre": "премаркет",
        "kind.post": "постмаркет",
        "kind.morning": "утро",
        "kind.evening": "вечер",
        "kind.auction": "аукцион",
        "lunch": "перерыв",
        "weekend": "выходной",
        "closed": "закрыта",
        "left": "ещё {delta}",
        "in": "через {delta}",
        "tomorrow": "завтра {hm}",
        "days_hours": "{days} д {hours} ч",
        "hours_min": "{hours} ч {minutes:02d} мин",
        "minutes": "{minutes} мин",
        "seconds": "{seconds} с",
        "vol_hot": "Высокая волатильность",
        "vol_hot_sub": "Лондон и Нью-Йорк · ещё {delta}",
        "vol_asia": "Токио и Лондон",
        "vol_asia_sub": "пересечение сессий · ещё {delta}",
        "vol_next": "Лондон + Нью-Йорк",
        "vol_next_sub": "пересечение через {delta}",
        "vol_none": "на этой неделе пересечения нет",
        "tz_missing": "Нет базы часовых поясов. На Windows установите пакет: pip install tzdata",
        "market.asx": "Сидней · ASX",
        "market.tse": "Токио · TSE",
        "market.hkex": "Гонконг · HKEX",
        "market.sse": "Шанхай · SSE / SZSE",
        "market.moex": "Москва · MOEX",
        "market.tasi": "Эр-Рияд · TASI",
        "market.lse": "Лондон · LSE",
        "market.xetra": "Франкфурт · Xetra",
        "market.b3": "Сан-Паулу · B3",
        "market.nyse": "Нью-Йорк · NYSE / Nasdaq",
        "market.tsx": "Торонто · TSX",
        "market.fx-syd": "Сидней · форекс",
        "market.fx-tyo": "Токио · форекс",
        "market.fx-lon": "Лондон · форекс",
        "market.fx-ny": "Нью-Йорк · форекс",
        "city.asx": "Сидней",
        "city.tse": "Токио",
        "city.hkex": "Гонконг",
        "city.tasi": "Эр-Рияд",
        "city.moex": "Москва",
        "city.xetra": "Франкфурт",
        "city.lse": "Лондон",
        "city.b3": "Сан-Паулу",
        "city.nyse": "Нью-Йорк",
        "city.tsx": "Торонто",
    },
    "en": {
        "app": "Market Clock",
        "forex": "Forex",
        "stocks": "Exchanges",
        "stocks_closed": "Exchanges · closed now",
        "stocks_open": "Exchanges · {status}",
        "open_1": "{n} exchange open",
        "open_2": "{n} exchanges open",
        "open_5": "{n} exchanges open",
        "above": "Always on top",
        "language": "Language",
        "local_tz": "local",
        "note": (
            "The gold arc is London and New York together. "
            "The light-green sector is the first and last 45 minutes of each main session, and only while that window is open. "
            "Arcs are UTC, with daylight saving and weekends. Exchange holidays are not included."
        ),
        "open.main": "open",
        "open.pre": "pre-market",
        "open.post": "after hours",
        "open.morning": "morning",
        "open.evening": "evening",
        "open.auction": "auction",
        "kind.main": "main",
        "kind.pre": "pre-market",
        "kind.post": "after hours",
        "kind.morning": "morning",
        "kind.evening": "evening",
        "kind.auction": "auction",
        "lunch": "lunch",
        "weekend": "weekend",
        "closed": "closed",
        "left": "{delta} left",
        "in": "in {delta}",
        "tomorrow": "tomorrow {hm}",
        "days_hours": "{days}d {hours}h",
        "hours_min": "{hours}h {minutes:02d}m",
        "minutes": "{minutes} min",
        "seconds": "{seconds}s",
        "vol_hot": "High volatility",
        "vol_hot_sub": "London and New York · {delta} left",
        "vol_asia": "Tokyo and London",
        "vol_asia_sub": "session overlap · {delta} left",
        "vol_next": "London + New York",
        "vol_next_sub": "overlap in {delta}",
        "vol_none": "no overlap this week",
        "tz_missing": "Time zone database is missing. On Windows install it with: pip install tzdata",
        "market.asx": "Sydney · ASX",
        "market.tse": "Tokyo · TSE",
        "market.hkex": "Hong Kong · HKEX",
        "market.sse": "Shanghai · SSE / SZSE",
        "market.moex": "Moscow · MOEX",
        "market.tasi": "Riyadh · TASI",
        "market.lse": "London · LSE",
        "market.xetra": "Frankfurt · Xetra",
        "market.b3": "Sao Paulo · B3",
        "market.nyse": "New York · NYSE / Nasdaq",
        "market.tsx": "Toronto · TSX",
        "market.fx-syd": "Sydney · forex",
        "market.fx-tyo": "Tokyo · forex",
        "market.fx-lon": "London · forex",
        "market.fx-ny": "New York · forex",
        "city.asx": "Sydney",
        "city.tse": "Tokyo",
        "city.hkex": "Hong Kong",
        "city.tasi": "Riyadh",
        "city.moex": "Moscow",
        "city.xetra": "Frankfurt",
        "city.lse": "London",
        "city.b3": "Sao Paulo",
        "city.nyse": "New York",
        "city.tsx": "Toronto",
    },
}

WEEKDAYS = {
    "ru": (
        "понедельник",
        "вторник",
        "среда",
        "четверг",
        "пятница",
        "суббота",
        "воскресенье",
    ),
    "en": (
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    ),
}
MONTHS = {
    "ru": (
        "января",
        "февраля",
        "марта",
        "апреля",
        "мая",
        "июня",
        "июля",
        "августа",
        "сентября",
        "октября",
        "ноября",
        "декабря",
    ),
    "en": (
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ),
}
SHORT_DAYS = {
    "ru": ("пн", "вт", "ср", "чт", "пт", "сб", "вс"),
    "en": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"),
}


def current() -> str:
    return _lang


def t(key: str, **kwargs) -> str:
    text = STRINGS.get(_lang, STRINGS["en"]).get(key) or STRINGS["en"].get(key) or key
    return text.format(**kwargs) if kwargs else text


def market_title(market_id: str) -> str:
    return t(f"market.{market_id}")


def city_title(market_id: str) -> str:
    return t(f"city.{market_id}")


def format_date(moment) -> str:
    weekday = WEEKDAYS[_lang][moment.weekday()]
    month = MONTHS[_lang][moment.month - 1]
    if _lang == "en":
        return f"{weekday}, {month} {moment.day}"
    return f"{weekday}, {moment.day} {month}"


def short_day(weekday: int) -> str:
    return SHORT_DAYS[_lang][weekday]


def plural_open(n: int) -> str:
    if _lang == "en":
        return t("open_1" if n == 1 else "open_5", n=n)
    if n % 10 == 1 and n % 100 != 11:
        return t("open_1", n=n)
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return t("open_2", n=n)
    return t("open_5", n=n)


def settings_path() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home()))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "market-clock" / "settings.json"


def detect_lang() -> str:
    saved = _read_saved()
    if saved in LANGS:
        return saved
    raw = locale.getlocale()[0] or os.environ.get("LANG", "") or ""
    return "ru" if raw.lower().startswith("ru") else "en"


def set_lang(lang: str, save: bool = True) -> str:
    global _lang
    _lang = lang if lang in LANGS else "en"
    if save:
        path = settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"lang": _lang}), encoding="utf-8")
    return _lang


def _read_saved() -> str | None:
    path = settings_path()
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    lang = data.get("lang")
    return lang if lang in LANGS else None


def load() -> str:
    return set_lang(detect_lang(), save=False)
