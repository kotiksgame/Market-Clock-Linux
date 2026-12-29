#!/usr/bin/env python3
"""Биржевые часы для Linux, Windows и macOS.

Суточный циферблат UTC: цветные дуги — сессии площадок, стрелка суток
показывает, какое сейчас место в торговых сутках. Сверху — местное время
городов. Справа — кто открыт и когда откроется следующая сессия.

Запуск: python3 market_clock.py
"""

from __future__ import annotations

import argparse
import math
import signal
import sys
import warnings
from datetime import timezone
from zoneinfo import ZoneInfo

import i18n
import platform_support

platform_support.prepare_runtime()

import cairo

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")

from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo

from sessions import (
    BY_ID,
    CITIES,
    FOREX_ORDER,
    LANE_COLOR,
    LANE_LABEL,
    LANE_ORDER,
    build_state,
    lane_markets,
    live_rush_arcs,
    ru_date,
    stock_views,
)
from i18n import city_title, market_title, plural_open, t

RUSH_COLOR = (0.64, 0.95, 0.62)

BG = (0.071, 0.078, 0.094)
PANEL = (0.094, 0.110, 0.133)
PANEL_RGBA = Gdk.RGBA(PANEL[0], PANEL[1], PANEL[2], 1)
HOVER_RGBA = Gdk.RGBA(0.16, 0.19, 0.24, 1)
TONE_HEX = {
    "open": "#6ee7b7",
    "extra": "#fbbf24",
    "lunch": "#f0a030",
    "closed": "#9aa3ad",
    "weekend": "#6b7280",
}
BANNER_BG = {
    "hot": Gdk.RGBA(0.23, 0.18, 0.08, 1),
    "warm": Gdk.RGBA(0.17, 0.16, 0.09, 1),
    "idle": Gdk.RGBA(0.13, 0.15, 0.18, 1),
}
BANNER_BAR = {
    "hot": (0.93, 0.76, 0.32),
    "warm": (0.86, 0.62, 0.28),
    "idle": (0.45, 0.52, 0.62),
}


def esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def hour_angle(hour: float) -> float:
    """0 суток — сверху, дальше по часовой."""
    return -math.pi / 2 + (hour / 24.0) * 2 * math.pi


def face_angle(fraction: float) -> float:
    return -math.pi / 2 + fraction * 2 * math.pi


def paint_text(
    cr,
    widget,
    text,
    x,
    y,
    size,
    color,
    anchor="c",
    weight=Pango.Weight.NORMAL,
    family="DejaVu Sans",
    rot=0.0,
):
    if len(color) == 3:
        color = (*color, 1.0)
    layout = widget.create_pango_layout(text)
    fd = Pango.FontDescription()
    fd.set_family(family)
    fd.set_absolute_size(size * Pango.SCALE)
    fd.set_weight(weight)
    layout.set_font_description(fd)
    PangoCairo.update_layout(cr, layout)
    width, height = layout.get_pixel_size()
    cr.save()
    cr.translate(x, y)
    if rot:
        cr.rotate(rot)
    if anchor == "l":
        cr.move_to(0, -height / 2)
    else:
        cr.move_to(-width / 2, -height / 2)
    cr.set_source_rgba(*color)
    PangoCairo.show_layout(cr, layout)
    cr.restore()
    return width, height


