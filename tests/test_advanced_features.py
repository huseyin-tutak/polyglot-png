"""Tests for Triple Polyglot (PNG+HTML+ZIP), LSB steganography, and SHA-256 metadata manifest."""

from __future__ import annotations

import io
from pathlib import Path
import zipfile

from PIL import Image
import pytest

from polyglot_png.cli import main
from polyglot_png.lsb import LsbError, embed_lsb, extract_lsb
from polyglot_png.packer import (
    POLYGLOT_META_KEYWORD,
    extract_bytes,
    inspect_png,
    pack_bytes,
    verify_polyglot,
)
from polyglot_png.png_chunks import (
    build_png,
    insert_chunk_before_iend,
    make_text_chunk,
    parse_chunks,
    strip_metadata_chunks,
)


def _make_cover(size: tuple[int, int] = (96, 64), mode: str = "RGBA") -> bytes:
    img = Image.new(mode, size)
    px = img.load()
    assert px is not None
    w, h = size
    for y in range(h):
        for x in range(w):
            if mode == "RGBA":
                px[x, y] = ((x * 7) % 256, (y * 9) % 256, ((x + y) * 5) % 256, 200)
            else:
                px[x, y] = ((x * 7) % 256, (y * 9) % 256, ((x + y) * 5) % 256)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_triple_polyglot_png_html_and_zip_all_valid() -> None:
    cover = _make_cover(mode="RGB")
    html = "<!DOCTYPE html><meta charset='utf-8'><h1>Triple Polyglot: PNG+HTML+ZIP 🚀</h1>".encode(
        "utf-8"
    )

    triple = pack_bytes(cover, html, compress=True, triple_zip=True)

    # 1) Valid PNG in Pillow (pixel-for-pixel identical!)
    with Image.open(io.BytesIO(cover)) as orig, Image.open(io.BytesIO(triple)) as img:
        img.load()
        assert img.format == "PNG"
        assert img.size == orig.size
        assert img.tobytes() == orig.tobytes()

    # 2) Valid HTML polyglot extraction + verification
    assert extract_bytes(triple) == html
    ver = verify_polyglot(triple)
    assert ver.ok is True
    assert any("Triple polyglot" in w for w in ver.warnings)
    assert ver.inspection is not None
    assert ver.inspection.zip_entries == ["index.html", "README.txt"]

    # 3) Valid ZIP archive with adjusted offsets
    with zipfile.ZipFile(io.BytesIO(triple), mode="r") as zf:
        assert zf.testzip() is None
        assert set(zf.namelist()) == {"index.html", "README.txt"}
        assert zf.read("index.html") == html

    # Security guard: cannot combine triple_zip with password encryption
    with pytest.raises(ValueError, match="Cannot combine triple_zip"):
        pack_bytes(cover, html, password="secret", triple_zip=True)


@pytest.mark.parametrize("mode", ["RGB", "RGBA"])
def test_lsb_steganography_roundtrip_and_survives_chunk_stripping(mode: str) -> None:
    cover = _make_cover(size=(80, 60), mode=mode)
    secret_msg = "LSB Kurtarma İmzası: ğüşıöç — https://example.dev/recover".encode("utf-8")

    stego = embed_lsb(cover, secret_msg)

    # Pillow must accept stego PNG, and every RGB channel differs by at most 1 (Alpha untouched!)
    with Image.open(io.BytesIO(cover)) as orig, Image.open(io.BytesIO(stego)) as img:
        img.verify()
    with Image.open(io.BytesIO(cover)) as orig, Image.open(io.BytesIO(stego)) as img:
        orig_bytes = orig.tobytes()
        stego_bytes = img.tobytes()
        assert len(orig_bytes) == len(stego_bytes)
        stride = 4 if mode == "RGBA" else 3
        for idx, (a, b) in enumerate(zip(orig_bytes, stego_bytes)):
            if mode == "RGBA" and idx % stride == 3:
                assert a == b  # Alpha channel must remain 100% untouched
            else:
                assert abs(a - b) <= 1

    assert extract_lsb(stego) == secret_msg

    # Pack with tEXt, then strip ALL tEXt/metadata chunks: LSB message STILL survives!
    packed = pack_bytes(cover, b"<h1>App</h1>", lsb_payload=secret_msg)
    stripped_only = build_png(strip_metadata_chunks(parse_chunks(packed)))
    assert extract_lsb(stripped_only) == secret_msg

    # Plain cover without LSB data raises LsbError
    with pytest.raises(LsbError, match="No LSB"):
        extract_lsb(cover)


