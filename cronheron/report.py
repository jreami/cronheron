"""The ``check`` report shared by the command line, the server and the web demo."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import asdict, replace
from datetime import datetime, timedelta
from typing import Any

from .lint import (
    command_findings,
    duration_findings,
    quieter_minute,
    running_findings,
    top_of_hour_findings,
)
from .parser import CronFile, load_zone
from .sim import (
    Finding,
    _iso,
    dst_findings,
    explain,
    next_runs,
    overlap_findings,
    run_to_dict,
    static_findings,
)

_PAIR = re.compile(r"Lines ([0-9]+) and ([0-9]+) ")


def _with_suggestion(cron_file: CronFile, finding: Finding, window: int) -> Finding:
    pair = _PAIR.match(finding.message)
    if not pair:
        return finding
    line = int(pair.group(2))
    better = quieter_minute(cron_file, line, window)
    if better is None:
        return finding
    return replace(finding, message=f"{finding.message}; try '{better}' on line {line}")


def check_report(
    files: Sequence[CronFile],
    start: datetime,
    days: int = 365,
    window: int = 0,
    overlaps: bool = True,
    strict: bool = False,
) -> dict[str, Any]:
    """Validate parsed files over the next ``days`` days."""
    end = start + timedelta(days=days)
    output: list[dict[str, Any]] = []
    failed = False
    for cron_file in files:
        findings = [
            Finding(issue.code or ("invalid" if issue.severity == "error" else "note"),
                    issue.severity, issue.message, issue.line, issue.severity == "error")
            for issue in cron_file.issues
        ]
        jobs: list[dict[str, Any]] = []
        for job in cron_file.jobs:
            zone = load_zone(job.timezone)
            findings += static_findings(job.expr, job.line)
            findings += dst_findings(job.expr, zone, start, end, job.line, cron_file.kind)
            findings += duration_findings(job, start)
            if cron_file.kind == "crontab":
                findings += command_findings(job, start)
            elif cron_file.kind == "github-actions":
                findings += top_of_hour_findings(job)
            upcoming = next_runs(job.expr, zone, start, 4)
            following = next((run for run in upcoming if run.fires), None)
            jobs.append({
                "line": job.line,
                "expression": job.expression,
                "duration": job.duration,
                "command": job.command,
                "timezone": job.timezone,
                "description": explain(job.expr),
                "next": run_to_dict(following, zone) if following else None,
            })
        if overlaps:
            for found in overlap_findings(cron_file, start, end, window):
                findings.append(_with_suggestion(cron_file, found, window))
            findings += running_findings(cron_file, start, end, window)
        ignored = {job.line: job.ignore for job in cron_file.jobs}
        findings = [
            f for f in findings
            if f.code == "invalid" or not ignored.get(f.line or 0, frozenset()) & {"*", f.code}
        ]
        if strict:
            findings = [
                replace(f, fails=True) if f.severity == "warning" else f for f in findings
            ]
        findings.sort(key=lambda f: (f.line or 0, f.code))
        failed = failed or any(f.fails for f in findings)
        output.append({
            "path": cron_file.path,
            "kind": cron_file.kind,
            "jobs": jobs,
            "findings": [asdict(finding) for finding in findings],
        })
    return {"ok": not failed, "from": _iso(start), "days": days, "files": output}
