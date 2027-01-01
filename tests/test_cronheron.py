"""Unit and integration tests for cronheron."""

from __future__ import annotations

import contextlib
import http.client
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from unittest import mock
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cronheron.analytics import analytics  # noqa: E402
from cronheron.api import browser_call  # noqa: E402
from cronheron.cli import main, run_command  # noqa: E402
from cronheron.formats import parse_on_calendar, parse_path, parse_text  # noqa: E402
from cronheron.lint import quieter_minute  # noqa: E402
from cronheron.parser import (  # noqa: E402
    CronError,
    duration_minutes,
    load_zone,
    parse_crontab,
    parse_expression,
    parse_workflow,
    split_percent,
)
from cronheron.report import check_report  # noqa: E402
from cronheron.server import CronServer  # noqa: E402
from cronheron.sim import (  # noqa: E402
    calendar_data,
    explain,
    explain_report,
    next_runs,
    static_findings,
)
from cronheron.ui import PAGE  # noqa: E402

NY = "America/New_York"


def at(year: int, month: int, day: int) -> datetime:
    return datetime(year, month, day, tzinfo=timezone.utc)


def stamps(expression: str, start: datetime, count: int, tz: str = "UTC") -> list[str]:
    runs = next_runs(parse_expression(expression), load_zone(tz), start, count)
    return [run.utc.strftime("%Y-%m-%d %H:%M") for run in runs]


class ParserTests(unittest.TestCase):
    def test_five_fields(self) -> None:
        expr = parse_expression("5 4 3 2 1")
        self.assertEqual((expr.minutes, expr.hours), ((5,), (4,)))
        self.assertEqual((expr.days, expr.months, expr.weekdays), ({3}, {2}, {1}))

    def test_macros(self) -> None:
        for macro, expected in {
            "@hourly": "0 * * * *",
            "@daily": "0 0 * * *",
            "@weekly": "0 0 * * 0",
            "@monthly": "0 0 1 * *",
            "@yearly": "0 0 1 1 *",
        }.items():
            with self.subTest(macro):
                self.assertEqual(parse_expression(macro).normalized, expected)

    def test_ranges_steps_lists_names(self) -> None:
        expr = parse_expression("*/15 1-5 1,15,30 jan-mar mon-fri")
        self.assertEqual(expr.minutes, (0, 15, 30, 45))
        self.assertEqual(expr.hours, (1, 2, 3, 4, 5))
        self.assertEqual(expr.days, {1, 15, 30})
        self.assertEqual(expr.months, {1, 2, 3})
        self.assertEqual(expr.weekdays, {1, 2, 3, 4, 5})
        self.assertEqual(parse_expression("10-20/5 * * * 7").minutes, (10, 15, 20))
        self.assertEqual(parse_expression("0 0 * * fri-sun").weekdays, {5, 6, 0})

    def test_invalid(self) -> None:
        for text in ("", "* * * *", "* * * * * *", "60 * * * *", "* 24 * * *", "* * 0 * *",
                     "* * * 13 *", "* * * * 8", "*/0 * * * *", "5-1 * * * *", "a * * * *",
                     "1,,2 * * * *", "@never", "@reboot", "\u00b2 * * * *"):
            with self.subTest(text), self.assertRaises(CronError):
                parse_expression(text)

    def test_unknown_zone(self) -> None:
        for name in ("Mars/Base", "../etc/passwd", "America", ""):
            with self.subTest(name), self.assertRaises(CronError):
                load_zone(name)

    def test_crontab_env_blocks(self) -> None:
        parsed = parse_crontab(
            "# c\nMAILTO=a@b\n0 1 * * * one\nTZ=Europe/Paris\n0 2 * * * two\n"
            'CRON_TZ="Asia/Tokyo"\n@daily three --flag\n@reboot four\nbad line here\n'
            "CRON_TZ=\nTZ=\n0 4 * * * five\n"
        )
        self.assertEqual(
            [(j.command, j.timezone) for j in parsed.jobs],
            [("one", "UTC"), ("two", "Europe/Paris"), ("three --flag", "Asia/Tokyo"),
             ("five", "UTC")],
        )
        self.assertEqual([i.line for i in parsed.issues if i.severity == "error"], [9])