def test_sha256_metadata_manifest_verification_and_tamper_detection() -> None:
    cover = _make_cover()
    html = "<!DOCTYPE html><h1>İmzalı İçerik</h1>".encode("utf-8")

    packed = pack_bytes(
        cover,
        html,
        compress=True,
        include_sha256=True,
        metadata={"title": "Demo App", "author": "Deniz"},
    )
    info = inspect_png(packed)
    assert info.metadata is not None
    assert info.metadata["title"] == "Demo App"
    assert info.metadata["author"] == "Deniz"
    assert info.sha256_verified is True

    ver = verify_polyglot(packed)
    assert ver.ok is True

    # Tamper SHA-256 inside polyglot-meta chunk -> verify must FAIL
    chunks = [
        c
        for c in parse_chunks(packed)
        if not (c.chunk_type == b"tEXt" and c.data.startswith(b"polyglot-meta\x00"))
    ]
    bad_meta = make_text_chunk(POLYGLOT_META_KEYWORD, b'{"sha256":"' + b"0" * 64 + b'"}')
    tampered = build_png(insert_chunk_before_iend(chunks, bad_meta))
    bad_ver = verify_polyglot(tampered)
    assert bad_ver.ok is False
    assert any("SHA-256 integrity mismatch" in e for e in bad_ver.errors)


def test_cli_advanced_flags_meta_lsb_zip_and_lsb_extract(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cover = tmp_path / "cover.png"
    html = tmp_path / "app.html"
    out = tmp_path / "triple.png"
    lsb_out = tmp_path / "lsb.txt"

    cover.write_bytes(_make_cover(size=(100, 80), mode="RGB"))
    html.write_text("<!DOCTYPE html><h1>Full Feature CLI</h1>", encoding="utf-8")

    rc = main(
        [
            "pack",
            str(cover),
            str(html),
            "-o",
            str(out),
            "--compress",
            "--sha256",
            "--meta",
            "author=Polyglot",
            "--lsb",
            "hidden-pixel-signature",
            "--zip",
        ]
    )
    assert rc == 0
    pack_msg = capsys.readouterr().out
    assert "sha256" in pack_msg
    assert "LSB" in pack_msg
    assert "PNG+HTML+ZIP" in pack_msg

    assert main(["verify", str(out)]) == 0
    ver_msg = capsys.readouterr().out
    assert "SHA-256 integrity verified" in ver_msg

    assert main(["inspect", str(out), "--no-color"]) == 0
    ins_msg = capsys.readouterr().out
    assert "[ZIP:2]" in ins_msg
    assert "Triple Polyglot ZIP: PRESENT" in ins_msg

    assert main(["lsb-extract", str(out), "-o", str(lsb_out)]) == 0
    assert lsb_out.read_text(encoding="utf-8") == "hidden-pixel-signature"


def test_hmac_sha256_authorship_signature_and_module_entrypoint(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    import os
    import subprocess
    import sys

    cover = tmp_path / "cover.png"
    html = tmp_path / "app.html"
    signed = tmp_path / "signed.png"
    unsigned = tmp_path / "unsigned.png"

    cover.write_bytes(_make_cover())
    html.write_text("<!DOCTYPE html><h1>Signed App</h1>", encoding="utf-8")

    # Pack signed with HMAC-SHA256
    assert (
        main(
            [
                "pack",
                str(cover),
                str(html),
                "-o",
                str(signed),
                "--compress",
                "--sign-key",
                "author-secret-key",
            ]
        )
        == 0
    )
    assert "HMAC-SHA256" in capsys.readouterr().out

    # Verify with right key passes
    assert main(["verify", str(signed), "--sign-key", "author-secret-key"]) == 0
    assert "HMAC-SHA256 authorship signature verified" in capsys.readouterr().out

    # Verify with wrong key fails
    assert main(["verify", str(signed), "--sign-key", "wrong-key"]) == 1
    assert "mismatch" in capsys.readouterr().err

    # Unsigned PNG fails when --sign-key is required
    assert main(["pack", str(cover), str(html), "-o", str(unsigned)]) == 0
    capsys.readouterr()
    assert main(["verify", str(unsigned), "--sign-key", "author-secret-key"]) == 1
    assert "No HMAC-SHA256" in capsys.readouterr().err

    # Verify `python -m polyglot_png` (__main__.py) entrypoint works
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
    proc = subprocess.run(
        [sys.executable, "-m", "polyglot_png", "verify", str(signed), "--sign-key", "author-secret-key"],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert proc.returncode == 0
    assert "HMAC-SHA256 authorship signature verified" in proc.stdout

