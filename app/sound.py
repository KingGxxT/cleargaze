"""提示音：在本地生成一段柔和的提示音（assets/chime.wav），用 winsound 异步播放。"""

from __future__ import annotations

import math
import struct
import sys
import wave
from pathlib import Path
from typing import Optional

from . import config

_SAMPLE_RATE = 44100


def ensure_chime(path: Optional[Path] = None) -> Path:
    """若提示音文件不存在则生成：A5 → E6 两声柔和上行的钟音。"""
    target = Path(path) if path else config.asset_path("chime.wav")
    if target.exists():
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    duration = 1.35
    frames = int(_SAMPLE_RATE * duration)
    notes = [(0.00, 0.52, 880.0, 0.55), (0.30, 0.95, 1318.51, 1.0)]
    samples = []
    for i in range(frames):
        t = i / _SAMPLE_RATE
        value = 0.0
        for start, length, freq, gain in notes:
            if start <= t < start + length:
                tt = t - start
                attack = min(1.0, tt / 0.012)
                decay = math.exp(-tt * 3.4)
                value += gain * attack * decay * (
                    0.78 * math.sin(2 * math.pi * freq * tt)
                    + 0.22 * math.sin(2 * math.pi * freq * 2 * tt)
                )
        value = max(-1.0, min(1.0, value * 0.28))
        samples.append(int(value * 32767))
    with wave.open(str(target), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(_SAMPLE_RATE)
        wav.writeframes(b"".join(struct.pack("<h", s) for s in samples))
    return target


def play_chime(path: Optional[Path] = None) -> None:
    """异步播放提示音；失败静默（声音不是核心功能）。"""
    target = Path(path) if path else ensure_chime()
    if sys.platform != "win32":
        return
    try:
        import winsound

        winsound.PlaySound(
            str(target),
            winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
        )
    except Exception:
        pass