def rounded(cr, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


def stroke_span(cr, cx, cy, radius, start, dur, width, color):
    if dur <= 0.02:
        return
    cr.set_line_width(width)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_source_rgba(*color)

    def arc(a, b):
        if b - a <= 0.02:
            return
        cr.new_path()
        cr.arc(cx, cy, radius, hour_angle(a), hour_angle(b))
        cr.stroke()

    if start + dur <= 24:
        arc(start, start + dur)
    else:
        arc(start, 24)
        arc(0, start + dur - 24)


def build_icon():
    size = 64
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    cr = cairo.Context(surface)
    cr.set_source_rgb(*BG)
    cr.arc(32, 32, 30, 0, 2 * math.pi)
    cr.fill()
    cr.set_line_width(5)
    cr.set_line_cap(cairo.LINE_CAP_BUTT)
    cr.set_source_rgb(0.88, 0.48, 0.20)
    cr.arc(32, 32, 22, hour_angle(21), hour_angle(24))
    cr.stroke()
    cr.arc(32, 32, 22, hour_angle(0), hour_angle(6))
    cr.stroke()
    cr.set_source_rgb(0.30, 0.55, 1)
    cr.arc(32, 32, 22, hour_angle(7), hour_angle(16.5))
    cr.stroke()
    cr.set_source_rgb(0.13, 0.77, 0.37)
    cr.arc(32, 32, 22, hour_angle(14.5), hour_angle(21))
    cr.stroke()
    cr.set_source_rgb(0.95, 0.95, 0.96)
    cr.set_line_width(2)
    ang = hour_angle(20.4)
    cr.move_to(32 - 4 * math.cos(ang), 32 - 4 * math.sin(ang))
    cr.line_to(32 + 18 * math.cos(ang), 32 + 18 * math.sin(ang))
    cr.stroke()
    return Gdk.pixbuf_get_from_surface(surface, 0, 0, size, size)


class CityBar(Gtk.DrawingArea):
    def __init__(self):
        super().__init__()
        self.set_size_request(-1, 138)
        self.state = None
        self.hover = None
        self.connect("draw", self.on_draw)

    def on_draw(self, _widget, cr):
        state = self.state
        if state is None:
            return False
        width = self.get_allocated_width()
        height = self.get_allocated_height()
        cr.set_source_rgb(*BG)
        cr.paint()
        n = len(CITIES)
        if n == 0 or width < 20:
            return False
        slot = width / n
        utc_day = state.now.date()
        for i, city in enumerate(CITIES):
            view = state.markets[city.market_id]
            local = state.now.astimezone(ZoneInfo(city.tz))
            cx = slot * i + slot / 2
            radius = min(slot * 0.30, 34)
            cy = 18 + radius
            open_now = view.open
            rim = view.market.color if open_now else (0.28, 0.31, 0.36)
            if self.hover and view.market.lane == self.hover:
                cr.set_source_rgba(*view.market.color, 0.35)
                cr.arc(cx, cy, radius + 5, 0, 2 * math.pi)
                cr.fill()

            cr.arc(cx, cy, radius, 0, 2 * math.pi)
            cr.set_source_rgb(0.05, 0.055, 0.07)
            cr.fill_preserve()
            cr.set_source_rgb(*rim)
            cr.set_line_width(2.4 if open_now else 1.4)
            cr.stroke()

            cr.set_source_rgba(0.75, 0.78, 0.82, 0.9)
            cr.set_line_width(1)
            for tick in range(12):
                ang = face_angle(tick / 12)
                inner = radius - (5 if tick % 3 == 0 else 3)
                cr.move_to(cx + (radius - 1.5) * math.cos(ang), cy + (radius - 1.5) * math.sin(ang))
                cr.line_to(cx + inner * math.cos(ang), cy + inner * math.sin(ang))
            cr.stroke()

            hour = (local.hour % 12) + local.minute / 60 + local.second / 3600
            minute = (local.minute + local.second / 60) / 60
            self._hand(cr, cx, cy, face_angle(hour / 12), radius * 0.52, 2.1, (0.93, 0.94, 0.95))
            self._hand(cr, cx, cy, face_angle(minute), radius * 0.74, 1.5, (0.93, 0.94, 0.95))
            cr.arc(cx, cy, 2.2, 0, 2 * math.pi)
            cr.set_source_rgb(0.93, 0.78, 0.35)
            cr.fill()

            day_shift = (local.date() - utc_day).days
            if slot > 112:
                stamp = local.strftime("%H:%M:%S")
                time_size = 11
            else:
                stamp = local.strftime("%H:%M")
                time_size = 10
            if day_shift:
                stamp += " +1" if day_shift > 0 else " −1"
            paint_text(
                cr,
                self,
                stamp,
                cx,
                13,
                time_size,
                (0.93, 0.94, 0.96),
                family="DejaVu Sans Mono",
            )
            name_color = (0.90, 0.92, 0.94) if view.trading_today or open_now else (0.55, 0.58, 0.63)
            paint_text(cr, self, city_title(city.market_id), cx, cy + radius + 16, 12, name_color)
            bar_w = min(46, slot * 0.36)
            alpha = 1.0 if open_now else (0.4 if view.trading_today else 0.16)
            cr.set_source_rgba(*view.market.color, alpha)
            rounded(cr, cx - bar_w / 2, cy + radius + 26, bar_w, 3, 1.5)
            cr.fill()

        cr.set_source_rgba(1, 1, 1, 0.06)
        cr.set_line_width(1)
        cr.move_to(0, height - 0.5)
        cr.line_to(width, height - 0.5)
        cr.stroke()
        return False

    @staticmethod
    def _hand(cr, cx, cy, ang, length, width, color):
        cr.save()
        cr.translate(cx, cy)
        cr.rotate(ang)
        cr.move_to(-length * 0.18, 0)
        cr.line_to(length, 0)
        cr.set_line_width(width)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_source_rgb(*color)
        cr.stroke()
        cr.restore()


class ClockFace(Gtk.DrawingArea):
    def __init__(self):
        super().__init__()
        self.state = None
        self.hover = None
        self.row_id = None
        self.pointer = None
        self._lanes = []
        self._origin = (0.0, 0.0)
        self.add_events(
            Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.BUTTON_PRESS_MASK
        )
        self.connect("draw", self.on_draw)
        self.connect("motion-notify-event", self.on_motion)
        self.connect("leave-notify-event", self.on_leave)
        self.on_hover = None

    def on_motion(self, _widget, event):
        self.pointer = (event.x, event.y)
        cx, cy = self._origin
        radius = math.hypot(event.x - cx, event.y - cy)
        found = None
        best = 1e9
        for lane_r, stroke, lane in self._lanes:
            dist = abs(radius - lane_r)
            if dist <= stroke / 2 + 4 and dist < best:
                best = dist
                found = lane
        if self.on_hover:
            self.on_hover(found)
        else:
            self.queue_draw()
        return False

    def on_leave(self, *_args):
        self.pointer = None
        if self.on_hover:
            self.on_hover(None)
        return False

    def on_draw(self, _widget, cr):
        state = self.state
        width = self.get_allocated_width()
        height = self.get_allocated_height()
        cr.set_source_rgb(*BG)
        cr.paint()
        if state is None or width < 40 or height < 40:
            return False

        top, bottom = 6, 36
        side = min(width - 12, height - top - bottom)
        radius = side / 2 - 2
        cx = width / 2
        cy = top + (height - top - bottom) / 2
        self._origin = (cx, cy)

        pat = cairo.RadialGradient(cx, cy - radius * 0.2, radius * 0.15, cx, cy, radius)
        pat.add_color_stop_rgb(0, 0.145, 0.155, 0.18)
        pat.add_color_stop_rgb(1, 0.055, 0.06, 0.072)
        cr.arc(cx, cy, radius, 0, 2 * math.pi)
        cr.set_source(pat)
        cr.fill()

        numeral_r = radius - 16
        tick_outer = numeral_r - 14
        tick_inner = tick_outer - 7
        major_inner = tick_outer - 13
        vol_r = tick_inner - 10
        ring_outer = vol_r - 12
        n = len(LANE_ORDER)
        inner_limit = max(58.0, radius * 0.27)
        pitch = (ring_outer - inner_limit) / n
        stroke = max(6.0, pitch * 0.70)
        font = max(8.0, min(10.5, stroke * 0.68))

        centers = []
        self._lanes = []
        for i, lane in enumerate(LANE_ORDER):
            lane_r = ring_outer - stroke / 2 - i * pitch
            centers.append((lane, lane_r))
            self._lanes.append((lane_r, stroke, lane))
            cr.new_path()
            cr.arc(cx, cy, lane_r, 0, 2 * math.pi)
            cr.set_line_width(stroke)
            cr.set_source_rgba(1, 1, 1, 0.045)
            cr.stroke()

        any_hover = self.hover is not None
        for lane, lane_r in centers:
            self._draw_lane(cr, state, cx, cy, lane, lane_r, stroke, any_hover)

        # Золото — пересечение форекс-сессий, не отдельная биржа.
        self._draw_vol(cr, state, cx, cy, vol_r)

        last_r = centers[-1][1]
        disk_r = max(40.0, last_r - stroke / 2 - 6)
        cr.arc(cx, cy, disk_r, 0, 2 * math.pi)
        cr.set_source_rgb(0.09, 0.095, 0.11)
        cr.fill()
        cr.set_source_rgba(1, 1, 1, 0.55)
        cr.set_line_width(1.3)
        for tick in range(12):
            ang = face_angle(tick / 12)
            outer = disk_r - 3
            inner = disk_r - (8 if tick % 3 == 0 else 5)
            cr.move_to(cx + outer * math.cos(ang), cy + outer * math.sin(ang))
            cr.line_to(cx + inner * math.cos(ang), cy + inner * math.sin(ang))
        cr.stroke()

        cr.set_line_cap(cairo.LINE_CAP_BUTT)
        cr.set_source_rgba(0.72, 0.76, 0.82, 0.85)
        cr.set_line_width(1.2)
        for hour in range(24):
            ang = hour_angle(hour)
            inner = major_inner if hour % 3 == 0 else tick_inner
            cr.move_to(cx + tick_outer * math.cos(ang), cy + tick_outer * math.sin(ang))
            cr.line_to(cx + inner * math.cos(ang), cy + inner * math.sin(ang))
        cr.stroke()

        for hour in range(24):
            ang = hour_angle(hour)
            label = "24" if hour == 0 else f"{hour:02d}"
            color = (0.95, 0.78, 0.32, 1) if hour == 0 else (0.78, 0.82, 0.87, 1)
            weight = Pango.Weight.BOLD if hour % 3 == 0 else Pango.Weight.NORMAL
            size = 13 if hour % 3 == 0 else 11
            paint_text(
                cr,
                self,
                label,
                cx + numeral_r * math.cos(ang),
                cy + numeral_r * math.sin(ang),
                size,
                color,
                weight=weight,
                family="DejaVu Sans Mono",
            )

        self._placed = []
        for lane, lane_r in centers:
            self._draw_label(cr, state, cx, cy, lane, lane_r, font)

        cr.set_source_rgba(1, 1, 1, 0.14)
        cr.set_line_width(1.5)
        cr.arc(cx, cy, radius - 1, 0, 2 * math.pi)
        cr.stroke()

        now = state.now
        frac = (now.hour + now.minute / 60 + now.second / 3600) / 24
        minute = (now.minute + now.second / 60) / 60
        second = now.second / 60
        hand_len = tick_outer - 2
        self._hand(cr, cx, cy, face_angle(minute), disk_r * 0.72, disk_r * 0.16, 2.0, (0.82, 0.84, 0.88))
        self._hand(cr, cx, cy, face_angle(frac), hand_len, 16, 3.0, (0.96, 0.97, 0.98))
        self._hand(cr, cx, cy, face_angle(second), disk_r * 0.86, 20, 1.15, (0.91, 0.36, 0.30))
        cr.arc(cx, cy, 5, 0, 2 * math.pi)
        cr.set_source_rgb(0.96, 0.97, 0.98)
        cr.fill()
        cr.arc(cx, cy, 2.4, 0, 2 * math.pi)
        cr.set_source_rgb(0.12, 0.13, 0.15)
        cr.fill()

        stamp = now.strftime("%H:%M:%S")
        paint_text(
            cr,
            self,
            f"{stamp}   UTC",
            cx,
            height - 16,
            15,
            (0.92, 0.93, 0.95),
            family="DejaVu Sans Mono",
        )
        self._draw_tooltip(cr, state, width, height)
        return False

    def _draw_lane(self, cr, state, cx, cy, lane, lane_r, stroke, any_hover):
        views = [state.markets[m.id] for m in lane_markets(lane)]
        if not views:
            return
        now = state.now
        now_hour = now.hour + now.minute / 60 + now.second / 3600
        trading = any(v.trading_today for v in views)
        hot = self.hover == lane
        color = LANE_COLOR[lane]
        dim = 0.40 if trading else 0.26
        if any_hover and not hot:
            dim *= 0.45

        extras = []
        mains = []
        for view in views:
            for kind, start, dur in view.dial_extra:
                if any(abs(start - s) < 0.02 and abs(dur - d) < 0.02 and kind == k for k, s, d in extras):
                    continue
                extras.append((kind, start, dur))
            for start, dur in view.dial_main:
                if any(abs(start - s) < 0.02 and abs(dur - d) < 0.02 for s, d in mains):
                    continue
                mains.append((start, dur))

        def lit(kind, start, dur):
            if not self._arc_contains(start, dur, now_hour):
                return False
            return any(v.open and v.kind == kind for v in views)

        for kind, start, dur in extras:
            if not lit(kind, start, dur):
                stroke_span(cr, cx, cy, lane_r, start, dur, stroke, (*color, dim * 0.8))
        for start, dur in mains:
            if not lit("main", start, dur):
                stroke_span(cr, cx, cy, lane_r, start, dur, stroke, (*color, dim))

        open_arcs = []
        for kind, start, dur in extras:
            if lit(kind, start, dur):
                open_arcs.append((start, dur))
        for start, dur in mains:
            if lit("main", start, dur):
                open_arcs.append((start, dur))
        for start, dur in open_arcs:
            self._paint_open(cr, cx, cy, lane_r, start, dur, stroke, color, hot)
        self._paint_rush(cr, state, cx, cy, lane, lane_r, stroke)

    def _paint_open(self, cr, cx, cy, lane_r, start, dur, stroke, color, hot):
        glow = tuple(channel + (1 - channel) * 0.30 for channel in color)
        core = tuple(channel + (1 - channel) * 0.55 for channel in color)
        stroke_span(cr, cx, cy, lane_r, start, dur, stroke + 8, (*color, 0.38))
        stroke_span(cr, cx, cy, lane_r, start, dur, stroke + 2, (*glow, 1))
        stroke_span(cr, cx, cy, lane_r, start, dur, stroke, (*core, 1))
        if hot:
            stroke_span(cr, cx, cy, lane_r, start, dur, stroke + 4, (1, 1, 1, 0.35))
            stroke_span(cr, cx, cy, lane_r, start, dur, stroke, (*core, 1))

    def _paint_rush(self, cr, state, cx, cy, lane, lane_r, stroke):
        arcs = []
        for market in lane_markets(lane):
            for start, dur in live_rush_arcs(market, state.now):
                if any(abs(start - seen) < 0.02 and abs(dur - seen_dur) < 0.02 for seen, seen_dur in arcs):
                    continue
                arcs.append((start, dur))
        for start, dur in arcs:
            stroke_span(cr, cx, cy, lane_r, start, dur, stroke + 10, (*RUSH_COLOR, 0.34))
            stroke_span(cr, cx, cy, lane_r, start, dur, stroke + 3, (*RUSH_COLOR, 1))

    @staticmethod
    def _arc_contains(start, dur, hour):
        if dur <= 0:
            return False
        hour %= 24
        end = start + dur
        if end <= 24:
            return start <= hour < end
        return hour >= start or hour < (end - 24)

    def _draw_vol(self, cr, state, cx, cy, vol_r):
        ov = state.overlap
        for start, dur in ov.asia_arcs:
            stroke_span(cr, cx, cy, vol_r, start, dur, 3.2, (0.93, 0.76, 0.32, 0.45))
        for start, dur in ov.major_arcs:
            if ov.major_now:
                stroke_span(cr, cx, cy, vol_r, start, dur, 7, (0.95, 0.78, 0.30, 0.22))
            stroke_span(
                cr,
                cx,
                cy,
                vol_r,
                start,
                dur,
                5.0,
                (0.97, 0.82, 0.36, 1.0 if ov.major_now else 0.9),
            )

    def _draw_label(self, cr, state, cx, cy, lane, lane_r, font):
        views = [state.markets[m.id] for m in lane_markets(lane)]
        if not views:
            return
        now = state.now
        now_hour = now.hour + now.minute / 60 + now.second / 3600
        open_arcs = []
        mains = []
        for view in views:
            mains.extend(view.dial_main)
            if not view.open:
                continue
            pool = view.dial_main if view.kind == "main" else [
                (start, dur) for kind, start, dur in view.dial_extra if kind == view.kind
            ]
            for start, dur in pool:
                if self._arc_contains(start, dur, now_hour):
                    open_arcs.append((start, dur))
        pool = open_arcs or mains
        if not pool:
            return
        text = LANE_LABEL[lane]
        longest = max(dur for _start, dur in pool)
        arc_px = (longest / 24) * 2 * math.pi * lane_r
        size = font * (1.08 if open_arcs else 1)
        est = max(len(text), 1) * size * 0.56
        if est > arc_px * 0.86:
            size = max(7.2, arc_px * 0.86 / (max(len(text), 1) * 0.56))
            est = max(len(text), 1) * size * 0.56
        picked = self._pick_arc(pool, lane_r, est)
        if picked is None:
            return
        _start, dur, mid = picked
        arc_px = (dur / 24) * 2 * math.pi * lane_r
        if est > arc_px * 0.86:
            size = max(7.2, arc_px * 0.86 / (max(len(text), 1) * 0.56))
        if self._draw_curved(cr, text, cx, cy, lane_r, mid, size):
            self._placed.append((mid, lane_r, max(len(text), 1) * size * 0.56, size))

    def _pick_arc(self, arcs, radius, text_px):
        best = None
        best_score = -1e9
        for start, dur in arcs:
            if dur < 1.05:
                continue
            for frac in (0.5, 0.35, 0.65, 0.22, 0.78, 0.15, 0.85):
                mid = (start + dur * frac) % 24
                free = self._label_clearance(mid, radius, text_px)
                score = free * 2 + dur * 6 - abs(frac - 0.5) * 30
                if score > best_score:
                    best_score = score
                    best = (start, dur, mid)
        return best

    def _label_clearance(self, mid, radius, text_px):
        """Свободное место вдоль дуги до соседних подписей, в пикселях."""
        if not self._placed:
            return 240.0
        nearest = 240.0
        for other_h, other_r, other_px, other_size in self._placed:
            radial = abs(radius - other_r)
            if radial > other_size + 10:
                continue
            hour_gap = self._hour_dist(mid, other_h)
            arc = hour_gap / 24 * 2 * math.pi * ((radius + other_r) / 2)
            nearest = min(nearest, arc - (text_px + other_px) / 2)
        return nearest

    @staticmethod
    def _hour_dist(a, b):
        delta = abs(a - b) % 24
        return min(delta, 24 - delta)

    def _draw_curved(self, cr, text, cx, cy, radius, mid, size):
        bottom = math.sin(hour_angle(mid)) > 0
        chars = list(text if not bottom else text[::-1])
        pieces = []
        for ch in chars:
            layout = self.create_pango_layout(ch)
            fd = Pango.FontDescription()
            fd.set_family("DejaVu Sans")
            fd.set_absolute_size(size * Pango.SCALE)
            fd.set_weight(Pango.Weight.BOLD)
            layout.set_font_description(fd)
            PangoCairo.update_layout(cr, layout)
            pieces.append((layout, layout.get_pixel_size()[0]))
        gap = size * 0.08
        total = sum(w for _layout, w in pieces) + gap * (len(pieces) - 1)
        px_to_hour = 24 / (2 * math.pi * max(radius, 1))
        cursor = mid - (total * px_to_hour) / 2
        for layout, width in pieces:
            center_h = cursor + (width * px_to_hour) / 2
            ang = hour_angle(center_h)
            rot = ang + math.pi / 2 + (math.pi if bottom else 0)
            px = cx + radius * math.cos(ang)
            py = cy + radius * math.sin(ang)
            self._show_layout(cr, layout, px + 0.8, py + 0.8, rot, (0, 0, 0, 0.75))
            self._show_layout(cr, layout, px, py, rot, (1, 1, 1, 0.97))
            cursor += (width + gap) * px_to_hour
        return True

    @staticmethod
    def _show_layout(cr, layout, x, y, rot, color):
        width, height = layout.get_pixel_size()
        cr.save()
        cr.translate(x, y)
        cr.rotate(rot)
        cr.move_to(-width / 2, -height / 2)
        cr.set_source_rgba(*color)
        PangoCairo.show_layout(cr, layout)
        cr.restore()

    @staticmethod
    def _hand(cr, cx, cy, ang, length, tail, width, color):
        cr.save()
        cr.translate(cx, cy)
        cr.rotate(ang)
        cr.move_to(-tail, 0)
        cr.line_to(length, 0)
        cr.set_line_width(width)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_source_rgb(*color)
        cr.stroke()
        cr.restore()

    def _draw_tooltip(self, cr, state, width, height):
        if not self.hover or not self.pointer:
            return
        views = [state.markets[m.id] for m in lane_markets(self.hover)]
        if not views:
            return
        lines = []
        for view in views:
            lines.append(market_title(view.market.id))
            lines.append(f"{view.primary} · {view.secondary}")
            lines.append(view.local_line)
            if view.extra_line:
                lines.append(view.extra_line)
        if views[0].utc_line:
            lines.append(views[0].utc_line)
        names = {market_title(view.market.id) for view in views}
        sizes = []
        layouts = []
        for line in lines:
            layout = self.create_pango_layout(line)
            fd = Pango.FontDescription()
            fd.set_family("DejaVu Sans")
            fd.set_absolute_size((12 if line in names else 11) * Pango.SCALE)
            if line in names:
                fd.set_weight(Pango.Weight.BOLD)
            layout.set_font_description(fd)
            PangoCairo.update_layout(cr, layout)
            layouts.append(layout)
            sizes.append(layout.get_pixel_size())
        tw = max(w for w, _h in sizes) + 22
        th = sum(h for _w, h in sizes) + 8 * (len(lines) - 1) + 16
        x, y = self.pointer
        x += 16
        y += 16
        if x + tw > width - 8:
            x = self.pointer[0] - tw - 12
        if y + th > height - 8:
            y = height - th - 8
        x = max(8, x)
        y = max(8, y)
        cr.save()
        rounded(cr, x, y, tw, th, 8)
        cr.set_source_rgba(0.08, 0.09, 0.11, 0.94)
        cr.fill_preserve()
        cr.set_source_rgba(*LANE_COLOR[self.hover], 0.9)
        cr.set_line_width(1)
        cr.stroke()
        cy = y + 8
        for layout, (_w, h) in zip(layouts, sizes):
            cr.set_source_rgb(0.93, 0.94, 0.96)
            cr.move_to(x + 11, cy)
            PangoCairo.show_layout(cr, layout)
            cy += h + 8
        cr.restore()


class MainWindow(Gtk.Window):
    def __init__(self, preview=None):
        super().__init__(title=t("app"))
        self.preview = preview
        self.hover = None
        self.row_id = None
        self._sec = None
        self._stock_order = None
        self._grab_tries = 0
        self.set_default_size(1240, 820)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon(build_icon())
        self.connect("destroy", Gtk.main_quit)
        self.connect("key-press-event", self.on_key)

        self.cities = CityBar()
        self.clock = ClockFace()
        self.clock.on_hover = self.set_hover

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        root.pack_start(self.cities, False, False, 0)
        body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        body.pack_start(self.clock, True, True, 0)
        body.pack_start(self._build_panel(), False, False, 0)
        root.pack_start(body, True, True, 0)
        self.add(root)

        self.state = build_state()
        self.cities.state = self.state
        self.clock.state = self.state
        self.refresh_panel()
        GLib.timeout_add(100, self.on_tick)
        if preview:
            GLib.timeout_add(400, self._grab_preview)

    def _build_panel(self):
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        panel.set_size_request(460, -1)
        panel.set_margin_top(16)
        panel.set_margin_bottom(12)
        panel.set_margin_start(16)
        panel.set_margin_end(16)
        self._paint(panel)

        self.date_l = Gtk.Label()
        self.date_l.set_halign(Gtk.Align.START)
        self.utc_l = Gtk.Label()
        self.utc_l.set_halign(Gtk.Align.START)
        self.local_l = Gtk.Label()
        self.local_l.set_halign(Gtk.Align.START)
        panel.pack_start(self.date_l, False, False, 0)
        panel.pack_start(self.utc_l, False, False, 0)
        panel.pack_start(self.local_l, False, False, 0)

        self.banner = Gtk.EventBox()
        self._paint(self.banner, BANNER_BG["idle"])
        banner_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        banner_box.set_margin_top(8)
        banner_box.set_margin_bottom(8)
        banner_box.set_margin_start(0)
        banner_box.set_margin_end(10)
        self.banner_bar = Gtk.DrawingArea()
        self.banner_bar.set_size_request(4, 36)
        self._banner_rgb = list(BANNER_BAR["idle"])
        self.banner_bar.connect("draw", self._draw_banner_bar)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.banner_title = Gtk.Label()
        self.banner_title.set_halign(Gtk.Align.START)
        self.banner_title.set_xalign(0)
        self.banner_sub = Gtk.Label()
        self.banner_sub.set_halign(Gtk.Align.START)
        self.banner_sub.set_xalign(0)
        self.banner_sub.set_line_wrap(True)
        self.banner_sub.set_max_width_chars(34)
        text.pack_start(self.banner_title, False, False, 0)
        text.pack_start(self.banner_sub, False, False, 0)
        banner_box.pack_start(self.banner_bar, False, False, 0)
        banner_box.pack_start(text, True, True, 0)
        self.banner.add(banner_box)
        panel.pack_start(self.banner, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_overlay_scrolling(False)
        scroll.set_vexpand(True)
        listing = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.fx_head = self._head(t("forex"))
        self.fx_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        self.stock_head = self._head(t("stocks"))
        self.stock_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        listing.pack_start(self.fx_head, False, False, 0)
        listing.pack_start(self.fx_box, False, False, 0)
        listing.pack_start(self.stock_head, False, False, 0)
        listing.pack_start(self.stock_box, False, False, 0)
        scroll.add(listing)
        panel.pack_start(scroll, True, True, 0)
        self._paint(listing)
        self._paint(self.fx_box)
        self._paint(self.stock_box)
        self._paint(scroll)
        viewport = scroll.get_child()
        if viewport is not None:
            self._paint(viewport)

        self.rows = {}
        for mid in FOREX_ORDER:
            ebox, title, sub, state_l = self._row(BY_ID[mid])
            self.rows[mid] = (ebox, title, sub, state_l)
            self.fx_box.pack_start(ebox, False, False, 0)
        for mid in (view.market.id for view in stock_views(build_state())):
            ebox, title, sub, state_l = self._row(BY_ID[mid])
            self.rows[mid] = (ebox, title, sub, state_l)
            self.stock_box.pack_start(ebox, False, False, 0)

        self.note = Gtk.Label()
        self.note.set_halign(Gtk.Align.START)
        self.note.set_xalign(0)
        self.note.set_line_wrap(True)
        self.note.set_max_width_chars(42)
        panel.pack_start(self.note, False, False, 0)

        lang_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.lang_label = Gtk.Label()
        self.lang_label.set_halign(Gtk.Align.START)
        self.lang = Gtk.ComboBoxText()
        self.lang.append("ru", "Русский")
        self.lang.append("en", "English")
        self.lang.set_active_id(i18n.current())
        self.lang.connect("changed", self._on_lang)
        lang_row.pack_start(self.lang_label, False, False, 0)
        lang_row.pack_start(self.lang, False, False, 0)
        panel.pack_start(lang_row, False, False, 0)

        self.above = Gtk.CheckButton.new_with_label(t("above"))
        self.above.connect("toggled", lambda b: self.set_keep_above(b.get_active()))
        self.above.set_halign(Gtk.Align.START)
        panel.pack_start(self.above, False, False, 0)
        return panel

    def _head(self, text):
        label = Gtk.Label()
        label.set_halign(Gtk.Align.START)
        label.set_markup(
            f'<span weight="bold" size="9000" foreground="#8b939e">{esc(text)}</span>'
        )
        return label

    def _row(self, market):
        ebox = Gtk.EventBox()
        self._paint(ebox)
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        box.set_margin_top(3)
        box.set_margin_bottom(3)
        box.set_margin_start(2)
        box.set_margin_end(8)
        swatch = Gtk.DrawingArea()
        swatch.set_size_request(8, 32)
        color = market.color

        def paint(_w, cr, color=color):
            cr.set_source_rgb(*color)
            h = _w.get_allocated_height()
            rounded(cr, 1, 6, 4, max(8, h - 12), 2)
            cr.fill()
            return False

        swatch.connect("draw", paint)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        title = Gtk.Label()
        title.set_halign(Gtk.Align.START)
        title.set_xalign(0)
        sub = Gtk.Label()
        sub.set_halign(Gtk.Align.START)
        sub.set_xalign(0)
        sub.set_line_wrap(False)
        sub.set_ellipsize(Pango.EllipsizeMode.END)
        text.pack_start(title, False, False, 0)
        text.pack_start(sub, False, False, 0)
        state_l = Gtk.Label()
        state_l.set_halign(Gtk.Align.END)
        state_l.set_valign(Gtk.Align.CENTER)
        state_l.set_justify(Gtk.Justification.RIGHT)
        state_l.set_xalign(1)
        state_l.set_line_wrap(True)
        state_l.set_max_width_chars(14)
        state_l.set_margin_end(2)
        box.pack_start(swatch, False, False, 0)
        box.pack_start(text, True, True, 0)
        box.pack_start(state_l, False, False, 0)
        ebox.add(box)
        ebox.connect("enter-notify-event", self._enter_row, market.id)
        ebox.connect("leave-notify-event", self._leave_row)
        return ebox, title, sub, state_l

    def _enter_row(self, _widget, _event, market_id):
        market = BY_ID[market_id]
        self.set_hover(market.lane, market.id)
        return False

    def _leave_row(self, *_args):
        self.set_hover(None)
        return False

    def set_hover(self, lane, row_id=None):
        if lane == self.hover and row_id == self.row_id:
            self.clock.queue_draw()
            return
        self.hover = lane
        self.row_id = row_id
        self.clock.hover = lane
        self.cities.hover = lane
        self.clock.queue_draw()
        self.cities.queue_draw()
        for mid, (ebox, *_rest) in self.rows.items():
            hot = mid == row_id or (lane is not None and BY_ID[mid].lane == lane)
            self._paint(ebox, HOVER_RGBA if hot else PANEL_RGBA)

    def _paint(self, widget, rgba=PANEL_RGBA):
        widget.override_background_color(Gtk.StateFlags.NORMAL, rgba)

    def _draw_banner_bar(self, widget, cr):
        cr.set_source_rgb(*self._banner_rgb)
        h = widget.get_allocated_height()
        cr.rectangle(0, 0, 4, h)
        cr.fill()
        return False

    def on_tick(self):
        self.state = build_state()
        self.clock.state = self.state
        self.cities.state = self.state
        self.clock.queue_draw()
        self.cities.queue_draw()
        sec = int(self.state.now.timestamp())
        if sec != self._sec:
            self._sec = sec
            self.refresh_panel()
        return True

    def _on_lang(self, combo):
        lang = combo.get_active_id()
        if not lang or lang == i18n.current():
            return
        i18n.set_lang(lang)
        self.apply_language()

    def apply_language(self):
        self.set_title(t("app"))
        self.fx_head.set_markup(
            f'<span weight="bold" size="9000" foreground="#8b939e">{esc(t("forex"))}</span>'
        )
        self.lang_label.set_markup(
            f'<span size="9000" foreground="#8b939e">{esc(t("language"))}</span>'
        )
        self.note.set_markup(
            f'<span size="8000" foreground="#7e8792">{esc(t("note"))}</span>'
        )
        self.above.set_label(t("above"))
        self.state = build_state()
        self.clock.state = self.state
        self.cities.state = self.state
        self.refresh_panel()
        self.clock.queue_draw()
        self.cities.queue_draw()

    def refresh_panel(self):
        state = self.state
        local = state.now.astimezone()
        self.date_l.set_markup(
            f'<span size="10200" foreground="#9aa3ad">{esc(ru_date(local))}</span>'
        )
        self.utc_l.set_markup(
            f'<span font="DejaVu Sans Mono 30" weight="bold">{state.now:%H:%M:%S}</span>'
            f' <span size="12000" foreground="#9aa3ad">UTC</span>'
        )
        tz_name = local.tzname() or t("local_tz")
        self.local_l.set_markup(
            f'<span font="DejaVu Sans Mono 14" foreground="#d5dae1">{local:%H:%M:%S}</span>'
            f' <span size="11000" foreground="#9aa3ad">{esc(tz_name)}</span>'
        )

        ov = state.overlap
        self.banner_title.set_markup(
            f'<span weight="bold" size="11200">{esc(ov.title)}</span>'
        )
        self.banner_sub.set_markup(
            f'<span size="9200" foreground="#c5ccd4">{esc(ov.subtitle)}</span>'
        )
        self._paint(self.banner, BANNER_BG[ov.tone])
        self._banner_rgb[:] = BANNER_BAR[ov.tone]
        self.banner_bar.queue_draw()

        head = (
            t("stocks_open", status=plural_open(state.open_stocks))
            if state.open_stocks
            else t("stocks_closed")
        )
        self.stock_head.set_markup(
            f'<span weight="bold" size="9000" foreground="#8b939e">{esc(head)}</span>'
        )

        order = [v.market.id for v in stock_views(state)]
        if order != self._stock_order:
            self._stock_order = order
            for child in list(self.stock_box.get_children()):
                self.stock_box.remove(child)
            for mid in order:
                self.stock_box.pack_start(self.rows[mid][0], False, False, 0)

        for mid, (_ebox, title, sub, state_l) in self.rows.items():
            view = state.markets[mid]
            title.set_markup(
                f'<span weight="bold" size="10400">{esc(market_title(view.market.id))}</span>'
            )
            sub.set_markup(
                f'<span size="8400" foreground="#b7bec7">{esc(view.local_line)}</span>'
            )
            color = TONE_HEX[view.tone]
            state_l.set_markup(
                f'<span weight="bold" foreground="{color}" size="9200">{esc(view.primary)}</span>\n'
                f'<span foreground="#8b939e" size="8000">{esc(view.secondary)}</span>'
            )

    def on_key(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape or (
            event.keyval == Gdk.KEY_q and event.state & Gdk.ModifierType.CONTROL_MASK
        ):
            Gtk.main_quit()
            return True
        return False

    def _grab_preview(self):
        self._grab_tries += 1
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        gdkwin = self.get_window()
        w = self.get_allocated_width()
        h = self.get_allocated_height()
        if gdkwin is None or w < 200 or h < 200:
            if self._grab_tries > 25:
                print("preview failed")
                Gtk.main_quit()
                return False
            return True
        pix = Gdk.pixbuf_get_from_window(gdkwin, 0, 0, w, h)
        if pix is None:
            return self._grab_tries <= 25
        pix.savev(self.preview, "png", [], [])
        print(f"preview {self.preview} {w}x{h}")
        Gtk.main_quit()
        return False


def main():
    parser = argparse.ArgumentParser(description="Биржевые часы — торговые сессии на циферблате 24 часа")
    parser.add_argument("--preview", metavar="PNG", help="сохранить снимок окна и выйти")
    parser.add_argument("--check", action="store_true", help="проверить расписание и выйти")
    parser.add_argument("--version", action="store_true", help="показать версию и выйти")
    parser.add_argument("--lang", choices=("ru", "en"), help="язык интерфейса")
    args = parser.parse_args()
    if args.lang:
        i18n.set_lang(args.lang)
    else:
        i18n.load()
    if args.version:
        print(platform_support.VERSION)
        return
    if args.check:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        from sessions import check

        check()
        return

    warnings.filterwarnings("ignore", category=DeprecationWarning)
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    if sys.platform != "win32" and hasattr(GLib, "unix_signal_add"):
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, lambda: Gtk.main_quit() or False)

    settings = Gtk.Settings.get_default()
    if settings is not None:
        settings.set_property("gtk-application-prefer-dark-theme", True)
    css = Gtk.CssProvider()
    css.load_from_data(
        b"""
        window { background-color: #121418; }
        checkbutton, checkbutton label { color: #c5cad3; }
        """
    )
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(),
        css,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
    )

    win = MainWindow(preview=args.preview)
    win.apply_language()
    win.show_all()
    _paint_viewports(win)
    Gtk.main()


def _paint_viewports(widget):
    if isinstance(widget, Gtk.ScrolledWindow):
        child = widget.get_child()
        if isinstance(child, Gtk.Viewport):
            child.override_background_color(Gtk.StateFlags.NORMAL, PANEL_RGBA)
    if isinstance(widget, Gtk.Container):
        for child in widget.get_children():
            _paint_viewports(child)


if __name__ == "__main__":
    main()
