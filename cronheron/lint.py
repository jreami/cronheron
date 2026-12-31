"""Checks beyond the calendar: command hygiene, run durations and quieter minutes."""

from __future__ import annotations

import heapq
import re
from collections import deque
from collections.abc import Iterator
from datetime import datetime
from itertools import islice

from .parser import CronFile, Job, load_zone
from .sim import UTC, Finding, next_runs, runs_between

# Tools usually installed outside cron's default PATH of /usr/bin:/bin.
OFF_PATH = frozenset(
    "node npm npx pnpm yarn bun deno composer wp kubectl helm terraform aws gcloud az "
    "bundle rake cargo go poetry pipenv conda pyenv nvm rbenv pm2 docker-compose".split()
)
MAX_STARTS = 100_000  # bounds the still-running scan for very busy files
_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_DISCARDED = re.compile(r"(?:&>|>&)\s*/dev/null|>\s*/dev/null\s+2>&1|2>\s*/dev/null.*>\s*/dev/null")
_LOCKS = ("flock", "run-one", "lockfile", "setlock", "chronic-lock")


def _segments(command: str) -> Iterator[list[str]]:
    """Split a shell command roughly into simple commands (quoted text is dropped)."""
    bare = re.sub(r"'[^']*'|\"[^\"]*\"", "Q", command)
    for part in re.split(r"&&|\|\||(?<!>)&(?!>)|[;|()]", bare):
        words = part.split()
        while words and _ASSIGNMENT.match(words[0]):
            words.pop(0)
        if words:
            yield words


def _smallest_gap(job: Job, start: datetime, samples: int = 200) -> int | None:
    runs = [r for r in next_runs(job.expr, load_zone(job.timezone), start, samples) if r.fires]
    gaps = [
        int((b.utc - a.utc).total_seconds()) // 60 for a, b in zip(runs, runs[1:], strict=False)
    ]
    return min((gap for gap in gaps if gap > 0), default=None)


def command_findings(job: Job, start: datetime) -> list[Finding]:
    """Traps in the command itself. Heuristics, so none of them parse the shell fully."""
    found: list[Finding] = []

    def add(code: str, severity: str, message: str) -> None:
        found.append(Finding(code, severity, message, job.line))

    path_set = any(key == "PATH" for key, _ in job.env) or "PATH=" in job.command
    changed_directory = False
    for words in _segments(job.command):
        program = words[0]
        if program == "cd":
            changed_directory = True
            continue
        if program in OFF_PATH and not path_set:
            add("cmd-not-found", "warning",
                f"{program!r} is often outside cron's PATH (/usr/bin:/bin); use its full path "
                "or set PATH")
        elif (not changed_directory and "/" in program
              and not program.startswith(("/", "~", "$", "Q"))):
            add("relative-path", "warning",
                f"{program!r} is relative; cron starts in the home directory")
        if program == "sudo" and job.user is None and "-n" not in words[1:3]:
            add("sudo", "warning", "sudo cannot ask for a password under cron")
    if _DISCARDED.search(job.command):
        add("no-output", "info", "all output is discarded, so failures leave no trace")
    gap = _smallest_gap(job, start, 30)
    if gap is not None and gap <= 5 and not job.duration and not any(
        lock in job.command for lock in _LOCKS
    ):
        add("no-lock", "info",
            f"runs every {gap} min without a lock such as flock; a slow run would stack up")
    return found


def top_of_hour_findings(job: Job) -> list[Finding]:
    """GitHub documents that schedules on the hour are the most likely to be late."""
    if job.expr.minutes != (0,):
        return []
    quiet = 7 + job.line % 47
    fields = job.expr.normalized.split()
    return [
        Finding("top-of-hour", "warning",
                "GitHub can delay or drop runs at the start of an hour; try "
                f"'{quiet} {' '.join(fields[1:])}'", job.line)
    ]


def duration_findings(job: Job, start: datetime) -> list[Finding]:
    """A job whose declared duration is longer than the gap between its runs."""
    if not job.duration:
        return []
    gap = _smallest_gap(job, start)
    if gap is None or gap >= job.duration:
        return []
    return [
        Finding("self-overlap", "warning",
                f"takes {job.duration} min but starts again after {gap} min", job.line, True)
    ]


def _starts(job: Job, index: int, start: datetime, end: datetime) -> Iterator[tuple[int, int]]:
    for run in runs_between(job.expr, load_zone(job.timezone), start, end):
        if run.fires:
            yield int(run.utc.timestamp()) // 60, index


def running_findings(
    cron_file: CronFile, start: datetime, end: datetime, window: int = 0
) -> list[Finding]:
    """Jobs that start while another job with a declared duration is still running."""
    jobs = cron_file.jobs
    if not any(job.duration for job in jobs):
        return []
    muted = {i for i, job in enumerate(jobs) if job.ignore & {"*", "still-running"}}
    # Starts of each timed job that have not finished yet, oldest first. Looking only at
    # the oldest keeps the cost per run proportional to the number of jobs.
    active: dict[int, deque[int]] = {i: deque() for i, job in enumerate(jobs) if job.duration}
    hits: dict[tuple[int, int], list[int]] = {}
    events = heapq.merge(*(_starts(job, i, start, end) for i, job in enumerate(jobs)))
    seen = 0
    for minute, index in islice(events, MAX_STARTS):
        seen += 1
        for other, began in active.items():
            while began and began[0] + jobs[other].duration <= minute:
                began.popleft()
            # Starts within the window are already reported as overlaps.
            if (began and minute - began[0] > window and other != index
                    and index not in muted and other not in muted):
                hits.setdefault((other, index), [0, minute])[0] += 1
        if index in active:
            active[index].append(minute)
    at_least = "at least " if seen == MAX_STARTS else ""  # counting stopped early
    found: list[Finding] = []
    for (running, starting), (count, first) in sorted(hits.items())[:50]:
        when = datetime.fromtimestamp(first * 60, UTC).strftime("%Y-%m-%d %H:%M UTC")
        found.append(
            Finding("still-running", "warning",
                    f"Line {jobs[starting].line} starts while line {jobs[running].line} is still "
                    f"running ({jobs[running].duration} min) {at_least}{count} time(s), "
                    f"first at {when}",
                    jobs[starting].line, True)
        )
    return found


def quieter_minute(cron_file: CronFile, line: int, window: int = 0) -> str | None:
    """Suggest a schedule for the job on ``line`` that no other job starts beside."""
    target = next((job for job in cron_file.jobs if job.line == line), None)
    if target is None or len(target.expr.minutes) != 1 or cron_file.kind == "systemd":
        return None
    if any(job.timezone != target.timezone for job in cron_file.jobs):
        return None  # offsets between zones would make the advice unreliable
    taken = {m for job in cron_file.jobs if job is not target for m in job.expr.minutes}
    original = target.expr.minutes[0]
    # Steps of 7 visit every minute and avoid round numbers. Jobs skip a different
    # number of free minutes, so two suggestions do not collide with each other.
    free = [
        minute
        for minute in ((original + 7 * step) % 60 for step in range(1, 60))
        if minute % 5
        and all(min((minute - other) % 60, (other - minute) % 60) > window for other in taken)
    ]
    if not free:
        return None
    fields = target.expr.normalized.split()
    return " ".join([str(free[cron_file.jobs.index(target) % len(free)]), *fields[1:]])

