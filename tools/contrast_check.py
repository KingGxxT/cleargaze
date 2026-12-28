"""清眸 ClearGaze 色彩对比度核验（WCAG 2.x 相对亮度公式）。

用法（项目根目录）：
    python tools/contrast_check.py

读取 app/config.py 的 PALETTE，对界面中实际出现的「前景 / 背景」配对逐项计算对比度：
  - normal：正文级文本（< 18 px，或非粗体 < 24 px），门限 4.5:1
  - large ：大号文本（≥ 24 px，或 ≥ 19 px 粗体），门限 3.0:1
  - ui    ：焦点环、控件边界等非文本元素，门限 3.0:1
结果写入 screenshots/contrast_checks.json；任一项不达标时进程退出码为 1。
禁用态（disabled）不参与判定，对应 WCAG「非活动 UI 组件」豁免，在文档中单列说明。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import PALETTE  # noqa: E402

THRESHOLDS = {"normal": 4.5, "large": 3.0, "ui": 3.0}

# 侧边栏为纵向渐变：start 0 #18473B（最亮，取作前景对比的最不利背景）→ stop 1 #10362F
SIDE_TOP = "#18473B"
SIDE_BOTTOM = "#10362F"
GOLD = "#F5C16C"          # heroKicker / linkDark / chipCream 选中底 / guidePrimary 底
CREAM = "#F7F2E7"
SEG_ROW_BG = "#FBF4E8"    # segRow[active=true] 底色
AMBER_DARK_ON_SOFT = "#6F4507"  # Banner 非错误态文字色


def _rgb(color: str) -> tuple[int, int, int]:
    value = color.strip().lstrip("#")
    if len(value) != 6:
        raise ValueError(f"仅支持 #RRGGBB：{color!r}")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def _linear(channel: int) -> float:
    c = channel / 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(color: str) -> float:
    r, g, b = (_linear(v) for v in _rgb(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg: str, bg: str) -> float:
    l1, l2 = relative_luminance(fg), relative_luminance(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def _pair(pid, fg_name, fg_hex, bg_name, bg_hex, level, usage):
    return {
        "id": pid, "fg_token": fg_name, "fg": fg_hex, "bg_token": bg_name, "bg": bg_hex,
        "level": level, "usage": usage,
    }


CHECKS = [
    # ---- 正文级文本 ----
    _pair("T01", "ink", PALETTE["ink"], "surface", PALETTE["surface"], "normal", "卡片正文"),
    _pair("T02", "ink", PALETTE["ink"], "canvas", PALETTE["canvas"], "normal", "页面底色上的正文"),
    _pair("T03", "ink_2", PALETTE["ink_2"], "surface", PALETTE["surface"], "normal", "卡片次级说明"),
    _pair("T04", "ink_2", PALETTE["ink_2"], "canvas", PALETTE["canvas"], "normal", "页面副标题"),
    _pair("T05", "ink_2", PALETTE["ink_2"], "surface_soft", PALETTE["surface_soft"], "normal", "浅底卡片次级文字"),
    _pair("T06", "ink_2", PALETTE["ink_2"], "surface_sunk", PALETTE["surface_sunk"], "normal", "图标芯片（安全边界）"),
    _pair("T07", "ink_3", PALETTE["ink_3"], "surface", PALETTE["surface"], "normal", "12 px 说明文字"),
    _pair("T08", "ink_3", PALETTE["ink_3"], "canvas", PALETTE["canvas"], "normal", "11–12 px 辅助文字"),
    _pair("T09", "ink_3", PALETTE["ink_3"], "surface_soft", PALETTE["surface_soft"], "normal", "浅底卡片说明文字"),
    _pair("T10", "ink", PALETTE["ink"], "surface", PALETTE["surface"], "normal", "节奏时间轴胶囊标签文字"),
    _pair("T11", "ink_3", PALETTE["ink_3"], "segRow", SEG_ROW_BG, "normal", "选中预设行的说明文字"),
    _pair("T12", "ink_inverse", PALETTE["ink_inverse"], "pine", PALETTE["pine"], "normal", "主按钮文字"),
    _pair("T13", "ink_inverse", PALETTE["ink_inverse"], "pine_deep", PALETTE["pine_deep"], "normal", "深松绿卡片文字"),
    _pair("T14", "hero_dim", PALETTE["hero_dim"], "pine_deep", PALETTE["pine_deep"], "normal", "深色卡片说明文字"),
    _pair("T15", "hero_dim", PALETTE["hero_dim"], "side_top", SIDE_TOP, "normal", "侧边栏说明文字（渐变最亮处）"),
    _pair("T16", "gold", GOLD, "pine_deep", PALETTE["pine_deep"], "normal", "heroKicker / linkDark"),
    _pair("T17", "nav_text", PALETTE["nav_text"], "side_top", SIDE_TOP, "normal", "侧边栏未选中导航项"),
    _pair("T18", "nav_dim", PALETTE["nav_dim"], "side_top", SIDE_TOP, "normal", "侧边栏分组标题（渐变最亮处）"),
    _pair("T19", "nav_dim", PALETTE["nav_dim"], "side_bottom", SIDE_BOTTOM, "normal", "侧边栏状态小字（渐变最暗处）"),
    _pair("T20", "pine", PALETTE["pine"], "pine_soft", PALETTE["pine_soft"], "normal", "soft 按钮 / 选中芯片文字"),
    _pair("T21", "pine", PALETTE["pine"], "surface", PALETTE["surface"], "normal", "链接按钮文字"),
    _pair("T22", "pine", PALETTE["pine"], "segRow", SEG_ROW_BG, "normal", "选中预设行标题"),
    _pair("T23", "amber_deep", PALETTE["amber_deep"], "amber_soft", PALETTE["amber_soft"], "normal", "暖黄芯片 / 提示条文字"),
    _pair("T24", "amber_deep", PALETTE["amber_deep"], "surface", PALETTE["surface"], "normal", "白底强调说明文字"),
    _pair("T25", "amber_deep", PALETTE["amber_deep"], "canvas", PALETTE["canvas"], "normal", "页面底色上的强调说明"),
    _pair("T26", "amber_dark", AMBER_DARK_ON_SOFT, "amber_soft", PALETTE["amber_soft"], "normal", "Banner 提示文字"),
    _pair("T27", "coral_deep", PALETTE["coral_deep"], "coral_soft", PALETTE["coral_soft"], "normal", "珊瑚芯片文字"),
    _pair("T28", "coral_deep", PALETTE["coral_deep"], "surface", PALETTE["surface"], "normal", "错误提示文字"),
    _pair("T29", "sky", PALETTE["sky"], "sky_soft", PALETTE["sky_soft"], "normal", "雾蓝芯片文字"),
    _pair("T30", "ink", PALETTE["ink"], "amber", PALETTE["amber"], "normal", "amber 按钮文字"),
    _pair("T31", "pine_deep", PALETTE["pine_deep"], "gold", GOLD, "normal", "引导页主按钮文字"),
    _pair("T32", "ink_inverse", PALETTE["ink_inverse"], "coral_deep", PALETTE["coral_deep"], "normal", "深珊瑚底浅色文字"),
    # ---- 大号文本 ----
    _pair("L01", "ink_inverse", PALETTE["ink_inverse"], "pine_deep", PALETTE["pine_deep"], "large", "hero 倒计时 58 px"),
    _pair("L02", "ink_inverse", PALETTE["ink_inverse"], "pine", PALETTE["pine"], "large", "深色卡片指标 26 px"),
    # ---- 非文本（焦点环 / 控件边界）----
    _pair("U01", "amber_deep", PALETTE["amber_deep"], "surface", PALETTE["surface"], "ui", "浅底焦点环"),
    _pair("U02", "amber_deep", PALETTE["amber_deep"], "canvas", PALETTE["canvas"], "ui", "页面底焦点环"),
    _pair("U03", "amber", PALETTE["amber"], "pine", PALETTE["pine"], "ui", "主按钮焦点环"),
    _pair("U04", "gold", GOLD, "pine_deep", PALETTE["pine_deep"], "ui", "深色区焦点环"),
    _pair("U05", "cream", CREAM, "pine_deep", PALETTE["pine_deep"], "ui", "深色区焦点环（反白）"),
    _pair("U06", "pine_deep", PALETTE["pine_deep"], "surface", PALETTE["surface"], "ui", "滑块拇指深色外描边（白底）"),
    _pair("U07", "pine_deep", PALETTE["pine_deep"], "slider_track_light", "#F0C26B", "ui", "滑块拇指深色外描边（最浅轨道色）"),
    _pair("U08", "chart_today_top", "#C98420", "surface", PALETTE["surface"], "ui", "周柱状图今日柱·上端"),
    _pair("U09", "chart_today_bottom", "#A9650F", "surface", PALETTE["surface"], "ui", "周柱状图今日柱·下端"),
    _pair("U10", "chart_day_top", "#5E9788", "surface", PALETTE["surface"], "ui", "周柱状图往日柱·上端"),
    _pair("U11", "chart_day_bottom", "#2C6C5D", "surface", PALETTE["surface"], "ui", "周柱状图往日柱·下端"),
    _pair("U12", "hour_now", "#B26E12", "surface", PALETTE["surface"], "ui", "今日时段条·当前小时"),
    _pair("U13", "hour_other", "#3E8273", "surface", PALETTE["surface"], "ui", "今日时段条·其他小时"),
    _pair("U14", "timeline_eye", PALETTE["pine"], "surface", PALETTE["surface"], "ui", "节奏时间轴·远眺条"),
    _pair("U15", "timeline_rest", PALETTE["amber_deep"], "surface", PALETTE["surface"], "ui", "节奏时间轴·休息条"),
    _pair("U16", "timeline_move", PALETTE["coral_deep"], "surface", PALETTE["surface"], "ui", "节奏时间轴·起身条"),
    _pair("U17", "ring_gold", GOLD, "pine_deep", PALETTE["pine_deep"], "ui", "hero 进度环"),
]


def evaluate() -> list[dict]:
    rows = []
    for item in CHECKS:
        ratio = contrast_ratio(item["fg"], item["bg"])
        need = THRESHOLDS[item["level"]]
        rows.append({
            **item,
            "ratio": round(ratio, 2),
            "min_required": need,
            "passed": ratio + 1e-9 >= need,
        })
    return rows


def main() -> int:
    rows = evaluate()
    failed = [r for r in rows if not r["passed"]]
    width = max(len(r["usage"]) for r in rows)
    print(f"{'ID':4s} {'前景':10s} {'背景':12s} {'级别':6s} {'对比度':>7s} {'门限':>5s}  结果  用途")
    for r in rows:
        mark = "PASS" if r["passed"] else "FAIL"
        print(f"{r['id']:4s} {r['fg']:10s} {r['bg']:12s} {r['level']:6s} "
              f"{r['ratio']:6.2f}:1 {r['min_required']:4.1f}  {mark}  {r['usage']}")
    print(f"\n共 {len(rows)} 项，通过 {len(rows) - len(failed)} 项，未通过 {len(failed)} 项。")
    out = ROOT / "screenshots" / "contrast_checks.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "standard": "WCAG 2.x relative luminance contrast ratio",
        "thresholds": THRESHOLDS,
        "total": len(rows),
        "passed": len(rows) - len(failed),
        "failed": len(failed),
        "checks": rows,
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("->", out.relative_to(ROOT).as_posix())
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
