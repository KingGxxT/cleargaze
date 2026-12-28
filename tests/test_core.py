"""清眸 ClearGaze 核心逻辑单元测试（不依赖 Qt）。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config  # noqa: E402
from app.engine import (  # noqa: E402
    Scheduler,
    add_active,
    date_key,
    equiv_kelvin,
    make_demo_stats,
    normalize_day,
    overlay_alpha,
    overlay_rgba,
    prune_days,
    record_break,
    week_series,
)
from app.store import Store  # noqa: E402

T0 = 1_800_000_000.0


def make_settings():
    return config.clamp_settings({})


class SchedulerTests(unittest.TestCase):
    def test_eye_cycle(self):
        s = Scheduler(make_settings(), T0)
        self.assertEqual(s.poll(T0 + 1199), [])
        self.assertEqual(s.poll(T0 + 1200), ["eye"])
        self.assertTrue(s.start_break("eye", T0 + 1200))
        self.assertFalse(s.start_break("rest", T0 + 1201))  # 已在休息中
        self.assertEqual(s.poll(T0 + 1220), [])
        self.assertEqual(s.finish_break(T0 + 1220), "eye")
        self.assertAlmostEqual(s.next_due["eye"], T0 + 1220 + 1200)
        self.assertIsNone(s.finish_break(T0 + 1221))

    def test_priority_and_rest_resets_all(self):
        s = Scheduler(make_settings(), T0)
        # 先完成一次远眺，下一次远眺与休息在 t0+2400 同时到期
        s.finish_break(T0) if False else None
        s.start_break("eye", T0 + 1200)
        s.finish_break(T0 + 1200)
        due = s.poll(T0 + 2400)
        self.assertEqual(due, ["rest", "move", "eye"])  # 同时到期，rest 优先
        before = T0 + 2400
        s.start_break("rest", before)
        self.assertEqual(s.finish_break(before + 300), "rest")
        self.assertAlmostEqual(s.next_due["eye"], before + 300 + 1200)
        self.assertAlmostEqual(s.next_due["rest"], before + 300 + 2400)
        self.assertAlmostEqual(s.next_due["move"], before + 300 + 1800)
        self.assertEqual(s.poll(before + 300 + 60), [])

    def test_move_resets_move_and_eye_only(self):
        s = Scheduler(make_settings(), T0)
        s.start_break("eye", T0 + 1200)
        s.finish_break(T0 + 1220)  # eye 下次到期 = t0+2420
        self.assertEqual(s.poll(T0 + 1800), ["move"])
        s.start_break("move", T0 + 1800)
        self.assertEqual(s.finish_break(T0 + 1920), "move")
        self.assertAlmostEqual(s.next_due["move"], T0 + 1920 + 1800)
        self.assertAlmostEqual(s.next_due["eye"], T0 + 1920 + 1200)
        self.assertAlmostEqual(s.next_due["rest"], T0 + 2400)  # 休息计时不变
        self.assertEqual(s.poll(T0 + 2400), ["rest"])

    def test_pause_expiry_shifts_timers(self):
        s = Scheduler(make_settings(), T0)
        s.pause(T0 + 60, 600)
        self.assertTrue(s.is_paused)
        self.assertEqual(s.poll(T0 + 500), [])
        self.assertEqual(s.poll(T0 + 700), [])  # 暂停在 t0+660 到期，顺延 640 秒
        self.assertFalse(s.is_paused)
        self.assertAlmostEqual(s.next_due["eye"], T0 + 1200 + 640)
        self.assertEqual(s.poll(T0 + 1840), ["eye"])

    def test_resume_early_shifts_by_elapsed(self):
        s = Scheduler(make_settings(), T0)
        s.pause(T0 + 60, 600)
        moved = s.resume(T0 + 160)
        self.assertAlmostEqual(moved, 100)
        self.assertAlmostEqual(s.next_due["eye"], T0 + 1300)
        self.assertEqual(s.resume(T0 + 200), 0.0)

    def test_snooze_and_skip(self):
        s = Scheduler(make_settings(), T0)
        s.start_break("eye", T0 + 1200)
        self.assertEqual(s.snooze_break(T0 + 1200, 300), "eye")
        self.assertEqual(s.poll(T0 + 1499), [])
        self.assertEqual(s.poll(T0 + 1500), ["eye"])
        s.start_break("eye", T0 + 1500)
        self.assertEqual(s.finish_break(T0 + 1510), "eye")  # 跳过也走 finish，由调用方记 skipped
        self.assertAlmostEqual(s.next_due["eye"], T0 + 1510 + 1200)

    def test_shift_for_idle(self):
        s = Scheduler(make_settings(), T0)
        s.shift(600)
        self.assertAlmostEqual(s.next_due["eye"], T0 + 1800)

    def test_set_plan(self):
        s = Scheduler(make_settings(), T0)
        self.assertTrue(s.set_plan(T0, "eye", interval_min=10))
        self.assertAlmostEqual(s.next_due["eye"], T0 + 600)
        self.assertFalse(s.set_plan(T0, "eye", duration_sec=30))  # 只改时长不重置
        self.assertEqual(s.duration("eye"), 30)
        self.assertTrue(s.set_plan(T0, "eye", enabled=False))
        due = s.poll(T0 + 99999)  # 其余到期，但 eye 关闭
        self.assertEqual(due, ["rest", "move"])
        s2 = Scheduler(make_settings(), T0)
        s2.set_plan(T0, "eye", enabled=False)
        s2.set_plan(T0 + 100, "eye", enabled=True)
        self.assertAlmostEqual(s2.next_due["eye"], T0 + 100 + 1200)
        s2.set_plan(T0 + 100, "eye", interval_min=999, duration_sec=9999)
        self.assertEqual(s2.interval("eye"), 60 * 60)
        self.assertEqual(s2.duration("eye"), 120)
        self.assertFalse(s2.set_plan(T0, "nope", enabled=False))

    def test_next_info_and_progress(self):
        s = Scheduler(make_settings(), T0)
        kind, remaining = s.next_info(T0 + 600)
        self.assertEqual(kind, "eye")
        self.assertAlmostEqual(remaining, 600)
        self.assertAlmostEqual(s.progress("eye", T0 + 600), 0.5)
        s.set_plan(T0, "eye", enabled=False)
        s.set_plan(T0, "move", enabled=False)
        s.set_plan(T0, "rest", enabled=False)
        self.assertIsNone(s.next_info(T0))


class BlueLightTests(unittest.TestCase):
    def test_overlay_mapping(self):
        self.assertEqual(overlay_alpha(0), 0.0)
        self.assertAlmostEqual(overlay_alpha(100), 0.40)
        self.assertEqual(overlay_rgba(0), (255, 141, 47, 0))
        self.assertEqual(overlay_rgba(100), (255, 141, 47, 102))
        self.assertEqual(overlay_rgba(50)[3], 51)
        self.assertEqual(overlay_rgba(-5)[3], 0)
        self.assertEqual(overlay_rgba(500)[3], 102)

    def test_kelvin(self):
        self.assertEqual(equiv_kelvin(0), 6500)
        self.assertEqual(equiv_kelvin(50), 4600)
        self.assertEqual(equiv_kelvin(100), 2700)
        self.assertEqual(equiv_kelvin(-10), 6500)
        self.assertEqual(equiv_kelvin(999), 2700)

    def test_schedule_percent(self):
        f = config.current_schedule_percent
        sch = config.DEFAULT_SCHEDULE
        self.assertEqual(f(sch, 7), 15)
        self.assertEqual(f(sch, 17), 15)
        self.assertEqual(f(sch, 18), 35)
        self.assertEqual(f(sch, 21), 35)
        self.assertEqual(f(sch, 22), 50)
        self.assertEqual(f(sch, 0), 50)
        self.assertEqual(f(sch, 6), 50)


class SettingsClampTests(unittest.TestCase):
    def test_clamp(self):
        out = config.clamp_settings({
            "blue_enabled": True,
            "blue_percent": 250,
            "plan": {"eye": {"interval_min": 1, "duration_sec": "abc", "enabled": "yes"}},
            "sound": "false",
            "schedule": [{"start": 7, "end": 18, "percent": 10}],
        })
        self.assertTrue(out["blue_enabled"])
        self.assertEqual(out["blue_percent"], 100)
        self.assertEqual(out["plan"]["eye"]["interval_min"], 5)
        self.assertEqual(out["plan"]["eye"]["duration_sec"], 20)  # 非法 → 默认
        self.assertTrue(out["plan"]["eye"]["enabled"])  # 非 bool → 默认 True
        self.assertTrue(out["sound"])  # 非 bool 不会被 "false" 字符串改掉
        self.assertEqual(out["schedule"], config.DEFAULT_SCHEDULE)

    def test_zero_percent_disables(self):
        out = config.clamp_settings({"blue_enabled": True, "blue_percent": 0})
        self.assertFalse(out["blue_enabled"])
        self.assertEqual(out["blue_percent"], 0)

    def test_bool_percent_rejected(self):
        out = config.clamp_settings({"blue_percent": True})
        self.assertEqual(out["blue_percent"], 0)

    def test_valid_schedule_kept(self):
        sch = [
            {"start": 8, "end": 19, "percent": 20},
            {"start": 19, "end": 23, "percent": 40},
            {"start": 23, "end": 8, "percent": 60},
        ]
        out = config.clamp_settings({"schedule": sch})
        self.assertEqual(out["schedule"], sch)


class StoreTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = Store(Path(tmp))
            self.assertEqual(s.load_errors, [])
            self.assertFalse(s.settings["blue_enabled"])
            s.settings["blue_enabled"] = True
            s.settings["blue_percent"] = 42
            s.save_settings()
            s2 = Store(Path(tmp))
            self.assertTrue(s2.settings["blue_enabled"])
            self.assertEqual(s2.settings["blue_percent"], 42)

    def test_corrupt_settings_recovers_with_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "settings.json"
            p.write_text("{ not json !!", encoding="utf-8")
            s = Store(Path(tmp))
            self.assertEqual(len(s.load_errors), 1)
            self.assertFalse(s.settings["blue_enabled"])
            backups = list(Path(tmp).glob("settings.json.corrupt-*"))
            self.assertEqual(len(backups), 1)
            # 保存后再次加载不再报错
            s.save_settings()
            s2 = Store(Path(tmp))
            self.assertEqual(s2.load_errors, [])

    def test_corrupt_stats_and_unknown_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "stats.json").write_text("[]", encoding="utf-8")
            (Path(tmp) / "settings.json").write_text(json.dumps({"unknown": 1, "blue_percent": -4}),
                                                    encoding="utf-8")
            s = Store(Path(tmp))
            self.assertEqual(len(s.load_errors), 1)
            self.assertEqual(s.settings["blue_percent"], 0)
            self.assertIn(date.today().strftime("%Y-%m-%d"), s.stats["days"])

    def test_demo_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = Store(Path(tmp), demo=True)
            self.assertEqual(len(s.stats["days"]), 7)
            today = s.today()
            self.assertEqual(today["active_sec"], 8160)
            self.assertEqual((today["eye_done"], today["rest_done"], today["move_done"]), (5, 2, 3))
            self.assertEqual(today["eye_skipped"], 1)
            self.assertEqual(s.settings["blue_percent"], 38)


class StatsTests(unittest.TestCase):
    def test_active_and_breaks(self):
        days = {}
        ts = datetime(2026, 1, 5, 10, 30, 0).timestamp()
        add_active(days, "2026-01-05", ts)
        add_active(days, "2026-01-05", ts)
        rec = days["2026-01-05"]
        self.assertEqual(rec["active_sec"], 2)
        self.assertEqual(rec["hourly_sec"][10], 2)
        record_break(days, "2026-01-05", "eye", "done", ts)
        record_break(days, "2026-01-05", "eye", "skipped", ts)
        record_break(days, "2026-01-05", "bad", "done", ts)
        record_break(days, "2026-01-05", "rest", "weird", ts)
        self.assertEqual(rec["eye_done"], 1)
        self.assertEqual(rec["eye_skipped"], 1)
        self.assertEqual(len(rec["events"]), 2)

    def test_events_capped(self):
        days = {}
        ts = 1_800_000_000.0
        for i in range(55):
            record_break(days, "2026-12-28", "move", "done", ts + i)
        self.assertEqual(len(days["2026-12-28"]["events"]), 40)
        self.assertEqual(days["2026-12-28"]["move_done"], 55)

    def test_normalize_and_prune(self):
        junk = {"active_sec": -5, "eye_done": "x", "hourly_sec": [1, -2], "events": [{"kind": "eye"}]}
        rec = normalize_day(junk)
        self.assertEqual(rec["active_sec"], 0)
        self.assertEqual(rec["eye_done"], 0)
        self.assertEqual(len(rec["hourly_sec"]), 24)
        self.assertEqual(rec["events"], [])
        days = {f"2026-01-{i:02d}": {} for i in range(1, 20)}
        prune_days(days, "2026-01-19", keep=14)
        self.assertEqual(len(days), 14)
        self.assertIn("2026-01-19", days)
        self.assertNotIn("2026-01-01", days)

    def test_week_series(self):
        days = {}
        today = date(2026, 12, 28)
        add_active(days, "2026-12-28", datetime(2026, 12, 28, 9, 0).timestamp(), 60)
        series = week_series(days, today, 7)
        self.assertEqual(len(series), 7)
        self.assertEqual(series[-1]["label"], "今天")
        self.assertTrue(series[-1]["is_today"])
        self.assertEqual(series[-1]["active_sec"], 60)
        self.assertEqual(series[0]["key"], "2026-12-22")

    def test_demo_stats_shape(self):
        data = make_demo_stats(date(2026, 12, 28))
        today = data["days"]["2026-12-28"]
        self.assertEqual(today["active_sec"], 8160)
        self.assertEqual(sum(today["hourly_sec"]), today["active_sec"])  # 时段分布与合计自洽
        self.assertEqual(max(range(24), key=lambda h: today["hourly_sec"][h]), 14)
        self.assertEqual(len(today["events"]), 11)
        self.assertEqual(len(data["days"]), 7)


class FormatTests(unittest.TestCase):
    def test_formats(self):
        self.assertEqual(config.fmt_hm(8160), "2 小时 16 分")
        self.assertEqual(config.fmt_hm(120), "2 分钟")
        self.assertEqual(config.fmt_duration_cn(20), "20 秒")
        self.assertEqual(config.fmt_duration_cn(300), "5 分钟")
        self.assertEqual(config.fmt_duration_cn(90), "1 分 30 秒")
        self.assertEqual(config.fmt_clock(768.2), "12:48")
        self.assertEqual(config.fmt_countdown(0.03), "00:01")
        self.assertEqual(config.fmt_countdown(0), "00:00")

    def test_date_key(self):
        ts = datetime(2026, 12, 28, 23, 59).timestamp()
        self.assertEqual(date_key(ts), "2026-12-28")


if __name__ == "__main__":
    unittest.main(verbosity=2)
