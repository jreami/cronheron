# Contributing

Thanks for helping. Bug reports with a cron expression, timezone and date are especially useful.

## Setup

No runtime dependencies. For the linters:

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e . mypy ruff
```

## Before a pull request

```bash
python -m unittest discover -v -s tests
mypy
ruff check .
```

## Releasing

Set `__version__`, update the changelog, tag `v<version>` and publish a GitHub release.
`release.yml` builds the package and uploads it to PyPI.

## Ground rules

- Standard library only at runtime.
- Keep `mypy --strict` clean and support Python 3.10.
- Add a test for every fix. For DST bugs, pin the date with `--from`.
- The dashboard must work under its Content-Security-Policy: no inline `style` attributes,
  no external assets, and no `innerHTML` with user data.
