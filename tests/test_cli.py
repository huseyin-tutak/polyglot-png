"""End-to-end CLI tests for polyglot_png.cli."""

from __future__ import annotations

from pathlib import Path

from PIL import Image
import pytest

from polyglot_png.cli import main


def _write_cover_png(path: Path) -> None:
    img = Image.new("RGB", (32, 32), (45, 90, 180))
    img.save(path, format="PNG")


def test_cli_pack_inspect_extract_flow(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cover = tmp_path / "cover.png"
    html = tmp_path / "app.html"
    packed = tmp_path / "card.png"
    extracted = tmp_path / "extracted.html"

    _write_cover_png(cover)
    html_content = "<!DOCTYPE html><meta charset='utf-8'><h1>CLI Test: İstanbul</h1>".encode(
        "utf-8"
    )
    html.write_bytes(html_content)

    # pack
    assert main(["pack", str(cover), str(html), "-o", str(packed)]) == 0
    out = capsys.readouterr().out
    assert "Packed" in out
    assert packed.exists()

    # Validate output PNG with Pillow
    with Image.open(packed) as img:
        img.verify()

    # inspect
    assert main(["inspect", str(packed)]) == 0
    inspect_out = capsys.readouterr().out
    assert "32x32" in inspect_out
    assert "tEXt" in inspect_out
    assert "IEND" in inspect_out
    assert "Polyglot payload: PRESENT" in inspect_out

    # extract
    assert main(["extract", str(packed), "-o", str(extracted)]) == 0
    assert extracted.read_bytes() == html_content


def test_cli_returns_nonzero_on_errors(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bad_png = tmp_path / "bad.png"
    bad_png.write_bytes(b"definitely not a png")
    html = tmp_path / "app.html"
    html.write_text("<h1>test</h1>", encoding="utf-8")

    rc = main(["pack", str(bad_png), str(html), "-o", str(tmp_path / "out.png")])
    assert rc == 1
    assert "Invalid PNG signature" in capsys.readouterr().err

    # Plain PNG without payload
    plain = tmp_path / "plain.png"
    _write_cover_png(plain)
    rc2 = main(["extract", str(plain), "-o", str(tmp_path / "x.html")])
    assert rc2 == 1
    assert "No embedded polyglot HTML payload" in capsys.readouterr().err


def test_cli_compress_strip_verify_and_json_inspect(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    import json

    cover = tmp_path / "cover.png"
    html = tmp_path / "app.html"
    packed = tmp_path / "compressed.png"
    extracted = tmp_path / "out.html"

    _write_cover_png(cover)
    html_bytes = ("<!DOCTYPE html><p>Merhaba Dünya! </p>" * 50).encode("utf-8")
    html.write_bytes(html_bytes)

    assert main(["pack", str(cover), str(html), "-o", str(packed), "--compress", "--strip"]) == 0
    pack_out = capsys.readouterr().out
    assert "deflate" in pack_out
    assert "stripped" in pack_out

    assert main(["verify", str(packed)]) == 0
    verify_out = capsys.readouterr().out
    assert "[OK]" in verify_out
    assert "compression=deflate" in verify_out

    assert main(["inspect", str(packed), "--json"]) == 0
    parsed = json.loads(capsys.readouterr().out)
    assert parsed["has_polyglot_payload"] is True
    assert parsed["compression"] == "deflate"
    assert parsed["payload_html_bytes"] == len(html_bytes)

    assert main(["extract", str(packed), "-o", str(extracted)]) == 0
    assert extracted.read_bytes() == html_bytes

    # verify on plain PNG returns non-zero
    assert main(["verify", str(cover)]) == 1
    assert "[FAIL]" in capsys.readouterr().err


def test_cli_password_bundle_and_xray_bar(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cover = tmp_path / "cover.png"
    _write_cover_png(cover)

    site_dir = tmp_path / "site"
    site_dir.mkdir()
    (site_dir / "style.css").write_text("h1 { color: cyan; }", encoding="utf-8")
    (site_dir / "app.js").write_text("window.ok = true;", encoding="utf-8")
    (site_dir / "index.html").write_text(
        '<!DOCTYPE html><link rel="stylesheet" href="style.css">'
        '<h1>Bundled + Locked</h1><script src="app.js"></script>',
        encoding="utf-8",
    )

    locked_png = tmp_path / "locked.png"
    extracted_html = tmp_path / "decrypted.html"

    rc = main(
        [
            "pack",
            str(cover),
            str(site_dir),
            "-o",
            str(locked_png),
            "--bundle",
            "--compress",
            "--password",
            "test-pass",
        ]
    )
    assert rc == 0
    pack_out = capsys.readouterr().out
    assert "bundled" in pack_out
    assert "AES-256-GCM" in pack_out

    # inspect includes X-Ray bar and encrypted marker
    assert main(["inspect", str(locked_png), "--no-color"]) == 0
    inspect_out = capsys.readouterr().out
    assert "X-Ray:" in inspect_out
    assert "[SIG]" in inspect_out
    assert "ENCRYPTED AES-256-GCM" in inspect_out

    # inspect --color emits ANSI codes
    assert main(["inspect", str(locked_png), "--color"]) == 0
    assert "\033[" in capsys.readouterr().out

    # verify with correct password passes, wrong password fails
    assert main(["verify", str(locked_png), "--password", "test-pass"]) == 0
    assert "AES-256-GCM decrypted" in capsys.readouterr().out
    assert main(["verify", str(locked_png), "--password", "wrong"]) == 1
    capsys.readouterr()

    # extract without password fails, with password succeeds and preserves bundled CSS/JS
    assert main(["extract", str(locked_png), "-o", str(extracted_html)]) == 1
    capsys.readouterr()
    assert main(["extract", str(locked_png), "-o", str(extracted_html), "--password", "test-pass"]) == 0
    html_text = extracted_html.read_text(encoding="utf-8")
    assert "h1 { color: cyan; }" in html_text
    assert "window.ok = true;" in html_text


