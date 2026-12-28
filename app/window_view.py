"""主窗口视图刷新与设置方法（Mixin，由 app/main_window.py 拆分）。"""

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

from .win_system import get_idle_seconds, set_startup, trim_working_set  # noqa: F401


class WindowViewMixin:

    # ------------------------------------------------------------------
    # 状态刷新
    # ------------------------------------------------------------------
    def _plan_chips(self) -> List[str]:
        def short_duration(sec: int) -> str:
            sec = int(sec)
            if sec >= 60:
                minutes, rest = divmod(sec, 60)
                return f"{minutes}′" if rest == 0 else f"{minutes}′{rest}″"
            return f"{sec}″"

        out = []
        for kind in KINDS:
            cfg = self.settings["plan"][kind]
            out.append(f"{KIND_LABELS[kind]} {cfg['interval_min']}′ / {short_duration(cfg['duration_sec'])}")
        return out

    def _greeting_title(self) -> str:
        hour = datetime.now().hour
        if hour < 6:
            greeting = "夜深了"
        elif hour < 12:
            greeting = "上午好"
        elif hour < 18:
            greeting = "下午好"
        else:
            greeting = "晚上好"
        return f"{greeting}，今天也要好好看世界"

    def _refresh_live_clock(self, now: float) -> None:
        sched = self.scheduler
        paused = sched.is_paused
        info = sched.next_info(now)
        plans = self._plan_chips()

        if paused:
            remaining = sched.paused_remaining(now)
            kicker = "已暂停 · 提醒暂时不会弹出"
            count = config.fmt_clock(remaining)
            sub = "点右上角「继续计时」可提前恢复；恢复后倒计时顺延"
            ring_value, ring_title, ring_sub = max(0.0, min(1.0, remaining / 1800.0)), "暂停", "休息中"
        elif info is None:
            kicker = "提醒已全部关闭"
            count = "未设提醒"
            sub = "到「休息计划」开启任意一档提醒"
            ring_value, ring_title, ring_sub = 0.0, "0", "已启用"
        else:
            kind, remaining = info
            label = KIND_LABELS[kind]
            kicker = f"下一项 · {label}"
            count = config.fmt_countdown(remaining)
            sub = {
                "eye": "后提醒你望向 6 米外 20 秒",
                "rest": "后提醒你离开屏幕，休息一下",
                "move": "后提醒你起身活动一下",
            }[kind]
            ring_value = max(0.0, min(1.0, remaining / max(1.0, sched.interval(kind))))
            ring_title = str(int(round(sched.interval(kind) / 60.0)))
            ring_sub = "分钟"

        self.dashboard.update_hero(kicker, count, sub, ring_value, ring_title, ring_sub, plans)

        if paused:
            header_sub = f"提醒已暂停 · {config.fmt_clock(sched.paused_remaining(now))} 后自动恢复"
        elif self.guide.active:
            header_sub = "正在休息引导中 · 跟着倒计时放松一下"
        elif self._away_since is not None:
            header_sub = "已离座 · 计时自动暂停，回来后顺延"
        elif info is None:
            header_sub = "所有提醒已关闭 · 到「休息计划」开启"
        else:
            header_sub = (f"已连续用眼 {config.fmt_duration_cn(self._focus_sec)} · "
                          f"下一次{KIND_LABELS[info[0]]} {config.fmt_countdown(info[1])}")
        self.dashboard.update_header(self._greeting_title(), header_sub, paused)

        if paused:
            side_kicker, side_count = "已暂停", config.fmt_clock(sched.paused_remaining(now))
            side_note = "点「继续计时」恢复"
        elif info is None:
            side_kicker, side_count, side_note = "提醒已关闭", "—", "到休息计划开启"
        else:
            side_kicker = f"下一次 · {KIND_LABELS[info[0]]}"
            side_count = config.fmt_countdown(info[1])
            side_note = ("休息引导进行中" if self.guide.active
                         else f"已连续用眼 {config.fmt_duration_cn(self._focus_sec)}")
        self.side_kicker.setText(side_kicker)
        self.side_count.setText(side_count)
        self.side_note.setText(side_note)

        if self.tray is not None:
            if paused:
                tip = "清眸 ClearGaze · 已暂停"
            elif info is None:
                tip = "清眸 ClearGaze · 提醒已关闭"
            else:
                tip = f"清眸 ClearGaze · 下一次{KIND_LABELS[info[0]]} {config.fmt_countdown(info[1])}"
            self.tray.setToolTip(tip)

    def _refresh_rhythm(self, now: float) -> None:
        enabled = [k for k in KINDS if self.scheduler.enabled(k)]
        enabled.sort(key=lambda k: self.scheduler.next_due.get(k, 0.0))
        items: List[Tuple[str, str, str]] = []
        for kind in enabled[:3]:
            due = self.scheduler.next_due.get(kind, now)
            rel = max(0.0, due - now)
            time_text = datetime.fromtimestamp(due).strftime("%H:%M")
            if self.scheduler.is_paused:
                cap = "已暂停，恢复后继续"
            elif rel >= 3600:
                cap = f"{rel / 3600:.1f} 小时后"
            else:
                cap = f"{max(1, int(round(rel / 60)))} 分钟后"
            items.append((
                time_text,
                f"{KIND_LABELS[kind]} · {config.fmt_duration_cn(self.scheduler.duration(kind))}",
                cap,
            ))
        self.dashboard.update_rhythm(items)

    def _refresh_stats_page(self) -> None:
        self.stats_page.set_data(self.store.today(), self.store.stats["days"],
                                 self.settings["plan"])

    def _refresh_state_ui(self) -> None:
        now = time.time()
        today = date.today()
        weekday = "一二三四五六日"[today.weekday()]
        self.date_label.setText(f"{today.month} 月 {today.day} 日 · 周{weekday}")
        self._refresh_live_clock(now)
        self.dashboard.update_filter(bool(self.settings["blue_enabled"]),
                                     int(self.settings["blue_percent"]))
        self.dashboard.update_stats(self.store.today())
        # 未访问过的页面尚未创建，只在已存在时同步状态
        filter_page = self.pages.get("filter")
        if filter_page is not None:
            filter_page.set_state(
                bool(self.settings["blue_enabled"]), int(self.settings["blue_percent"]),
                bool(self.settings["auto_schedule"]), self.settings["schedule"],
            )
        plan_page = self.pages.get("plan")
        if plan_page is not None:
            plan_page.set_state(self.settings["plan"])
        self._refresh_rhythm(now)
        if self.stack.currentWidget() is self.pages.get("stats"):
            self._refresh_stats_page()
        self._sync_tray_menu()

    def _trim_memory(self) -> None:
        """把工作集页交还系统（隐藏到托盘 / 启动绘制完成后调用）。"""
        try:
            import gc

            gc.collect()
            trim_working_set()
        except Exception:
            pass

    def _sync_tray_menu(self) -> None:
        if self.tray is None:
            return
        if self.scheduler.is_paused:
            self.act_pause.setText("继续计时")
        else:
            self.act_pause.setText("暂停 30 分钟")
        self.act_blue.blockSignals(True)
        self.act_blue.setChecked(bool(self.settings["blue_enabled"]))
        self.act_blue.blockSignals(False)

    # ------------------------------------------------------------------
    # 设置 / 托盘 / 退出
    # ------------------------------------------------------------------
    def _open_settings(self) -> None:
        if self._settings_dialog is None:
            dialog = SettingsDialog(self)
            dialog.toggle_requested.connect(self._apply_setting)
            dialog.open_data_dir_requested.connect(self._open_data_dir)
            dialog.open_learn_requested.connect(lambda: self._show_page("learn"))
            self._settings_dialog = dialog
        dialog = self._settings_dialog
        dialog.set_values(self.settings)
        geometry = self.frameGeometry()
        dialog.move(geometry.center().x() - dialog.width() // 2,
                    geometry.center().y() - dialog.height() // 2)
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _apply_setting(self, key: str, value: bool) -> None:
        if key not in config.DEFAULT_SETTINGS:
            return
        if key == "start_with_windows":
            ok, error = set_startup(bool(value))
            if not ok:
                if self._settings_dialog is not None:
                    self._settings_dialog.set_toggle(key, bool(self.settings.get(key, False)))
                    self._settings_dialog.show_error(f"开机自启设置失败：{error}")
                return
        self.settings[key] = bool(value)
        self._save_settings()
        if self._settings_dialog is not None:
            self._settings_dialog.clear_error()
        self._refresh_state_ui()

    def _open_data_dir(self) -> None:
        try:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.store.dir)))
        except Exception:
            pass

    def _on_tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger,
                      QSystemTrayIcon.ActivationReason.DoubleClick):
            self._show_from_tray()

    def _show_from_tray(self) -> None:
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        self.raise_()
        self.activateWindow()

    def _mark_settings_dirty(self) -> None:
        self._settings_dirty = True
        self._settings_dirty_at = time.time()

    def _save_settings(self) -> None:
        try:
            self.store.save_settings()
            self._settings_dirty = False
        except Exception as exc:
            self.banner.show_message(f"保存设置失败：{exc}", "error")

    def _tray_hint(self) -> None:
        if self.tray is not None and not self._tray_hint_shown:
            self._tray_hint_shown = True
            self.tray.showMessage(
                "清眸仍在后台守护",
                "提醒会继续工作。点击托盘图标可重新打开，右键可暂停或退出。",
                QSystemTrayIcon.MessageIcon.Information,
                3500,
            )

    def _shutdown(self) -> None:
        try:
            self.store.save_all()
        except Exception:
            pass
        self._timer.stop()
        try:
            self.guide.abort()
        except Exception:
            pass
        try:
            self.blue.shutdown()
        except Exception:
            pass
        if self.tray is not None:
            self.tray.hide()

    def quit_app(self) -> None:
        self._quitting = True
        self.close()

    def closeEvent(self, event) -> None:
        if self._quitting or not (self.tray is not None and self.settings.get("close_to_tray", True)):
            self._shutdown()
            event.accept()
            app = QApplication.instance()
            if app is not None:
                QTimer.singleShot(0, app.quit)
        else:
            event.ignore()
            self.hide()
            QTimer.singleShot(400, self._trim_memory)
            self._tray_hint()
