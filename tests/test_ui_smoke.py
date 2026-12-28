"""界面冒烟测试（真实 Windows 平台窗口；无桌面环境时自动跳过）。

覆盖：蓝光开关→遮罩→文案联动、时段自动、计划步进/预设→节奏预览、
暂停/继续文案、预览引导不写统计、真实引导完成后写统计、最大化/还原几何。

运行（项目根目录）：
    python -m unittest discover -s tests
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("CLEARGAZE_DATA_DIR", tempfile.mkdtemp(prefix="cleargaze_ui_"))

_HAS_QT = True
try:
    from PySide6.QtCore import Qt  # noqa: E402
    from PySide6.QtGui import QGuiApplication  # noqa: E402
    from PySide6.QtWidgets import QApplication  # noqa: E402
except Exception:  # pragma: no cover - 未安装 PySide6 时跳过
    _HAS_QT = False


def _pump(app, seconds: float = 0.3) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


@unittest.skipUnless(_HAS_QT and sys.platform == "win32", "需要 Windows 桌面与 PySide6")
class UiSmokeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )
        cls.app = QApplication.instance() or QApplication(["cleargaze-ui-test"])
        from app import icons
        from app.theme import apply_theme

        apply_theme(cls.app)
        cls.app.setWindowIcon(icons.app_icon())

    def setUp(self):
        from app.main_window import MainWindow
        from app.store import Store

        self.tmp = tempfile.TemporaryDirectory(prefix="cleargaze_ui_")
        os.environ["CLEARGAZE_DATA_DIR"] = self.tmp.name
        self.store = Store(Path(self.tmp.name), demo=False)
        self.win = MainWindow(self.store, demo=False)
        self.win.show()
        _pump(self.app, 0.45)

    def tearDown(self):
        try:
            self.win.quit_app()
            _pump(self.app, 0.3)
        finally:
            self.tmp.cleanup()

    # ---- 蓝光 ----
    def test_blue_toggle_overlay_and_labels(self):
        from app import engine

        win = self.win
        self.assertFalse(win.settings["blue_enabled"])
        win._on_blue_toggled(True)
        _pump(self.app, 0.15)
        self.assertTrue(win.settings["blue_enabled"])
        self.assertEqual(win.settings["blue_percent"], 30)  # 0% 打开时自动给 30%
        self.assertEqual(win.blue.effective_percent(), 30)
        self.assertGreaterEqual(win.blue.active_count, 1)
        card = win.dashboard.filter_card
        self.assertEqual(card.slider.value(), 30)
        self.assertTrue(card.toggle.isChecked())
        self.assertEqual(card.pct.text(), "30%")

        win._on_blue_percent(50)
        _pump(self.app, 0.15)
        self.assertEqual(win.blue.effective_percent(), 50)
        self.assertEqual(engine.overlay_rgba(50), (255, 141, 47, 51))
        self.assertEqual(engine.equiv_kelvin(50), 4600)
        self.assertIn("4,600 K", card.foot.text())
        self.assertIn("已覆盖全部屏幕", card.foot.text())
        self.assertEqual(win.filter_page.slider.value(), 50)

        win._on_blue_percent(0)
        _pump(self.app, 0.15)
        self.assertFalse(win.settings["blue_enabled"])
        self.assertEqual(win.blue.effective_percent(), 0)
        self.assertEqual(win.blue.active_count, 0)
        self.assertIn("已关闭", card.foot.text())

    def test_auto_schedule_toggle_uses_current_segment(self):
        from app import config

        win = self.win
        win._on_auto_toggled(True)
        _pump(self.app, 0.15)
        expect = config.current_schedule_percent(win.settings["schedule"], time.localtime().tm_hour)
        self.assertTrue(win.settings["auto_schedule"])
        self.assertEqual(win.settings["blue_percent"], expect)
        self.assertEqual(win.blue.effective_percent(), expect)
        win._on_auto_toggled(False)
        self.assertFalse(win.settings["auto_schedule"])

    # ---- 计划与节奏预览 ----
    def test_plan_changes_update_preview(self):
        from app.pages import simulate_rhythm

        win = self.win
        page = win.pages["plan"]
        before = list(page.preview_card.timeline._events)
        self.assertTrue(before, "默认计划应能模拟出 60 分钟内的事件")
        self.assertEqual(before[0][0], "eye")  # 20′ 远眺是第一个事件

        win._on_plan_interval("eye", 60)
        _pump(self.app, 0.15)
        self.assertEqual(win.settings["plan"]["eye"]["interval_min"], 60)
        after = list(page.preview_card.timeline._events)
        self.assertNotEqual(before, after)
        self.assertEqual(after, simulate_rhythm(win.settings["plan"], 60.0))
        # 远眺变成 60 分钟一次：60 分钟内只见 30′ 起身 与 40′ 休息
        self.assertEqual([e[0] for e in after], ["move", "rest"])

        win._on_plan_preset("study")
        _pump(self.app, 0.2)
        plan = win.settings["plan"]
        self.assertEqual(plan["rest"]["interval_min"], 30)
        self.assertEqual(plan["rest"]["duration_sec"], 600)
        self.assertEqual(plan["move"]["interval_min"], 45)
        self.assertEqual(page.preview_card.timeline._events,
                         simulate_rhythm(plan, 60.0))

        win._on_plan_enabled("rest", False)
        win._on_plan_enabled("move", False)
        win._on_plan_enabled("eye", False)
        _pump(self.app, 0.2)
        self.assertEqual(page.preview_card.timeline._events, [])

    # ---- 暂停 ----
    def test_pause_resume_ui(self):
        win = self.win
        win._on_pause_clicked()
        _pump(self.app, 0.2)
        self.assertTrue(win.scheduler.is_paused)
        self.assertEqual(win.dashboard.btn_pause.text(), "继续计时")
        self.assertIn("已暂停", win.dashboard.sub_label.text())
        self.assertEqual(win.scheduler.poll(time.time()), [])
        win._on_pause_clicked()
        _pump(self.app, 0.2)
        self.assertFalse(win.scheduler.is_paused)
        self.assertEqual(win.dashboard.btn_pause.text(), "暂停 30 分钟")

    # ---- 引导 ----
    def test_preview_guide_writes_no_stats(self):
        win = self.win
        before = dict(win.store.today())
        self.assertTrue(win._start_break("eye", preview=True))
        _pump(self.app, 0.35)
        self.assertTrue(win.guide.active)
        win.guide._finish("skip")
        _pump(self.app, 0.5)
        self.assertFalse(win.guide.active)
        after = win.store.today()
        for key in ("eye_done", "eye_skipped", "rest_done", "move_done"):
            self.assertEqual(after[key], before.get(key, 0), key)
        self.assertIsNone(win.scheduler.current_break)

    def test_guide_done_records_stats_and_resets(self):
        win = self.win
        before = dict(win.store.today())
        self.assertTrue(win._start_break("move", preview=False))
        _pump(self.app, 0.35)
        self.assertTrue(win.guide.active)
        self.assertIsNotNone(win.scheduler.current_break)
        win.guide._finish("done")
        _pump(self.app, 0.55)
        self.assertFalse(win.guide.active)
        self.assertIsNone(win.scheduler.current_break)
        after = win.store.today()
        self.assertEqual(after["move_done"], before.get("move_done", 0) + 1)
        self.assertEqual(after["eye_done"], before.get("eye_done", 0))
        last = after["events"][-1]
        self.assertEqual((last["kind"], last["status"]), ("move", "done"))

    # ---- 最大化 ----
    def test_maximize_and_restore_geometry(self):
        win = self.win
        before = win.geometry()
        win._toggle_max()
        _pump(self.app, 0.3)
        avail = (win.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        self.assertTrue(win._maxed)
        self.assertEqual(win.width(), min(win.maximumWidth(), avail.width()))
        self.assertEqual(win.height(), min(win.maximumHeight(), avail.height()))
        win._toggle_max()
        _pump(self.app, 0.3)
        self.assertFalse(win._maxed)
        self.assertEqual(win.geometry(), before)

    # ---- 内存：按需建页 + 工作集修剪 ----
    def test_pages_built_lazily_and_trim(self):
        from app.win_system import trim_working_set

        win = self.win
        self.assertEqual(len(win.pages), 1)       # 启动只实例化「总览」
        self.assertEqual(win.stack.count(), 1)
        self.assertIn("dashboard", win.pages)
        page = win.pages["plan"]                   # 首次访问才创建
        self.assertEqual(type(page).__name__, "PlanPage")
        self.assertEqual(len(win.pages), 2)
        self.assertEqual(win.stack.count(), 2)
        win._show_page("learn")
        self.assertIs(win.stack.currentWidget(), win.pages["learn"])
        self.assertEqual(len(win.pages), 3)
        self.assertIs(win.filter_page, win.pages["filter"])
        self.assertEqual(len(win.pages), 4)
        win._show_page("stats")
        self.assertEqual(len(win.pages), 5)
        # 工作集修剪：Windows 返回 True，其它平台 False；任何平台都不应抛异常
        self.assertIsInstance(trim_working_set(), bool)


if __name__ == "__main__":
    unittest.main()
