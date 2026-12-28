"""系统辅助：空闲检测与开机自启（由 app/main_window.py 拆分）。"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Tuple

# ---------------------------------------------------------------------------
# 系统辅助：空闲检测 / 开机自启
# ---------------------------------------------------------------------------
def get_idle_seconds() -> float:
    """返回距离最后一次键鼠输入的秒数（Windows）；不可用时返回 0。"""
    if sys.platform != "win32":
        return 0.0
    try:
        import ctypes
        from ctypes import wintypes

        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

        info = LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(LASTINPUTINFO)
        user32 = ctypes.windll.user32
        if not user32.GetLastInputInfo(ctypes.byref(info)):
            return 0.0
        now_ms = int(ctypes.windll.kernel32.GetTickCount64())
        now_low = now_ms & 0xFFFFFFFF
        elapsed = now_low - int(info.dwTime)
        if elapsed < 0:
            elapsed += 0x100000000
        return max(0.0, elapsed / 1000.0)
    except Exception:
        return 0.0


def set_startup(enabled: bool) -> Tuple[bool, str]:
    """写入 / 移除 HKCU Run 启动项；返回 (是否成功, 错误信息)。"""
    if sys.platform != "win32":
        return False, "仅支持 Windows"
    try:
        import winreg

        run_key = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                if getattr(sys, "frozen", False):
                    command = f'"{sys.executable}"'
                else:
                    exe = Path(sys.executable)
                    pythonw = exe.with_name("pythonw.exe")
                    runner = pythonw if pythonw.exists() else exe
                    script = Path(__file__).resolve().parent.parent / "main.py"
                    command = f'"{runner}" "{script}"'
                winreg.SetValueEx(key, "ClearGaze", 0, winreg.REG_SZ, command)
            else:
                try:
                    winreg.DeleteValue(key, "ClearGaze")
                except FileNotFoundError:
                    pass
        return True, ""
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


def trim_working_set() -> bool:
    """把本进程的工作集页交还系统（Win32 EmptyWorkingSet）。

    只降低物理内存驻留（任务管理器「内存」列的读数），不改变提交内存；
    页面再次被访问时由系统按需换回，不影响功能。
    """
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.EmptyWorkingSet.argtypes = [wintypes.HANDLE]
        psapi.EmptyWorkingSet.restype = wintypes.BOOL
        return bool(psapi.EmptyWorkingSet(kernel32.GetCurrentProcess()))
    except Exception:
        return False


# ---------------------------------------------------------------------------
# 主窗口
# ---------------------------------------------------------------------------
