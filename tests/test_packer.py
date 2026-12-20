"""Tests for polyglot_png.packer including strict Pillow validation."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image
import pytest

from polyglot_png.packer import (
    POLYGLOT_KEYWORD,
    PolyglotError,
    PolyglotPasswordRequiredError,
    PolyglotPayloadNotFoundError,
    extract_bytes,
    extract_file,
    inspect_png,
    pack_bytes,
    pack_file,
    unwrap_html_payload,
    verify_polyglot,
    wrap_html_payload,
)
from polyglot_png.png_chunks import (
    PngChunk,
    PngFormatError,
    build_png,
    insert_chunk_before_iend,
    make_text_chunk,
    parse_chunks,
    parse_text_chunk,
)


def _make_gradient_png(width: int = 64, height: int = 48, mode: str = "RGBA") -> bytes:
    img = Image.new(mode, (width, height))
    pixels = img.load()
    assert pixels is not None
    for y in range(height):
        for x in range(width):
            if mode == "RGBA":
                pixels[x, y] = ((x * 4) % 256, (y * 5) % 256, ((x + y) * 3) % 256, 255)
            else:
                pixels[x, y] = ((x * 4) % 256, (y * 5) % 256, ((x + y) * 3) % 256)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _assert_valid_png_with_pillow(original_png: bytes, polyglot_png: bytes) -> None:
    """Verify via Pillow that the polyglot PNG is strictly valid and visually identical."""
    # First pass: strict structural verification (CRC, headers, decompression)
    with Image.open(io.BytesIO(polyglot_png)) as verified:
        verified.verify()

    # Second pass: full pixel decode and pixel-for-pixel comparison with cover image
    with Image.open(io.BytesIO(original_png)) as orig, Image.open(
        io.BytesIO(polyglot_png)
    ) as poly:
        poly.load()
        assert poly.format == "PNG"
        assert poly.size == orig.size
        assert poly.mode == orig.mode
        assert poly.tobytes() == orig.tobytes()
        assert POLYGLOT_KEYWORD in poly.info


def test_pack_and_extract_lossless_with_pillow_validation() -> None:
    cover_png = _make_gradient_png()
    html_app = (
        "<!DOCTYPE html>\n"
        '<html lang="tr">\n'
        "<head><meta charset=\"utf-8\"><title>Polyglot Test</title></head>\n"
        "<body>\n"
        "<h1>Merhaba Dünya! ğüşıöç ĞÜŞİÖÇ 🚀</h1>\n"
        "<script>\n"
        'const tricky = "</script><style>/* test */</style>";\n'
        'document.body.dataset.ready = "true";\n'
        "</script>\n"
        "</body>\n"
        "</html>\n"
    ).encode("utf-8")

    polyglot = pack_bytes(cover_png, html_app)

    # Strict Pillow validation & pixel equality
    _assert_valid_png_with_pillow(cover_png, polyglot)

    # Chunk layout: polyglot tEXt immediately precedes IEND
    chunks = parse_chunks(polyglot, verify_crc=True)
    assert chunks[-1].chunk_type == b"IEND"
    assert chunks[-2].chunk_type == b"tEXt"
    kw, payload = parse_text_chunk(chunks[-2])
    assert kw == POLYGLOT_KEYWORD
    # Bootstrap shell must be pure printable ASCII, ending with '<!--' to hide CRC+IEND
    assert payload.isascii()
    assert payload.endswith(b"<!--")
    assert b"document.open();document.write(h);document.close();" in payload

    # Lossless round-trip extraction
    extracted = extract_bytes(polyglot)
    assert extracted == html_app


def test_large_html_payload_several_hundred_kb() -> None:
    cover_png = _make_gradient_png(width=96, height=96, mode="RGB")
    repeated_block = "<p>Büyük Türkçe içerik: çğıöşü ÇĞİÖŞÜ — 0123456789</p>\n"
    large_html = (
        "<!DOCTYPE html><html><body>" + (repeated_block * 6000) + "</body></html>"
    ).encode("utf-8")
    assert len(large_html) > 350_000

    polyglot = pack_bytes(cover_png, large_html)
    _assert_valid_png_with_pillow(cover_png, polyglot)
    assert extract_bytes(polyglot) == large_html


def test_repacking_replaces_existing_polyglot_chunk() -> None:
    cover_png = _make_gradient_png()
    first = pack_bytes(cover_png, b"<html><body>v1</body></html>")
    second = pack_bytes(first, b"<html><body>v2</body></html>")

    _assert_valid_png_with_pillow(cover_png, second)
    assert extract_bytes(second) == b"<html><body>v2</body></html>"

    chunks = parse_chunks(second)
    polyglot_chunks = [
        c
        for c in chunks
        if c.chunk_type == b"tEXt" and parse_text_chunk(c)[0] == POLYGLOT_KEYWORD
    ]
    assert len(polyglot_chunks) == 1


def test_extract_from_plain_png_raises_not_found() -> None:
    cover_png = _make_gradient_png()
    with pytest.raises(PolyglotPayloadNotFoundError):
        extract_bytes(cover_png)


def test_pack_and_extract_reject_corrupt_or_non_png() -> None:
    with pytest.raises(PngFormatError):
        pack_bytes(b"not a png file", b"<h1>hi</h1>")

    with pytest.raises(PngFormatError):
        extract_bytes(b"not a png file")


def test_unwrap_rejects_corrupted_shell_or_base64() -> None:
    with pytest.raises(PolyglotError, match="bootstrap shell"):
        unwrap_html_payload(b"random text")

    valid_wrapped = wrap_html_payload(b"<h1>ok</h1>")
    assert unwrap_html_payload(valid_wrapped) == b"<h1>ok</h1>"

    # Corrupt one Base64 byte inside the shell
    marker = b'var p="'
    idx = valid_wrapped.index(marker) + len(marker)
    corrupted = valid_wrapped[:idx] + b"!!!" + valid_wrapped[idx + 3 :]
    with pytest.raises(PolyglotError, match="Corrupted Base64"):
        unwrap_html_payload(corrupted)


def test_inspect_png_reports_chunks_and_payload_stats() -> None:
    cover_png = _make_gradient_png(width=50, height=25, mode="RGBA")
    plain_info = inspect_png(cover_png)
    assert plain_info.width == 50
    assert plain_info.height == 25
    assert plain_info.has_polyglot_payload is False
    assert plain_info.payload_html_bytes is None

    html = "<!DOCTYPE html><h1>İnceleme</h1>".encode("utf-8")
    polyglot = pack_bytes(cover_png, html)
    poly_info = inspect_png(polyglot)
    assert poly_info.has_polyglot_payload is True
    assert poly_info.payload_html_bytes == len(html)
    assert poly_info.payload_chunk_bytes is not None
    assert poly_info.chunks[-1].chunk_type == "IEND"
    assert poly_info.chunks[-2].chunk_type == "tEXt"


def test_pack_file_and_extract_file_preserve_exact_bytes(tmp_path: Path) -> None:
    cover_path = tmp_path / "cover.png"
    html_path = tmp_path / "app.html"
    packed_path = tmp_path / "out" / "card.png"
    extracted_path = tmp_path / "out" / "extracted.html"

    cover_bytes = _make_gradient_png()
    # Include CRLF line endings and UTF-8 bytes to confirm byte-for-byte fidelity
    html_bytes = "<!DOCTYPE html>\r\n<p>Şifre &amp; Örnek</p>\r\n".encode("utf-8")

    cover_path.write_bytes(cover_bytes)
    html_path.write_bytes(html_bytes)

    pack_file(cover_path, html_path, packed_path)
    _assert_valid_png_with_pillow(cover_bytes, packed_path.read_bytes())

    extract_file(packed_path, extracted_path)
    assert extracted_path.read_bytes() == html_bytes


def test_pack_with_deflate_compression_reduces_size_and_extracts_losslessly() -> None:
    cover_png = _make_gradient_png()
    html_bytes = (
        "<!DOCTYPE html><html lang='tr'><head><meta charset='utf-8'></head><body>"
        + ("<p>Türkçe sıkıştırma testi: ğüşıöç ĞÜŞİÖÇ</p>\n" * 200)
        + "<script>console.log('ok');</script></body></html>"
    ).encode("utf-8")

    plain_poly = pack_bytes(cover_png, html_bytes, compress=False)
    compressed_poly = pack_bytes(cover_png, html_bytes, compress=True)

    _assert_valid_png_with_pillow(cover_png, compressed_poly)
    assert len(compressed_poly) < len(plain_poly) * 0.4
    assert extract_bytes(compressed_poly) == html_bytes

    info = inspect_png(compressed_poly)
    assert info.has_polyglot_payload is True
    assert info.compression == "deflate"
    assert info.payload_html_bytes == len(html_bytes)

    # Corrupted deflate payload must raise PolyglotError
    wrapped = wrap_html_payload(b"<h1>hello</h1>", compress=True)
    marker = b'var p="'
    idx = wrapped.index(marker) + len(marker)
    # Replace valid zlib Base64 with valid Base64 of invalid zlib bytes
    bad_deflate = wrapped[:idx] + b"AAAA" + wrapped[wrapped.index(b'";', idx) :]
    with pytest.raises(PolyglotError, match="Corrupted deflate"):
        unwrap_html_payload(bad_deflate)


def test_pack_with_strip_metadata_removes_ancillary_text_and_exif() -> None:
    cover_png = _make_gradient_png()
    chunks = parse_chunks(cover_png)
    chunks = insert_chunk_before_iend(chunks, make_text_chunk("Comment", "Secret camera note"))
    chunks = insert_chunk_before_iend(chunks, PngChunk.create(b"eXIf", b"Exif\x00\x00dummy"))
    chunks = insert_chunk_before_iend(chunks, PngChunk.create(b"tIME", b"\x07\xea\x01\x01\x00\x00\x00"))
    dirty_png = build_png(chunks)

    html = b"<!DOCTYPE html><h1>Stripped</h1>"
    packed = pack_bytes(dirty_png, html, strip_metadata=True)
    _assert_valid_png_with_pillow(cover_png, packed)

    packed_chunks = parse_chunks(packed)
    chunk_types = [c.chunk_type for c in packed_chunks]
    assert b"eXIf" not in chunk_types
    assert b"tIME" not in chunk_types
    # Only the polyglot tEXt chunk should remain
    text_chunks = [c for c in packed_chunks if c.chunk_type == b"tEXt"]
    assert len(text_chunks) == 1
    assert parse_text_chunk(text_chunks[0])[0] == POLYGLOT_KEYWORD
    assert extract_bytes(packed) == html


def test_verify_polyglot_reports_valid_and_invalid_states() -> None:
    cover_png = _make_gradient_png()
    html = b"<!DOCTYPE html><h1>Verified</h1>"

    for comp in (False, True):
        poly = pack_bytes(cover_png, html, compress=comp)
        result = verify_polyglot(poly)
        assert result.ok is True
        assert result.errors == []
        assert result.warnings == []
        assert result.inspection is not None
        assert result.inspection.compression == ("deflate" if comp else "none")

    # Plain PNG without payload fails verification
    plain_result = verify_polyglot(cover_png)
    assert plain_result.ok is False
    assert any("No polyglot tEXt chunk" in e for e in plain_result.errors)

    # Corrupted PNG fails verification
    bad_result = verify_polyglot(b"not a png")
    assert bad_result.ok is False
    assert any("Invalid PNG structure" in e for e in bad_result.errors)


def test_demo_polyglot_asset_is_valid_and_lossless() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    demo_png = repo_root / "examples" / "demo_polyglot.png"
    cover_png = repo_root / "examples" / "cover.png"
    card_html = repo_root / "examples" / "business_card.html"

    assert demo_png.exists() and cover_png.exists() and card_html.exists()

    demo_bytes = demo_png.read_bytes()
    _assert_valid_png_with_pillow(cover_png.read_bytes(), demo_bytes)

    result = verify_polyglot(demo_bytes)
    assert result.ok is True
    assert result.inspection is not None
    assert result.inspection.compression == "deflate"
    assert extract_bytes(demo_bytes) == card_html.read_bytes()


@pytest.mark.parametrize("compress", [False, True])
def test_pack_and_extract_with_aes256_gcm_password(compress: bool) -> None:
    cover_png = _make_gradient_png()
    secret_html = (
        "<!DOCTYPE html><meta charset='utf-8'><h1>Çok Gizli Türkçe Veri: ğüşıöç</h1>"
    ).encode("utf-8")

    locked = pack_bytes(cover_png, secret_html, compress=compress, password="gizli-parola")
    _assert_valid_png_with_pillow(cover_png, locked)

    # Extract without password must raise PolyglotPasswordRequiredError
    with pytest.raises(PolyglotPasswordRequiredError):
        extract_bytes(locked)

    # Wrong password must fail GCM authentication
    with pytest.raises(PolyglotError, match="Wrong password"):
        extract_bytes(locked, password="hatali-parola")

    # Right password restores exact bytes
    assert extract_bytes(locked, password="gizli-parola") == secret_html

    # Inspect works both with and without password
    info_locked = inspect_png(locked)
    assert info_locked.has_polyglot_payload is True
    assert info_locked.encrypted is True
    assert info_locked.payload_html_bytes is None
    assert info_locked.compression == ("deflate" if compress else "none")

    info_unlocked = inspect_png(locked, password="gizli-parola")
    assert info_unlocked.payload_html_bytes == len(secret_html)

    # Verify works without password (envelope check) and with password (full decryption)
    assert verify_polyglot(locked).ok is True
    assert verify_polyglot(locked, password="gizli-parola").ok is True
    assert verify_polyglot(locked, password="wrong").ok is False



