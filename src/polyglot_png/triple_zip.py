"""Experimental Triple Polyglot builder: valid PNG + live HTML + valid ZIP archive."""

from __future__ import annotations

import io
import struct
from typing import Mapping
import zipfile

ZIP_LOCAL_HEADER_SIG: bytes = b"PK\x03\x04"
_ZIP_CD_HEADER_SIG: bytes = b"PK\x01\x02"
_ZIP_EOCD_SIG: bytes = b"PK\x05\x06"


def _find_eocd(data: bytes) -> int:
    """Locate the ZIP End-of-Central-Directory record offset."""
    search_start = max(0, len(data) - 65557)
    idx = data.rfind(_ZIP_EOCD_SIG, search_start)
    if idx == -1 or idx + 22 > len(data):
        raise ValueError("Invalid ZIP buffer: End-of-Central-Directory record not found.")
    return idx


def _adjust_zip_offsets(zip_bytes: bytes, delta: int) -> bytes:
    """Shift all Central Directory and EOCD offsets by `delta` so the ZIP is valid after a PNG prefix."""
    buf = bytearray(zip_bytes)
    eocd_pos = _find_eocd(zip_bytes)

    # EOCD layout: sig(4) disk(2) cd_disk(2) entries_disk(2) entries_total(2) cd_size(4) cd_offset(4) comment_len(2)
    total_entries, cd_size, cd_offset = struct.unpack_from("<HII", buf, eocd_pos + 10)
    pos = cd_offset
    for _ in range(total_entries):
        if buf[pos : pos + 4] != _ZIP_CD_HEADER_SIG:
            raise ValueError(f"Corrupted ZIP Central Directory header at offset {pos}.")
        fname_len, extra_len, comment_len = struct.unpack_from("<HHH", buf, pos + 28)
        (local_header_offset,) = struct.unpack_from("<I", buf, pos + 42)
        struct.pack_into("<I", buf, pos + 42, local_header_offset + delta)
        pos += 46 + fname_len + extra_len + comment_len

    struct.pack_into("<I", buf, eocd_pos + 16, cd_offset + delta)
    return bytes(buf)


def build_zip_bytes(files: Mapping[str, bytes]) -> bytes:
    """Create a compressed in-memory ZIP archive from `{arcname: raw_bytes}`."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for arcname, content in files.items():
            zf.writestr(arcname, content)
    return buf.getvalue()


def append_zip_polyglot(
    png_bytes: bytes,
    files: Mapping[str, bytes],
) -> bytes:
    """Append an offset-adjusted ZIP archive after PNG IEND to form a PNG+HTML+ZIP triple polyglot."""
    raw_zip = build_zip_bytes(files)
    adjusted_zip = _adjust_zip_offsets(raw_zip, delta=len(png_bytes))
    return png_bytes + adjusted_zip


def inspect_trailing_zip(data: bytes) -> list[str] | None:
    """If `data` contains a valid trailing ZIP archive, return its member filenames; else None."""
    if _ZIP_EOCD_SIG not in data:
        return None
    try:
        with zipfile.ZipFile(io.BytesIO(data), mode="r") as zf:
            if zf.testzip() is not None:
                return None
            return zf.namelist()
    except zipfile.BadZipFile:
        return None
