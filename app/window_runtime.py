"""主窗口运行时方法（Mixin，由 app/main_window.py 拆分）：蓝光、计划、引导、暂停与 1 Hz 主循环。"""

from __future__ import annotations

import sys
import time
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QPoint, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QMenu,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from . import config
from . import engine
from . import icons
from .config import (
    APP_VERSION,
    IDLE_THRESHOLD_SEC,
    KIND_LABELS,
    KINDS,
    SNOOZE_SEC,
)
from .dialogs import SettingsDialog
from .engine import (
    Scheduler,
    add_active,
    ensure_day,
    record_break,
)
from .overlay import BlueLightManager, GuideManager
from .pages import (
    DashboardPage,
    FilterPage,
    LearnPage,
    PlanPage,
    StatsPage,
)
from .sound import play_chime
from .store import Store
from .widgets import (
    Banner,
    BrandMark,
    NavButton,
    Toast,
    add_shadow,
    make_icon_button,
    make_label,
)

from .win_system import get_idle_seconds, set_startup  # noqa: F401


class WindowRuntimeMixin:

    # ------------------------------------------------------------------
    # 护眼模式
    # ------------------------------------------------------------------
    def _set_blue(self, percent: int, enabled: bool, save: bool = True) -> None:
        percent = max(0, min(100, int(percent)))
        enabled = bool(enabled) and percent > 0
        self.settings["blue_percent"] = percent
        self.settings["blue_enabled"] = enabled
        self.blue.apply()
        error = self.blue.last_error
        if error:
            self.banner.show_message(f"全屏遮罩创建失败：{error}", "error")
        self.dashboard.update_filter(enabled, percent)
        filter_page = self.pages.get("filter")
        if filter_page is not None:
            filter_page.set_state(enabled, percent, bool(self.settings["auto_schedule"]),
                                  self.settings["schedule"])
        self._sync_tray_menu()
        if save:
            self._save_settings()

    def _on_blue_toggled(self, checked: bool) -> None:
        if checked:
            percent = int(self.settings["blue_percent"])
            if self.settings["auto_schedule"]:
                percent = config.current_schedule_percent(
                    self.settings["schedule"], datetime.now().hour
                )
            if percent <= 0:
                percent = 30
            self._set_blue(percent, True)
        else:
            self._set_blue(int(self.settings["blue_percent"]), False)

    def _on_blue_percent(self, value: int) -> None:
        value = max(0, min(100, int(value)))
        if self.settings["auto_schedule"]:
            idx = config.schedule_segment_index(self.settings["schedule"], datetime.now().hour)
            self.settings["schedule"][idx]["percent"] = value
        self._set_blue(value, value > 0, save=False)
        self._mark_settings_dirty()

    def _on_blue_preset(self, value: int) -> None:
        value = max(0, min(100, int(value)))
        if self.settings["auto_schedule"] and value > 0:
            idx = config.schedule_segment_index(self.settings["schedule"], datetime.now().hour)
            self.settings["schedule"][idx]["percent"] = value
        self._set_blue(value, value > 0)

    def _on_auto_toggled(self, checked: bool) -> None:
        self.settings["auto_schedule"] = bool(checked)
        if checked:
            idx = config.schedule_segment_index(self.settings["schedule"], datetime.now().hour)
            self._last_schedule_idx = idx
            percent = int(self.settings["schedule"][idx]["percent"])
            self._set_blue(percent, percent > 0)
            self.toast.show_message("已开启按时段自动调节")
        else:
            self._set_blue(int(self.settings["blue_percent"]),
                           bool(self.settings["blue_enabled"]))

    def _check_schedule_rollover(self, now: float) -> None:
        if not self.settings.get("auto_schedule"):
            return
        idx = config.schedule_segment_index(self.settings["schedule"], datetime.now().hour)
        if idx != self._last_schedule_idx:
            self._last_schedule_idx = idx
            percent = int(self.settings["schedule"][idx]["percent"])
            self._set_blue(percent, percent > 0)
            self._refresh_live_clock(now)

    # ------------------------------------------------------------------
    # 休息计划
    # ------------------------------------------------------------------
    def _after_plan_change(self) -> None:
        self._save_settings()
        self._refresh_state_ui()

    def _on_plan_enabled(self, kind: str, value: bool) -> None:
        self.scheduler.set_plan(time.time(), kind, enabled=bool(value))
        self._after_plan_change()

    def _on_plan_interval(self, kind: str, value: int) -> None:
        self.scheduler.set_plan(time.time(), kind, interval_min=int(value))
        self._after_plan_change()

    def _on_plan_duration(self, kind: str, value: int) -> None:
        self.scheduler.set_plan(time.time(), kind, duration_sec=int(value))
        self._after_plan_change()

    def _on_plan_preset(self, key: str) -> None:
        preset = config.PLAN_PRESETS.get(key)
        if preset is None:
            return
        now = time.time()
        for kind in KINDS:
            interval, duration = preset["plan"][kind]
            self.scheduler.set_plan(now, kind, enabled=True,
                                    interval_min=interval, duration_sec=duration)
        self._after_plan_change()
        self.toast.show_message(f"已切换到「{preset['name']}」预设")

    # ------------------------------------------------------------------
    # 休息引导
    # ------------------------------------------------------------------
    def _start_break(self, kind: str, *, preview: bool = False) -> bool:
        if self.guide.active or kind not in KINDS:
            return False
        now = time.time()
        duration = self.scheduler.duration(kind)
        if not preview:
            if not self.scheduler.start_break(kind, now):
                return False
        ok = self.guide.start(
            kind, duration, preview=preview,
            reduce_motion=bool(self.settings.get("reduce_motion", False)),
        )
        if not ok:
            if not preview:
                self.scheduler.finish_break(now)
            self.banner.show_message("无法创建休息引导窗口，已跳过本次提醒。", "error")
            return False
        return True

    def _on_eye_now(self) -> None:
        if self.guide.active:
            return
        self._start_break("eye", preview=False)

    def _on_preview_requested(self, kind: str) -> None:
        if self.guide.active:
            return
        self._start_break(kind, preview=True)

    def _on_guide_opened(self, kind: str) -> None:
        self.blue.set_suspended(True)
        if self.settings.get("sound", True):
            play_chime()
        self._refresh_state_ui()

    def _on_guide_closed(self, kind: str, outcome: str, actual: float, preview: bool) -> None:
        self.blue.set_suspended(False)
        now = time.time()
        if preview or self.scheduler.current_break is None:
            self._refresh_state_ui()
            return
        if outcome == "done":
            self.scheduler.finish_break(now)
            self._record_break(kind, "done", now)
            self._focus_sec = 0
        elif outcome == "skip":
            self.scheduler.finish_break(now)
            self._record_break(kind, "skipped", now)
        elif outcome == "snooze":
            self.scheduler.snooze_break(now, SNOOZE_SEC)
            word = {"eye": "远眺", "rest": "休息", "move": "起身活动"}.get(kind, "休息")
            self.toast.show_message(f"好的，{SNOOZE_SEC // 60} 分钟后再提醒你{word}")
        try:
            self.store.save_stats()
        except Exception:
            pass
        self._refresh_state_ui()

    def _record_break(self, kind: str, status: str, ts: float) -> None:
        key = date.today().strftime("%Y-%m-%d")
        record_break(self.store.stats["days"], key, kind, status, ts)

    # ------------------------------------------------------------------
    # 暂停
    # ------------------------------------------------------------------
    def _on_pause_clicked(self) -> None:
        now = time.time()
        if self.scheduler.is_paused:
            self.scheduler.resume(now)
            self.toast.show_message("已恢复提醒，倒计时已顺延")
        else:
            self.scheduler.pause(now, 30 * 60)
            self.toast.show_message("已暂停提醒 30 分钟，可随时继续")
        self._refresh_state_ui()

    # ------------------------------------------------------------------
    # 主循环（1 Hz）
    # ------------------------------------------------------------------
    def _tick(self) -> None:
        now = time.time()
        today_key = date.today().strftime("%Y-%m-%d")
        if today_key != self._today_key:
            self._today_key = today_key
            self._focus_sec = 0
            try:
                self.store.today()
            except Exception:
                pass
            self._refresh_state_ui()

        rec = self.store.today()
        idle = get_idle_seconds()
        auto_idle = bool(self.settings.get("auto_pause_idle", True))
        guide_active = self.guide.active

        if auto_idle and not guide_active:
            if idle >= IDLE_THRESHOLD_SEC:
                if self._away_since is None and not self.scheduler.is_paused:
                    self._away_since = now - idle
            elif self._away_since is not None:
                delta = now - self._away_since
                if not self.scheduler.is_paused:
                    self.scheduler.shift(delta)
                self._focus_sec = 0
                self._away_since = None
                self._refresh_state_ui()
        elif not auto_idle:
            self._away_since = None

        is_active = (not guide_active) and (idle < IDLE_THRESHOLD_SEC or not auto_idle)
        if is_active:
            add_active(self.store.stats["days"], today_key, now, 1)
            self._focus_sec += 1
            if self._focus_sec > int(rec.get("longest_focus_sec", 0)):
                rec["longest_focus_sec"] = self._focus_sec

        self._tick_count += 1
        if self._tick_count % 5 == 0 or not is_active:
            self.dashboard.update_stats(rec)

        self._check_schedule_rollover(now)
        if not guide_active:
            due = self.scheduler.poll(now)
            if due:
                self._start_break(due[0], preview=False)

        self._refresh_live_clock(now)
        if self._tick_count % 15 == 0 and self.stack.currentWidget() is self.pages.get("stats"):
            self._refresh_stats_page()
        if self._tick_count % 300 == 0:
            # 每 5 分钟归还一次工作集页，常驻内存保持低位（页面按需换回，不丢数据）
            self._trim_memory()

        if now - self._last_stats_save >= 20:
            try:
                self.store.save_stats()
            except Exception:
                pass
            self._last_stats_save = now
        if self._settings_dirty and now - self._settings_dirty_at >= 0.6:
            self._settings_dirty = False
            try:
                self.store.save_settings()
            except Exception:
                pass
