"""Run-time simulation, plain-English explanation and trap detection."""

from __future__ import annotations

import heapq
from collections import Counter, deque
from collections.abc import Iterator, Sequence
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
from itertools import combinations, groupby, islice
from operator import itemgetter
from typing import Any
from zoneinfo import ZoneInfo

from .parser import CronError, CronExpr, CronFile, Job, load_zone, parse_expression

UTC = timezone.utc
ONE_DAY = timedelta(days=1)
# A leap day on a given weekday can be 40 years apart (around 2100).
MAX_EMPTY_DAYS = 366 * 41
MAX_OVERLAP_PAIRS = 50
MONTH_LENGTHS = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
MONTHS = (
    "January February March April May June July August September October November December"
).split()
WEEKDAYS = "Sunday Monday Tuesday Wednesday Thursday Friday Saturday".split()


@dataclass(frozen=True)
class Run:
    """One simulated firing.

    ``status`` is ``normal``, ``ambiguous`` (first pass through a repeated local
    time), ``duplicate`` (second pass) or ``skipped`` (the local time does not
    exist). For skipped runs ``utc`` is the instant the clock jumped.
    """

    wall: datetime
    utc: datetime
    status: str

    @property
    def fires(self) -> bool:
        return self.status != "skipped"


@dataclass(frozen=True)
class Finding:
    """Something worth telling the user. ``fails`` makes ``check`` exit 1."""

    code: str
    severity: str  # "error" | "warning" | "info"
    message: str
    line: int | None = None
    fails: bool = False


