"""Tests for pure-stdlib procedural PNG cover generator and file watcher."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image
import pytest

from polyglot_png.cli import main
from polyglot_png.cover_gen import generate_auto_cover, parse_dimensions
from polyglot_png.packer import extract_bytes, verify_polyglot
from polyglot_png.watcher import collect_watch_snapshot, diff_snapshots, watch_and_rebuild


def test_generate_auto_cover_produces_deterministic_pillow_valid_png() -> None:
    png1 = generate_auto_cover(b"<h1>seed-a</h1>", width=256, height=160)
    png2 = generate_auto_cover(b"<h1>seed-a</h1>", width=256, height=160)
    png3 = generate_auto_cover(b"<h1>seed-b</h1>", width=256, height=160)

    # Same seed -> identical bytes; different seed -> distinct art
    assert png1 == png2
    assert png1 != png3

    with Image.open(io.BytesIO(png1)) as img:
        img.verify()
    with Image.open(io.BytesIO(png1)) as img:
        img.load()
        assert img.format == "PNG"
        assert img.size == (256, 160)
        assert img.mode == "RGB"


def test_parse_dimensions_validation() -> None:
    assert parse_dimensions("640x360") == (640, 360)
    assert parse_dimensions("512X320") == (512, 320)
    with pytest.raises(ValueError):
        parse_dimensions("invalid")
    with pytest.raises(ValueError):
        parse_dimensions("10x10")


def test_cli_pack_with_auto_cover(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    html = tmp_path / "app.html"
    out = tmp_path / "auto_polyglot.png"
    html_bytes = "<!DOCTYPE html><meta charset='utf-8'><h1>Auto Cover Test</h1>".encode("utf-8")
    html.write_bytes(html_bytes)

    rc = main(
        [
            "pack",
            "--auto-cover",
            "--cover-size",
            "320x200",
            str(html),
            "-o",
            str(out),
            "--compress",
        ]
    )
    assert rc == 0
    assert "auto-cover:320x200" in capsys.readouterr().out
    assert out.exists()

    with Image.open(out) as img:
        img.verify()
    with Image.open(out) as img:
        assert img.size == (320, 200)

    raw = out.read_bytes()
    assert verify_polyglot(raw).ok is True
    assert extract_bytes(raw) == html_bytes


def test_watcher_rebuilds_on_file_change_and_ignores_output(tmp_path: Path) -> None:
    src = tmp_path / "app.html"
    out = tmp_path / "out.png"
    src.write_text("<h1>v1</h1>", encoding="utf-8")

    snap1 = collect_watch_snapshot([src, out], exclude=out)
    assert src.resolve() in snap1
    assert out.resolve() not in snap1

    build_count = 0
    logs: list[str] = []

    def _rebuild() -> int:
        nonlocal build_count
        build_count += 1
        out.write_bytes(b"built-" + str(build_count).encode("ascii"))
        if build_count == 1:
            # Trigger a real modification on the source file during cycle 1
            src.write_text("<h1>v2 - updated content</h1>", encoding="utf-8")
        return out.stat().st_size

    builds = watch_and_rebuild(
        [src],
        out,
        _rebuild,
        interval=0.02,
        max_cycles=3,
        log=logs.append,
    )
    assert builds == 2
    assert any("Initial build" in line for line in logs)
    assert any("Changed (app.html)" in line for line in logs)

    # Verify diff_snapshots detects removals too
    snap_a = collect_watch_snapshot([src])
    src.unlink()
    snap_b = collect_watch_snapshot([src])
    assert diff_snapshots(snap_a, snap_b) == [src.resolve()]