WORKFLOW = """\
name: nightly
on:
  push:
  schedule:
  # a comment
  - cron: '30 5 * * 1-5'   # weekdays
    timezone: "America/New_York"
  - cron: "0 0 * * *"
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: |
          schedule:
            - cron: 'not real'
"""


class WorkflowTests(unittest.TestCase):
    def test_extracts_schedules(self) -> None:
        parsed = parse_workflow(WORKFLOW)
        self.assertEqual(parsed.issues, [])
        self.assertEqual(
            [(j.expression, j.timezone, j.line) for j in parsed.jobs],
            [("30 5 * * 1-5", NY, 6), ("0 0 * * *", "UTC", 8)],
        )

    def test_reports_bad_entries(self) -> None:
        for entry in ("cron: '99 * * * *'", "cron: */5 * * * *", "cron: '@daily'"):
            with self.subTest(entry):
                parsed = parse_workflow(f"on:\n  schedule:\n    - {entry}\n")
                self.assertEqual(parsed.jobs, [])
                self.assertEqual(len(parsed.issues), 1)

    def test_inline_schedule_is_not_silent(self) -> None:
        parsed = parse_workflow("on:\n  schedule: [{cron: '0 0 * * *'}]\n")
        self.assertEqual(len(parsed.issues), 1)

    def test_directory(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "a.yml").write_text(WORKFLOW, encoding="utf-8", newline="\n")
            self.assertEqual(len(parse_path(folder)[0].jobs), 2)


class SimulationTests(unittest.TestCase):
    def test_next_runs(self) -> None:
        self.assertEqual(
            stamps("*/20 * * * *", at(2027, 1, 1), 3),
            ["2027-01-01 00:20", "2027-01-01 00:40", "2027-01-01 01:00"],
        )

    def test_day_of_month_or_weekday(self) -> None:
        # 1 January 2027 is a Friday.
        self.assertEqual(
            stamps("0 12 10 * fri", at(2027, 1, 1), 3),
            ["2027-01-01 12:00", "2027-01-08 12:00", "2027-01-10 12:00"],
        )

    def test_leap_day_and_impossible(self) -> None:
        self.assertEqual(stamps("0 0 29 2 *", at(2027, 1, 1), 1), ["2028-02-29 00:00"])
        self.assertEqual(stamps("0 0 31 2 *", at(2027, 1, 1), 1), [])

    def test_calendar_traps(self) -> None:
        self.assertEqual(
            [f.code for f in static_findings(parse_expression("0 0 31 2 *"))], ["never-fires"]
        )
        rare = static_findings(parse_expression("30 2 30 * *"))
        self.assertIn("Feb (30)", rare[0].message)

    def test_spring_forward_skip(self) -> None:
        report = explain_report("30 2 * * *", NY, 3, at(2027, 3, 13))
        self.assertEqual(
            [r["status"] for r in report["runs"]], ["normal", "skipped", "normal"]
        )
        self.assertEqual(report["runs"][1]["local"], "2027-03-14T02:30")
        self.assertEqual(report["runs"][1]["utc"], "2027-03-14T07:00+00:00")
        self.assertIn("dst-skipped", [f["code"] for f in report["findings"]])

    def test_fall_back_duplicate(self) -> None:
        report = explain_report("30 1 * * *", NY, 3, at(2027, 11, 7))
        self.assertEqual(
            [(r["status"], r["utc"][11:16]) for r in report["runs"][:2]],
            [("ambiguous", "05:30"), ("duplicate", "06:30")],
        )
        self.assertIn("dst-duplicate", [f["code"] for f in report["findings"]])

    def test_half_hour_dst(self) -> None:
        report = explain_report("15 2 * * *", "Australia/Lord_Howe", 2, at(2027, 10, 1))
        self.assertIn("skipped", [r["status"] for r in report["runs"]])

    def test_runs_are_ordered_across_fall_back(self) -> None:
        found = stamps("*/30 * * * *", at(2027, 11, 7), 20, NY)
        self.assertEqual(found, sorted(set(found)))

    def test_wildcard_dst_does_not_fail(self) -> None:
        report = check_report(
            [parse_crontab("*/5 * * * * x", NY)], at(2027, 1, 1), overlaps=False
        )
        self.assertTrue(report["ok"])

    def test_overlaps(self) -> None:
        cron = parse_crontab("0 3 * * * a\n0 3 * * 1 b\n2 3 * * * c\n")
        exact = check_report([cron], at(2027, 1, 1), days=14)
        messages = [f["message"] for f in exact["files"][0]["findings"]]
        self.assertEqual(len(messages), 1)
        self.assertIn("Lines 1 and 2", messages[0])
        self.assertIn("2 time(s)", messages[0])
        near = check_report([cron], at(2027, 1, 1), days=14, window=5)
        self.assertEqual(len(near["files"][0]["findings"]), 3)

    def test_many_jobs_are_summarised(self) -> None:
        cron = parse_crontab("0 * * * * x\n" * 12)
        found = check_report([cron], at(2027, 1, 1), days=2)["files"][0]["findings"]
        self.assertEqual(len(found), 51)  # 50 pairs and one summary of the other 16
        self.assertTrue(any("16 more" in f["message"] for f in found))

    def test_pre_commit_pattern(self) -> None:
        text = (ROOT / ".pre-commit-hooks.yaml").read_text(encoding="utf-8")
        pattern = re.compile(text.split("files: ")[1].strip())
        for path in ("crontab", "ops/backup.cron", "a.crontab", ".github/workflows/ci.yml"):
            self.assertIsNotNone(pattern.search(path), path)
        for path in ("src/crontab.py", "crontab_utils.py", "docs/crontab.md", "a.yml"):
            self.assertIsNone(pattern.search(path), path)

    def test_overlap_across_zones(self) -> None:
        cron = parse_crontab("0 12 * * * a\nCRON_TZ=Asia/Tokyo\n0 21 * * * b\n")
        self.assertFalse(check_report([cron], at(2027, 1, 1), days=3)["ok"])

    def test_explainer(self) -> None:
        cases = {
            "30 2 * * 0": "At 02:30 every Sunday",
            "*/5 * * * *": "Every 5 minutes",
            "0 * * * *": "Every hour, on the hour",
            "0 9 * * 1-5": "At 09:00 on Monday through Friday",
            "0 0 1 1 *": "At 00:00 on day 1 of the month in January",
            "* * * * 0": "Every minute on Sunday",
        }
        for expression, expected in cases.items():
            with self.subTest(expression):
                self.assertEqual(explain(parse_expression(expression)), expected)