def parse_instant(text: str | None) -> datetime:
    """Parse an ISO-8601 instant (UTC if no offset); ``None`` means now."""
    if text is None or not text.strip():
        return datetime.now(UTC)
    value = text.strip()
    if value.endswith(("Z", "z")):
        value = value[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        parsed = parsed.astimezone(UTC)
    except (ValueError, OverflowError) as exc:
        raise CronError(f"invalid date/time: {text!r}") from exc
    if not 1970 <= parsed.year <= 9000:
        raise CronError("date must be between the years 1970 and 9000")
    return parsed


def _day_matches(expr: CronExpr, day: date) -> bool:
    if day.month not in expr.months:
        return False
    in_dom = day.day in expr.days
    in_dow = (day.weekday() + 1) % 7 in expr.weekdays
    return (in_dom or in_dow) if expr.either_day else (in_dom and in_dow)


def fires_at(expr: CronExpr, zone: ZoneInfo, instant: datetime) -> bool:
    """True if the expression fires at exactly this (whole-minute) instant."""
    local = instant.astimezone(zone)
    return (
        local.minute in expr.minutes
        and local.hour in expr.hours
        and _day_matches(expr, local.date())
    )


def never_fires(expr: CronExpr) -> bool:
    """True when no calendar date can ever satisfy the expression."""
    if expr.either_day:
        return False  # every weekday occurs in every month
    first_day = min(expr.days)
    return all(first_day > MONTH_LENGTHS[month - 1] for month in expr.months)


def _offset(wall: datetime, zone: ZoneInfo, fold: int) -> timedelta:
    offset = wall.replace(tzinfo=zone, fold=fold).utcoffset()
    assert offset is not None  # ZoneInfo always supplies an offset
    return offset


def _exists(wall: datetime, zone: ZoneInfo, fold: int) -> bool:
    aware = wall.replace(tzinfo=zone, fold=fold)
    return aware.astimezone(UTC).astimezone(zone).replace(tzinfo=None) == wall


def _resolve(wall: datetime, zone: ZoneInfo) -> list[Run]:
    """Map a local wall-clock time to zero, one or two instants."""
    first, second = _offset(wall, zone, 0), _offset(wall, zone, 1)
    early = (wall - first).replace(tzinfo=UTC)
    if first == second:
        return [Run(wall, early, "normal")]
    if _exists(wall, zone, 0) and _exists(wall, zone, 1):
        late = (wall - second).replace(tzinfo=UTC)
        return [Run(wall, early, "ambiguous"), Run(wall, late, "duplicate")]
    probe = wall
    while not _exists(probe, zone, 0):  # walk forward to the end of the gap
        probe += timedelta(minutes=1)
    jumped = (probe - _offset(probe, zone, 0)).replace(tzinfo=UTC)
    return [Run(wall, jumped, "skipped")]


def _has_transition(day: date, zone: ZoneInfo) -> bool:
    start = datetime(day.year, day.month, day.day)
    end = start + ONE_DAY
    offsets = {_offset(moment, zone, fold) for moment in (start, end) for fold in (0, 1)}
    return len(offsets) > 1


def _day_runs(expr: CronExpr, day: date, zone: ZoneInfo) -> list[Run]:
    walls = [
        datetime(day.year, day.month, day.day, hour, minute)
        for hour in expr.hours
        for minute in expr.minutes
    ]
    if not _has_transition(day, zone):  # fast path: one offset all day
        offset = _offset(walls[0], zone, 0)
        return [Run(wall, (wall - offset).replace(tzinfo=UTC), "normal") for wall in walls]
    runs = [run for wall in walls for run in _resolve(wall, zone)]
    return sorted(runs, key=lambda run: (run.utc, run.wall))


def iter_runs(expr: CronExpr, zone: ZoneInfo, start: datetime) -> Iterator[Run]:
    """Yield runs strictly after ``start``, in chronological order."""
    if never_fires(expr):
        return
    day = start.astimezone(zone).date() - ONE_DAY
    empty = 0
    while empty <= MAX_EMPTY_DAYS and day.year < 9999:
        if _day_matches(expr, day):
            empty = 0
            for run in _day_runs(expr, day, zone):
                if run.utc > start:
                    yield run
        else:
            empty += 1
        day += ONE_DAY


def next_runs(expr: CronExpr, zone: ZoneInfo, start: datetime, count: int = 50) -> list[Run]:
    return list(islice(iter_runs(expr, zone, start), count))


def runs_between(expr: CronExpr, zone: ZoneInfo, start: datetime, end: datetime) -> Iterator[Run]:
    for run in iter_runs(expr, zone, start):
        if run.utc > end:
            return
        yield run


# --- Explanation -----------------------------------------------------------


def _join(items: Sequence[str], last: str = "and") -> str:
    if len(items) < 2:
        return "".join(items)
    return f"{', '.join(items[:-1])} {last} {items[-1]}"


def _ranges(values: Sequence[int], names: Sequence[str] | None = None, base: int = 0) -> list[str]:
    """Collapse runs of 3+ consecutive values into "a through b"."""

    def label(number: int) -> str:
        return names[number - base] if names else str(number)

    groups: list[list[int]] = []
    for value in values:
        if groups and value == groups[-1][-1] + 1:
            groups[-1].append(value)
        else:
            groups.append([value])
    output: list[str] = []
    for group in groups:
        if len(group) > 2:
            output.append(f"{label(group[0])} through {label(group[-1])}")
        else:
            output.extend(label(value) for value in group)
    return output


def _even_step(values: Sequence[int], size: int) -> int | None:
    """Return the step if ``values`` are evenly spaced round a cycle of ``size``."""
    if len(values) < 2 or values[0] != 0:
        return None
    step = values[1]
    return step if size % step == 0 and list(values) == list(range(0, size, step)) else None


def _describe_time(expr: CronExpr) -> str:
    minutes, hours = expr.minutes, expr.hours
    if len(minutes) == 1 and len(hours) <= 4:
        return "At " + _join([f"{hour:02d}:{minutes[0]:02d}" for hour in hours])

    minute_step = _even_step(minutes, 60)
    if len(minutes) == 60:
        text = "Every minute"
    elif minute_step:
        text = f"Every {minute_step} minutes"
    else:
        noun = "minute" if len(minutes) == 1 else "minutes"
        text = f"At {noun} {_join(_ranges(minutes))}"

    hour_step = _even_step(hours, 24)
    if len(hours) == 24:
        if len(minutes) == 1:
            return "Every hour, on the hour" if minutes[0] == 0 else f"{text} of every hour"
        return text if len(minutes) == 60 or minute_step else f"{text} of every hour"
    if hour_step:
        ordinal = {2: "2nd", 3: "3rd"}.get(hour_step, f"{hour_step}th")
        return f"{text} past every {ordinal} hour"
    contiguous = list(hours) == list(range(hours[0], hours[-1] + 1))
    if contiguous:
        return f"{text} between {hours[0]:02d}:00 and {hours[-1]:02d}:59"
    return f"{text} during the hours {_join([f'{hour:02d}' for hour in hours])}"


def _describe_days(expr: CronExpr) -> str:
    all_dom, all_dow = len(expr.days) == 31, len(expr.weekdays) == 7
    all_months = len(expr.months) == 12
    days = sorted(expr.days)
    noun = "day" if len(days) == 1 else "days"
    dom_text = f"on {noun} {_join(_ranges(days))} of the month"
    # Order weekdays Monday..Sunday so weekends and work weeks read naturally.
    ordered = sorted((day - 1) % 7 for day in expr.weekdays)
    monday_first = WEEKDAYS[1:] + WEEKDAYS[:1]
    if len(expr.weekdays) == 1:
        dow_text = f"every {WEEKDAYS[next(iter(expr.weekdays))]}"
    else:
        dow_text = "on " + _join(_ranges(ordered, monday_first))

    if (all_dom and all_dow) or (expr.either_day and (all_dom or all_dow)):
        text = "every day"  # with OR, one full field already covers every date
    elif all_dom:
        text = dow_text
    elif all_dow:
        text = dom_text
    elif expr.either_day:
        text = f"{dom_text} or {dow_text}"
    else:
        allowed = _join([WEEKDAYS[d] for d in sorted(expr.weekdays)], "or")
        text = f"{dom_text}, but only if it is a {allowed}"
    if not all_months:
        month_text = _join(_ranges(sorted(expr.months), MONTHS, base=1))
        text = f"in {month_text}" if text == "every day" else f"{text} in {month_text}"
    return text


def explain(expr: CronExpr) -> str:
    """Describe an expression in plain English."""
    time_text, day_text = _describe_time(expr), _describe_days(expr)
    if not time_text.startswith("At ") or time_text.startswith("At minute"):
        # "Every 5 minutes on Sunday" rather than "... every day/every Sunday".
        if day_text == "every day":
            return time_text
        if day_text.startswith("every day "):
            day_text = day_text[len("every day "):]
        elif day_text.startswith("every "):
            day_text = "on " + day_text[len("every "):]
    return f"{time_text} {day_text}"


# --- Traps -----------------------------------------------------------------


def static_findings(expr: CronExpr, line: int | None = None) -> list[Finding]:
    """Calendar traps that do not depend on a timezone or date range."""
    if never_fires(expr):
        return [
            Finding("never-fires", "error", "This date never exists, so the job never runs",
                    line, True)
        ]
    findings: list[Finding] = []
    for text, label, size in zip(
        expr.normalized.split()[:2], ("minute", "hour"), (60, 24), strict=True
    ):
        base, _, step = text.partition("/")
        if base == "*" and step.isdigit() and size % int(step):
            last = (size - 1) // int(step) * int(step)
            findings.append(
                Finding("uneven-step", "info",
                        f"*/{int(step)} in the {label} field restarts at 0: the gap after "
                        f"{label} {last} is {size - last}, not {int(step)}", line)
            )
    days, months = sorted(expr.days), sorted(expr.months)
    if len(days) < 31:
        missing: list[str] = []
        for month in months:
            absent = [d for d in days if d > MONTH_LENGTHS[month - 1]]
            if absent and not expr.dom_star:
                missing.append(f"{MONTHS[month - 1][:3]} ({', '.join(map(str, absent))})")
        if missing:
            findings.append(
                Finding("rare-date", "warning",
                        "Some listed days never occur in: " + ", ".join(missing), line)
            )
        if 29 in days and 2 in months and not expr.dom_star:
            findings.append(
                Finding("leap-day", "warning", "29 February exists only in leap years", line)
            )
    if expr.either_day and len(expr.days) < 31 and len(expr.weekdays) < 7:
        findings.append(
            Finding("day-or", "info",
                    "Both day fields are restricted: cron fires when EITHER one matches", line)
        )
    return findings


def _dst_advice(status: str, runs: Sequence[Run], zone: ZoneInfo, kind: str) -> str:
    """What real schedulers are documented to do with a fixed-time job."""
    if status == "skipped":
        later = runs[0].utc.astimezone(zone).strftime("%H:%M")
        if kind == "github-actions":
            return f"GitHub Actions moves it to the next valid time, {later}"
        if kind in ("kubernetes", "systemd"):
            return "check how your scheduler version treats skipped times"
        return (f"cron(8) says cronie/Debian run it at {later}, cronie's crontab(5) says it "
                "does not run: do not rely on it")
    if kind == "github-actions":
        return "GitHub does not document whether it runs once or twice"
    if kind in ("kubernetes", "systemd"):
        return "check how your scheduler version treats repeated times"
    return "cron(8) says cronie/Debian run it once, cronie's crontab(5) says twice"


def dst_findings(
    expr: CronExpr,
    zone: ZoneInfo,
    start: datetime,
    end: datetime,
    line: int | None = None,
    kind: str = "crontab",
) -> list[Finding]:
    """Summarise skipped and repeated local times, one finding per date."""
    groups: dict[tuple[str, date], list[Run]] = {}
    # Only days adjacent to an offset change can produce a finding.
    day = start.astimezone(zone).date()
    last = end.astimezone(zone).date()
    while day <= last:
        if _day_matches(expr, day) and _has_transition(day, zone):
            for run in _day_runs(expr, day, zone):
                if run.status in ("skipped", "duplicate") and start < run.utc <= end:
                    groups.setdefault((run.status, day), []).append(run)
        day += ONE_DAY

    findings: list[Finding] = []
    for (status, when), runs in sorted(groups.items(), key=lambda item: item[0][1]):
        times = ", ".join(run.wall.strftime("%H:%M") for run in runs[:3])
        if len(runs) > 3:
            times += f" (+{len(runs) - 3} more)"
        if status == "skipped":
            message = f"{when}: {times} does not exist in {zone.key} (clocks jump forward)"
        else:
            message = f"{when}: {times} happens twice in {zone.key} (clocks fall back)"
        if expr.fixed_time:
            message += "; " + _dst_advice(status, runs, zone, kind)
        findings.append(
            Finding(
                f"dst-{status}",
                "warning" if expr.fixed_time else "info",
                message,
                line,
                expr.fixed_time,
            )
        )
    return findings


def _fire_minutes(
    job: Job, index: int, start: datetime, end: datetime
) -> Iterator[tuple[int, int]]:
    zone = load_zone(job.timezone)
    for run in runs_between(job.expr, zone, start, end):
        if run.fires:
            yield int(run.utc.timestamp()) // 60, index


def _same_minute_hits(
    events: Iterator[tuple[int, int]], muted: set[int]
) -> dict[tuple[int, int], list[int]]:
    """Count colliding pairs. Grouping identical job sets first keeps this fast."""
    groups: dict[tuple[int, ...], list[int]] = {}  # jobs -> [count, first minute]
    for minute, batch in groupby(events, key=itemgetter(0)):
        jobs = tuple(sorted({job for _, job in batch} - muted))
        if len(jobs) > 1:
            groups.setdefault(jobs, [0, minute])[0] += 1
    hits: dict[tuple[int, int], list[int]] = {}
    for jobs, (count, first) in groups.items():
        for pair in combinations(jobs, 2):
            record = hits.setdefault(pair, [0, first])
            record[0] += count
            record[1] = min(record[1], first)
    return hits


def _window_hits(
    events: Iterator[tuple[int, int]], muted: set[int], window: int
) -> dict[tuple[int, int], list[int]]:
    """Count events that have another job's event up to ``window`` minutes before."""
    recent: deque[tuple[int, int]] = deque()  # events still inside the window
    active: Counter[int] = Counter()  # job index -> number of events in ``recent``
    hits: dict[tuple[int, int], list[int]] = {}
    for minute, job in events:
        if job in muted:
            continue
        while recent and recent[0][0] < minute - window:
            _, old = recent.popleft()
            active[old] -= 1
            if not active[old]:
                del active[old]
        for other in active:
            if other != job:
                pair = (other, job) if other < job else (job, other)
                hits.setdefault(pair, [0, minute])[0] += 1
        recent.append((minute, job))
        active[job] += 1
    return hits


def overlap_findings(
    cron_file: CronFile, start: datetime, end: datetime, window: int = 0
) -> list[Finding]:
    """Find jobs that fire within ``window`` minutes of each other.

    Job timelines are merged lazily, so memory does not grow with the horizon.
    """
    events = heapq.merge(
        *(_fire_minutes(job, i, start, end) for i, job in enumerate(cron_file.jobs))
    )
    muted = {i for i, job in enumerate(cron_file.jobs) if job.ignore & {"*", "overlap"}}
    hits = (
        _window_hits(events, muted, window) if window else _same_minute_hits(events, muted)
    )

    findings: list[Finding] = []
    scope = "in the same minute" if window == 0 else f"within {window} min"
    ordered = sorted(hits.items())
    for (a, b), (count, first) in ordered[:MAX_OVERLAP_PAIRS]:
        first_job, second_job = cron_file.jobs[a], cron_file.jobs[b]
        when = datetime.fromtimestamp(first * 60, UTC).strftime("%Y-%m-%d %H:%M UTC")
        findings.append(
            Finding(
                "overlap",
                "warning",
                f"Lines {first_job.line} and {second_job.line} fire {scope} "
                f"{count} time(s), first at {when}",
                first_job.line,
                True,
            )
        )
    if len(ordered) > MAX_OVERLAP_PAIRS:
        findings.append(
            Finding("overlap", "warning",
                    f"{len(ordered) - MAX_OVERLAP_PAIRS} more overlapping pairs not listed",
                    fails=True)
        )
    return findings


# --- Dashboard data --------------------------------------------------------


def field_summaries(expr: CronExpr) -> list[dict[str, str]]:
    """One short description per field, for the dashboard's breakdown."""
    specs: list[tuple[str, Sequence[int], int, Sequence[str] | None, int]] = [
        ("minute", expr.minutes, 60, None, 0),
        ("hour", expr.hours, 24, None, 0),
        ("day of month", sorted(expr.days), 31, None, 0),
        ("month", sorted(expr.months), 12, [m[:3] for m in MONTHS], 1),
        ("day of week", sorted(expr.weekdays), 7, [d[:3] for d in WEEKDAYS], 0),
    ]
    output: list[dict[str, str]] = []
    for token, (name, values, size, names, base) in zip(
        expr.normalized.split(), specs, strict=True
    ):
        if len(values) == size:
            summary = f"every {name}"
        else:
            parts = _ranges(values, names, base)
            summary = ", ".join(parts[:6]) + (" ..." if len(parts) > 6 else "")
        output.append({"name": name, "token": token, "summary": summary})
    return output


def calendar_data(expr: CronExpr, zone: ZoneInfo, start: datetime) -> list[dict[str, Any]]:
    """Firings per local day for 53 weeks, beginning on the Sunday before ``start``."""
    today = start.astimezone(zone).date()
    day = today - timedelta(days=(today.weekday() + 1) % 7)
    per_day = len(expr.hours) * len(expr.minutes)
    output: list[dict[str, Any]] = []
    for _ in range(53 * 7):
        count, dst = 0, None
        if _day_matches(expr, day):
            count = per_day
            if _has_transition(day, zone):
                runs = _day_runs(expr, day, zone)
                count = sum(run.fires for run in runs)
                odd = [run.status for run in runs if run.status in ("skipped", "duplicate")]
                dst = odd[0] if odd else None
        output.append({"date": day.isoformat(), "count": count, "dst": dst})
        day += ONE_DAY
    return output


def _as_cron(expr: CronExpr) -> str:
    """The equivalent cron text, or "" when cron cannot express it (systemd AND days)."""
    both = len(expr.days) < 31 and len(expr.weekdays) < 7
    return "" if both and not expr.either_day else expr.normalized


def agenda(
    files: Sequence[CronFile], start: datetime, hours: int = 24, limit: int = 1500
) -> list[dict[str, Any]]:
    """Every job's firing instants in the next ``hours`` hours, one lane per job."""
    end = start + timedelta(hours=hours)
    lanes: list[dict[str, Any]] = []
    for cron_file in files:
        for job in cron_file.jobs:
            zone = load_zone(job.timezone)
            fired = (r for r in runs_between(job.expr, zone, start, end) if r.fires)
            times = [_iso(run.utc) for run in islice(fired, limit + 1)]
            lanes.append({
                "path": cron_file.path,
                "line": job.line,
                "expression": job.expression,
                "cron": _as_cron(job.expr),
                "duration": job.duration,
                "command": job.command,
                "timezone": job.timezone,
                "times": times[:limit],
                "truncated": len(times) > limit,
            })
    return lanes


# --- Reports shared by the CLI and the web server --------------------------


def _iso(moment: datetime) -> str:
    return moment.isoformat(timespec="minutes")


def run_to_dict(run: Run, zone: ZoneInfo) -> dict[str, Any]:
    # A skipped wall time has no UTC offset because it does not exist.
    local = _iso(run.utc.astimezone(zone) if run.fires else run.wall)
    return {"utc": _iso(run.utc), "local": local, "status": run.status}


def explain_report(
    expression: str, tz: str, count: int = 50, start: datetime | None = None
) -> dict[str, Any]:
    """Everything known about one expression, as JSON-ready data."""
    expr = parse_expression(expression)
    zone = load_zone(tz)
    begin = start or datetime.now(UTC)
    runs = next_runs(expr, zone, begin, count)
    findings = static_findings(expr)
    if runs:
        # Look at least a year ahead so upcoming DST traps are never missed.
        # Bounded: rare schedules can span centuries, where DST rules are guesswork.
        end = min(max(runs[-1].utc, begin + timedelta(days=366)),
                  begin + timedelta(days=5 * 366))
        findings += dst_findings(expr, zone, begin, end)
    return {
        "expression": expr.source,
        "normalized": expr.normalized,
        "description": explain(expr),
        "timezone": zone.key,
        "from": _iso(begin),
        "runs": [run_to_dict(run, zone) for run in runs],
        "fields": field_summaries(expr),
        "hours": list(expr.hours),
        "minutes": list(expr.minutes),
        "findings": [asdict(finding) for finding in findings],
    }
