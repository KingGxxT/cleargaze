"""五个页面的聚合导出：实现按页面拆分在 page_dashboard / page_filter / page_plan / page_stats / page_learn。"""

from .page_base import Page, _dot, page_header  # noqa: F401
from .page_dashboard import DashboardPage
from .page_filter import FilterPage
from .page_plan import PlanPage, RhythmPreviewCard, RhythmTimeline, simulate_rhythm
from .page_stats import StatsPage
from .page_learn import LearnPage

__all__ = ["Page", "page_header", "DashboardPage", "FilterPage", "PlanPage", "simulate_rhythm",
           "RhythmTimeline", "RhythmPreviewCard", "StatsPage", "LearnPage"]
