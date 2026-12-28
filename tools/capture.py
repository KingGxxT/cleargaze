"""清眸 ClearGaze 截图与多分辨率适配自检。

用法（在项目根目录）：
    python tools/capture.py            # 页面截图 + 引导截图 + 分辨率矩阵检查
    python tools/capture.py --pages    # 只截默认尺寸的页面与引导

输出：
    screenshots/*.png
    screenshots/layout_checks.json     # 布局溢出 / 文本截断断言结果
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.environ.setdefault("CLEARGAZE_DATA_DIR", tempfile.mkdtemp(prefix="cleargaze_capture_"))

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QAbstractButton,
    QApplication,
    QLabel,
    QWidget,
)

from app import icons  # noqa: E402
from app.main_window import MainWindow  # noqa: E402
from app.store import Store  # noqa: E402
from app.theme import apply_theme  # noqa: E402

PAGE_ORDER = [
    ("dashboard", "01-dashboard.png"),
    ("filter", "02-filter.png"),
    ("plan", "03-plan.png"),
    ("stats", "04-stats.png"),
    ("learn", "05-learn.png"),
]

# 逻辑尺寸（窗口外框），对应常见屏幕 / 缩放组合：
SIZE_MATRIX = [
    (1248, 656, "1280x720-1080p150"),
    (1504, 808, "1536x864-1080p125"),
    (1888, 1016, "1920x1080-1080p100"),
    (2400, 1400, "2560x1440-2k100-wide"),
    (3840, 2160, "3840x2160-4k100"),
]


def pump(app: QApplication, seconds: float = 0.3) -> None:
    t0 = time.time()
    while time.time() - t0 < seconds:
        app.processEvents()
        time.sleep(0.01)


def collect_violations(win: MainWindow, page_key: str) -> list:
    """检查当前页：水平溢出、内容超宽、单行文本截断、按钮过窄。"""
    page = win.pages[page_key]
    page_width = page.width()
    violations = []
    content = page.content
    if content.width() > 1521:
        violations.append({"type": "content_too_wide", "width": content.width()})
    if content.width() > page_width + 1:
        violations.append({"type": "content_wider_than_page", "content": content.width(),
                           "page": page_width})
    for widget in page.findChildren(QWidget):
        if not widget.isVisible() or widget.width() <= 0 or widget.height() <= 0:
            continue
        # 只检查当前页内的控件（不含滚动条等其他页）
        if not page.isAncestorOf(widget):
            continue
        top_left = widget.mapTo(page, QPoint(0, 0))
        right = top_left.x() + widget.width()
        if right > page_width + 2:
            violations.append({
                "type": "horizontal_overflow",
                "widget": type(widget).__name__,
                "text": getattr(widget, "text", lambda: "")()[:30] if isinstance(widget, (QLabel, QAbstractButton)) else "",
                "right": right, "page": page_width,
            })
        if isinstance(widget, QLabel) and not widget.wordWrap():
            text = widget.text()
            if text and "\n" not in text:
                need = widget.fontMetrics().horizontalAdvance(text)
                if need > widget.width() + 2:
                    violations.append({
                        "type": "label_clipped",
                        "text": text[:36], "need": need, "have": widget.width(),
                    })
        if isinstance(widget, QAbstractButton) and widget.text() and widget.property("variant") != "chip":
            hint = widget.sizeHint().width()
            if widget.width() + 2 < hint and widget.width() > 0:
                violations.append({
                    "type": "button_narrow",
                    "text": widget.text(), "need": hint, "have": widget.width(),
                })
    return violations


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pages", action="store_true", help="只截默认尺寸页面")
    parser.add_argument("--sizes", action="store_true", help="只跑分辨率矩阵")
    args = parser.parse_args()

    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication([sys.argv[0]])
    apply_theme(app)
    app.setWindowIcon(icons.app_icon())

    outdir = ROOT / "screenshots"
    outdir.mkdir(exist_ok=True)
    store = Store(demo=True)
    win = MainWindow(store, demo=True)
    win.show()
    pump(app, 1.2)

    report = {"default_size": [win.width(), win.height()], "sizes": {}, "pages": {}}

    if not args.sizes:
        # 1) 五个页面（默认 2K 屏窗口）
        for key, filename in PAGE_ORDER:
            win._show_page(key)
            pump(app, 0.45)
            win.shell.grab().save(str(outdir / filename))
            report["pages"][key] = collect_violations(win, key)

        # 2) 设置对话框
        win._show_page("dashboard")
        win._open_settings()
        pump(app, 0.4)
        if win._settings_dialog is not None:
            win._settings_dialog.grab().save(str(outdir / "06-settings.png"))
            win._settings_dialog.reject()
        pump(app, 0.25)

        # 3) 三类休息引导（预览模式，不计统计）
        for kind, filename in (("eye", "07-guide-eye.png"),
                               ("rest", "08-guide-rest.png"),
                               ("move", "09-guide-move.png")):
            win._start_break(kind, preview=True)
            pump(app, 3.35)  # 等待「我休息好了」按钮可用
            primary = win.guide._primary
            if primary is not None:
                primary.grab().save(str(outdir / filename))
            win.guide._finish("skip")
            pump(app, 0.45)

    if not args.pages:
        # 4) 分辨率矩阵
        for width, height, tag in SIZE_MATRIX:
            win.resize(width, height)
            pump(app, 0.5)
            for key, _ in PAGE_ORDER:
                win._show_page(key)
                pump(app, 0.35)
                violations = collect_violations(win, key)
                report["sizes"].setdefault(tag, {})[key] = {
                    "window": [win.width(), win.height()],
                    "page_width": win.pages[key].width(),
                    "content_width": win.pages[key].content.width(),
                    "violations": violations,
                }
            win._show_page("dashboard")
            pump(app, 0.3)
            win.shell.grab().save(str(outdir / f"size-{tag}.png"))
        # 复原
        win.resize(1480, 920)
        pump(app, 0.3)

    with open(outdir / "layout_checks.json", "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)

    total = 0
    for key, items in report["pages"].items():
        total += len(items)
    for tag, pages in report["sizes"].items():
        for key, item in pages.items():
            total += len(item["violations"])
    print("screenshots ->", outdir)
    print("total violations:", total)
    print(json.dumps({
        "pages": {k: len(v) for k, v in report["pages"].items()},
        "sizes": {t: {k: len(v["violations"]) for k, v in p.items()}
                  for t, p in report["sizes"].items()},
    }, ensure_ascii=False))

    win.quit_app()
    for _ in range(15):
        app.processEvents()
        time.sleep(0.02)
    return 0


if __name__ == "__main__":
    sys.exit(main())
