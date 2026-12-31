"""Load statistics for a set of jobs."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any

from .parser import CronFile, load_zone
from .sim import runs_between

MAX_EVENTS = 500_000


def analytics(
    files: Sequence[CronFile], start: datetime, tz: str = "UTC", days: int = 7
) -> dict[str, Any]:
    """When the load happens over the next ``days`` days, shown in ``tz``."""
    zone = load_zone(tz)
    end = start + timedelta(days=days)
    per_minute: Counter[datetime] = Counter()
    jobs: list[dict[str, Any]] = []
    total, truncated = 0, False
    for cron_file in files:
        for job in cron_file.jobs:
            count = 0
            for run in runs_between(job.expr, load_zone(job.timezone), start, end):
                if total >= MAX_EVENTS:
                    truncated = True
                    break
                if run.fires:
                    per_minute[run.utc] += 1
                    count += 1
                    total += 1
            jobs.append({
                "path": cron_file.path, "line": job.line, "command": job.command,
                "expression": job.expression, "runs": count,
                "busy_minutes": count * job.duration,
            })
    grid = [[0] * 24 for _ in range(7)]  # Monday first
    of_hour = [0] * 60
    for instant, count in per_minute.items():
        local = instant.astimezone(zone)
        grid[local.weekday()][local.hour] += count
        of_hour[local.minute] += count
    busiest = None
    if per_minute:
        instant, count = min(per_minute.items(), key=lambda item: (-item[1], item[0]))
        busiest = {"local": instant.astimezone(zone).isoformat(timespec="minutes"), "jobs": count}
    return {
        "timezone": zone.key,
        "days": days,
        "total_runs": total,
        "job_count": len(jobs),
        "shared_minutes": sum(1 for count in per_minute.values() if count > 1),
        "busiest": busiest,
        "grid": grid,
        "minute_of_hour": of_hour,
        "jobs": sorted(jobs, key=lambda item: (-item["runs"], item["path"], item["line"])),
        "truncated": truncated,
    }
