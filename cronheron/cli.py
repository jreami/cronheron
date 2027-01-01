"""Command-line interface."""

from __future__ import annotations

import argparse
import contextlib
import errno
import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Sequence
from typing import IO, Any

from . import __version__
from .analytics import analytics
from .formats import parse_file, parse_path
from .parser import (
    MAX_FILE_BYTES,
    CronError,
    CronFile,
    parse_crontab,
    split_percent,
)
from .report import check_report
from .server import serve
from .sim import agenda, explain_report, parse_instant

EXIT_OK, EXIT_FINDINGS, EXIT_USAGE, EXIT_TIMEOUT = 0, 1, 2, 124
OUTPUT_LIMIT = 64 * 1024
COLORS = {"red": "31", "yellow": "33", "green": "32", "cyan": "36", "dim": "2", "bold": "1"}
SEVERITY_COLOR = {"error": "red", "warning": "yellow", "info": "dim"}


def use_color(stream: IO[str]) -> bool:
    return "NO_COLOR" not in os.environ and stream.isatty()


def paint(text: str, color: str) -> str:
    if not use_color(sys.stdout):
        return text
    return f"\x1b[{COLORS[color]}m{text}\x1b[0m"


def clean(text: str) -> str:
    """Strip control characters so file contents cannot drive the terminal."""
    return "".join(ch if ch.isprintable() or ch in "\n\t" else "?" for ch in text)


def _stamp(iso: str) -> str:
    return f"{iso[:10]} {iso[11:16]} {iso[16:]}".rstrip()


def _print_finding(finding: dict[str, Any]) -> None:
    color = SEVERITY_COLOR[finding["severity"]]
    where = f"line {finding['line']}: " if finding["line"] else ""
    print(f"  {paint(finding['severity'].ljust(7), color)} {finding['code']:<13} "
          f"{where}{clean(finding['message'])}")


def cmd_explain(args: argparse.Namespace) -> int:
    report = explain_report(args.expression, args.tz, args.next, parse_instant(args.start))
    if args.json:
        print(json.dumps(report, indent=2))
        return EXIT_OK
    print(paint(report["description"], "bold"))
    print(paint(f"{report['normalized']}  |  {report['timezone']}", "dim"))
    print()
    print(paint(f"{'#':>3}  {'LOCAL':<25}{'UTC':<25}FLAGS", "cyan"))
    for number, run in enumerate(report["runs"], start=1):
        flag = {"skipped": paint("DST SKIP (no such time)", "red"),
                "duplicate": paint("DST DUPLICATE", "yellow"),
                "ambiguous": paint("REPEATED HOUR (1st)", "yellow")}.get(run["status"], "")
        line = f"{number:>3}  {_stamp(run['local']):<25}{_stamp(run['utc'][:16]):<25}{flag}"
        print(line.rstrip())
    if report["findings"]:
        print()
        for finding in report["findings"]:
            _print_finding(finding)
    return EXIT_OK


def _load(paths: Sequence[str], tz: str, system: bool) -> list[CronFile]:
    files: list[CronFile] = []
    for path in paths:
        if path == "-":
            data = sys.stdin.buffer.read(MAX_FILE_BYTES + 1)
            if len(data) > MAX_FILE_BYTES:
                raise CronError(f"input is larger than {MAX_FILE_BYTES} bytes")
            text = data.decode("utf-8-sig", "replace")
            files.append(parse_crontab(text, tz, "<stdin>", system))
        else:
            files.extend(parse_path(path, tz, system))
    return files


def _escape(text: str, prop: bool = False) -> str:
    """Escape text for a GitHub Actions workflow command."""
    text = text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return text.replace(":", "%3A").replace(",", "%2C") if prop else text


def _print_github(report: dict[str, Any]) -> None:
    for entry in report["files"]:
        for finding in entry["findings"]:
            level = "error" if finding["fails"] else (
                "warning" if finding["severity"] == "warning" else "notice"
            )
            where = f"file={_escape(entry['path'], True)}"
            if finding["line"]:
                where += f",line={finding['line']}"
            print(f"::{level} {where},title=cronheron {finding['code']}::"
                  f"{_escape(finding['message'])}")


