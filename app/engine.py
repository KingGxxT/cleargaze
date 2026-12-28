"""纯逻辑层：计时调度、蓝光映射、统计计算。不依赖 Qt，可直接单元测试。"""

from __future__ import annotations

import copy
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from .config import (
    IDLE_THRESHOLD_SEC,
    KINDS,
    MAX_OVERLAY_ALPHA,
    PLAN_LIMITS,
    SNOOZE_SEC,
)

PRIORITY: Tuple[str, ...] = ("rest", "move", "eye")  # 同时到期时的优先顺序


# ---------------------------------------------------------------------------
# 蓝光强度映射（产品设计值，L1；见调研报告 4.4）
# ---------------------------------------------------------------------------
def _clamp_percent(percent: float) -> float:
    try:
        value = float(percent)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(100.0, value))


def overlay_alpha(percent: float) -> float:
    """0–100% → 遮罩透明度 0–0.40。"""
    return MAX_OVERLAY_ALPHA * _clamp_percent(percent) / 100.0


def overlay_rgba(percent: float) -> Tuple[int, int, int, int]:
    """0–100% → 暖色遮罩 RGBA（#FF8D2F）。"""
    alpha = int(round(255 * overlay_alpha(percent)))
    return (255, 141, 47, alpha)


def equiv_kelvin(percent: float) -> int:
    """0–100% → 估算等效色温 6500K–2700K（仅作感知参考）。"""
    return int(round(6500 - 38.0 * _clamp_percent(percent)))


# ---------------------------------------------------------------------------
# 计时调度器
# ---------------------------------------------------------------------------
class Scheduler:
    """三档提醒的纯计时逻辑。所有时间均为 epoch 秒（float）。

    规则：
      - 每种提醒有独立的下次到期时间；
      - 同时到期按 rest > move > eye 只弹一个；
      - 完成 eye：重置 eye；
      - 完成 rest：重置全部；
      - 完成 move：重置 move 与 eye；
      - 跳过 / 稍后：按调用方给出的策略重排；
      - 暂停期间不触发，暂停结束后所有到期时间顺延暂停时长；
      - 空闲离座由控制器调用 shift() 顺延。
    """

    def __init__(self, settings: Dict[str, Any], now: float):
        self.settings = settings
        self.next_due: Dict[str, float] = {}
        self._break: Optional[Dict[str, Any]] = None
        self._pause_started: Optional[float] = None
        self.paused_until: Optional[float] = None
        self.reschedule_all(now)

    # ---- 查询 ----
    def _cfg(self, kind: str) -> Dict[str, Any]:
        return self.settings["plan"][kind]

    def enabled(self, kind: str) -> bool:
        return bool(self._cfg(kind).get("enabled", True))

    def interval(self, kind: str) -> float:
        return float(self._cfg(kind)["interval_min"]) * 60.0

    def duration(self, kind: str) -> float:
        return float(self._cfg(kind)["duration_sec"])

    @property
    def is_paused(self) -> bool:
        return self._pause_started is not None

    @property
    def current_break(self) -> Optional[Dict[str, Any]]:
        return self._break

    def paused_remaining(self, now: float) -> float:
        if not self.is_paused or self.paused_until is None:
            return 0.0
        return max(0.0, self.paused_until - float(now))

    # ---- 排程 ----
    def reschedule_kind(self, kind: str, now: float) -> None:
        self.next_due[kind] = float(now) + self.interval(kind)

    def reschedule_all(self, now: float) -> None:
        for kind in KINDS:
            self.reschedule_kind(kind, now)

    def set_plan(
        self,
        now: float,
        kind: str,
        *,
        enabled: Optional[bool] = None,
        interval_min: Optional[int] = None,
        duration_sec: Optional[int] = None,
    ) -> bool:
        """修改单档计划并立即保存到 settings；返回是否改变了间隔或开启状态。"""
        if kind not in KINDS:
            return False
        cfg = self._cfg(kind)
        limits = PLAN_LIMITS[kind]
        reset = False
        if enabled is not None:
            enabled = bool(enabled)
            if enabled != cfg["enabled"]:
                cfg["enabled"] = enabled
                reset = True
        if interval_min is not None:
            value = max(limits["interval_min"][0],
                        min(limits["interval_min"][1], int(interval_min)))
            if value != cfg["interval_min"]:
                cfg["interval_min"] = value
                reset = True
        if duration_sec is not None:
            value = max(limits["duration_sec"][0],
                        min(limits["duration_sec"][1], int(duration_sec)))
            cfg["duration_sec"] = value
        if reset and cfg["enabled"]:
            self.reschedule_kind(kind, now)
        return reset

    # ---- 暂停 / 顺延 ----
    def pause(self, now: float, seconds: float) -> None:
        if self._pause_started is None:
            self._pause_started = float(now)
        self.paused_until = float(now) + max(1.0, float(seconds))

    def resume(self, now: float) -> float:
        """结束暂停并按已暂停时长顺延所有计时器；返回顺延秒数。"""
        if self._pause_started is None:
            return 0.0
        elapsed = max(0.0, float(now) - self._pause_started)
        self._shift(elapsed)
        self._pause_started = None
        self.paused_until = None
        return elapsed

    def shift(self, delta: float) -> None:
        """把所有提醒的到期时间向后顺延 delta 秒（用于离座返回）。"""
        if delta > 0:
            self._shift(float(delta))

    def _shift(self, delta: float) -> None:
        for kind in KINDS:
            self.next_due[kind] = self.next_due.get(kind, 0.0) + delta

    def _expire_pause(self, now: float) -> None:
        if self.paused_until is not None and now >= self.paused_until:
            self.resume(now)

    # ---- 轮询 ----
    def poll(self, now: float) -> List[str]:
        """返回当前到期的提醒种类（按优先级排序，可能多个）。"""
        now = float(now)
        self._expire_pause(now)
        if self.is_paused or self._break is not None:
            return []
        return [k for k in PRIORITY if self.enabled(k) and now >= self.next_due.get(k, 0.0)]

    def next_info(self, now: float) -> Optional[Tuple[str, float]]:
        """最近的提醒：返回 (kind, 剩余秒数)；无启用的提醒时返回 None。"""
        now = float(now)
        candidates = [(self.next_due[k] - now, k) for k in KINDS if self.enabled(k)]
        if not candidates:
            return None
        remaining, kind = min(candidates, key=lambda item: (item[0], PRIORITY.index(item[1])))
        return kind, max(0.0, remaining)

    def progress(self, kind: str, now: float) -> float:
        """某档提醒在当前间隔内的进度 0–1。"""
        if kind not in self.next_due or self.interval(kind) <= 0:
            return 0.0
        remaining = self.next_due[kind] - float(now)
        return max(0.0, min(1.0, 1.0 - remaining / self.interval(kind)))

    # ---- 休息浮层生命周期 ----
    def start_break(self, kind: str, now: float) -> bool:
        if kind not in KINDS or self._break is not None:
            return False
        self._break = {"kind": kind, "started": float(now)}
        return True

    def finish_break(self, now: float) -> Optional[str]:
        """完成当前休息并重置相应计时器；返回种类。调用方负责统计。"""
        if self._break is None:
            return None
        kind = self._break["kind"]
        now = float(now)
        if kind == "rest":
            self.reschedule_all(now)
        elif kind == "move":
            self.reschedule_kind("move", now)
            self.reschedule_kind("eye", now)
        else:  # eye
            self.reschedule_kind("eye", now)
        self._break = None
        return kind

    def snooze_break(self, now: float, seconds: float = SNOOZE_SEC) -> Optional[str]:
        """稍后提醒：当前种类顺延 seconds，其余不变。"""
        if self._break is None:
            return None
        kind = self._break["kind"]
        self.next_due[kind] = float(now) + max(1.0, float(seconds))
        self._break = None
        return kind


