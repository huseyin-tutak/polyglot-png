"""Allow invoking polyglot-png via `python -m polyglot_png`."""

from __future__ import annotations

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
