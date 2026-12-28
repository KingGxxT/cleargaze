# -*- mode: python ; coding: utf-8 -*-
"""清眸 ClearGaze 的 PyInstaller 打包规格（单文件 Windows exe，剔除未使用的 Qt 组件）。

用法（在仓库根目录）：
    python tools/make_ico.py                 # 先生成 assets/cleargaze.ico
    pyinstaller --noconfirm --clean ClearGaze.spec

输出：
    dist/ClearGaze.exe

说明：
    默认 PyInstaller 会带上 Qt 的软件 OpenGL、Qml/Quick、Pdf、Network、图片格式插件等
    本程序用不到的库（约 100 MB 未压缩）。这里按文件名剔除，只保留 QtCore / QtGui /
    QtWidgets / QtSvg 及其所需的平台插件 qwindows，单文件 exe 体积可缩小一半以上。
"""

import fnmatch
import os

ROOT = os.path.abspath(SPECPATH)

DROP_BINARIES = {
    # Qt 的软件 OpenGL（仅无显卡驱动时兜底；本程序用 QPainter 光栅绘制，不需要）
    "opengl32sw.dll",
    # Qml / Quick / Pdf / OpenGL / 虚拟键盘
    "Qt6Quick.dll", "Qt6Qml.dll", "Qt6QmlModels.dll", "Qt6QmlMeta.dll", "Qt6QmlWorkerScript.dll",
    "Qt6Pdf.dll", "qpdf.dll",
    "Qt6OpenGL.dll",
    "Qt6VirtualKeyboard.dll", "qtvirtualkeyboardplugin.dll",
    # QtNetwork 及其 TLS 后端（程序不联网）
    "Qt6Network.dll", "QtNetwork.pyd",
    "libssl-3-x64.dll", "libcrypto-3-x64.dll",
    "qopensslbackend.dll", "qschannelbackend.dll", "qcertonlybackend.dll", "qnetworklistmanager.dll",
    # 样式插件与 Direct2D 合成（程序固定使用 Fusion 风格）
    "qdirect2d.dll",
    "qmodernwindowsstyle.dll",
    # 图片格式插件（界面只画矢量图标，不读取位图文件）
    "qjpeg.dll", "qwebp.dll", "qtiff.dll", "qtga.dll", "qwbmp.dll", "qicns.dll", "qgif.dll", "qico.dll",
    "qsvg.dll", "qsvgicon.dll",
    # 仅测试用的平台插件：qminimal / qoffscreen
    "qminimal.dll", "qoffscreen.dll",
    "qtuiotouchplugin.dll",
}

# 通配剔除：CI 用的较新 Python 3.12 构建会顺带带上 UCRT 转发 DLL（api-ms-win-*）、
# ucrtbase.dll 与 libcrypto-3/libssl-3（Windows 10/11 自带 UCRT；程序不联网、不用 ssl）。
# 本地 3.12.6 构建本来就不含这些，加通配后两处产物一致。
DROP_PATTERNS = (
    "api-ms-win-*",
    "ucrtbase.dll",
    "libcrypto-3*.dll",
    "libssl-3*.dll",
)


def _dropped(path: str) -> bool:
    name = os.path.basename(path)
    if name in DROP_BINARIES:
        return True
    low = name.lower()
    return any(fnmatch.fnmatch(low, pattern) for pattern in DROP_PATTERNS)


a = Analysis(
    [os.path.join(ROOT, "main.py")],
    pathex=[ROOT],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
a.binaries = [b for b in a.binaries if not _dropped(b[0])]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="ClearGaze",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join(ROOT, "assets", "cleargaze.ico"),
)