# ---------------------------------------------------------------------------
# 统计工具
# ---------------------------------------------------------------------------
def date_key(ts: float) -> str:
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d")


def new_day() -> Dict[str, Any]:
    return {
        "active_sec": 0,
        "eye_done": 0, "rest_done": 0, "move_done": 0,
        "eye_skipped": 0, "rest_skipped": 0, "move_skipped": 0,
        "longest_focus_sec": 0,
        "hourly_sec": [0] * 24,
        "events": [],
    }


def ensure_day(days: Dict[str, Any], key: str) -> Dict[str, Any]:
    rec = days.get(key)
    if not isinstance(rec, dict):
        rec = new_day()
        days[key] = rec
    return rec


def add_active(days: Dict[str, Any], key: str, ts: float, seconds: int = 1) -> None:
    rec = ensure_day(days, key)
    hour = datetime.fromtimestamp(ts).hour
    rec["active_sec"] = int(rec.get("active_sec", 0)) + int(seconds)
    hourly = rec.get("hourly_sec")
    if not isinstance(hourly, list) or len(hourly) != 24:
        hourly = [0] * 24
        rec["hourly_sec"] = hourly
    hourly[hour] = int(hourly[hour]) + int(seconds)


def record_break(
    days: Dict[str, Any], key: str, kind: str, status: str, ts: float
) -> None:
    """status 仅接受 done / skipped；只记录真实发生的完成或跳过。"""
    if kind not in KINDS or status not in ("done", "skipped"):
        return
    rec = ensure_day(days, key)
    counter = f"{kind}_{status}"
    rec[counter] = int(rec.get(counter, 0)) + 1
    events = rec.get("events")
    if not isinstance(events, list):
        events = []
    events.append({"t": int(ts), "kind": kind, "status": status})
    rec["events"] = events[-40:]


def today_done_total(rec: Dict[str, Any]) -> int:
    return sum(int(rec.get(f"{k}_done", 0) or 0) for k in KINDS)


def today_skipped_total(rec: Dict[str, Any]) -> int:
    return sum(int(rec.get(f"{k}_skipped", 0) or 0) for k in KINDS)


