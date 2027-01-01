# Changelog

## 0.1.1

- Windows: piping output into a command that exits early no longer prints a traceback.
- Missing timezone data now says how to install it.
- Oversized pasted text gets an error message instead of a dropped connection on macOS.
- Tests run on Windows and macOS as well as Linux.

## 0.1.0

First release.

- `explain`, `check`, `agenda`, `stats`, `ui` and `run` commands.
- DST skip and repeat detection, impossible dates, overlaps and crontab pitfalls.
- Crontabs, GitHub Actions workflows, Kubernetes CronJobs and systemd timers.
- Command checks, job durations, quieter-minute suggestions and Windows line endings.
- Load insights in the dashboard and on the command line.
- Local dashboard with 24-hour dial, year view and crontab inspector.
- GitHub Action, pre-commit hook and annotations.
- Browser demo that needs no install.
- In-dashboard help for the syntax, the tabs and every warning.
- A one-window dashboard: long lists are split into pages, and Overview,
  Inspector and Help are organized into sections.
