"""Schedule service (excerpt).

A schedule activity is a planned or actual unit of work on a project.
Critical-path status is computed from the float, not from the activity name.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum


class ActivityStatus(str, Enum):
    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    COMPLETE = "complete"
    SUSPENDED = "suspended"


@dataclass
class ScheduleActivity:
    activity_code: str
    project_id: int
    name: str
    status: ActivityStatus
    planned_start: date | None
    planned_finish: date | None
    percent_complete: float = 0.0
    total_float_days: int = 0

    @property
    def is_critical(self) -> bool:
        """An activity is critical when its total float is zero or less."""
        return self.total_float_days <= 0

    def delay_days(self, as_of: date) -> int:
        if self.planned_finish is None or self.status is ActivityStatus.COMPLETE:
            return 0
        return max(0, (as_of - self.planned_finish).days)


def rollup_project(activities: list[ScheduleActivity]) -> dict:
    weight = max(1, len(activities))
    percent = sum(a.percent_complete for a in activities) / weight
    return {
        "activity_count": len(activities),
        "percent_complete": round(percent, 2),
        "critical_count": sum(1 for a in activities if a.is_critical),
    }
