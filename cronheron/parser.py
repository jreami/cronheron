"""Pure-Python parsing of cron expressions, crontab files and GitHub workflows."""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from zoneinfo import ZoneInfo, available_timezones

MAX_EXPRESSION_LENGTH = 256
MAX_FILE_BYTES = 1_000_000

MACROS: dict[str, str] = {
    "@yearly": "0 0 1 1 *",
    "@annually": "0 0 1 1 *",
    "@monthly": "0 0 1 * *",
    "@weekly": "0 0 * * 0",
    "@daily": "0 0 * * *",
    "@midnight": "0 0 * * *",
    "@hourly": "0 * * * *",
}

MONTH_NAMES: dict[str, int] = {
    name: number
    for number, name in enumerate(
        "jan feb mar apr may jun jul aug sep oct nov dec".split(), start=1
    )
}
DOW_NAMES: dict[str, int] = {
    name: number for number, name in enumerate("sun mon tue wed thu fri sat".split())
}


class CronError(ValueError):
    """Raised for an invalid cron expression, timezone or input file."""


@dataclass(frozen=True)
class CronExpr:
    """A validated 5-field cron expression.

    The ``*_star`` flags record that a field's text began with ``*``. Vixie-derived
    cron daemons use this to decide how day-of-month and day-of-week combine, and
    how a job behaves across clock changes.
    """

    source: str
    normalized: str
    minutes: tuple[int, ...]
    hours: tuple[int, ...]
    days: frozenset[int]
    months: frozenset[int]
    weekdays: frozenset[int]
    minute_star: bool
    hour_star: bool
    dom_star: bool
    dow_star: bool

    @property
    def either_day(self) -> bool:
        """True when day-of-month OR day-of-week is enough to fire."""
        return not self.dom_star and not self.dow_star

    @property
    def fixed_time(self) -> bool:
        """True when neither the minute nor the hour field starts with ``*``."""
        return not self.minute_star and not self.hour_star


@dataclass(frozen=True)
class Job:
    """One scheduled entry read from a file."""

    line: int
    expression: str
    command: str
    timezone: str
    expr: CronExpr
    env: tuple[tuple[str, str], ...] = ()  # assignments in force on this line
    user: str | None = None  # only in system crontabs
    ignore: frozenset[str] = frozenset()  # finding codes to suppress; "*" is all
    duration: int = 0  # declared run time in minutes; 0 means unknown


@dataclass(frozen=True)
class Issue:
    """A problem or remark tied to a line of a file."""

    line: int
    message: str
    severity: str = "error"  # "error" | "warning" | "info"
    code: str = ""  # finding code; defaults to "invalid" or "note"


@dataclass
class CronFile:
    """Parsed contents of a crontab or GitHub Actions workflow."""

    path: str
    kind: str  # "crontab" | "github-actions" | "kubernetes" | "systemd"
    jobs: list[Job] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)


def load_zone(name: str) -> ZoneInfo:
    """Return the IANA zone ``name`` or raise :class:`CronError`."""
    try:
        return ZoneInfo(name)
    except (KeyError, ValueError, OSError) as exc:
        if not available_timezones():
            raise CronError("no timezone data found; on Windows run: pip install tzdata") from exc
        raise CronError(f"unknown timezone: {name!r}{_suggest_zone(name)}") from exc


def _suggest_zone(name: str) -> str:
    known = {zone.lower(): zone for zone in available_timezones()}
    close = difflib.get_close_matches(name.lower(), known, n=1, cutoff=0.8)
    return f" (did you mean {known[close[0]]!r}?)" if close else ""


_IGNORE = re.compile(r"#\s*cronheron:\s*ignore(?:\s*=\s*([a-z, \-]+))?\s*$")


def _ignore_codes(line: str) -> frozenset[str]:
    """Read a ``# cronheron: ignore[=code,...]`` comment."""
    found = _IGNORE.search(line)
    if not found:
        return frozenset()
    codes = frozenset(c.strip() for c in (found.group(1) or "").split(",") if c.strip())
    return codes or frozenset({"*"})


_DURATION = re.compile(r"#\s*(?:cronheron:\s*)?duration\s*[:=]\s*([0-9]{1,6})\s*([smh])\b")


