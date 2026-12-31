"""Kubernetes CronJob manifests, systemd timers and file loading."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

from .parser import (
    _BLOCK_SCALAR,
    _KEY_LINE,
    MAX_FILE_BYTES,
    CronError,
    CronExpr,
    CronFile,
    Issue,
    Job,
    _ignore_codes,
    _scalar,
    _unquote,
    duration_minutes,
    load_zone,
    parse_crontab,
    parse_expression,
    parse_workflow,
)

_CRONJOB = re.compile(r"""^kind:\s*["']?CronJob\b""", re.MULTILINE)
SUFFIXES = (".yml", ".yaml", ".timer")


def _walk(lines: list[tuple[int, str]]) -> Iterator[tuple[int, tuple[str, ...], str, str]]:
    """Yield ``(line, key_path, value, raw)`` for the mapping keys of one YAML document."""
    parents: list[tuple[int, str]] = []
    block: int | None = None
    for number, raw in lines:
        stripped = raw.strip()
        indent = len(raw) - len(raw.lstrip(" "))
        if block is not None:
            if not stripped or indent > block:
                continue
            block = None
        if not stripped or stripped.startswith("#"):
            yield number, (), "", stripped
            continue
        if _BLOCK_SCALAR.search(stripped):
            block = indent
        pair = _KEY_LINE.match(stripped)
        if not pair:
            continue
        while parents and parents[-1][0] >= indent:
            parents.pop()
        key = _unquote(pair.group("key"))
        value, _ = _scalar(pair.group("value") or "")
        parents.append((indent, key))
        yield number, tuple(name for _, name in parents), value, stripped


def parse_kubernetes(text: str, path: str = "<manifest>") -> CronFile:
    """Read every ``kind: CronJob`` document in a block-style manifest."""
    result = CronFile(path=path, kind="kubernetes")
    documents: list[list[tuple[int, str]]] = [[]]
    for number, raw in enumerate(text.splitlines(), start=1):
        if raw == "---" or raw.startswith("--- "):
            documents.append([])
        else:
            documents[-1].append((number, raw))
    for document in documents:
        found: dict[tuple[str, ...], tuple[int, str]] = {}
        ignore: frozenset[str] = frozenset()
        duration = 0
        for number, keys, value, raw in _walk(document):
            ignore |= _ignore_codes(raw)
            duration = duration_minutes(raw) or duration
            if keys:
                found.setdefault(keys, (number, value))
        if found.get(("kind",), (0, ""))[1] != "CronJob":
            continue
        name = found.get(("metadata", "name"), (0, "cronjob"))[1]
        if ("spec", "schedule") not in found:
            result.issues.append(Issue(found[("kind",)][0], f"{name}: CronJob has no schedule"))
            continue
        line, expression = found[("spec", "schedule")]
        if found.get(("spec", "suspend"), (0, ""))[1].lower() == "true":
            result.issues.append(Issue(line, f"{name}: suspended, so not simulated", "info"))
            continue
        zone = found.get(("spec", "timeZone"), (0, ""))[1]
        try:
            load_zone(zone or "UTC")
            expr = parse_expression(expression)
        except CronError as exc:
            result.issues.append(Issue(line, f"{name}: {exc}"))
            continue
        if not zone:
            result.issues.append(
                Issue(line, f"{name}: no timeZone, so the cluster's controller timezone applies; "
                      "simulated as UTC", "info")
            )
        result.jobs.append(
            Job(line, expression, name, zone or "UTC", expr, ignore=ignore, duration=duration)
        )
    return result


_SHORTHAND = {
    "minutely": "* * * * *",
    "hourly": "0 * * * *",
    "daily": "0 0 * * *",
    "weekly": "0 0 * * 1",
    "monthly": "0 0 1 * *",
    "quarterly": "0 0 1 1,4,7,10 *",
    "semiannually": "0 0 1 1,7 *",
    "yearly": "0 0 1 1 *",
    "annually": "0 0 1 1 *",
}


def _component(text: str, last: int) -> str:
    """Translate one systemd date or time component to cron syntax."""
    parts: list[str] = []
    for part in text.split(","):
        base, slash, step = part.partition("/")
        base = base.replace("..", "-")
        if slash and base != "*" and "-" not in base:
            base = f"{base}-{last}"
        parts.append(base + slash + step)
    return ",".join(parts)


