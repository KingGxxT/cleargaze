"""清眸 ClearGaze —— 应用配置与设计 token。"""

from __future__ import annotations

import copy
import os
from pathlib import Path

APP_NAME = "清眸"
APP_NAME_EN = "ClearGaze"
APP_VERSION = "1.0.0"
ORG_NAME = "ClearGaze"
APP_ID = "ClearGaze"

# ---------------------------------------------------------------------------
# 设计 token（与 docs/清眸-UI设计规范与设计系统-v1.0.md 保持一致）
# ---------------------------------------------------------------------------
PALETTE = {
    # 文字
    "ink": "#1E2A26",
    "ink_2": "#4F6159",
    "ink_3": "#5F6F67",
    "ink_inverse": "#F7F2E7",
    # 表面
    "canvas": "#F4F0E8",
    "surface": "#FFFFFF",
    "surface_soft": "#FBF9F4",
    "surface_sunk": "#EFE9DE",
    "line": "#E6E0D5",
    "line_soft": "#F0EBE2",
    # 品牌
    "pine": "#1D5A4C",
    "pine_deep": "#153F36",
    "pine_deeper": "#0F322B",
    "pine_soft": "#E4EFEA",
    "pine_line": "#C7DAD2",
    "amber": "#E8A23A",
    "amber_deep": "#94570A",
    "amber_soft": "#FBF0DC",
    "coral": "#C9563F",
    "coral_deep": "#A6432E",
    "coral_soft": "#F8E4DE",
    "sky": "#3F7186",
    "sky_soft": "#E4EEF3",
    "hero_dim": "#C9DCD4",
    # 侧边栏
    "side_bg": "#153F36",
    "side_bg_2": "#1A4B40",
    "nav_text": "#C5D8D0",
    "nav_dim": "#96B6AA",
    "nav_active": "#F7F2E7",
    # 遮罩
    "warm_rgb": "#FF8D2F",
}

FONT_UI = "Microsoft YaHei UI"
FONT_NUM = "Segoe UI Variable Display"
FONT_FALLBACK = "Segoe UI"

RADIUS = {"xs": 8, "sm": 10, "md": 14, "lg": 20, "xl": 24}
SPACE = {"xxs": 4, "xs": 8, "sm": 12, "md": 16, "lg": 20, "xl": 24, "xxl": 32}

# ---------------------------------------------------------------------------
# 提醒 / 护眼模式默认值（与调研报告第 9 节一致）
# ---------------------------------------------------------------------------
KINDS = ("eye", "rest", "move")
KIND_LABELS = {"eye": "远眺", "rest": "休息", "move": "起身活动"}
KIND_DESCRIPTIONS = {
    "eye": ("每 20 分钟，望向 6 米（20 英尺）外至少 20 秒。",
            "依据：AOA / AAO / Mayo Clinic 的 20-20-20 法则；国家卫健委科普同推荐。"),
    "rest": ("每 40 分钟，离开屏幕休息 5 分钟。",
             "依据：连续近距离用眼 >45 分钟为近视危险因素（《近视防治指南（2024 年版）》）；5 分钟为产品默认值。"),
    "move": ("每 30 分钟，起身走动 2 分钟。",
             "依据：Mayo Clinic 建议每 30 分钟起身；ACP 建议每半小时活动 1–3 分钟。"),
}

PLAN_LIMITS = {
    "eye": {"interval_min": (5, 60), "duration_sec": (10, 120)},
    "rest": {"interval_min": (20, 120), "duration_sec": (60, 900)},
    "move": {"interval_min": (15, 120), "duration_sec": (30, 600)},
}

# 步进器步长（分钟 / 秒）
PLAN_STEPS = {
    "eye": {"interval_min": 5, "duration_sec": 5},
    "rest": {"interval_min": 5, "duration_sec": 60},
    "move": {"interval_min": 5, "duration_sec": 30},
}

PLAN_PRESETS = {
    "office": {
        "name": "办公久坐", "hint": "推荐",
        "plan": {"eye": (20, 20), "rest": (40, 300), "move": (30, 120)},
    },
    "study": {
        "name": "备考学习", "hint": "青少年指南",
        "plan": {"eye": (20, 20), "rest": (30, 600), "move": (45, 180)},
    },
    "light": {
        "name": "轻提醒", "hint": "专注优先",
        "plan": {"eye": (30, 20), "rest": (60, 300), "move": (60, 120)},
    },
}

BLUE_PRESETS = [(20, "轻柔"), (35, "阅读"), (50, "夜间")]
DEFAULT_SCHEDULE = [
    {"start": 7, "end": 18, "percent": 15},
    {"start": 18, "end": 22, "percent": 35},
    {"start": 22, "end": 7, "percent": 50},
]
IDLE_THRESHOLD_SEC = 180
SNOOZE_SEC = 300
MAX_OVERLAY_ALPHA = 0.40

# ---------------------------------------------------------------------------
# 设置默认值 / 校验
# ---------------------------------------------------------------------------
DEFAULT_SETTINGS = {
    "schema_version": 1,
    "blue_enabled": False,
    "blue_percent": 0,
    "auto_schedule": False,
    "schedule": copy.deepcopy(DEFAULT_SCHEDULE),
    "plan": {
        "eye": {"enabled": True, "interval_min": 20, "duration_sec": 20},
        "rest": {"enabled": True, "interval_min": 40, "duration_sec": 300},
        "move": {"enabled": True, "interval_min": 30, "duration_sec": 120},
    },
    "sound": True,
    "close_to_tray": True,
    "start_with_windows": False,
    "auto_pause_idle": True,
    "reduce_motion": False,
}

