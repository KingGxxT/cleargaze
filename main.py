"""清眸 ClearGaze 入口。

用法：
    python main.py                 # 正常启动
    python main.py --demo          # 演示统计（用于截图 / 评审，不写真实统计）
    python main.py --data-dir DIR  # 指定数据目录（默认 %APPDATA%/ClearGaze）
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app import config  # noqa: E402
from app import icons  # noqa: E402
from app.main_window import MainWindow  # noqa: E402
from app.sound import ensure_chime  # noqa: E402
from app.store import Store  # noqa: E402
from app.theme import apply_theme  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="清眸 ClearGaze · 电脑护眼程序")
    parser.add_argument("--demo", action="store_true", help="使用演示统计（截图 / 评审用）")
    parser.add_argument("--data-dir", default=None, help="覆盖数据目录")
    args = parser.parse_args(argv)
    if args.data_dir:
        os.environ["CLEARGAZE_DATA_DIR"] = args.data_dir
    elif args.demo and not os.environ.get("CLEARGAZE_DATA_DIR"):
        # 演示模式不碰真实数据：未显式指定目录时使用系统临时目录，退出后由系统回收
        os.environ["CLEARGAZE_DATA_DIR"] = tempfile.mkdtemp(prefix="cleargaze_demo_")

    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication([sys.argv[0]])
    app.setApplicationName(config.APP_NAME_EN)
    app.setOrganizationName(config.ORG_NAME)
    app.setApplicationVersion(config.APP_VERSION)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(icons.app_icon())
    apply_theme(app)
    try:
        ensure_chime()
    except Exception:
        pass

    store = Store(demo=args.demo)
    window = MainWindow(store, demo=args.demo)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
