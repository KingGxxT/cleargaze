"""生成 Windows 图标文件 assets/cleargaze.ico（供 PyInstaller --icon 与发布使用）。

用法：
    python tools/make_ico.py

依赖：PySide6（复用 app.icons.app_icon 的绘制）、Pillow（写出多尺寸 .ico）。
不依赖屏幕：默认使用 Qt 的 offscreen 平台渲染。
"""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image  # noqa: E402
from PySide6.QtCore import QBuffer, QIODevice  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app import icons  # noqa: E402

SIZES = (16, 24, 32, 48, 64, 128, 256)


def _pil_from_icon(icon, size: int) -> Image.Image:
    pixmap = icon.pixmap(size, size)
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    pixmap.save(buffer, "PNG")
    data = bytes(buffer.data())
    buffer.close()
    return Image.open(io.BytesIO(data)).convert("RGBA")


def main() -> int:
    app = QApplication.instance() or QApplication([sys.argv[0]])  # noqa: F841
    icon = icons.app_icon()
    frames = [_pil_from_icon(icon, size) for size in SIZES]

    out = ROOT / "assets" / "cleargaze.ico"
    out.parent.mkdir(parents=True, exist_ok=True)
    frames[-1].save(out, format="ICO", sizes=[(s, s) for s in SIZES], append_images=frames[:-1])
    print(f"icon written: {out} ({out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