_BOOL_KEYS = (
    "blue_enabled", "auto_schedule", "sound", "close_to_tray",
    "start_with_windows", "auto_pause_idle", "reduce_motion",
)


def _clamp_int(value, default: int, lo: int, hi: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    try:
        ivalue = int(round(value))
    except (ValueError, OverflowError):
        return default
    return max(lo, min(hi, ivalue))


def _valid_schedule(raw) -> bool:
    if not isinstance(raw, list) or len(raw) != 3:
        return False
    for seg in raw:
        if not isinstance(seg, dict):
            return False
        for key in ("start", "end", "percent"):
            v = seg.get(key)
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                return False
        if not (0 <= seg["start"] <= 23 and 0 <= seg["end"] <= 23):
            return False
        if not (0 <= seg["percent"] <= 100):
            return False
    return True


def clamp_settings(raw) -> dict:
    """把任意输入收敛为合法 settings；非法字段回退默认值。"""
    out = copy.deepcopy(DEFAULT_SETTINGS)
    if not isinstance(raw, dict):
        return out

    for key in _BOOL_KEYS:
        if isinstance(raw.get(key), bool):
            out[key] = raw[key]

    out["blue_percent"] = _clamp_int(raw.get("blue_percent"), 0, 0, 100)
    # 强度为 0 时自动关闭，避免出现"已开启但无效果"的矛盾状态
    if out["blue_percent"] == 0:
        out["blue_enabled"] = False

    if _valid_schedule(raw.get("schedule")):
        out["schedule"] = [
            {"start": int(seg["start"]), "end": int(seg["end"]),
             "percent": int(seg["percent"])}
            for seg in raw["schedule"]
        ]

    plan_raw = raw.get("plan") if isinstance(raw.get("plan"), dict) else {}
    for kind in KINDS:
        src = plan_raw.get(kind) if isinstance(plan_raw.get(kind), dict) else {}
        defaults = DEFAULT_SETTINGS["plan"][kind]
        limits = PLAN_LIMITS[kind]
        out["plan"][kind] = {
            "enabled": src.get("enabled") if isinstance(src.get("enabled"), bool)
            else defaults["enabled"],
            "interval_min": _clamp_int(src.get("interval_min"), defaults["interval_min"],
                                       *limits["interval_min"]),
            "duration_sec": _clamp_int(src.get("duration_sec"), defaults["duration_sec"],
                                       *limits["duration_sec"]),
        }
    out["schema_version"] = 1
    return out


def plan_signature(plan: dict) -> tuple:
    """用于判断计划是否与预置一致。"""
    return tuple(
        (k, plan[k]["interval_min"], plan[k]["duration_sec"]) for k in KINDS
    )


def match_preset(plan: dict):
    sig = plan_signature(plan)
    for key, preset in PLAN_PRESETS.items():
        want = tuple((k, preset["plan"][k][0], preset["plan"][k][1]) for k in KINDS)
        if sig == want:
            return key
    return None


# ---------------------------------------------------------------------------
# 数据目录
# ---------------------------------------------------------------------------
def data_dir() -> Path:
    override = os.environ.get("CLEARGAZE_DATA_DIR")
    if override:
        path = Path(override)
    else:
        base = os.environ.get("APPDATA") or str(Path.home())
        path = Path(base) / "ClearGaze"
    path.mkdir(parents=True, exist_ok=True)
    return path


def asset_path(*parts: str) -> Path:
    return Path(__file__).resolve().parent.parent.joinpath("assets", *parts)


# ---------------------------------------------------------------------------
# 展示格式化
# ---------------------------------------------------------------------------
def fmt_hm(seconds: int) -> str:
    seconds = max(0, int(seconds))
    h, rem = divmod(seconds, 3600)
    m = rem // 60
    if h and m:
        return f"{h} 小时 {m} 分"
    if h:
        return f"{h} 小时"
    if m:
        return f"{m} 分钟"
    return f"{seconds} 秒"


def fmt_hm_compact(seconds: int) -> str:
    seconds = max(0, int(seconds))
    h, rem = divmod(seconds, 3600)
    m = rem // 60
    if h:
        return f"{h}h {m:02d}m"
    return f"{m}m"


def fmt_duration_cn(seconds: int) -> str:
    seconds = max(0, int(seconds))
    if seconds < 60:
        return f"{seconds} 秒"
    m, s = divmod(seconds, 60)
    if s == 0:
        return f"{m} 分钟"
    return f"{m} 分 {s} 秒"


def fmt_interval_cn(minutes: int) -> str:
    return f"{int(minutes)} 分钟"


def fmt_clock(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def fmt_countdown(seconds: float) -> str:
    """最接近整秒的向上取整，避免 0:00 提前出现。"""
    seconds = max(0, int(seconds + 0.999))
    return fmt_clock(seconds)


def current_schedule_percent(schedule: list, hour: int) -> int:
    for seg in schedule:
        start, end, percent = int(seg["start"]), int(seg["end"]), int(seg["percent"])
        if start == end:
            continue
        if start < end:
            if start <= hour < end:
                return percent
        else:
            if hour >= start or hour < end:
                return percent
    return int(schedule[0]["percent"]) if schedule else 0


def schedule_segment_index(schedule: list, hour: int) -> int:
    for idx, seg in enumerate(schedule):
        s, e = int(seg["start"]), int(seg["end"])
        if s == e:
            continue
        if s < e and s <= hour < e:
            return idx
        if s > e and (hour >= s or hour < e):
            return idx
    return 0