def cmd_check(args: argparse.Namespace) -> int:
    files = _load(args.files, args.tz, args.system)
    report = check_report(files, parse_instant(args.start), args.days, args.window,
                          not args.allow_overlaps, args.strict)
    output = "json" if args.json else args.format
    if output == "json":
        print(json.dumps(report, indent=2))
    elif output == "github":
        _print_github(report)
    else:
        for entry in report["files"]:
            print(paint(clean(entry["path"]), "bold") + paint(f"  ({entry['kind']})", "dim"))
            width = max((len(job["expression"]) for job in entry["jobs"]), default=0)
            zone_width = max((len(job["timezone"]) for job in entry["jobs"]), default=0)
            for job in entry["jobs"]:
                print(f"  {job['line']:>4}  {job['expression']:<{width}}  "
                      f"{job['timezone']:<{zone_width}}  {job['description']}")
            if not entry["jobs"]:
                print(paint("  no scheduled jobs found", "dim"))
            for finding in entry["findings"]:
                _print_finding(finding)
        print()
        if report["ok"]:
            print(paint(f"OK: no failing problems in the next {args.days} days", "green"))
        else:
            print(paint(f"FAILED: problems found in the next {args.days} days", "red"))
    return EXIT_OK if report["ok"] else EXIT_FINDINGS


def cmd_agenda(args: argparse.Namespace) -> int:
    start = parse_instant(args.start)
    lanes = agenda(_load(args.files, args.tz, args.system), start, args.hours)
    events = sorted(
        (
            {"utc": time_, "line": lane["line"], "path": lane["path"],
             "command": lane["command"]}
            for lane in lanes for time_ in lane["times"]
        ),
        key=lambda event: (str(event["utc"]), str(event["path"]), int(str(event["line"]))),
    )
    cut = any(lane["truncated"] for lane in lanes)
    if args.json:
        print(json.dumps({"events": events, "truncated": cut}, indent=2))
        return EXIT_OK
    counts: dict[str, int] = {}
    for event in events:
        counts[str(event["utc"])] = counts.get(str(event["utc"]), 0) + 1
    print(paint(f"{'UTC':<18}{'LINE':>5}  COMMAND", "cyan"))
    for event in events:
        line = f"{_stamp(str(event['utc'])[:16]):<18}{event['line']:>5}  "
        line += clean(str(event["command"]))
        print(paint(line, "yellow") if counts[str(event["utc"])] > 1 else line)
    if not events:
        print(paint(f"nothing runs in the next {args.hours} hours", "dim"))
    if cut:
        print(paint("some frequent jobs were truncated; use fewer --hours", "yellow"))
    return EXIT_OK


def _plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def cmd_stats(args: argparse.Namespace) -> int:
    files = _load(args.files, args.tz, args.system)
    stats = analytics(files, parse_instant(args.start), args.tz, args.days)
    if args.json:
        print(json.dumps(stats, indent=2))
        return EXIT_OK
    print(paint(f"{stats['total_runs']} runs from {_plural(stats['job_count'], 'job')} in the next "
                f"{stats['days']} days ({stats['timezone']})", "bold"))
    if stats["busiest"]:
        print(f"busiest minute: {_stamp(stats['busiest']['local'])[:16]} "
              f"with {_plural(stats['busiest']['jobs'], 'start')}")
    print(f"minutes with more than one start: {stats['shared_minutes']}")
    print()
    peak = max(max(row) for row in stats["grid"]) or 1
    print(paint("      " + "".join(f"{hour:<3}" for hour in range(0, 24, 3)), "cyan"))
    shades = ".123456789"
    for name, row in zip("Mon Tue Wed Thu Fri Sat Sun".split(), stats["grid"], strict=True):
        cells = "".join(shades[-(-value * 9 // peak)] for value in row)
        print(f"  {name} {cells}")
    print(paint(f"  9 = {peak} runs in that hour, . = none", "dim"))
    print()
    print(paint(f"{'RUNS':>7}  {'LINE':>4}  COMMAND", "cyan"))
    for job in stats["jobs"][:15]:
        where = f"{clean(job['path'])}: " if len(files) > 1 else ""
        print(f"{job['runs']:>7}  {job['line']:>4}  {where}{clean(job['command'])}")
    if stats["truncated"]:
        print(paint("too many runs to count them all; use fewer --days", "yellow"))
    return EXIT_OK


def cmd_ui(args: argparse.Namespace) -> int:
    try:
        serve(args.host, args.port, args.file, args.tz)
    except OSError as exc:
        raise CronError(f"cannot listen on {args.host}:{args.port}: {exc}") from exc
    return EXIT_OK


def cron_environment() -> dict[str, str]:
    """The sparse environment a typical cron daemon gives its jobs."""
    env = {"PATH": "/usr/bin:/bin", "SHELL": "/bin/sh"}
    for name in ("HOME", "LOGNAME", "USER"):
        if name in os.environ:
            env[name] = os.environ[name]
    return env


def _kill_tree(process: subprocess.Popen[bytes]) -> None:
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)],
                       capture_output=True, check=False)
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)


