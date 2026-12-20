# Contributing to `polyglot-png`

Thank you for your interest in contributing to `polyglot-png`!

## Core Principles

1. **Zero runtime dependencies:** The Python package (`src/polyglot_png/`) must rely exclusively on the Python 3.11+ standard library. Third-party tools (`pytest`, `Pillow`) are strictly dev/test dependencies.
2. **Zero-build Web Studio:** `web/` must remain directly openable via `file://` and deployable to GitHub Pages with no bundler or npm build step required.
3. **Python ↔ Browser binary parity:** Any change to chunk framing, bootstrap shells, compression, or encryption must remain 100% compatible between `src/polyglot_png/` and `web/src/`.

## Local Development

```bash
pip install -e ".[dev]"
pytest
```

Or without installation:

```bash
PYTHONPATH=src python -m polyglot_png --help
pytest
```

## Pull Request Checklist

- All tests pass (`pytest`) including Pillow verification of generated PNGs.
- New features include targeted unit tests under `tests/`.
- Any changes to browser bootstrap shells are verified in headless Chromium/Edge.
- Documentation (`README.md` / `README.tr.md`) is updated if CLI flags or behaviors change.
