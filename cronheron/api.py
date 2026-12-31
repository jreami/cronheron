"""The dashboard's JSON API, independent of how requests arrive."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from zoneinfo import available_timezones

from . import __version__
from .analytics import analytics
from .formats import parse_path, parse_text
from .parser import CronError, CronFile, load_zone, parse_expression
from .report import check_report
from .sim import agenda, calendar_data, explain_report, fires_at, parse_instant

MAX_COUNT = 500
MAX_DAYS = 366
MAX_PASTED_JOBS = 40
PASTE_DAYS = 30
KINDS = ("crontab", "github-actions", "kubernetes", "systemd")


def _number(query: dict[str, str], key: str, default: int, maximum: int) -> int:
    text = query.get(key, str(default))
    if not (text.isascii() and text.isdigit() and len(text) <= 6):
        raise CronError(f"{key} must be a whole number")
    number = int(text)
    if not 1 <= number <= maximum:
        raise CronError(f"{key} must be between 1 and {maximum}")
    return number


class Api:
    """Answers dashboard requests. ``file`` comes from the command line only."""

    def __init__(self, file: str | Path | None = None, tz: str = "UTC") -> None:
        load_zone(tz)
        if file is not None:
            parse_path(file, tz)  # fail at start-up, not on first request
        self.file = None if file is None else Path(file)
        self.tz = tz

    def load_files(self, tz: str) -> list[CronFile]:
        return [] if self.file is None else parse_path(self.file, tz)

    def meta(self) -> dict[str, Any]:
        return {
            "version": __version__,
            "timezone": self.tz,
            "timezones": sorted(available_timezones()),
            "file": None if self.file is None else self.file.name,
        }

    def explain(self, query: dict[str, str]) -> dict[str, Any]:
        tz = query.get("tz") or self.tz
        start = parse_instant(query.get("from"))
        count = _number(query, "count", 50, MAX_COUNT)
        report = explain_report(query.get("expr", ""), tz, count, start)
        self._mark_overlaps(report, query)
        return report

    def _mark_overlaps(self, report: dict[str, Any], query: dict[str, str]) -> None:
        """Flag runs that share a minute with a job in the loaded file.

        ``file`` and ``line`` identify the job being viewed, so it is not
        compared with itself. An ad-hoc expression is compared with every job in
        the first file only.
        """
        runs = report["runs"]
        for run in runs:
            run["overlaps"] = []
        files = self.load_files(str(report["timezone"]))
        if not files or not runs:
            return
        chosen = next((f for f in files if f.path == query.get("file")), files[0])
        jobs = [
            (job, load_zone(job.timezone))
            for job in chosen.jobs
            if str(job.line) != query.get("line")
        ]
        # Test each shown run directly: cost stays flat however far apart runs are.
        for run in runs:
            if run["status"] != "skipped":
                instant = parse_instant(run["utc"])
                run["overlaps"] = [j.line for j, zone in jobs if fires_at(j.expr, zone, instant)]

    def calendar(self, query: dict[str, str]) -> dict[str, Any]:
        expr = parse_expression(query.get("expr", ""))
        zone = load_zone(query.get("tz") or self.tz)
        return {"days": calendar_data(expr, zone, parse_instant(query.get("from")))}

    def _report(self, files: list[CronFile], tz: str, start_text: str | None,
                days: int) -> dict[str, Any]:
        start = parse_instant(start_text)
        report = check_report(files, start, days)
        report["agenda"] = agenda(files, start)
        report["stats"] = analytics(files, start, tz)
        return report

    def loaded_file(self, query: dict[str, str]) -> dict[str, Any]:
        if self.file is None:
            raise CronError("no file loaded; start with: cronheron ui --file <path>")
        tz = query.get("tz") or self.tz
        load_zone(tz)
        days = _number(query, "days", 90, MAX_DAYS)
        return self._report(self.load_files(tz), tz, query.get("from"), days)

    def inspect(self, data: object) -> dict[str, Any]:
        """Check pasted text. Nothing is stored or executed."""
        if not isinstance(data, dict) or "text" not in data:
            raise CronError("expected a JSON object with a 'text' string")
        text, kind = data["text"], data.get("kind", "crontab")
        tz = data.get("tz") or self.tz
        if not isinstance(text, str) or not isinstance(tz, str) or kind not in KINDS:
            raise CronError("'text' and 'tz' must be strings and 'kind' a known format")
        load_zone(tz)
        parsed = parse_text(text, kind, f"pasted {kind}", tz)
        if len(parsed.jobs) > MAX_PASTED_JOBS:
            raise CronError(f"paste at most {MAX_PASTED_JOBS} jobs")
        return self._report([parsed], tz, None, PASTE_DAYS)

    def handle(self, path: str, query: dict[str, str], body: object = None) -> dict[str, Any]:
        """Route one request. Raises :class:`KeyError` for an unknown path."""
        if path == "/api/inspect":
            return self.inspect(body)
        routes = {
            "/api/meta": lambda: self.meta(),
            "/api/explain": lambda: self.explain(query),
            "/api/calendar": lambda: self.calendar(query),
            "/api/file": lambda: self.loaded_file(query),
        }
        return routes[path]()


def browser_call(path: str, query_json: str, body_json: str) -> str:
    """Entry point for the in-browser demo, where there is no server."""
    try:
        body = json.loads(body_json) if body_json else None
        return json.dumps({"data": Api().handle(path, json.loads(query_json), body)})
    except (CronError, OverflowError, ValueError, KeyError) as exc:
        return json.dumps({"error": str(exc)})