def _read_capped(handle: IO[bytes]) -> tuple[str, bool]:
    handle.seek(0)
    data = handle.read(OUTPUT_LIMIT + 1)
    return data[:OUTPUT_LIMIT].decode("utf-8", "replace"), len(data) > OUTPUT_LIMIT


def run_command(
    command: str,
    timeout: float,
    inherit_env: bool = False,
    env_extra: dict[str, str] | None = None,
    stdin_text: str | None = None,
) -> dict[str, Any]:
    """Execute ``command`` through the shell and capture what happened.

    This really runs the command: it is a rehearsal of the cron environment,
    not a sandbox.
    """
    windows = sys.platform == "win32"
    env = dict(os.environ) if inherit_env or windows else cron_environment()
    env.update(env_extra or {})
    shell = None if windows else env.get("SHELL") or "/bin/sh"
    timed_out = False
    # Temporary files, not pipes: a background child cannot keep us waiting.
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err, \
            tempfile.TemporaryFile() as feed:
        feed.write((stdin_text or "").encode())
        feed.seek(0)
        started = time.perf_counter()
        try:
            process = subprocess.Popen(
                command, shell=True, executable=shell, stdin=feed, stdout=out, stderr=err,
                env=env, start_new_session=not windows,
            )
        except (OSError, ValueError) as exc:
            raise CronError(f"cannot run command: {exc}") from exc
        try:
            code = process.wait(timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            code = EXIT_TIMEOUT
        finally:
            if process.poll() is None:  # timeout or Ctrl+C
                _kill_tree(process)
                process.wait()
        elapsed = time.perf_counter() - started
        stdout, stdout_cut = _read_capped(out)
        stderr, stderr_cut = _read_capped(err)
    return {
        "command": command,
        "exit_code": 128 - code if code < 0 else code,
        "timed_out": timed_out,
        "duration_seconds": round(elapsed, 4),
        "stdout": stdout,
        "stderr": stderr,
        "truncated": stdout_cut or stderr_cut,
    }


def _job_command(args: argparse.Namespace) -> tuple[str, dict[str, str], str | None]:
    """Resolve what ``run`` should execute, from the command line or a crontab."""
    if (args.cmd is None) == (args.file is None):
        raise CronError("give either a command or --file with --line")
    if args.file is None:
        return args.cmd, {}, None
    parsed = parse_file(args.file)
    if parsed.kind != "crontab":
        raise CronError("--file runs crontab jobs only")
    for job in parsed.jobs:
        if job.line == args.line:
            command, stdin_text = split_percent(job.command)
            return command, dict(job.env), stdin_text
    lines = ", ".join(str(job.line) for job in parsed.jobs) or "none"
    raise CronError(f"--line must name a job; job lines are: {lines}")


def cmd_run(args: argparse.Namespace) -> int:
    command, env_extra, stdin_text = _job_command(args)
    if args.file and not args.json:
        print(paint(f"$ {clean(command)}", "dim"))
    result = run_command(command, args.timeout, args.inherit_env, env_extra, stdin_text)
    if args.json:
        print(json.dumps(result, indent=2))
        return int(result["exit_code"])
    for name in ("stdout", "stderr"):
        if result[name]:
            print(paint(f"--- {name} ---", "cyan"))
            print(clean(result[name]).rstrip("\n"))
    status = "timed out" if result["timed_out"] else f"exit {result['exit_code']}"
    print(paint(f"{status} in {result['duration_seconds']:.3f}s",
                "green" if result["exit_code"] == 0 else "red"))
    if result["truncated"]:
        print(paint(f"output truncated to {OUTPUT_LIMIT} bytes per stream", "yellow"))
    return int(result["exit_code"])


def _bounded(low: int, high: int) -> Any:
    def parse(text: str) -> int:
        try:
            number = int(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"{text!r} is not a whole number") from None
        if not low <= number <= high:
            raise argparse.ArgumentTypeError(f"must be between {low} and {high}")
        return number

    return parse


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cronheron", description="Simulate cron schedules and find their traps."
    )
    parser.add_argument("--version", action="version", version=f"cronheron {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    start_help = "simulate from this ISO-8601 time instead of now (UTC if no offset)"

    explain = commands.add_parser("explain", help="describe an expression and list runs")
    explain.add_argument("expression")
    explain.add_argument("--tz", default="UTC")
    explain.add_argument("--next", type=_bounded(1, 10_000), default=50)
    explain.add_argument("--from", dest="start", help=start_help)
    explain.add_argument("--json", action="store_true")
    explain.set_defaults(handler=cmd_explain)

    check = commands.add_parser("check", help="find problems in schedule files")
    check.add_argument("files", nargs="+", metavar="path",
                       help="crontab, workflow, CronJob, .timer, folder or -")
    check.add_argument("--system", action="store_true", help="crontabs have a user column")
    check.add_argument("--strict", action="store_true", help="warnings also fail")
    check.add_argument("--format", choices=("text", "json", "github"), default="text")
    check.add_argument("--tz", default="UTC", help="default zone for crontabs")
    check.add_argument("--days", type=_bounded(1, 3660), default=365)
    check.add_argument("--window", type=_bounded(0, 1440), default=0,
                       help="also flag jobs this many minutes apart")
    check.add_argument("--allow-overlaps", action="store_true", help="do not report overlaps")
    check.add_argument("--from", dest="start", help=start_help)
    check.add_argument("--json", action="store_true")
    check.set_defaults(handler=cmd_check)

    plan = commands.add_parser("agenda", help="merged upcoming runs of every job")
    plan.add_argument("files", nargs="+", metavar="path")
    plan.add_argument("--hours", type=_bounded(1, 744), default=24)
    plan.add_argument("--tz", default="UTC", help="default zone for crontabs")
    plan.add_argument("--system", action="store_true", help="crontabs have a user column")
    plan.add_argument("--from", dest="start", help=start_help)
    plan.add_argument("--json", action="store_true")
    plan.set_defaults(handler=cmd_agenda)

    stats = commands.add_parser("stats", help="when the load happens")
    stats.add_argument("files", nargs="+", metavar="path")
    stats.add_argument("--days", type=_bounded(1, 31), default=7)
    stats.add_argument("--tz", default="UTC", help="zone for the heatmap and crontabs")
    stats.add_argument("--system", action="store_true", help="crontabs have a user column")
    stats.add_argument("--from", dest="start", help=start_help)
    stats.add_argument("--json", action="store_true")
    stats.set_defaults(handler=cmd_stats)

    ui = commands.add_parser("ui", help="start the local web dashboard")
    ui.add_argument("--file")
    ui.add_argument("--tz", default="UTC")
    ui.add_argument("--host", default="127.0.0.1", help="loopback addresses only")
    ui.add_argument("--port", type=_bounded(0, 65535), default=4141)
    ui.set_defaults(handler=cmd_ui)

    run = commands.add_parser(
        "run", help="execute a command now in a cron-like environment (not a sandbox)"
    )
    run.add_argument("cmd", nargs="?")
    run.add_argument("--file", help="run a job from this crontab, with its variables")
    run.add_argument("--line", type=_bounded(1, 1_000_000), help="line number of that job")
    run.add_argument("--timeout", type=_bounded(1, 86_400), default=30)
    run.add_argument("--inherit-env", action="store_true", help="keep your shell's environment")
    run.add_argument("--json", action="store_true")
    run.set_defaults(handler=cmd_run)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="replace")  # never crash on a narrow encoding
    args = build_parser().parse_args(argv)
    try:
        code = int(args.handler(args))
        sys.stdout.flush()
        return code
    except OSError as exc:
        # The reader went away, e.g. piped into `head`. Windows reports this as EINVAL.
        windows_pipe = sys.platform == "win32" and exc.errno == errno.EINVAL
        if not (isinstance(exc, BrokenPipeError) or windows_pipe):
            raise
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        return EXIT_OK
    except CronError as exc:
        print(f"cronheron: error: {clean(str(exc))}", file=sys.stderr)
        return EXIT_USAGE  # bad input; findings from `check` use exit 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