def parse_on_calendar(spec: str, default_tz: str = "UTC") -> tuple[CronExpr, str]:
    """Convert the minute-resolution subset of systemd ``OnCalendar=`` syntax.

    Unlike cron, systemd requires the weekday AND the date to match.
    """
    tokens = spec.split()
    zone = default_tz
    if len(tokens) > 1 and (tokens[-1] == "UTC" or re.match(r"[A-Za-z_]+/", tokens[-1])):
        zone = tokens.pop()
        load_zone(zone)
    if len(tokens) == 1 and tokens[0].lower() in _SHORTHAND:
        fields = _SHORTHAND[tokens[0].lower()].split()
    else:
        weekday, month, day, hour, minute = "*", "*", "*", "0", "0"
        if tokens and tokens[0][:1].isalpha():
            names = tokens.pop(0).replace("..", "-").lower().rstrip(",")
            weekday = re.sub(r"(mon|tue|wed|thu|fri|sat|sun)[a-z]*", r"\1", names)
        if tokens and "-" in tokens[0]:
            date = tokens.pop(0).split("-")
            if len(date) == 3 and date.pop(0) != "*":
                raise CronError("a specific year is not supported")
            if len(date) != 2:
                raise CronError("unsupported date")
            month, day = _component(date[0], 12), _component(date[1], 31)
        if tokens and ":" in tokens[0]:
            clock = tokens.pop(0).split(":")
            if len(clock) == 3 and clock.pop() not in ("0", "00"):
                raise CronError("seconds other than 00 are not supported")
            if len(clock) != 2:
                raise CronError("unsupported time")
            hour, minute = _component(clock[0], 23), _component(clock[1], 59)
        if tokens:
            raise CronError(f"unsupported OnCalendar part: {tokens[0]!r}")
        fields = [minute, hour, day, month, weekday]
    expr = parse_expression(" ".join(fields))
    # dow_star=True makes the two day fields combine with AND, as systemd does.
    return replace(expr, source=spec, dow_star=True), zone


def parse_timer(text: str, path: str = "<timer>", default_tz: str = "UTC") -> CronFile:
    """Read the ``OnCalendar=`` lines of a systemd ``.timer`` unit."""
    result = CronFile(path=path, kind="systemd")
    name = Path(path).stem if path != "<timer>" and "pasted" not in path else "timer"
    section = ""
    ignore: frozenset[str] = frozenset()
    duration = 0
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if line.startswith(("#", ";")):
            ignore |= _ignore_codes(line)
            duration = duration_minutes(line) or duration
            continue
        if line.startswith("["):
            section = line
            continue
        key, equals, value = (part.strip() for part in line.partition("="))
        if section != "[Timer]" or not equals:
            continue
        if key.startswith("On") and key != "OnCalendar":
            result.issues.append(Issue(number, f"{key}= is relative, so not simulated", "info"))
        if key != "OnCalendar":
            continue
        if not value:  # an empty assignment resets the list
            result.jobs.clear()
            continue
        try:
            expr, zone = parse_on_calendar(value, default_tz)
        except CronError as exc:
            result.issues.append(Issue(number, f"not simulated: {exc}", "warning"))
            continue
        result.jobs.append(
            Job(number, value, name, zone, expr, ignore=ignore, duration=duration)
        )
    return result


def parse_text(
    text: str, kind: str, path: str, default_tz: str = "UTC", system: bool = False
) -> CronFile:
    """Parse text of a known kind."""
    if kind == "github-actions":
        return parse_workflow(text, path)
    if kind == "kubernetes":
        return parse_kubernetes(text, path)
    if kind == "systemd":
        return parse_timer(text, path, default_tz)
    return parse_crontab(text, default_tz, path, system)


def detect_kind(path: Path, text: str) -> str:
    suffix = path.suffix.lower()
    if suffix == ".timer":
        return "systemd"
    if suffix in (".yml", ".yaml"):
        return "kubernetes" if _CRONJOB.search(text) else "github-actions"
    return "crontab"


def parse_file(path: str | Path, default_tz: str = "UTC", system: bool = False) -> CronFile:
    """Read and parse any supported file."""
    target = Path(path)
    try:
        if not target.is_file():
            raise CronError(f"not a regular file: {target}")
        if target.stat().st_size > MAX_FILE_BYTES:
            raise CronError(f"file is larger than {MAX_FILE_BYTES} bytes")
        # Decoding bytes (not text mode) keeps CRLF and a missing newline visible.
        text = target.read_bytes().decode("utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise CronError(f"cannot read {target}: {exc}") from exc
    kind = detect_kind(target, text)
    parent = target.resolve().parent.name
    system = system or parent == "cron.d" or target.resolve().as_posix() == "/etc/crontab"
    result = parse_text(text, kind, str(target), default_tz, system)
    if parent == "cron.d" and "." in target.name:
        result.issues.append(
            Issue(1, "Debian and Ubuntu skip files in cron.d whose names contain a dot",
                  "warning", "crond-filename")
        )
    return result


def parse_path(
    path: str | Path, default_tz: str = "UTC", system: bool = False
) -> list[CronFile]:
    """Parse a file, or every workflow, manifest and timer in a directory."""
    target = Path(path)
    if target.is_dir():
        found = sorted(
            p for p in target.iterdir() if p.is_file() and p.suffix.lower() in SUFFIXES
        )
        if not found:
            raise CronError(f"no .yml, .yaml or .timer files in {target}")
        return [parse_file(p, default_tz) for p in found]
    return [parse_file(target, default_tz, system)]