def normalize_day(raw: Any) -> Dict[str, Any]:
    """把读入的单日统计收敛为合法结构（字段缺失补 0）。"""
    out = new_day()
    if not isinstance(raw, dict):
        return out

    def nonneg(value) -> int:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return 0
        return max(0, int(value))

    for key in ("active_sec", "eye_done", "rest_done", "move_done",
                "eye_skipped", "rest_skipped", "move_skipped", "longest_focus_sec"):
        out[key] = nonneg(raw.get(key))
    hourly = raw.get("hourly_sec")
    if isinstance(hourly, list):
        out["hourly_sec"] = [nonneg(v) for v in hourly[:24]] + [0] * max(0, 24 - len(hourly))
    events = raw.get("events")
    if isinstance(events, list):
        clean = []
        for ev in events[-40:]:
            if not isinstance(ev, dict):
                continue
            kind, status, t = ev.get("kind"), ev.get("status"), ev.get("t")
            if kind in KINDS and status in ("done", "skipped") and isinstance(t, (int, float)):
                clean.append({"t": int(t), "kind": kind, "status": status})
        out["events"] = clean[-40:]
    return out


def prune_days(days: Dict[str, Any], today: str, keep: int = 14) -> None:
    """只保留不晚于今天的最近 keep 天。"""
    valid = sorted(k for k in days.keys() if isinstance(k, str) and k <= today)[-keep:]
    valid_set = set(valid)
    for key in list(days.keys()):
        if key not in valid_set:
            del days[key]


def week_series(days: Dict[str, Any], today: date, n: int = 7) -> List[Dict[str, Any]]:
    weekdays = "一二三四五六日"
    out: List[Dict[str, Any]] = []
    for i in range(n - 1, -1, -1):
        day = today - timedelta(days=i)
        key = day.strftime("%Y-%m-%d")
        rec = days.get(key) if isinstance(days.get(key), dict) else {}
        out.append({
            "key": key,
            "label": "今天" if i == 0 else "周" + weekdays[day.weekday()],
            "active_sec": int(rec.get("active_sec", 0) or 0),
            "done": sum(int(rec.get(f"{k}_done", 0) or 0) for k in KINDS),
            "is_today": i == 0,
        })
    return out


# ---------------------------------------------------------------------------
# 演示数据（--demo 专用；仅注入统计，不改变真实运行逻辑）
# ---------------------------------------------------------------------------
def make_demo_stats(today: Optional[date] = None) -> Dict[str, Any]:
    today = today or date.today()
    days: Dict[str, Any] = {}
    week_minutes = [118, 142, 96, 155, 131, 104, 136]
    week_eye = [4, 6, 3, 7, 6, 4, 5]
    week_rest = [1, 3, 1, 3, 2, 2, 2]
    week_move = [2, 4, 2, 5, 4, 3, 3]
    for i in range(6, -1, -1):
        key = (today - timedelta(days=i)).strftime("%Y-%m-%d")
        idx = 6 - i
        rec = new_day()
        rec["active_sec"] = week_minutes[idx] * 60
        rec["eye_done"] = week_eye[idx]
        rec["rest_done"] = week_rest[idx]
        rec["move_done"] = week_move[idx]
        rec["eye_skipped"] = 1 if idx in (0, 1, 3) else 0
        rec["rest_skipped"] = 0
        rec["move_skipped"] = 0
        rec["longest_focus_sec"] = 2280 if i == 0 else (1800 + idx * 120)
        hourly = [0] * 24
        for hour in range(9, 18):
            if idx == 6 and hour > 14:
                break
            hourly[hour] = 60 * (6 if hour in (9, 10, 14, 15) else 4)
        if idx == 6:
            # 今日时段分布与 active_sec 自洽：12+16+8+38+24+22+16 = 136 分钟（峰值 14 时）
            hourly = [0] * 24
            for hour, mins in ((9, 12), (10, 16), (11, 8), (14, 38),
                               (15, 24), (16, 22), (17, 16)):
                hourly[hour] = 60 * mins
            rec["active_sec"] = 136 * 60  # 2 小时 16 分
        rec["hourly_sec"] = hourly
        days[key] = rec

    # 今日事件（相对今天 09:00 起，按真实时间戳存储）
    base = datetime(today.year, today.month, today.day, 9, 0, 0)
    events = [
        (0, "move", "done"), (18, "eye", "done"), (42, "eye", "done"),
        (51, "rest", "done"), (80, "move", "done"), (95, "eye", "done"),
        (116, "eye", "done"), (128, "eye", "skipped"), (132, "rest", "done"),
        (136, "move", "done"), (139, "eye", "done"),
    ]
    rec = days[today.strftime("%Y-%m-%d")]
    rec["events"] = [
        {"t": int((base + timedelta(minutes=m)).timestamp()), "kind": k, "status": s}
        for m, k, s in events
    ]
    for kind in KINDS:
        rec[f"{kind}_done"] = sum(1 for _, k, s in events if k == kind and s == "done")
        rec[f"{kind}_skipped"] = sum(1 for _, k, s in events if k == kind and s == "skipped")
    return {"schema_version": 1, "days": days}