def duration_minutes(line: str) -> int:
    """Read a ``# duration: 20m`` comment (s, m or h), rounded up to whole minutes."""
    found = _DURATION.search(line)
    if not found:
        return 0
    seconds = int(found.group(1)) * {"s": 1, "m": 60, "h": 3600}[found.group(2)]
    return min(-(-seconds // 60), 7 * 24 * 60)


def split_percent(command: str) -> tuple[str, str | None]:
    """Apply cron's ``%`` rule, returning ``(command, stdin_or_None)``.

    The first unescaped ``%`` ends the command; the rest is fed to it on standard
    input with further ``%`` turned into newlines. ``\\%`` is a literal percent.
    """
    parts = [part.replace("\\%", "%") for part in re.split(r"(?<!\\)%", command)]
    if len(parts) == 1:
        return parts[0], None
    return parts[0], "\n".join(parts[1:]) + "\n"


def _value(token: str, label: str, low: int, high: int, names: dict[str, int]) -> int:
    lowered = token.lower()
    if lowered in names:
        return names[lowered]
    if not re.fullmatch(r"[0-9]{1,4}", token):
        raise CronError(f"{label}: {token!r} is not a valid value")
    number = int(token)
    if not low <= number <= high:
        raise CronError(f"{label}: {number} is outside the range {low}-{high}")
    return number


def _parse_field(
    text: str, label: str, low: int, high: int, names: dict[str, int] | None = None
) -> frozenset[int]:
    lookup = names or {}
    result: set[int] = set()
    for part in text.split(","):
        base, slash, step_text = part.partition("/")
        step = 1
        if slash:
            if not re.fullmatch(r"[0-9]{1,4}", step_text) or int(step_text) == 0:
                raise CronError(f"{label}: step in {part!r} must be a positive integer")
            step = int(step_text)
        if base == "*":
            start, end = low, high
        elif "-" in base:
            first, _, last = base.partition("-")
            start = _value(first, label, low, high, lookup)
            end = _value(last, label, low, high, lookup)
            # "fri-sun" style: Sunday may close a weekday range as 7.
            if label == "day-of-week" and end == 0 and last.lower() == "sun" and start > 0:
                end = 7
            if start > end:
                raise CronError(f"{label}: range {base!r} runs backwards")
        else:
            start = _value(base, label, low, high, lookup)
            end = high if slash else start
        result.update(range(start, end + 1, step))
    return frozenset(result)


def parse_expression(text: str) -> CronExpr:
    """Parse a 5-field expression or macro."""
    source = text.strip()
    if len(source) > MAX_EXPRESSION_LENGTH:
        raise CronError("expression is too long")
    if not source:
        raise CronError("expression is empty")
    if source.startswith("@"):
        if source.lower() == "@reboot":
            raise CronError("@reboot runs at daemon start and has no schedule to simulate")
        if source.lower() not in MACROS:
            raise CronError(f"unknown macro: {source!r}")
        expanded = MACROS[source.lower()]
    else:
        expanded = source
    fields = expanded.split()
    if len(fields) != 5:
        raise CronError(f"expected 5 fields, got {len(fields)}")
    minute, hour, dom, month, dow = fields
    weekdays = _parse_field(dow, "day-of-week", 0, 7, DOW_NAMES)
    return CronExpr(
        source=source,
        normalized=" ".join(fields),
        minutes=tuple(sorted(_parse_field(minute, "minute", 0, 59))),
        hours=tuple(sorted(_parse_field(hour, "hour", 0, 23))),
        days=_parse_field(dom, "day-of-month", 1, 31),
        months=_parse_field(month, "month", 1, 12, MONTH_NAMES),
        weekdays=frozenset(day % 7 for day in weekdays),
        minute_star=minute.startswith("*"),
        hour_star=hour.startswith("*"),
        dom_star=dom.startswith("*"),
        dow_star=dow.startswith("*"),
    )


_ENV_LINE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$")


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def parse_crontab(
    text: str, default_tz: str = "UTC", path: str = "<crontab>", system: bool = False
) -> CronFile:
    """Parse a crontab, tracking ``CRON_TZ`` / ``TZ`` for each block.

    ``CRON_TZ`` wins over ``TZ``. Set ``system`` for ``/etc/crontab`` style files,
    which have a user name between the schedule and the command.
    """
    load_zone(default_tz)
    result = CronFile(path=path, kind="crontab")
    assigned: dict[str, str] = {}
    env_now: dict[str, str] = {}
    pending: frozenset[str] = frozenset()  # ignore comment waiting for its job
    if text and not text.endswith("\n"):
        result.issues.append(
            Issue(len(text.splitlines()), "no newline at end of file: cron may treat the "
                  "crontab as broken and skip this line", "warning")
        )
    runtime = 0  # duration comment waiting for its job
    windows = next(
        (n for n, row in enumerate(text.split("\n"), start=1) if row.endswith("\r")), None
    )
    if windows:
        result.issues.append(
            Issue(windows, "Windows line endings (CRLF): cron can pass the hidden carriage "
                  "return to the command so it fails; convert the file with dos2unix",
                  "error", "crlf")
        )
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            pending |= _ignore_codes(line)
            runtime = duration_minutes(line) or runtime
            continue
        env = _ENV_LINE.match(line)
        if env:
            key, value = env.group(1), _unquote(env.group(2))
            env_now[key] = value
            if key in ("CRON_TZ", "TZ"):
                assigned.pop(key, None)
                if value:
                    try:
                        load_zone(value)
                    except CronError as exc:
                        result.issues.append(Issue(number, f"{key}: {exc}"))
                        continue
                    assigned[key] = value
                    if key == "TZ":
                        result.issues.append(
                            Issue(
                                number,
                                "TZ is applied to the simulation, but many cron daemons only "
                                "pass it to the job; CRON_TZ is the scheduling setting "
                                "where supported",
                                "info",
                            )
                        )
            continue
        parts = line.split(None, 1) if line.startswith("@") else line.split(None, 5)
        width = 1 if line.startswith("@") else 5
        expression = " ".join(parts[:width])
        if expression.lower() == "@reboot":
            result.issues.append(Issue(number, "@reboot job skipped: no schedule", "info"))
            continue
        if len(parts) <= width:
            result.issues.append(Issue(number, "expected a schedule followed by a command"))
            continue
        try:
            expr = parse_expression(expression)
        except CronError as exc:
            result.issues.append(Issue(number, str(exc)))
            continue
        command, user = parts[width], None
        if system:
            pieces = command.split(None, 1)
            if len(pieces) < 2:
                result.issues.append(Issue(number, "system crontab lines need a user and command"))
                continue
            user, command = pieces
        if split_percent(command)[1] is not None:
            result.issues.append(
                Issue(number, "unescaped % ends the command and sends the rest to stdin; "
                      "write \\% for a literal percent", "warning")
            )
        for part in expression.split()[:5]:
            for item in part.split(","):
                base, slash, step = item.partition("/")
                if slash and base != "*" and "-" not in base:
                    result.issues.append(
                        Issue(number, f"{item!r}: a step after a single value is not described "
                              "by crontab(5); write a range such as 5-59/10", "info")
                    )
        zone = assigned.get("CRON_TZ") or assigned.get("TZ") or default_tz
        result.jobs.append(
            Job(number, expression, command, zone, expr, tuple(env_now.items()), user, pending,
                runtime)
        )
        pending, runtime = frozenset(), 0
    return result


_KEY_LINE = re.compile(
    r"""^(?P<key>"[^"]*"|'[^']*'|[^\s:#'"\-][^:#]*?)\s*:(?:\s+(?P<value>.*))?$"""
)
_BLOCK_SCALAR = re.compile(r"(?::|^-)\s+[|>][0-9+\-]*\s*(?:#.*)?$")


def _scalar(raw: str) -> tuple[str, bool]:
    """Return ``(value, was_quoted)`` for an inline YAML scalar."""
    text = raw.strip()
    if text[:1] in ("'", '"'):
        closing = text.find(text[0], 1)
        if closing > 0:
            return text[1:closing], True
    return re.split(r"(?:^|\s)#", text, maxsplit=1)[0].strip(), False


@dataclass
class _Entry:
    line: int
    cron: str | None = None
    quoted: bool = False
    timezone: str | None = None
    ignore: frozenset[str] = frozenset()
    duration: int = 0


def _add_workflow_job(result: CronFile, entry: _Entry) -> None:
    if entry.cron is None:
        result.issues.append(Issue(entry.line, "schedule item has no 'cron' key"))
        return
    if not entry.quoted and entry.cron.startswith("*"):
        result.issues.append(Issue(entry.line, "cron starting with * must be quoted in YAML"))
        return
    if entry.cron.startswith("@"):
        result.issues.append(Issue(entry.line, "GitHub Actions does not support @ macros"))
        return
    zone = entry.timezone or "UTC"
    try:
        load_zone(zone)
        expr = parse_expression(entry.cron)
    except CronError as exc:
        result.issues.append(Issue(entry.line, str(exc)))
        return
    minutes = expr.minutes
    gaps = [later - earlier for earlier, later in zip(minutes, minutes[1:], strict=False)]
    if len(expr.hours) > 1:
        gaps.append(60 - minutes[-1] + minutes[0])
    if gaps and min(gaps) < 5:
        result.issues.append(
            Issue(entry.line, "GitHub Actions runs schedules at most every 5 minutes", "warning")
        )
    result.jobs.append(
        Job(entry.line, entry.cron, "workflow schedule", zone, expr, ignore=entry.ignore,
            duration=entry.duration)
    )


def parse_workflow(text: str, path: str = "<workflow>") -> CronFile:
    """Extract ``on.schedule`` cron entries from a GitHub Actions workflow.

    This reads the block-style YAML that workflows normally use. Inline (flow
    style) schedules are reported as errors rather than silently ignored.
    Times are UTC unless an entry sets ``timezone``.
    """
    result = CronFile(path=path, kind="github-actions")
    parents: list[tuple[int, str]] = []
    block_indent: int | None = None  # inside a "|" or ">" scalar
    schedule_indent: int | None = None
    entry: _Entry | None = None
    pending: frozenset[str] = frozenset()
    runtime = 0

    def flush() -> None:
        nonlocal entry
        if entry is not None:
            _add_workflow_job(result, entry)
            entry = None

    for number, raw in enumerate(text.splitlines(), start=1):
        stripped = raw.strip()
        indent = len(raw) - len(raw.lstrip(" "))
        if block_indent is not None:
            if not stripped or indent > block_indent:
                continue
            block_indent = None
        if not stripped or stripped.startswith("#"):
            pending |= _ignore_codes(stripped)
            runtime = duration_minutes(stripped) or runtime
            continue

        if schedule_indent is not None:
            is_item = stripped == "-" or stripped.startswith("- ")
            if indent > schedule_indent or (indent == schedule_indent and is_item):
                body = stripped
                if is_item:
                    flush()
                    entry = _Entry(number, ignore=pending, duration=runtime)
                    pending, runtime = frozenset(), 0
                    body = stripped[1:].strip()
                if body.startswith("{"):
                    result.issues.append(Issue(number, "inline schedule items are not supported"))
                    entry = None
                    continue
                pair = _KEY_LINE.match(body)
                if pair and entry is not None:
                    key = _unquote(pair.group("key"))
                    value, quoted = _scalar(pair.group("value") or "")
                    if entry.cron is None:
                        entry.ignore |= _ignore_codes(body)
                    if key == "cron":
                        entry.ignore |= _ignore_codes(body)
                        entry.duration = duration_minutes(body) or entry.duration
                        entry.cron, entry.quoted, entry.line = value, quoted, number
                    elif key == "timezone":
                        entry.timezone = value
                continue
            flush()
            schedule_indent = None

        if _BLOCK_SCALAR.search(stripped):
            block_indent = indent
        pair = _KEY_LINE.match(stripped)
        if not pair:
            continue
        while parents and parents[-1][0] >= indent:
            parents.pop()
        key = _unquote(pair.group("key"))
        value, _ = _scalar(pair.group("value") or "")
        under_on = bool(parents) and parents[-1][1] == "on" and len(parents) == 1
        if key == "schedule" and under_on:
            if value:
                result.issues.append(Issue(number, "inline 'schedule' values are not supported"))
            else:
                schedule_indent = indent
        elif key == "on" and indent == 0 and value.startswith("{") and "schedule" in value:
            result.issues.append(Issue(number, "inline 'on' mappings are not supported"))
        parents.append((indent, key))
    flush()
    return result
