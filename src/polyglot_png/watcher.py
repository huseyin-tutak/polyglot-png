"""Pure-stdlib file watcher for `polyglot-png watch` live rebuilds."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import time
from typing import Callable, Sequence

_IGNORED_DIRS: frozenset[str] = frozenset(
    {".git", "__pycache__", ".pytest_cache", "node_modules", ".venv", "venv"}
)


def collect_watch_snapshot(
    paths: Sequence[Path], *, exclude: Path | None = None
) -> dict[Path, tuple[int, int]]:
    """Snapshot (mtime_ns, size) for watched files and directories."""
    excluded = exclude.resolve() if exclude is not None else None
    snapshot: dict[Path, tuple[int, int]] = {}

    for raw_path in paths:
        path = raw_path.resolve()
        if not path.exists():
            continue
        if path.is_file():
            if excluded is not None and path == excluded:
                continue
            stat = path.stat()
            snapshot[path] = (stat.st_mtime_ns, stat.st_size)
        elif path.is_dir():
            for item in path.rglob("*"):
                if any(part in _IGNORED_DIRS for part in item.parts):
                    continue
                if not item.is_file():
                    continue
                resolved = item.resolve()
                if excluded is not None and resolved == excluded:
                    continue
                try:
                    stat = resolved.stat()
                except OSError:
                    continue
                snapshot[resolved] = (stat.st_mtime_ns, stat.st_size)
    return snapshot


def diff_snapshots(
    previous: dict[Path, tuple[int, int]],
    current: dict[Path, tuple[int, int]],
) -> list[Path]:
    """Return sorted list of files that were added, modified, or removed."""
    changed: set[Path] = set()
    for path, meta in current.items():
        if previous.get(path) != meta:
            changed.add(path)
    for path in previous:
        if path not in current:
            changed.add(path)
    return sorted(changed)


def watch_and_rebuild(
    watch_paths: Sequence[Path],
    output_path: Path,
    rebuild_fn: Callable[[], int],
    *,
    interval: float = 0.5,
    max_cycles: int | None = None,
    log: Callable[[str], None] = print,
) -> int:
    """Build immediately and watch paths for changes until interrupted (or max_cycles reached)."""
    if interval <= 0:
        raise ValueError("Watch interval must be greater than 0.")

    builds = 0
    snapshot = collect_watch_snapshot(watch_paths, exclude=output_path)

    def _run_build(reason: str) -> None:
        nonlocal builds
        stamp = datetime.now().strftime("%H:%M:%S")
        try:
            out_bytes = rebuild_fn()
            builds += 1
            log(f"[{stamp}] {reason} -> {output_path} ({out_bytes:,} bytes)")
        except Exception as exc:  # noqa: BLE001 — keep watcher alive on transient edits
            log(f"[{stamp}] Build failed ({exc})")

    _run_build("Initial build")

    cycles = 0
    try:
        while max_cycles is None or cycles < max_cycles:
            time.sleep(interval)
            cycles += 1
            next_snapshot = collect_watch_snapshot(watch_paths, exclude=output_path)
            changed = diff_snapshots(snapshot, next_snapshot)
            if changed:
                snapshot = next_snapshot
                names = ", ".join(p.name for p in changed[:3])
                if len(changed) > 3:
                    names += f" (+{len(changed) - 3} more)"
                _run_build(f"Changed ({names})")
    except KeyboardInterrupt:
        log("Watch stopped.")

    return builds