def invoke(*args: str) -> tuple[int, str]:
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(io.StringIO()):
        code = main(list(args))
    return code, buffer.getvalue()


class CliTests(unittest.TestCase):
    def test_explain_json(self) -> None:
        code, out = invoke("explain", "@daily", "--next", "2", "--from", "2027-01-01", "--json")
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(out)["runs"]), 2)

    def test_check_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "crontab")
            for text, expected in (("0 3 * * * a\n", 0), ("99 * * * * a\n", 1),
                                   ("0 0 31 2 * a\n", 1)):
                path.write_text(text, encoding="utf-8", newline="\n")
                code, out = invoke("check", str(path), "--json", "--from", "2027-01-01")
                self.assertEqual(code, expected, text)
                self.assertEqual(json.loads(out)["ok"], expected == 0)
            self.assertEqual(invoke("check", str(Path(folder, "missing")))[0], 2)
        self.assertEqual(invoke("explain", "nope")[0], 2)

    def test_module_entry_point_has_no_color_when_piped(self) -> None:
        done = subprocess.run(
            [sys.executable, "-m", "cronheron", "explain", "@hourly", "--next", "1"],
            cwd=ROOT, capture_output=True, text=True, timeout=30, check=False,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("\x1b[", done.stdout)

    def test_run_captures_output(self) -> None:
        code = "import sys; print('out'); print('err', file=sys.stderr); sys.exit(3)"
        result = run_command(f'"{sys.executable}" -c "{code}"', 30)
        self.assertEqual(result["exit_code"], 3)
        self.assertEqual((result["stdout"].strip(), result["stderr"].strip()), ("out", "err"))

    @unittest.skipIf(os.name == "nt", "POSIX shell")
    def test_run_timeout(self) -> None:
        result = run_command("sleep 10", 0.2)
        self.assertTrue(result["timed_out"])
        self.assertEqual(result["exit_code"], 124)
        self.assertLess(result["duration_seconds"], 5)


class FeatureTests(unittest.TestCase):
    def check(self, text: str, **options: Any) -> dict[str, Any]:
        return check_report([parse_crontab(text)], at(2027, 1, 1), days=30, **options)

    def codes(self, report: dict[str, Any]) -> list[str]:
        return [f["code"] for f in report["files"][0]["findings"]]

    def test_calendar_counts_and_dst(self) -> None:
        days = calendar_data(parse_expression("30 2 * * *"), load_zone(NY), at(2027, 1, 1))
        self.assertEqual(len(days), 371)
        spring = next(d for d in days if d["date"] == "2027-03-14")
        self.assertEqual((spring["count"], spring["dst"]), (0, "skipped"))

    def test_agenda_command(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "crontab")
            path.write_text("0 */6 * * * a\n0 12 * * * b\n", encoding="utf-8", newline="\n")
            code, out = invoke("agenda", str(path), "--from", "2027-01-01", "--json")
        self.assertEqual(code, 0)
        self.assertEqual(
            [e["utc"][11:16] for e in json.loads(out)["events"]],
            ["06:00", "12:00", "12:00", "18:00", "00:00"],
        )

    def test_split_percent(self) -> None:
        self.assertEqual(split_percent(r"date +\%F"), ("date +%F", None))
        self.assertEqual(split_percent("mail joe%Hi%there"), ("mail joe", "Hi\nthere\n"))

    def test_percent_and_missing_newline_warn(self) -> None:
        report = self.check("0 1 * * * date +%F")
        self.assertEqual(len(report["files"][0]["findings"]), 2)
        self.assertTrue(report["ok"])
        self.assertFalse(self.check("0 1 * * * date +%F", strict=True)["ok"])

    def test_ignore_comment(self) -> None:
        text = "0 1 * * * a\n# cronheron: ignore=overlap\n0 1 * * * b\n"
        self.assertTrue(self.check(text)["ok"])
        self.assertFalse(self.check(text.replace("=overlap", "=rare-date"))["ok"])
        self.assertTrue(self.check("# cronheron: ignore\n0 0 31 2 * a\n")["ok"])

    def test_ignore_comment_in_workflow(self) -> None:
        parsed = parse_workflow(
            "on:\n  schedule:\n    - cron: '0 0 31 2 *'  # cronheron: ignore=never-fires\n"
        )
        self.assertEqual(parsed.jobs[0].ignore, {"never-fires"})

    def test_system_crontab(self) -> None:
        job = parse_crontab("0 1 * * * root /bin/x -v\n", system=True).jobs[0]
        self.assertEqual((job.user, job.command), ("root", "/bin/x -v"))

    def test_uneven_step(self) -> None:
        self.assertIn("uneven-step", self.codes(self.check("*/7 * * * * a\n")))
        self.assertNotIn("uneven-step", self.codes(self.check("*/5 * * * * a\n")))

    def test_timezone_suggestion(self) -> None:
        with self.assertRaisesRegex(CronError, "America/New_York"):
            load_zone("America/New_Yrok")

    def test_github_dst_advice(self) -> None:
        parsed = parse_workflow(
            "on:\n  schedule:\n    - cron: '30 2 * * *'\n      timezone: America/New_York\n"
        )
        report = check_report([parsed], at(2027, 3, 1), days=30)
        message = report["files"][0]["findings"][0]["message"]
        self.assertIn("GitHub Actions moves it", message)
        self.assertNotIn("cronie", message)

    def test_github_annotations(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "crontab")
            path.write_text("0 0 31 2 * a\n", encoding="utf-8", newline="\n")
            code, out = invoke("check", str(path), str(path), "--format", "github")
        self.assertEqual(code, 1)
        self.assertEqual(out.count("::error file="), 2)

    def test_missing_timezone_data(self) -> None:
        with mock.patch("cronheron.parser.ZoneInfo", side_effect=KeyError("UTC")), mock.patch(
            "cronheron.parser.available_timezones", return_value=set()
        ), self.assertRaisesRegex(CronError, "pip install tzdata"):
            load_zone("UTC")

    def test_stdin(self) -> None:
        done = subprocess.run(
            [sys.executable, "-m", "cronheron", "check", "-"], input="99 * * * * a\n",
            cwd=ROOT, capture_output=True, text=True, timeout=30, check=False,
        )
        self.assertEqual(done.returncode, 1, done.stderr)

    @unittest.skipIf(os.name == "nt", "POSIX shell")
    def test_run_job_from_crontab(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "crontab")
            path.write_text('WHO=world\n0 1 * * * echo "hi $WHO"; cat%from stdin\n',
                            encoding="utf-8", newline="\n")
            code, out = invoke("run", "--file", str(path), "--line", "2", "--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["stdout"], "hi world\nfrom stdin\n")
        self.assertEqual(invoke("run")[0], 2)

    def test_closed_pipe_and_ascii_terminal(self) -> None:
        env = {**os.environ, "PYTHONIOENCODING": "ascii"}
        with subprocess.Popen(
            [sys.executable, "-m", "cronheron", "explain", "@hourly", "--next", "9000"],
            cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ) as process:
            assert process.stdout is not None and process.stderr is not None
            process.stdout.readline()
            process.stdout.close()
            errors = process.stderr.read()
            process.wait(timeout=30)
        self.assertNotIn(b"Traceback", errors)


class ServerTests(unittest.TestCase):
    folder: tempfile.TemporaryDirectory[str]
    server: CronServer
    thread: threading.Thread

    @classmethod
    def setUpClass(cls) -> None:
        cls.folder = tempfile.TemporaryDirectory()
        path = Path(cls.folder.name, "crontab")
        path.write_text("0 3 * * * a\n0 3 * * 1 b\n", encoding="utf-8", newline="\n")
        cls.server = CronServer(port=0, file=path)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.folder.cleanup()

    def get(self, path: str, headers: dict[str, str] | None = None) -> tuple[int, str]:
        connection = http.client.HTTPConnection(
            "127.0.0.1", self.server.server_address[1], timeout=10
        )
        try:
            connection.request("GET", path, headers=headers or {})
            response = connection.getresponse()
            return response.status, response.read().decode()
        finally:
            connection.close()

    def get_json(self, path: str, **params: str) -> tuple[int, dict[str, Any]]:
        status, body = self.get(f"{path}?{urlencode(params)}")
        payload: dict[str, Any] = json.loads(body)
        return status, payload

    def test_page(self) -> None:
        status, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertNotIn("__NONCE__", body)

    def test_explain_and_overlap_flags(self) -> None:
        status, data = self.get_json(
            "/api/explain", expr="0 3 * * *", line="1", **{"from": "2027-01-01"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(data["runs"]), 50)
        self.assertEqual(data["runs"][3]["overlaps"], [2])  # Monday 4 January
        self.assertEqual(data["runs"][0]["overlaps"], [])

    def test_rare_expression_with_busy_job_is_quick(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "crontab")
            path.write_text("* * * * * busy\n", encoding="utf-8", newline="\n")
            with CronServer(port=0, file=path) as server:
                worker = threading.Thread(target=server.serve_forever, daemon=True)
                worker.start()
                connection = http.client.HTTPConnection(
                    "127.0.0.1", server.server_address[1], timeout=20
                )
                connection.request("GET", "/api/explain?expr=%40yearly")
                data = json.loads(connection.getresponse().read())
                connection.close()
                server.shutdown()
                worker.join()
        self.assertEqual(data["runs"][-1]["overlaps"], [1])

    def test_file_and_meta(self) -> None:
        status, data = self.get_json("/api/file")
        self.assertEqual(status, 200)
        self.assertEqual(len(data["files"][0]["jobs"]), 2)
        self.assertEqual(self.get_json("/api/meta")[1]["file"], "crontab")

    def test_errors(self) -> None:
        self.assertEqual(self.get_json("/api/explain", expr="bad")[0], 400)
        self.assertEqual(self.get_json("/api/explain", expr="@daily", count="9999")[0], 400)
        self.assertEqual(self.get_json("/api/explain", expr="@daily", tz="No/Zone")[0], 400)
        self.assertEqual(self.get("/nope")[0], 404)

    def test_rejects_foreign_requests(self) -> None:
        for headers in (
            {"Host": "evil.example"},
            {"Origin": "http://evil.example"},
            {"Sec-Fetch-Site": "cross-site"},
            {"X-Forwarded-For": "1.2.3.4"},
            {"Forwarded": "for=1.2.3.4"},
        ):
            with self.subTest(headers):
                self.assertEqual(self.get("/api/meta", headers)[0], 403)

    def post(self, body: str, headers: dict[str, str] | None = None) -> tuple[int, str]:
        connection = http.client.HTTPConnection(
            "127.0.0.1", self.server.server_address[1], timeout=10
        )
        try:
            connection.request(
                "POST", "/api/inspect", body,
                {"Content-Type": "application/json", **(headers or {})},
            )
            response = connection.getresponse()
            return response.status, response.read().decode()
        finally:
            connection.close()

    def test_inspect_pasted_text(self) -> None:
        status, body = self.post(json.dumps({"text": "0 0 31 2 * x\n"}))
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["files"][0]["findings"][0]["code"], "never-fires")

    def test_inspect_rejects_bad_requests(self) -> None:
        good = json.dumps({"text": ""})
        self.assertEqual(self.post("[]")[0], 400)
        self.assertEqual(self.post('{"text": 5}')[0], 400)
        self.assertEqual(self.post("[" * 50000)[0], 400)
        self.assertEqual(self.post("x" * 200_000, {"Content-Length": "200000"})[0], 413)
        self.assertEqual(self.post(good, {"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.post(good, {"Origin": "http://evil.example"})[0], 403)
        many = json.dumps({"text": "0 0 * * * x\n" * 41})
        self.assertEqual(self.post(many)[0], 400)

    def test_calendar_endpoint(self) -> None:
        status, data = self.get_json("/api/calendar", expr="@daily")
        self.assertEqual((status, len(data["days"])), (200, 371))

    def test_refuses_public_bind(self) -> None:
        with self.assertRaises(CronError):
            CronServer(host="0.0.0.0", port=0)


START = datetime(2026, 1, 1, tzinfo=timezone.utc)


def codes(text: str, kind: str = "crontab") -> set[str]:
    parsed = parse_text(text, kind, "pasted", "UTC")
    report = check_report([parsed], START, 30, overlaps=True)
    return {f["code"] for entry in report["files"] for f in entry["findings"]}


class LintTests(unittest.TestCase):
    def test_windows_line_endings_fail(self) -> None:
        parsed = parse_text("0 3 * * * /bin/a\r\n", "crontab", "pasted")
        report = check_report([parsed], START, 30)
        self.assertFalse(report["ok"])
        self.assertIn("crlf", {f["code"] for f in report["files"][0]["findings"]})

    def test_command_traps(self) -> None:
        self.assertIn("cmd-not-found", codes("0 3 * * * node app.js\n"))
        self.assertNotIn("cmd-not-found", codes("PATH=/opt/bin\n0 3 * * * node app.js\n"))
        self.assertIn("relative-path", codes("0 3 * * * ./backup.sh\n"))
        self.assertNotIn("relative-path", codes("0 3 * * * cd /srv && ./backup.sh\n"))
        self.assertNotIn("relative-path", codes("0 3 * * * /bin/echo 'a/b'\n"))
        self.assertIn("sudo", codes("0 3 * * * sudo /bin/a\n"))
        self.assertNotIn("sudo", codes("0 3 * * * sudo -n /bin/a\n"))
        self.assertIn("no-output", codes("0 3 * * * /bin/a >/dev/null 2>&1\n"))
        self.assertIn("no-lock", codes("*/5 * * * * /bin/a\n"))
        self.assertNotIn("no-lock", codes("*/5 * * * * flock -n /tmp/a /bin/a\n"))

    def test_durations(self) -> None:
        self.assertEqual(duration_minutes("# duration: 90s"), 2)
        self.assertEqual(duration_minutes("# duration: 2h"), 120)
        found = codes("# duration: 90m\n0 * * * * /bin/a\n30 1 * * * /bin/b\n")
        self.assertLessEqual({"self-overlap", "still-running"}, found)
        self.assertNotIn("self-overlap", codes("# duration: 5m\n0 * * * * /bin/a\n"))

    def test_top_of_hour_is_github_only(self) -> None:
        workflow = 'on:\n  schedule:\n    - cron: "0 3 * * *"\n'
        self.assertIn("top-of-hour", codes(workflow, "github-actions"))
        self.assertNotIn("top-of-hour", codes("0 3 * * * /bin/a\n"))

    def test_quieter_minute_suggestions_differ(self) -> None:
        parsed = parse_text("".join(f"0 3 * * * /bin/{n}\n" for n in "abc"), "crontab", "x")
        first, second = (quieter_minute(parsed, line) for line in (2, 3))
        self.assertIsNotNone(first)
        self.assertNotEqual(first, second)


class FormatTests(unittest.TestCase):
    def test_kubernetes(self) -> None:
        text = (
            "kind: ConfigMap\ndata:\n  schedule: bad\n---\nkind: CronJob\nmetadata:\n"
            "  name: nightly\nspec:\n  # duration: 2h\n  schedule: '30 2 * * *'\n"
            "  timeZone: Europe/Berlin\n"
        )
        parsed = parse_text(text, "kubernetes", "job.yaml")
        self.assertEqual(
            [(j.command, j.expression, j.timezone, j.duration) for j in parsed.jobs],
            [("nightly", "30 2 * * *", "Europe/Berlin", 120)],
        )

    def test_systemd_calendar(self) -> None:
        expr, zone = parse_on_calendar("Fri *-*-13 04:00 Europe/Berlin")
        self.assertEqual(zone, "Europe/Berlin")
        first = next_runs(expr, load_zone("UTC"), START, 1)[0].utc
        self.assertEqual((first.weekday(), first.day, first.hour), (4, 13, 4))
        self.assertEqual(parse_on_calendar("*:0/15")[0].minutes, (0, 15, 30, 45))
        self.assertEqual(parse_on_calendar("weekly")[0].weekdays, {1})
        for unsupported in ("2027-01-01 00:00", "*-*~1", "*:*:30"):
            with self.assertRaises(CronError):
                parse_on_calendar(unsupported)

    def test_folder_detects_each_kind(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "a.timer").write_text(
                "[Timer]\nOnCalendar=daily\n", encoding="utf-8", newline="\n"
            )
            (root / "b.yaml").write_text(
                "kind: CronJob\nspec:\n  schedule: '@daily'\n", encoding="utf-8"
            )
            (root / "c.yml").write_text(
                "on:\n  schedule:\n    - cron: '7 3 * * *'\n", encoding="utf-8"
            )
            kinds = [f.kind for f in parse_path(root)]
        self.assertEqual(kinds, ["systemd", "kubernetes", "github-actions"])


class AnalyticsTests(unittest.TestCase):
    def test_counts(self) -> None:
        parsed = parse_text("0 3 * * * /bin/a\n0 3 * * * /bin/b\n", "crontab", "x")
        stats = analytics([parsed], START)
        self.assertEqual(stats["total_runs"], 14)
        self.assertEqual(stats["busiest"]["jobs"], 2)
        self.assertEqual(stats["shared_minutes"], 7)
        self.assertEqual(sum(map(sum, stats["grid"])), 14)
        self.assertEqual(stats["minute_of_hour"][0], 14)


class HelpTests(unittest.TestCase):
    def test_every_finding_code_is_explained(self) -> None:
        package = Path(__file__).resolve().parent.parent / "cronheron"
        source = "".join(p.read_text(encoding="utf-8") for p in package.glob("*.py"))
        emitted = set(re.findall(r'(?:Finding|\badd)\(\s*"([a-z]+-[a-z-]+|sudo|overlap)"', source))
        emitted |= {"dst-skipped", "dst-duplicate", "crlf", "crond-filename", "invalid", "note"}
        for code in sorted(emitted):
            self.assertIn(f'id="help-{code}"', PAGE, code)


class DemoTests(unittest.TestCase):
    def test_browser_entry_point_and_build(self) -> None:
        reply = json.loads(browser_call("/api/inspect", "{}", '{"text": "0 3 * * * /bin/a\\n"}'))
        self.assertTrue(reply["data"]["ok"])
        self.assertIn("error", json.loads(browser_call("/api/file", "{}", "")))
        with tempfile.TemporaryDirectory() as folder:
            script = Path(__file__).resolve().parent.parent / "tools" / "build_demo.py"
            subprocess.run([sys.executable, str(script), folder], check=True)
            page = (Path(folder) / "index.html").read_text(encoding="utf-8")
            self.assertIn("window.cronheronApi =", page)
            self.assertNotIn("__NONCE__", page)


if __name__ == "__main__":
    unittest.main()
