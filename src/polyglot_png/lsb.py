"""Pure-stdlib PNG pixel-level LSB steganography (RGB/RGBA, 8-bit non-interlaced)."""

from __future__ import annotations

import struct
import zlib

from .png_chunks import (
    PngChunk,
    PngFormatError,
    build_png,
    parse_chunks,
    parse_ihdr,
)

LSB_MAGIC: bytes = b"PGLS"


class LsbError(ValueError):
    """Raised when LSB steganography embedding or extraction fails."""


def _paeth_predictor(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def _unfilter_scanlines(raw: bytes, width: int, height: int, bpp: int) -> bytearray:
    """Reconstruct raw pixel rows (without filter bytes) from decompressed IDAT bytes."""
    stride = width * bpp
    expected_len = height * (stride + 1)
    if len(raw) != expected_len:
        raise LsbError(
            f"Unexpected decompressed IDAT length {len(raw)} (expected {expected_len})."
        )

    pixels = bytearray(height * stride)
    prev_row = bytearray(stride)

    for y in range(height):
        row_start = y * (stride + 1)
        ftype = raw[row_start]
        src = raw[row_start + 1 : row_start + 1 + stride]
        dst = bytearray(stride)

        if ftype == 0:  # None
            dst[:] = src
        elif ftype == 1:  # Sub
            for i in range(stride):
                left = dst[i - bpp] if i >= bpp else 0
                dst[i] = (src[i] + left) & 0xFF
        elif ftype == 2:  # Up
            for i in range(stride):
                dst[i] = (src[i] + prev_row[i]) & 0xFF
        elif ftype == 3:  # Average
            for i in range(stride):
                left = dst[i - bpp] if i >= bpp else 0
                up = prev_row[i]
                dst[i] = (src[i] + ((left + up) >> 1)) & 0xFF
        elif ftype == 4:  # Paeth
            for i in range(stride):
                left = dst[i - bpp] if i >= bpp else 0
                up = prev_row[i]
                up_left = prev_row[i - bpp] if i >= bpp else 0
                dst[i] = (src[i] + _paeth_predictor(left, up, up_left)) & 0xFF
        else:
            raise LsbError(f"Unsupported PNG scanline filter type: {ftype}.")

        pixels[y * stride : (y + 1) * stride] = dst
        prev_row = dst

    return pixels


def _encode_scanlines_none(pixels: bytearray, width: int, height: int, bpp: int) -> bytes:
    """Wrap raw pixel rows with PNG filter byte 0 (None)."""
    stride = width * bpp
    out = bytearray(height * (stride + 1))
    for y in range(height):
        out_pos = y * (stride + 1)
        out[out_pos] = 0
        out[out_pos + 1 : out_pos + 1 + stride] = pixels[y * stride : (y + 1) * stride]
    return bytes(out)


def _decode_rgb_or_rgba(png_data: bytes) -> tuple[list[PngChunk], int, int, int, bytearray]:
    chunks = parse_chunks(png_data, verify_crc=True, allow_trailing_zip=True)
    ihdr = parse_ihdr(chunks[0])
    width = int(ihdr["width"])
    height = int(ihdr["height"])
    bit_depth = int(ihdr["bit_depth"])
    color_type = int(ihdr["color_type"])
    interlace = int(ihdr["interlace"])

    if bit_depth != 8 or color_type not in (2, 6) or interlace != 0:
        raise LsbError(
            "LSB steganography supports 8-bit non-interlaced RGB (color_type=2) "
            f"and RGBA (color_type=6) PNGs; got bit_depth={bit_depth}, "
            f"color_type={color_type}, interlace={interlace}."
        )

    bpp = 3 if color_type == 2 else 4
    idat_joined = b"".join(c.data for c in chunks if c.chunk_type == b"IDAT")
    try:
        raw = zlib.decompress(idat_joined)
    except zlib.error as exc:
        raise PngFormatError(f"Failed to decompress IDAT stream: {exc}") from exc

    pixels = _unfilter_scanlines(raw, width, height, bpp)
    return chunks, width, height, bpp, pixels


def embed_lsb(png_data: bytes, payload: bytes | str) -> bytes:
    """Embed a hidden payload into RGB pixel LSBs (survives tEXt/EXIF chunk stripping)."""
    raw_payload = payload.encode("utf-8") if isinstance(payload, str) else bytes(payload)
    chunks, width, height, bpp, pixels = _decode_rgb_or_rgba(png_data)

    # Frame: magic(4) + length(4) + crc32(4) + payload
    crc = zlib.crc32(raw_payload) & 0xFFFFFFFF
    frame = LSB_MAGIC + struct.pack(">II", len(raw_payload), crc) + raw_payload
    total_bits = len(frame) * 8

    # Use only R, G, B channels (3 bits per pixel), keeping Alpha channel untouched on RGBA
    capacity_bits = width * height * 3
    if total_bits > capacity_bits:
        max_bytes = (capacity_bits // 8) - 12
        raise LsbError(
            f"LSB payload ({len(raw_payload)} bytes) exceeds image capacity ({max(0, max_bytes)} bytes)."
        )

    bit_idx = 0
    pixel_count = width * height
    for p in range(pixel_count):
        base = p * bpp
        for ch in range(3):
            if bit_idx >= total_bits:
                break
            byte_val = frame[bit_idx >> 3]
            bit = (byte_val >> (7 - (bit_idx & 7))) & 1
            pixels[base + ch] = (pixels[base + ch] & 0xFE) | bit
            bit_idx += 1
        if bit_idx >= total_bits:
            break

    compressed_idat = zlib.compress(_encode_scanlines_none(pixels, width, height, bpp), level=6)
    new_idat = PngChunk.create(b"IDAT", compressed_idat)

    # Replace existing IDAT chunk(s) in place while preserving all other chunks (including tEXt)
    rebuilt_chunks: list[PngChunk] = []
    inserted_idat = False
    for chunk in chunks:
        if chunk.chunk_type == b"IDAT":
            if not inserted_idat:
                rebuilt_chunks.append(new_idat)
                inserted_idat = True
            continue
        rebuilt_chunks.append(chunk)

    return build_png(rebuilt_chunks)


def extract_lsb(png_data: bytes) -> bytes:
    """Extract and CRC-verify a hidden LSB payload from RGB pixel bits."""
    _, width, height, bpp, pixels = _decode_rgb_or_rgba(png_data)
    capacity_bits = width * height * 3
    if capacity_bits < 12 * 8:
        raise LsbError("Image is too small to contain an LSB payload.")

    def _read_bytes(start_byte: int, count: int) -> bytes:
        out = bytearray(count)
        start_bit = start_byte * 8
        for i in range(count):
            val = 0
            for b in range(8):
                bit_pos = start_bit + i * 8 + b
                pixel_idx = bit_pos // 3
                ch = bit_pos % 3
                bit = pixels[pixel_idx * bpp + ch] & 1
                val = (val << 1) | bit
            out[i] = val
        return bytes(out)

    header = _read_bytes(0, 12)
    if header[:4] != LSB_MAGIC:
        raise LsbError("No LSB steganography payload found (missing PGLS header).")
    length, expected_crc = struct.unpack(">II", header[4:12])
    if (12 + length) * 8 > capacity_bits:
        raise LsbError(f"Invalid or corrupted LSB payload length ({length} bytes).")

    payload = _read_bytes(12, length)
    actual_crc = zlib.crc32(payload) & 0xFFFFFFFF
    if actual_crc != expected_crc:
        raise LsbError(
            f"LSB payload CRC mismatch (stored=0x{expected_crc:08X}, actual=0x{actual_crc:08X})."
        )
    return payload
