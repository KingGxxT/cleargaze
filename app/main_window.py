"""主窗口：无边框圆角外壳、侧栏导航、计时调度、托盘、空闲检测与设置。"""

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

from .win_system import get_idle_seconds, set_startup  # noqa: F401（兼容导出）
from .window_runtime import WindowRuntimeMixin
from .window_view import WindowViewMixin

_NAV_ITEMS = [
    ("dashboard", "dashboard", "总览"),
    ("filter", "sun", "护眼模式"),
    ("plan", "timer", "休息计划"),
    ("stats", "chart", "数据与节律"),
    ("learn", "book", "护眼科普"),
]
_PAGE_KEYS = [item[0] for item in _NAV_ITEMS]


class _PageMap(dict):
    """按需建页的页表：首次以 pages[key] 访问时才实例化该页并接入主窗口。"""

    def __init__(self, factory):
        super().__init__()
        self._factory = factory

    def __missing__(self, key: str):
        page = self._factory(key)
        self[key] = page
        return page


class MainWindow(WindowRuntimeMixin, WindowViewMixin, QWidget):
    def __init__(self, store: Store, demo: bool = False):
        super().__init__()
        self.store = store
        self.settings = store.settings
        self.demo = demo

        self._quitting = False
        self._drag_offset: Optional[QPoint] = None
        self._maxed = False
        self._normal_geom = None
        self._settings_dialog: Optional[SettingsDialog] = None
        self._tray_hint_shown = False
        self._focus_sec = 0
        self._away_since: Optional[float] = None
        self._last_stats_save = time.time()
        self._settings_dirty = False
        self._settings_dirty_at = 0.0
        self._tick_count = 0
        self._shortcuts: List[QShortcut] = []
        self._last_schedule_idx = config.schedule_segment_index(
            self.settings["schedule"], datetime.now().hour
        )
        self._today_key = date.today().strftime("%Y-%m-%d")

        # 时段自动模式下，启动时先同步到当前时段
        if self.settings.get("auto_schedule"):
            current = config.current_schedule_percent(
                self.settings["schedule"], datetime.now().hour
            )
            self.settings["blue_percent"] = current
            if current <= 0:
                self.settings["blue_enabled"] = False

        self.scheduler = Scheduler(self.settings, time.time())
        if demo:
            now = time.time()
            self.scheduler.next_due = {
                "eye": now + 768,
                "move": now + 1140,
                "rest": now + 1560,
            }
            self._focus_sec = 18 * 60

        self._init_window()
        self._init_ui()
        self._init_overlays()
        self._init_tray()
        self._init_shortcuts()
        self._show_page("dashboard")
        self._refresh_state_ui()
        self.blue.apply()

        if self.store.load_errors:
            self.banner.show_message("；".join(self.store.load_errors) + "。", "error")
        elif self.blue.last_error:
            self.banner.show_message(f"全屏遮罩暂不可用：{self.blue.last_error}", "error")

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        # 首屏绘制完成后归还一次工作集页（只降低物理驻留，提交内存不变）
        QTimer.singleShot(2500, self._trim_memory)

    # ------------------------------------------------------------------
    # 窗口与布局
    # ------------------------------------------------------------------
    def _init_window(self) -> None:
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle("清眸 ClearGaze")
        self.setWindowIcon(icons.app_icon())
        self.setMinimumSize(1040, 640)
        # 上限：在大屏 / 4K 100% 缩放下避免窗口被拉到过宽导致内容区两侧出现大片留白
        self.setMaximumSize(1800, 1140)
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            width = max(1040, min(1480, int(avail.width() * 0.86)))
            height = max(640, min(920, int(avail.height() * 0.86)))
            self.resize(width, height)
        else:
            self.resize(1240, 760)

    def _init_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(0)
        self.shell = QFrame()
        self.shell.setObjectName("shell")
        add_shadow(self.shell, 44, 12, 72)
        outer.addWidget(self.shell)

        shell_lay = QHBoxLayout(self.shell)
        shell_lay.setContentsMargins(0, 0, 0, 0)
        shell_lay.setSpacing(0)

        # ---------------- 侧栏 ----------------
        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(224)
        side = QVBoxLayout(self.sidebar)
        side.setContentsMargins(16, 20, 16, 16)
        side.setSpacing(0)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        brand_row.addWidget(BrandMark(42))
        brand_col = QVBoxLayout()
        brand_col.setSpacing(0)
        brand_col.addWidget(make_label("清眸", obj="navBrand"))
        brand_col.addWidget(make_label("CLEARGAZE", obj="navBrandSub"))
        brand_row.addLayout(brand_col)
        brand_row.addStretch(1)
        side.addLayout(brand_row)
        side.addSpacing(24)
        side.addWidget(make_label("工作台", size=11, weight=700, color="nav_dim"))
        side.addSpacing(8)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons: Dict[str, NavButton] = {}
        for idx, (key, icon_name, text) in enumerate(_NAV_ITEMS):
            button = NavButton(icon_name, text)
            self.nav_buttons[key] = button
            self.nav_group.addButton(button, idx)
            button.clicked.connect(lambda _c=False, k=key: self._show_page(k))
            side.addWidget(button)
            side.addSpacing(4)

        side.addSpacing(14)
        self.side_status = QFrame()
        self.side_status.setObjectName("sideStatus")
        status_lay = QVBoxLayout(self.side_status)
        status_lay.setContentsMargins(14, 12, 14, 12)
        status_lay.setSpacing(1)
        self.side_kicker = make_label("下一次 · 远眺", size=11, weight=600, color="nav_dim")
        self.side_count = make_label("--:--", size=26, weight=700, numeric=True, color="#F7F2E7")
        self.side_note = make_label("", size=11, color="nav_dim", wrap=True)
        status_lay.addWidget(self.side_kicker)
        status_lay.addWidget(self.side_count)
        status_lay.addWidget(self.side_note)
        side.addWidget(self.side_status)
        side.addStretch(1)
        side.addWidget(make_label(f"v{APP_VERSION} · 数据仅存本机", obj="navFoot"))

        # ---------------- 主区域 ----------------
        main_area = QWidget()
        main_lay = QVBoxLayout(main_area)
        main_lay.setContentsMargins(0, 0, 0, 0)
        main_lay.setSpacing(0)

        self.topbar = QWidget()
        self.topbar.setFixedHeight(46)
        top_lay = QHBoxLayout(self.topbar)
        top_lay.setContentsMargins(26, 6, 12, 0)
        top_lay.setSpacing(4)
        self.date_label = make_label("", obj="micro")
        top_lay.addWidget(self.date_label)
        top_lay.addStretch(1)
        self.btn_settings = make_icon_button("settings", "设置（Ctrl+,）", "ink_2", 34, 18, "win")
        self.btn_settings.clicked.connect(self._open_settings)
        self.btn_min = make_icon_button("minimize", "最小化", "ink_2", 34, 18, "win")
        self.btn_min.clicked.connect(self.showMinimized)
        self.btn_max = make_icon_button("maximize", "最大化", "ink_2", 34, 18, "win")
        self.btn_max.clicked.connect(self._toggle_max)
        self.btn_close = make_icon_button("close", "关闭", "ink_2", 34, 18, "win")
        self.btn_close.setProperty("danger", True)
        self.btn_close.clicked.connect(self.close)
        top_lay.addWidget(self.btn_settings)
        top_lay.addWidget(self.btn_min)
        top_lay.addWidget(self.btn_max)
        top_lay.addWidget(self.btn_close)
        main_lay.addWidget(self.topbar)

        self.banner = Banner()
        banner_wrap = QWidget()
        banner_lay = QVBoxLayout(banner_wrap)
        banner_lay.setContentsMargins(26, 0, 26, 6)
        banner_lay.setSpacing(0)
        banner_lay.addWidget(self.banner)
        main_lay.addWidget(banner_wrap)

        self.stack = QStackedWidget()
        # 首屏只实例化「总览」；其余页面在首次访问时由 _build_page 按需创建
        self.dashboard = DashboardPage()
        self.pages = _PageMap(self._build_page)
        self.pages["dashboard"] = self.dashboard
        self._connect_dashboard(self.dashboard)
        self.stack.addWidget(self.dashboard)
        main_lay.addWidget(self.stack, 1)

        shell_lay.addWidget(self.sidebar)
        shell_lay.addWidget(main_area, 1)
        self.toast = Toast(self.shell)

    def _connect_dashboard(self, d) -> None:
        d.pause_clicked.connect(self._on_pause_clicked)
        d.eye_clicked.connect(self._on_eye_now)
        d.filter_toggled.connect(self._on_blue_toggled)
        d.filter_percent_changed.connect(self._on_blue_percent)
        d.filter_preset.connect(self._on_blue_preset)
        d.goto_page.connect(self._show_page)

    def _build_page(self, key: str) -> QWidget:
        """按需创建页面：信号接线、初始状态都在这里一次完成。"""
        if key == "filter":
            page = FilterPage()
            page.toggled.connect(self._on_blue_toggled)
            page.percent_changed.connect(self._on_blue_percent)
            page.preset_picked.connect(self._on_blue_preset)
            page.auto_toggled.connect(self._on_auto_toggled)
            page.goto_learn.connect(lambda: self._show_page("learn"))
            page.set_state(
                bool(self.settings["blue_enabled"]), int(self.settings["blue_percent"]),
                bool(self.settings["auto_schedule"]), self.settings["schedule"],
            )
        elif key == "plan":
            page = PlanPage()
            page.plan_enabled_changed.connect(self._on_plan_enabled)
            page.plan_interval_changed.connect(self._on_plan_interval)
            page.plan_duration_changed.connect(self._on_plan_duration)
            page.preset_picked.connect(self._on_plan_preset)
            page.preview_requested.connect(self._on_preview_requested)
            page.set_state(self.settings["plan"])
        elif key == "stats":
            page = StatsPage()
            page.eye_clicked.connect(self._on_eye_now)
            page.set_data(self.store.today(), self.store.stats["days"], self.settings["plan"])
        elif key == "learn":
            page = LearnPage()
            page.eye_clicked.connect(self._on_eye_now)
        else:
            raise KeyError(key)
        self.stack.addWidget(page)
        return page

    # 页面属性：访问即确保该页已创建（页面切换、测试与外部调用都用这套入口）
    @property
    def filter_page(self):
        return self.pages["filter"]

    @property
    def plan_page(self):
        return self.pages["plan"]

    @property
    def stats_page(self):
        return self.pages["stats"]

    @property
    def learn_page(self):
        return self.pages["learn"]

    def _init_overlays(self) -> None:
        self.blue = BlueLightManager(self.settings, self)
        self.guide = GuideManager(self)
        self.guide.opened.connect(self._on_guide_opened)
        self.guide.closed.connect(self._on_guide_closed)

    def _init_tray(self) -> None:
        self.tray: Optional[QSystemTrayIcon] = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(icons.app_icon(), self)
        self.tray.setToolTip("清眸 ClearGaze")
        menu = QMenu(self)
        self.act_show = menu.addAction("打开清眸")
        self.act_show.triggered.connect(lambda: self._show_from_tray())
        self.act_pause = menu.addAction("暂停 30 分钟")
        self.act_pause.triggered.connect(lambda: self._on_pause_clicked())
        self.act_eye = menu.addAction("立即远眺")
        self.act_eye.triggered.connect(lambda: self._on_eye_now())
        menu.addSeparator()
        self.act_blue = menu.addAction("护眼模式")
        self.act_blue.setCheckable(True)
        self.act_blue.triggered.connect(lambda checked: self._on_blue_toggled(bool(checked)))
        menu.addSeparator()
        self.act_quit = menu.addAction("退出清眸")
        self.act_quit.triggered.connect(lambda: self.quit_app())
        menu.aboutToShow.connect(self._sync_tray_menu)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()
        self._tray_menu = menu

    def _init_shortcuts(self) -> None:
        def add(seq: str, fn) -> None:
            shortcut = QShortcut(QKeySequence(seq), self)
            shortcut.activated.connect(fn)
            self._shortcuts.append(shortcut)

        for idx, key in enumerate(_PAGE_KEYS, start=1):
            add(f"Ctrl+{idx}", lambda k=key: self._show_page(k))
        add("Ctrl+,", self._open_settings)
        add("Ctrl+Shift+E", self._on_eye_now)

    # ------------------------------------------------------------------
    # 页面导航与窗口拖动
    # ------------------------------------------------------------------
    def _show_page(self, key: str) -> None:
        if key not in _PAGE_KEYS:
            return
        page = self.pages[key]
        self.stack.setCurrentWidget(page)
        idx = _PAGE_KEYS.index(key)
        button = self.nav_group.button(idx)
        if button is not None:
            button.setChecked(True)
            # 让键盘焦点跟随当前页面，避免焦点环停留在旧导航项上
            if self.isActiveWindow():
                button.setFocus(Qt.FocusReason.OtherFocusReason)
        page.scroll.verticalScrollBar().setValue(0)
        if key == "stats":
            self._refresh_stats_page()

    def _drag_zone(self, pos: QPoint) -> bool:
        margin, side_w, top_h = 16, 224, 46
        x, y = pos.x(), pos.y()
        if x >= margin + side_w and y <= margin + top_h:
            return True
        if x <= margin + side_w and y <= margin + 94:
            return True
        return False

    def mousePressEvent(self, event) -> None:
        if (event.button() == Qt.MouseButton.LeftButton
                and self._drag_zone(event.position().toPoint())):
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    # ------------------------------------------------------------------
    # 最大化 / 还原（无边框窗口没有系统标题栏按钮，由顶栏自绘）
    # ------------------------------------------------------------------
    def _toggle_max(self) -> None:
        if self._maxed:
            self._maxed = False
            if self._normal_geom is not None and self._normal_geom.isValid():
                self.setGeometry(self._normal_geom)
        else:
            self._normal_geom = self.geometry()
            screen = self.screen() or QGuiApplication.primaryScreen()
            avail = screen.availableGeometry()
            width = min(self.maximumWidth(), avail.width())
            height = min(self.maximumHeight(), avail.height())
            x = avail.x() + max(0, (avail.width() - width) // 2)
            y = avail.y() + max(0, (avail.height() - height) // 2)
            self._maxed = True
            self.setGeometry(x, y, width, height)
        self._sync_max_button()

    def _sync_max_button(self) -> None:
        self.btn_max.setIcon(icons.make_icon("restore" if self._maxed else "maximize", "#4F6159", 18, 1.8))
        tip = "还原窗口" if self._maxed else "最大化（不超过 1800×1140）"
        self.btn_max.setToolTip(tip)
        self.btn_max.setAccessibleName(tip)

    def mouseDoubleClickEvent(self, event) -> None:
        if (event.button() == Qt.MouseButton.LeftButton
                and self._drag_zone(event.position().toPoint())):
            self._toggle_max()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)
