<p align="center">
  <img src="https://raw.githubusercontent.com/jreami/cronheron/main/docs/logo.png" width="112" alt="cronheron logo">
</p>

# cronheron

*Watches your schedules so nothing slips.*

[![CI](https://github.com/jreami/cronheron/actions/workflows/ci.yml/badge.svg)](https://github.com/jreami/cronheron/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)
![License](https://img.shields.io/badge/license-MIT-green)
[![PyPI](https://img.shields.io/pypi/v/cronheron?label=pypi&color=blue)](https://pypi.org/project/cronheron/)

**See when your cron jobs will really run, before production does.** cronheron explains
expressions, lists upcoming runs in any timezone, and fails CI on DST traps, dates that
never exist and colliding jobs. It reads crontabs, GitHub Actions workflows, Kubernetes
CronJobs and systemd timers. Standard library only.

**[Try it in your browser](https://jreami.github.io/cronheron/)**, no install. What you paste
stays on your machine.

![cronheron dashboard demo](https://raw.githubusercontent.com/jreami/cronheron/main/docs/demo.gif)

<details><summary>Screenshot</summary>

![cronheron dashboard](https://raw.githubusercontent.com/jreami/cronheron/main/docs/dashboard.png)

</details>

## What it catches

```console
$ cronheron check examples/traps.txt
  warning dst-skipped    line 3: 02:30 does not exist on 2027-03-14 in America/New_York
  warning dst-duplicate  line 4: 01:30 happens twice on 2027-11-07
  error   never-fires    line 5: 31 February never comes
  warning overlap        line 6: lines 6 and 7 start together; try '42 3 * * 1'
FAILED
```

(Output shortened.)

## 30-second quickstart

```bash
pipx install cronheron        # or: pip install cronheron
cronheron explain "30 2 * * *" --tz America/New_York --next 5
crontab -l | cronheron check -
cronheron ui                         # dashboard at http://127.0.0.1:4141
```

From a clone, `python -m cronheron` works without installing anything:

```bash
git clone https://github.com/jreami/cronheron && cd cronheron
python -m cronheron check examples/traps.txt   # broken on purpose, so it exits 1
```

## Dashboard

One window with five tabs: **Overview**, **Runs**, **Year**, **Inspector** and **Insights**. The expression
and timezone stay in view above them.

- **24-hour dial** showing every firing time, with a hand at the current time in your zone.
- **Field cards** that explain each of the five fields; select one to change it.
- **Countdown and world clocks** for the next run, plus the five after it.
- **Copy link** to share the exact expression, timezone and tab.
- **Upcoming runs** as a timeline and table, with `.ics` and CSV download.
- **Year view** heatmap; clock changes are outlined, and any day can be selected.
- **Inspector**: check the `--file` you loaded or pasted text of any supported kind, with a
  24-hour agenda showing which jobs start together.
- **Insights**: load by weekday and hour, starts by minute of the hour, the busiest
  minute, runs per job and a count of problems.
- On a desktop window every tab fits without cut-off content; long lists are paged.
- Built-in help (`?`): syntax, keys and what each warning means. Select a warning's code
  to jump to it.
- Light and dark themes, shareable URLs, recent expressions, `/` to focus the input.
  Animation is disabled when your system asks for reduced motion.

## CLI reference

| Command | Purpose | Options |
|---|---|---|
| `explain "<expr>"` | Plain English, upcoming runs, traps | `--tz` `--next` (50) `--from` `--json` |
| `check <path>...` | Lint any supported file, a folder, or a crontab on stdin (`-`) | `--tz` `--days` (365) `--window` `--allow-overlaps` `--strict` `--system` `--format text\|json\|github` `--from` `--json` |
| `agenda <path>...` | Merged upcoming runs of every job | `--hours` (24) `--tz` `--system` `--from` `--json` |
| `stats <path>...` | Load heatmap, busiest minute, runs per job | `--days` (7) `--tz` `--system` `--from` `--json` |
| `ui` | Local dashboard | `--file` `--tz` `--host` `--port` (4141) |
| `run "<cmd>"` | Execute now in a cron-like environment | `--timeout` (30) `--inherit-env` `--json` |
| `run --file <crontab> --line <n>` | Execute one crontab job with its variables and `%` input | as above |

`--tz` defaults to `UTC`. Colour is off when `NO_COLOR` is set or output is not a terminal.

> **`run` really executes the command.** It uses `/bin/sh`, a minimal `PATH`, no stdin and
> a timeout, which surfaces "works in my shell, fails in cron" bugs. It is not a sandbox.
> On Windows it uses the default shell and your normal environment.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | No failing problems |
| 1 | `check`: invalid syntax, never-firing date, DST trap or overlap |
| 2 | Bad arguments, unreadable input or unknown timezone |
| other | `run`: the command's own exit code (124 on timeout) |

### Recipes

```bash
crontab -l | python -m cronheron check -          # lint what is installed
python -m cronheron check --system /etc/crontab   # files with a user column
python -m cronheron run --file my.cron --line 4   # rehearse one job
```

### What `check` finds

| Code | Catches | Fails `check` |
|---|---|---|
| `dst-skipped`, `dst-duplicate` | Runs that vanish or repeat when clocks change | fixed times |
| `never-fires` | 31 February and friends | yes |
| `overlap` | Jobs starting in the same minute, with a quieter minute to move to | yes |
| `self-overlap`, `still-running` | A job still running when it, or another, starts | yes |
| `crlf` | Windows line endings in a crontab | yes |
| `rare-date`, `leap-day` | Schedules that fire far less often than they look | with `--strict` |
| `uneven-step` | `*/7` is not every 7 minutes across the hour | with `--strict` |
| `cmd-not-found` | `node`, `npm`, `kubectl` and others outside cron's `PATH` | with `--strict` |
| `relative-path` | `./script.sh` run from the wrong directory | with `--strict` |
| `sudo` | `sudo` without `-n`, which cannot ask for a password | with `--strict` |
| `top-of-hour` | GitHub schedules at minute 0, which GitHub may delay or drop | with `--strict` |
| `crond-filename` | A `cron.d` file name with a dot, which Debian skips | with `--strict` |
| `day-or` | Day-of-month and day-of-week combining with OR | no |
| `no-lock`, `no-output` | Frequent jobs without a lock; output thrown away | no |
| `note` | Unescaped `%`, missing final newline, `5/10` style steps | warnings with `--strict` |

The command checks read the command line only. They do not look inside your scripts.

### Job durations

Cron does not know how long a job takes. Tell cronheron and it can:

```
# duration: 90m
0 * * * * /usr/local/bin/sync
```

Use `s`, `m` or `h`. It works above a crontab line, above or after a workflow `cron:` line,
and in CronJob and timer files.

### Silencing a finding

Put a comment on the line above a job (workflows also accept it at the end of the `cron:` line):

```
# cronheron: ignore=overlap,dst-skipped
0 3 * * * /usr/local/bin/backup
```

`# cronheron: ignore` alone silences everything for that job except syntax errors.
With `--strict`, warnings fail the check too.

### pre-commit

```yaml
- repo: https://github.com/jreami/cronheron
  rev: v0.1.1
  hooks:
    - id: cronheron
```

### GitHub Action

```yaml
- uses: actions/checkout@v7
- uses: jreami/cronheron@v0.1.1
  with:
    path: .github/workflows   # the default
    strict: "true"            # optional
```

Findings show up as inline annotations. Elsewhere in CI, `pip install cronheron` and run
`cronheron check`.

## DST trap examples

In `America/New_York`, 2027:

| Expression | Date | What happens |
|---|---|---|
| `30 2 * * *` | 14 March | 02:30 does not exist: clocks jump from 02:00 to 03:00 |
| `30 1 * * *` | 7 November | 01:30 happens twice |

```bash
python -m cronheron explain "30 2 * * *" --tz America/New_York --from 2027-03-13T00:00 --next 3
```

**What your scheduler actually does differs.** cronheron reports the wall-clock hazard.

- The cron documentation disagrees with itself. [cronie's cron(8)](https://man7.org/linux/man-pages/man8/cron.8.html)
  and [Debian's](https://manpages.debian.org/trixie/cron/cron.8.en.html) say skipped
  fixed-time jobs run soon after the jump and are not repeated. cronie's
  [crontab(5)](https://man7.org/linux/man-pages/man5/crontab.5.html) says skipped jobs do
  not run and repeated ones run twice. Do not rely on either.
- GitHub Actions moves a run in a skipped hour to the next valid time when a schedule sets
  `timezone`. Without one, schedules are UTC and have no DST.
- Other schedulers may skip or double-run. Check yours.

Jobs whose minute or hour starts with `*` (for example `*/5 * * * *`) are reported as
information only and do not fail `check`.

## Supported syntax

- Five fields with `*`, lists, ranges, steps, `jan`-`dec`, `sun`-`sat`, and 7 as Sunday.
- `@hourly` `@daily` `@midnight` `@weekly` `@monthly` `@yearly` `@annually`.
  `@reboot` in a crontab is noted and skipped.
- Day-of-month and day-of-week are OR-ed when neither starts with `*`, otherwise AND-ed,
  as in Vixie cron.
- `CRON_TZ` and `TZ` apply to the lines below them; `CRON_TZ` wins.
- GitHub Actions: block-style `on.schedule` with `cron` and optional `timezone`.

- Kubernetes: block-style `kind: CronJob` manifests, including `timeZone` and several
  documents per file. Without `timeZone`, times are simulated as UTC.
- systemd: `OnCalendar=` in `.timer` units, to the minute, with weekdays, lists, ranges,
  repeats and a timezone. Weekday and date must both match, as systemd does. Other forms
  are reported as not simulated.

Not supported: seconds or year fields, `L`, `W`, `#`, `?`, and inline (flow-style) YAML
schedules, which are reported as errors.

## Overlaps

Two jobs in one file that fire in the same minute (or within `--window` minutes) are
flagged (the first 50 pairs are listed). Run times are known only where you declare a
duration. Each file is checked on its own. Use `--allow-overlaps` if collisions are intended.

## Dashboard security

The server binds to loopback addresses only, checks the client address and `Host` header,
and rejects proxy and cross-site requests. It never runs commands or writes files, and it
reads only the `--file` path given at start-up. Pasted text is limited to 100 KB and 40 jobs. Any local user on the machine can still
connect, and the page shows the commands in that file.

## Architecture

```
cronheron/
  parser.py     expressions, crontabs, workflow YAML subset
  formats.py    Kubernetes CronJobs, systemd timers, file loading
  sim.py        run generation, DST resolution, explainer, overlaps
  lint.py       command checks, durations, quieter-minute suggestions
  report.py     the check report
  analytics.py  load statistics
  api.py        dashboard JSON API
  server.py     loopback HTTP server
  ui.py         single-page dashboard (inline HTML, CSS, JS)
  cli.py        explain / check / agenda / stats / ui / run
```

The browser demo is the same page with the package running in
[Pyodide](https://pyodide.org) instead of a server: `python tools/build_demo.py site`.

API: `GET /api/meta`, `GET /api/explain?expr=&tz=&count=&from=`,
`GET /api/file?tz=&days=&from=`, `GET /api/calendar?expr=&tz=&from=`,
`POST /api/inspect` with JSON `{"text", "kind", "tz"}` (nothing is stored or executed).

## Development

```bash
python -m unittest discover -v -s tests
pip install mypy ruff && mypy && ruff check .
```

Timezone data comes from your operating system. Windows has none that Python's `zoneinfo`
can read, so there you need the `tzdata` package.

## Contributing

See [CONTRIBUTING.md](https://github.com/jreami/cronheron/blob/main/CONTRIBUTING.md). Please report security problems as described in
[SECURITY.md](https://github.com/jreami/cronheron/blob/main/SECURITY.md).

## License

MIT
