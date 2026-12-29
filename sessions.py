"""Торговые сессии для циферблата биржевых часов.

Окна заданы местным временем площадки. Перевод в UTC и летнее время
считает zoneinfo, поэтому дуги сами сдвигаются весной и осенью.
Интервалы полуоткрытые: [начало, конец).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import i18n

try:
    ZoneInfo("UTC")
except ZoneInfoNotFoundError as exc:
    raise SystemExit(
        __import__("i18n").t("tz_missing")
    ) from exc

WEEKDAYS = frozenset(range(5))  # пн–пт
SUN_TO_THU = frozenset({6, 0, 1, 2, 3})

SHORT_DAYS = ("пн", "вт", "ср", "чт", "пт", "сб", "вс")
WEEKDAYS_RU = (
    "понедельник",
    "вторник",
    "среда",
    "четверг",
    "пятница",
    "суббота",
    "воскресенье",
)
MONTHS_RU = (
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
)

KIND_RU = {
    "main": "основная",
    "pre": "премаркет",
    "post": "постмаркет",
    "morning": "утро",
    "evening": "вечер",
    "auction": "аукцион",
}
OPEN_RU = {
    "main": "открыта",
    "pre": "премаркет",
    "post": "постмаркет",
    "morning": "утренняя",
    "evening": "вечерняя",
    "auction": "аукцион",
}
# Чем меньше, тем важнее, если окна вдруг пересеклись.
KIND_RANK = {"main": 0, "evening": 1, "morning": 2, "post": 3, "pre": 4, "auction": 5}


def rgb(hex_color: str) -> tuple[float, float, float]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))


@dataclass(frozen=True)
class Span:
    start: tuple[int, int]
    end: tuple[int, int]
    kind: str = "main"


@dataclass(frozen=True)
class Market:
    id: str
    code: str
    name: str
    tz: str
    color: tuple[float, float, float]
    spans: tuple[Span, ...]
    days: frozenset[int] = WEEKDAYS
    group: str = "stock"  # stock | forex
    lane: str | None = None


@dataclass(frozen=True)
class City:
    name: str
    tz: str
    market_id: str


def _m(
    id: str,
    code: str,
    name: str,
    tz: str,
    color: str,
    spans: tuple[Span, ...],
    days: frozenset[int] = WEEKDAYS,
    group: str = "stock",
    lane: str | None = None,
    on_dial: bool = True,
) -> Market:
    if not on_dial:
        resolved = None
    elif lane is None:
        resolved = id
    else:
        resolved = lane
    return Market(id, code, name, tz, rgb(color), spans, days, group, resolved)


# Основная сессия MOEX с 14 сентября 2026: 09:00–19:00 МСК.
# Утро 06:50–09:00, вечер 19:00–23:50. Редкие сессии выходного дня не включены.
MARKETS: tuple[Market, ...] = (
    _m(
        "asx",
        "ASX",
        "Сидней · ASX",
        "Australia/Sydney",
        "#e07a32",
        (
            Span((7, 0), (10, 0), "pre"),
            Span((10, 0), (16, 10), "main"),
        ),
    ),
    _m(
        "tse",
        "TSE",
        "Токио · TSE",
        "Asia/Tokyo",
        "#f0a030",
        (
            Span((9, 0), (11, 30), "main"),
            Span((12, 30), (15, 0), "main"),
        ),
    ),
    _m(
        "hkex",
        "HKEX",
        "Гонконг · HKEX",
        "Asia/Hong_Kong",
        "#e15b4a",
        (
            Span((9, 30), (12, 0), "main"),
            Span((13, 0), (16, 0), "main"),
        ),
    ),
    _m(
        "sse",
        "SSE",
        "Шанхай · SSE / SZSE",
        "Asia/Shanghai",
        "#d34558",
        (
            Span((9, 30), (11, 30), "main"),
            Span((13, 0), (15, 0), "main"),
        ),
    ),
    _m(
        "moex",
        "MOEX",
        "Москва · MOEX",
        "Europe/Moscow",
        "#5b8cff",
        (
            Span((6, 50), (9, 0), "morning"),
            Span((9, 0), (19, 0), "main"),
            Span((19, 0), (23, 50), "evening"),
        ),
    ),
    _m(
        "tasi",
        "TASI",
        "Эр-Рияд · TASI",
        "Asia/Riyadh",
        "#c49a52",
        (
            Span((9, 30), (10, 0), "auction"),
            Span((10, 0), (15, 10), "main"),
        ),
        SUN_TO_THU,
    ),
    _m(
        "lse",
        "LSE",
        "Лондон · LSE",
        "Europe/London",
        "#4c8dff",
        (Span((8, 0), (16, 30), "main"),),
        lane="europe",
    ),
    _m(
        "xetra",
        "XETRA",
        "Франкфурт · Xetra",
        "Europe/Berlin",
        "#4c8dff",
        (Span((9, 0), (17, 30), "main"),),
        lane="europe",
    ),
    _m(
        "b3",
        "B3",
        "Сан-Паулу · B3",
        "America/Sao_Paulo",
        "#2fbf71",
        (Span((10, 0), (17, 0), "main"),),
    ),
    _m(
        "nyse",
        "NYSE",
        "Нью-Йорк · NYSE / Nasdaq",
        "America/New_York",
        "#22c55e",
        (
            Span((4, 0), (9, 30), "pre"),
            Span((9, 30), (16, 0), "main"),
            Span((16, 0), (20, 0), "post"),
        ),
    ),
    _m(
        "tsx",
        "TSX",
        "Торонто · TSX",
        "America/Toronto",
        "#14b8a6",
        (Span((9, 30), (16, 0), "main"),),
    ),
    _m(
        "fx-syd",
        "FX",
        "Сидней · форекс",
        "Australia/Sydney",
        "#e7c15a",
        (Span((7, 0), (16, 0), "main"),),
        group="forex",
        on_dial=False,
    ),
    _m(
        "fx-tyo",
        "FX",
        "Токио · форекс",
        "Asia/Tokyo",
        "#e7c15a",
        (Span((9, 0), (18, 0), "main"),),
        group="forex",
        on_dial=False,
    ),
    _m(
        "fx-lon",
        "FX",
        "Лондон · форекс",
        "Europe/London",
        "#e7c15a",
        (Span((8, 0), (17, 0), "main"),),
        group="forex",
        on_dial=False,
    ),
    _m(
        "fx-ny",
        "FX",
        "Нью-Йорк · форекс",
        "America/New_York",
        "#e7c15a",
        (Span((8, 0), (17, 0), "main"),),
        group="forex",
        on_dial=False,
    ),
)

BY_ID = {m.id: m for m in MARKETS}

LANE_ORDER = ("asx", "tse", "hkex", "sse", "moex", "tasi", "europe", "b3", "nyse", "tsx")
LANE_LABEL = {
    "asx": "Sydney",
    "tse": "Tokyo",
    "hkex": "Hong Kong",
    "sse": "Shanghai",
    "moex": "Moscow",
    "tasi": "Riyadh",
    "europe": "London",
    "b3": "Sao Paulo",
    "nyse": "New York",
    "tsx": "Toronto",
}
LANE_COLOR = {
    "asx": rgb("#e07a32"),
    "tse": rgb("#f0a030"),
    "hkex": rgb("#e15b4a"),
    "sse": rgb("#d34558"),
    "moex": rgb("#5b8cff"),
    "tasi": rgb("#c49a52"),
    "europe": rgb("#4c8dff"),
    "b3": rgb("#2fbf71"),
    "nyse": rgb("#22c55e"),
    "tsx": rgb("#14b8a6"),
}

CITIES = (
    City("Сидней", "Australia/Sydney", "asx"),
    City("Токио", "Asia/Tokyo", "tse"),
    City("Гонконг", "Asia/Hong_Kong", "hkex"),
    City("Эр-Рияд", "Asia/Riyadh", "tasi"),
    City("Москва", "Europe/Moscow", "moex"),
    City("Франкфурт", "Europe/Berlin", "xetra"),
    City("Лондон", "Europe/London", "lse"),
    City("Сан-Паулу", "America/Sao_Paulo", "b3"),
    City("Нью-Йорк", "America/New_York", "nyse"),
    City("Торонто", "America/Toronto", "tsx"),
)

FOREX_ORDER = ("fx-syd", "fx-tyo", "fx-lon", "fx-ny")
STOCK_IDS = tuple(m.id for m in MARKETS if m.group == "stock")


def _wall(day, hh: int, mm: int, tz: ZoneInfo) -> datetime:
    return datetime(day.year, day.month, day.day, hh, mm, tzinfo=tz)


def iter_windows(market: Market, start_day, count: int):
    """Окна [start, end) в UTC для `count` местных дат начиная со start_day."""
    tz = ZoneInfo(market.tz)
    for i in range(count):
        day = start_day + timedelta(days=i)
        if day.weekday() not in market.days:
            continue
        for span in market.spans:
            start = _wall(day, span.start[0], span.start[1], tz)
            end = _wall(day, span.end[0], span.end[1], tz)
            if end <= start:
                end += timedelta(days=1)
            yield span.kind, start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def _nearby(market: Market, now: datetime, back: int = 1, forward: int = 8):
    local_day = now.astimezone(ZoneInfo(market.tz)).date()
    return list(iter_windows(market, local_day - timedelta(days=back), back + forward))


def _hhmm(pair: tuple[int, int]) -> str:
    return f"{pair[0]:02d}:{pair[1]:02d}"


def _range(span: Span) -> str:
    return f"{_hhmm(span.start)}–{_hhmm(span.end)}"


def fmt_delta(delta: timedelta) -> str:
    sec = max(0, int(delta.total_seconds()))
    days, sec = divmod(sec, 86400)
    hours, sec = divmod(sec, 3600)
    minutes, seconds = divmod(sec, 60)
    if days:
        return i18n.t("days_hours", days=days, hours=hours)
    if hours:
        return i18n.t("hours_min", hours=hours, minutes=minutes)
    if minutes:
        return i18n.t("minutes", minutes=minutes)
    return i18n.t("seconds", seconds=seconds)


def fmt_when(moment: datetime, now: datetime, tz_name: str) -> str:
    tz = ZoneInfo(tz_name)
    loc = moment.astimezone(tz)
    now_l = now.astimezone(tz)
    hm = loc.strftime("%H:%M")
    if loc.date() == now_l.date():
        return i18n.t("in", delta=fmt_delta(moment - now))
    if loc.date() == now_l.date() + timedelta(days=1):
        return i18n.t("tomorrow", hm=hm)
    return f"{i18n.short_day(loc.weekday())} {hm}"


def ru_date(moment: datetime) -> str:
    return i18n.format_date(moment)


def _dedupe(arcs: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for start, dur in arcs:
        if dur <= 0:
            continue
        if any(abs(start - s) < 0.02 and abs(dur - d) < 0.02 for s, d in out):
            continue
        out.append((start, dur))
    return out


def _dedupe_kind(arcs: list[tuple[str, float, float]]) -> list[tuple[str, float, float]]:
    out: list[tuple[str, float, float]] = []
    for kind, start, dur in arcs:
        if dur <= 0:
            continue
        if any(
            kind == k and abs(start - s) < 0.02 and abs(dur - d) < 0.02
            for k, s, d in out
        ):
            continue
        out.append((kind, start, dur))
    return out


def zone_abbr(local_now: datetime, tz_name: str) -> str:
    name = local_now.tzname() or ""
    if name and not name.startswith(("+", "-")):
        return name
    fallback = {
        "Asia/Riyadh": "AST",
        "America/Sao_Paulo": "BRT",
    }
    if tz_name in fallback:
        return fallback[tz_name]
    return name or "UTC"


def _to_dial(start: datetime, end: datetime) -> tuple[float, float]:
    start = start.astimezone(timezone.utc)
    hour = start.hour + start.minute / 60 + start.second / 3600
    dur = (end - start).total_seconds() / 3600
    return hour, dur


# Самые плотные минуты кассовой сессии: старт основной сессии и подход к её закрытию.
# Сектор рисуется только пока это окно идёт, а не весь день.
RUSH_MINUTES = 45


def _minutes(pair: tuple[int, int]) -> int:
    return pair[0] * 60 + pair[1]


def _pair(minutes: int) -> tuple[int, int]:
    minutes %= 24 * 60
    return minutes // 60, minutes % 60


def rush_windows(market: Market) -> tuple[tuple[tuple[int, int], tuple[int, int]], ...]:
    """Местные [start, end) открытия и закрытия каждой основной сессии."""
    windows = []
    for span in market.spans:
        if span.kind != "main":
            continue
        start = _minutes(span.start)
        end = _minutes(span.end)
        length = end - start
        if length < 60:
            continue
        rush = min(RUSH_MINUTES, length // 3)
        if rush < 20:
            continue
        windows.append((_pair(start), _pair(start + rush)))
        windows.append((_pair(end - rush), _pair(end)))
    return tuple(windows)


def live_rush_arcs(market: Market, now: datetime) -> list[tuple[float, float]]:
    """Дуги циферблата для окон, внутри которых биржа находится прямо сейчас."""
    windows = rush_windows(market)
    if not windows:
        return []
    tz = ZoneInfo(market.tz)
    local = now.astimezone(tz)
    if local.weekday() not in market.days:
        return []
    arcs: list[tuple[float, float]] = []
    for start_hm, end_hm in windows:
        start = _wall(local.date(), start_hm[0], start_hm[1], tz)
        end = _wall(local.date(), end_hm[0], end_hm[1], tz)
        if end <= start:
            end += timedelta(days=1)
        if start <= now < end:
            arcs.append(_to_dial(start, end))
    return arcs


@dataclass
class MarketView:
    market: Market
    open: bool
    kind: str | None
    trading_today: bool
    primary: str
    secondary: str
    tone: str
    local_line: str
    utc_line: str
    extra_line: str
    dial_main: list[tuple[float, float]]
    dial_extra: list[tuple[str, float, float]]
    sort_seconds: float


@dataclass
class OverlapView:
    major_now: bool
    asia_now: bool
    title: str
    subtitle: str
    tone: str
    major_arcs: list[tuple[float, float]] = field(default_factory=list)
    asia_arcs: list[tuple[float, float]] = field(default_factory=list)


@dataclass
class ClockState:
    now: datetime
    markets: dict[str, MarketView]
    overlap: OverlapView
    open_stocks: int


def _schedule_day(market: Market, now: datetime):
    local = now.astimezone(ZoneInfo(market.tz)).date()
    for i in range(8):
        day = local + timedelta(days=i)
        if day.weekday() in market.days:
            return day
    return local


def describe(market: Market, now: datetime) -> MarketView:
    tz = ZoneInfo(market.tz)
    local_now = now.astimezone(tz)
    trading_today = local_now.weekday() in market.days
    windows = _nearby(market, now)
    active = [w for w in windows if w[1] <= now < w[2]]
    active.sort(key=lambda w: KIND_RANK.get(w[0], 9))
    current = active[0] if active else None

    future = [w for w in windows if w[1] > now]
    future.sort(key=lambda w: w[1])
    nxt = future[0] if future else None

    today_windows = [
        w for w in windows if w[1].astimezone(tz).date() == local_now.date()
    ]
    ended = any(en <= now for _, _, en in today_windows)
    upcoming_today = any(st > now for _, st, _ in today_windows)
    lunch = current is None and ended and upcoming_today

    sched = list(iter_windows(market, _schedule_day(market, now), 1))
    dial_main = _dedupe([_to_dial(st, en) for kind, st, en in sched if kind == "main"])
    dial_extra = _dedupe_kind(
        [(kind, *_to_dial(st, en)) for kind, st, en in sched if kind != "main"]
    )

    abbr = zone_abbr(local_now, market.tz)
    main_local = ", ".join(_range(s) for s in market.spans if s.kind == "main")
    extra_bits = [
        f"{i18n.t('kind.' + s.kind)} {_range(s)}" for s in market.spans if s.kind != "main"
    ]
    utc_main = ", ".join(
        f"{st.strftime('%H:%M')}–{en.strftime('%H:%M')}"
        for kind, st, en in sched
        if kind == "main"
    )

    if current is not None:
        tone = "open" if current[0] == "main" else "extra"
        primary = i18n.t("open." + current[0])
        secondary = i18n.t("left", delta=fmt_delta(current[2] - now))
        sort_seconds = (current[2] - now).total_seconds()
    elif lunch:
        tone = "lunch"
        primary = i18n.t("lunch")
        secondary = fmt_when(nxt[1], now, market.tz) if nxt else ""
        sort_seconds = (nxt[1] - now).total_seconds() if nxt else 1e12
    elif not trading_today:
        tone = "weekend"
        primary = i18n.t("weekend")
        secondary = fmt_when(nxt[1], now, market.tz) if nxt else ""
        sort_seconds = (nxt[1] - now).total_seconds() if nxt else 1e12
    else:
        tone = "closed"
        primary = i18n.t("closed")
        secondary = fmt_when(nxt[1], now, market.tz) if nxt else ""
        sort_seconds = (nxt[1] - now).total_seconds() if nxt else 1e12

    return MarketView(
        market=market,
        open=current is not None,
        kind=current[0] if current else None,
        trading_today=trading_today,
        primary=primary,
        secondary=secondary,
        tone=tone,
        local_line=f"{main_local} {abbr}".strip(),
        utc_line=f"{utc_main} UTC" if utc_main else "",
        extra_line=" · ".join(extra_bits),
        dial_main=dial_main,
        dial_extra=dial_extra,
        sort_seconds=sort_seconds,
    )


def _intersect(a, b):
    out = []
    for a0, a1 in a:
        for b0, b1 in b:
            start, end = max(a0, b0), min(a1, b1)
            if end > start:
                out.append((start, end))
    out.sort()
    return out


def _overlap(now: datetime) -> OverlapView:
    lon = _nearby(BY_ID["fx-lon"], now, back=0, forward=6)
    ny = _nearby(BY_ID["fx-ny"], now, back=0, forward=6)
    tyo = _nearby(BY_ID["fx-tyo"], now, back=0, forward=6)
    major = _intersect([(s, e) for _, s, e in lon], [(s, e) for _, s, e in ny])
    asia = _intersect([(s, e) for _, s, e in tyo], [(s, e) for _, s, e in lon])

    def flags(intervals):
        active = next(((s, e) for s, e in intervals if s <= now < e), None)
        nxt = next((s for s, e in intervals if s > now), None)
        return active, nxt

    major_on, major_next = flags(major)
    asia_on, asia_next = flags(asia)

    # Дуги — положение ближайшего пересечения на суточном круге.
    def arcs(intervals):
        chosen = [iv for iv in intervals if iv[1] > now][:1] or intervals[:1]
        return _dedupe([_to_dial(s, e) for s, e in chosen])

    if major_on:
        title = i18n.t("vol_hot")
        subtitle = i18n.t("vol_hot_sub", delta=fmt_delta(major_on[1] - now))
        tone = "hot"
    elif asia_on:
        title = i18n.t("vol_asia")
        subtitle = i18n.t("vol_asia_sub", delta=fmt_delta(asia_on[1] - now))
        tone = "warm"
    elif major_next is not None:
        title = i18n.t("vol_next")
        subtitle = i18n.t("vol_next_sub", delta=fmt_delta(major_next - now))
        tone = "idle"
    else:
        title = i18n.t("vol_next")
        subtitle = i18n.t("vol_none")
        tone = "idle"

    return OverlapView(
        major_now=major_on is not None,
        asia_now=asia_on is not None and major_on is None,
        title=title,
        subtitle=subtitle,
        tone=tone,
        major_arcs=arcs(major),
        asia_arcs=arcs(asia),
    )


def build_state(now: datetime | None = None) -> ClockState:
    if now is None:
        now = datetime.now(timezone.utc)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    markets = {m.id: describe(m, now) for m in MARKETS}
    open_stocks = sum(1 for m in markets.values() if m.market.group == "stock" and m.open)
    return ClockState(now=now, markets=markets, overlap=_overlap(now), open_stocks=open_stocks)


def stock_views(state: ClockState) -> list[MarketView]:
    views = [state.markets[i] for i in STOCK_IDS]
    views.sort(key=lambda v: (0 if v.open else 1, v.sort_seconds, v.market.name))
    return views


def lane_markets(lane: str) -> list[Market]:
    return [m for m in MARKETS if m.lane == lane]


def check() -> None:
    def near(a, b, eps=0.03):
        if abs(a - b) > eps:
            raise SystemExit(f"FAIL {a} != {b}")

    ny = ZoneInfo("America/New_York")
    off = datetime(2026, 11, 30, 12, tzinfo=ny).utcoffset()
    if off != timedelta(hours=-5):
        raise SystemExit(f"FAIL NY offset {off}")

    monday = datetime(2026, 11, 30, 15, 0, tzinfo=timezone.utc)
    st = build_state(monday)
    nyse = st.markets["nyse"]
    if not (nyse.open and nyse.kind == "main"):
        raise SystemExit(f"FAIL NYSE {nyse.primary}")
    if not st.markets["lse"].open or not st.markets["xetra"].open:
        raise SystemExit("FAIL Europe should be open at 15:00 UTC")
    if not st.markets["moex"].open or st.markets["moex"].kind != "main":
        raise SystemExit(f"FAIL MOEX {st.markets['moex'].primary} {st.markets['moex'].kind}")
    if st.markets["tse"].open:
        raise SystemExit("FAIL TSE should be closed at 15:00 UTC")
    near(nyse.dial_main[0][0], 14.5)
    near(nyse.dial_main[0][1], 6.5)
    pre = next(a for a in nyse.dial_extra if a[0] == "pre")
    near(pre[1], 9.0)
    near(pre[2], 5.5)
    if not st.overlap.major_now:
        raise SystemExit("FAIL expected London/NY overlap")

    asx = st.markets["asx"]
    near(asx.dial_main[0][0], 23.0)
    near(asx.dial_main[0][1], 6 + 10 / 60)
    near(asx.dial_extra[0][1], 20.0)
    near(asx.dial_extra[0][2], 3.0)

    early = datetime(2026, 11, 30, 1, 0, tzinfo=timezone.utc)
    st = build_state(early)
    if not st.markets["tse"].open or not st.markets["asx"].open:
        raise SystemExit("FAIL Asia cash should be open at 01:00 UTC")
    if st.markets["hkex"].open:
        raise SystemExit("FAIL HKEX opens 01:30 UTC")

    lunch = datetime(2026, 11, 30, 3, 0, tzinfo=timezone.utc)
    if build_state(lunch).markets["tse"].tone != "lunch":
        raise SystemExit("FAIL TSE lunch at 03:00 UTC")

    eve = datetime(2026, 11, 30, 16, 30, tzinfo=timezone.utc)
    moex = build_state(eve).markets["moex"]
    if not (moex.open and moex.kind == "evening"):
        raise SystemExit(f"FAIL MOEX evening {moex.kind} {moex.primary}")

    sunday = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
    st = build_state(sunday)
    if st.markets["nyse"].trading_today:
        raise SystemExit("FAIL NYSE weekend")
    if not st.markets["tasi"].open:
        raise SystemExit("FAIL TASI should still be open Sunday 12:00 UTC")
    if st.markets["fx-syd"].open:
        raise SystemExit("FAIL Sydney FX opens later on Sunday")

    syd = datetime(2026, 11, 29, 20, 30, tzinfo=timezone.utc)
    st = build_state(syd)
    if not st.markets["fx-syd"].open:
        raise SystemExit("FAIL Sydney FX should be open Sunday 20:30 UTC")
    if not st.markets["asx"].open or st.markets["asx"].kind != "pre":
        raise SystemExit(f"FAIL ASX pre-open {st.markets['asx'].kind}")
    if st.markets["nyse"].tone != "weekend":
        raise SystemExit("FAIL NY still weekend")

    london_open = datetime(2026, 11, 30, 8, 10, tzinfo=timezone.utc)
    london_mid = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)
    london_close = datetime(2026, 11, 30, 16, 10, tzinfo=timezone.utc)
    ny_open = datetime(2026, 11, 30, 14, 40, tzinfo=timezone.utc)
    tokyo_open = datetime(2026, 11, 30, 0, 10, tzinfo=timezone.utc)
    tokyo_mid = datetime(2026, 11, 30, 1, 20, tzinfo=timezone.utc)
    tokyo_morn_close = datetime(2026, 11, 30, 2, 0, tzinfo=timezone.utc)
    if not live_rush_arcs(BY_ID["lse"], london_open):
        raise SystemExit("FAIL LSE opening rush")
    if live_rush_arcs(BY_ID["lse"], london_mid):
        raise SystemExit("FAIL LSE should be quiet at midday")
    if not live_rush_arcs(BY_ID["lse"], london_close):
        raise SystemExit("FAIL LSE closing rush")
    if not live_rush_arcs(BY_ID["nyse"], ny_open):
        raise SystemExit("FAIL NYSE opening rush")
    if live_rush_arcs(BY_ID["nyse"], london_close):
        raise SystemExit("FAIL NYSE is mid-session at 16:10 UTC")
    if live_rush_arcs(BY_ID["nyse"], sunday):
        raise SystemExit("FAIL NYSE rush on weekend")
    if not live_rush_arcs(BY_ID["tse"], tokyo_open):
        raise SystemExit("FAIL TSE opening rush")
    if live_rush_arcs(BY_ID["tse"], tokyo_mid):
        raise SystemExit("FAIL TSE rush should have ended")
    if not live_rush_arcs(BY_ID["tse"], tokyo_morn_close):
        raise SystemExit("FAIL TSE morning close")
    if live_rush_arcs(BY_ID["asx"], syd):
        raise SystemExit("FAIL premarket is not the cash open")

    print("sessions ok")
    now = datetime.now(timezone.utc)
    cur = build_state(now)
    print(f"now {now:%Y-%m-%d %H:%M} UTC  {cur.overlap.title}: {cur.overlap.subtitle}")
    for view in list(cur.markets[i] for i in FOREX_ORDER) + stock_views(cur):
        mark = "OPEN" if view.open else "----"
        print(
            f"  {mark} {view.market.name:28} {view.primary:12} {view.secondary:22} "
            f"{view.local_line}  |  {view.utc_line}"
        )


if __name__ == "__main__":
    check()
