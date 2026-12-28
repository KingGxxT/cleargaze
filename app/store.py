"""本地存储：settings.json / stats.json 的读取、校验、原子写入与损坏恢复。"""

from __future__ import annotations

import copy
import json
import os
import time
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import config
from .engine import (
    ensure_day,
    make_demo_stats,
    normalize_day,
    prune_days,
)


class Store:
    def __init__(self, directory: Optional[Path] = None, demo: bool = False):
        self.dir = Path(directory) if directory else config.data_dir()
        self.dir.mkdir(parents=True, exist_ok=True)
        self.settings_path = self.dir / "settings.json"
        self.stats_path = self.dir / "stats.json"
        self.settings: Dict[str, Any] = copy.deepcopy(config.DEFAULT_SETTINGS)
        self.stats: Dict[str, Any] = {"schema_version": 1, "days": {}}
        self.load_errors: List[str] = []
        self.demo = demo
        self._load()

    # ---- 读 ----
    def _read_json(self, path: Path, label: str) -> Optional[dict]:
        if not path.exists():
            return None
        try:
            raw = path.read_text(encoding="utf-8")
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError("root is not an object")
            return data
        except Exception:
            backup = path.with_name(f"{path.name}.corrupt-{int(time.time())}")
            try:
                path.replace(backup)
            except OSError:
                backup = None
            where = f"，原文件已备份为 {backup.name}" if backup else ""
            self.load_errors.append(f"{label}文件读取失败，已恢复默认值{where}")
            return None

    def _load(self) -> None:
        self.load_errors = []
        raw_settings = self._read_json(self.settings_path, "设置")
        if raw_settings is not None:
            self.settings = config.clamp_settings(raw_settings)
        raw_stats = self._read_json(self.stats_path, "统计")
        if raw_stats is not None:
            days: Dict[str, Any] = {}
            src_days = raw_stats.get("days")
            if isinstance(src_days, dict):
                for key, rec in src_days.items():
                    if isinstance(key, str) and len(key) == 10:
                        days[key] = normalize_day(rec)
            self.stats = {"schema_version": 1, "days": days}
        if self.demo:
            self.stats = make_demo_stats(date.today())
            self.settings["blue_enabled"] = True
            self.settings["blue_percent"] = 38
        today = date.today().strftime("%Y-%m-%d")
        prune_days(self.stats["days"], today, keep=14)
        ensure_day(self.stats["days"], today)

    # ---- 写 ----
    @staticmethod
    def _atomic_write(path: Path, data: dict) -> None:
        tmp = path.with_name(path.name + ".tmp")
        payload = json.dumps(data, ensure_ascii=False, indent=2)
        tmp.write_text(payload, encoding="utf-8")
        os.replace(tmp, path)

    def save_settings(self) -> None:
        self._atomic_write(self.settings_path, self.settings)

    def save_stats(self) -> None:
        today = date.today().strftime("%Y-%m-%d")
        prune_days(self.stats["days"], today, keep=14)
        ensure_day(self.stats["days"], today)
        self._atomic_write(self.stats_path, self.stats)

    def save_all(self) -> None:
        self.save_settings()
        self.save_stats()

    # ---- 便捷访问 ----
    def today(self) -> Dict[str, Any]:
        key = date.today().strftime("%Y-%m-%d")
        return ensure_day(self.stats["days"], key)

    def reset_today(self) -> None:
        key = date.today().strftime("%Y-%m-%d")
        self.stats["days"][key] = normalize_day({})
