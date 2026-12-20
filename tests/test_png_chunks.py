"""Unit tests for polyglot_png.png_chunks."""

from __future__ import annotations

import io
import struct
import zlib

from PIL import Image
import pytest

from polyglot_png.png_chunks import (
    PNG_SIGNATURE,
    PngChunk,
    PngFormatError,
    build_png,
    calculate_crc,
    insert_chunk_before_iend,
    make_text_chunk,
    parse_chunks,
    parse_ihdr,
    parse_text_chunk,
    validate_signature,
)


def _make_sample_png(
    size: tuple[int, int] = (32, 24), mode: str = "RGBA", color: tuple[int, ...] = (12, 134, 210, 255)
) -> bytes:
    buf = io.BytesIO()
    img = Image.new(mode, size, color)
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_validate_signature_accepts_valid_png() -> None:
    raw = _make_sample_png()
    validate_signature(raw)


@pytest.mark.parametrize(
    "bad_data",
    [
        b"",
        b"\x89PNG",
        b"<html>not a png</html>",
        b"\xff\xd8\xff\xe0" + b"\x00" * 32,  # JPEG header
    ],
)
def test_validate_signature_rejects_invalid_data(bad_data: bytes) -> None:
    with pytest.raises(PngFormatError, match="Invalid PNG signature"):
        validate_signature(bad_data)


@pytest.mark.parametrize(
    ("mode", "color"),
    [
        ("RGB", (20, 40, 60)),
        ("RGBA", (20, 40, 60, 180)),
        ("L", 128),
    ],
)
def test_parse_and_build_roundtrip_is_byte_identical(mode: str, color: int | tuple[int, ...]) -> None:
    raw = _make_sample_png(size=(40, 30), mode=mode, color=color)  # type: ignore[arg-type]
    chunks = parse_chunks(raw, verify_crc=True)

    assert chunks[0].chunk_type == b"IHDR"
    assert chunks[-1].chunk_type == b"IEND"
    assert all(chunk.verify_crc() for chunk in chunks)

    rebuilt = build_png(chunks)
    assert rebuilt == raw


def test_calculate_crc_matches_png_iend_standard_value() -> None:
    # Standard PNG specification CRC-32 for empty IEND chunk is 0xAE426082
    assert calculate_crc(b"IEND", b"") == 0xAE426082
    assert calculate_crc(b"tEXt", b"k\x00v") == (zlib.crc32(b"tEXtk\x00v") & 0xFFFFFFFF)


def test_parse_chunks_detects_crc_mismatch() -> None:
    raw = bytearray(_make_sample_png())
    # Flip a bit inside the IHDR data payload (starts at byte 16)
    raw[18] ^= 0x01
    with pytest.raises(PngFormatError, match="CRC mismatch"):
        parse_chunks(bytes(raw), verify_crc=True)


def test_parse_chunks_detects_truncation_and_trailing_bytes() -> None:
    raw = _make_sample_png()
    with pytest.raises(PngFormatError, match="Truncated"):
        parse_chunks(raw[:-5])

    with pytest.raises(PngFormatError, match="trailing byte"):
        parse_chunks(raw + b"extra")


def test_parse_chunks_rejects_missing_iend_and_bad_start_chunk() -> None:
    raw = _make_sample_png()
    # Strip the 12-byte IEND chunk
    without_iend = raw[:-12]
    with pytest.raises(PngFormatError, match="missing required IEND"):
        parse_chunks(without_iend)

    # Start with tEXt instead of IHDR
    text_chunk = make_text_chunk("Note", "hello")
    iend = PngChunk.create(b"IEND", b"")
    bad_png = PNG_SIGNATURE + text_chunk.to_bytes() + iend.to_bytes()
    with pytest.raises(PngFormatError, match="must start with an IHDR"):
        parse_chunks(bad_png)


def test_insert_chunk_before_iend_always_places_iend_last() -> None:
    raw = _make_sample_png()
    chunks = parse_chunks(raw)

    custom = make_text_chunk("Author", "PolyglotTest")
    updated = insert_chunk_before_iend(chunks, custom)

    assert updated[-2].chunk_type == b"tEXt"
    assert updated[-1].chunk_type == b"IEND"
    assert updated[-1].length == 0
    assert updated[-2].verify_crc()

    # Even if IEND was misplaced in the input sequence, build_png puts it at the end
    misplaced = [chunks[0], PngChunk.create(b"IEND", b""), *chunks[1:-1], custom]
    rebuilt = build_png(misplaced)
    reparsed = parse_chunks(rebuilt)
    assert reparsed[-1].chunk_type == b"IEND"
    assert reparsed[-2].chunk_type == b"tEXt"

    # Pillow must accept the rebuilt image
    with Image.open(io.BytesIO(rebuilt)) as img:
        img.verify()


def test_insert_chunk_before_iend_rejects_boundary_chunks() -> None:
    chunks = parse_chunks(_make_sample_png())
    with pytest.raises(ValueError):
        insert_chunk_before_iend(chunks, PngChunk.create(b"IEND", b""))
    with pytest.raises(ValueError):
        insert_chunk_before_iend(chunks, chunks[0])


def test_make_and_parse_text_chunk_validation() -> None:
    chunk = make_text_chunk("polyglot-png", b"ascii-payload")
    assert chunk.chunk_type == b"tEXt"
    assert chunk.verify_crc()
    assert parse_text_chunk(chunk) == ("polyglot-png", b"ascii-payload")

    with pytest.raises(ValueError):
        make_text_chunk("", "empty keyword")
    with pytest.raises(ValueError):
        make_text_chunk(" leading", "bad")
    with pytest.raises(ValueError):
        make_text_chunk("double  space", "bad")
    with pytest.raises(ValueError):
        make_text_chunk("a" * 80, "too long")
    with pytest.raises(ValueError):
        make_text_chunk("valid", b"no\x00nul")


def test_parse_ihdr_extracts_dimensions() -> None:
    raw = _make_sample_png(size=(64, 48), mode="RGB", color=(10, 20, 30))
    chunks = parse_chunks(raw)
    ihdr = parse_ihdr(chunks[0])
    assert ihdr["width"] == 64
    assert ihdr["height"] == 48
    assert ihdr["bit_depth"] == 8
    assert ihdr["color_type"] == 2
    assert ihdr["color_type_name"] == "RGB"

    # Non-13-byte IHDR should raise PngFormatError
    bad_ihdr = PngChunk.create(b"IHDR", struct.pack(">II", 1, 1))
    with pytest.raises(PngFormatError):
        parse_ihdr(bad_ihdr)
