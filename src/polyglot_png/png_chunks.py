"""Low-level binary PNG chunk parser, writer, and CRC-32 calculator."""

from __future__ import annotations

from dataclasses import dataclass
import struct
from typing import Sequence
import zlib

PNG_SIGNATURE: bytes = b"\x89PNG\r\n\x1a\n"
MAX_CHUNK_LENGTH: int = 0x7FFFFFFF

_COLOR_TYPES: dict[int, str] = {
    0: "Grayscale",
    2: "RGB",
    3: "Indexed",
    4: "Grayscale+Alpha",
    6: "RGBA",
}


class PngFormatError(ValueError):
    """Raised when binary data does not conform to the PNG format."""


def calculate_crc(chunk_type: bytes, data: bytes) -> int:
    """Calculate the unsigned 32-bit CRC-32 for a PNG chunk (type + data)."""
    crc = zlib.crc32(chunk_type)
    crc = zlib.crc32(data, crc)
    return crc & 0xFFFFFFFF


def validate_chunk_type(chunk_type: bytes) -> None:
    """Validate that a PNG chunk type consists of 4 ASCII letters."""
    if not isinstance(chunk_type, bytes) or len(chunk_type) != 4:
        raise PngFormatError(f"Chunk type must be exactly 4 bytes, got {chunk_type!r}.")
    for byte in chunk_type:
        if not (65 <= byte <= 90 or 97 <= byte <= 122):
            raise PngFormatError(
                f"Chunk type must contain only ASCII letters, got {chunk_type!r}."
            )


def validate_signature(raw: bytes) -> None:
    """Validate the 8-byte PNG file signature."""
    if len(raw) < len(PNG_SIGNATURE) or raw[: len(PNG_SIGNATURE)] != PNG_SIGNATURE:
        raise PngFormatError("Invalid PNG signature.")


@dataclass(frozen=True, slots=True)
class PngChunk:
    """Represents a single PNG chunk."""

    chunk_type: bytes
    data: bytes
    crc: int

    def __post_init__(self) -> None:
        validate_chunk_type(self.chunk_type)
        if not isinstance(self.data, bytes):
            raise PngFormatError("Chunk data must be bytes.")
        if len(self.data) > MAX_CHUNK_LENGTH:
            raise PngFormatError(
                f"Chunk data length {len(self.data)} exceeds PNG limit {MAX_CHUNK_LENGTH}."
            )
        if not (0 <= self.crc <= 0xFFFFFFFF):
            raise PngFormatError(f"CRC must be an unsigned 32-bit integer, got {self.crc}.")

    @classmethod
    def create(cls, chunk_type: bytes, data: bytes) -> PngChunk:
        """Create a PNG chunk and automatically compute its CRC-32."""
        validate_chunk_type(chunk_type)
        crc = calculate_crc(chunk_type, data)
        return cls(chunk_type=chunk_type, data=data, crc=crc)

    @property
    def type_name(self) -> str:
        """Return the 4-character ASCII chunk type name."""
        return self.chunk_type.decode("ascii")

    @property
    def length(self) -> int:
        """Return the byte length of the chunk data payload."""
        return len(self.data)

    def verify_crc(self) -> bool:
        """Return True if the stored CRC matches the calculated CRC-32."""
        return self.crc == calculate_crc(self.chunk_type, self.data)

    def to_bytes(self) -> bytes:
        """Serialize the chunk into its binary PNG representation."""
        return (
            struct.pack(">I", len(self.data))
            + self.chunk_type
            + self.data
            + struct.pack(">I", self.crc)
        )


def parse_chunks(
    raw: bytes, *, verify_crc: bool = True, allow_trailing_zip: bool = False
) -> list[PngChunk]:
    """Parse a binary PNG stream into a validated list of PngChunk objects."""
    validate_signature(raw)

    chunks: list[PngChunk] = []
    offset = len(PNG_SIGNATURE)
    total_len = len(raw)
    found_iend = False

    while offset < total_len:
        if offset + 8 > total_len:
            raise PngFormatError(f"Truncated chunk header at byte offset {offset}.")

        (length,) = struct.unpack_from(">I", raw, offset)
        if length > MAX_CHUNK_LENGTH:
            raise PngFormatError(
                f"Invalid chunk length {length} at byte offset {offset}."
            )

        chunk_type = raw[offset + 4 : offset + 8]
        validate_chunk_type(chunk_type)

        data_start = offset + 8
        data_end = data_start + length
        crc_end = data_end + 4

        if crc_end > total_len:
            raise PngFormatError(
                f"Truncated {chunk_type.decode('ascii')} chunk at byte offset {offset}: "
                f"expected {length} data bytes plus 4 CRC bytes."
            )

        data = raw[data_start:data_end]
        (stored_crc,) = struct.unpack_from(">I", raw, data_end)

        if verify_crc:
            expected_crc = calculate_crc(chunk_type, data)
            if stored_crc != expected_crc:
                raise PngFormatError(
                    f"CRC mismatch in {chunk_type.decode('ascii')} chunk at offset {offset}: "
                    f"stored=0x{stored_crc:08X}, expected=0x{expected_crc:08X}."
                )

        chunks.append(PngChunk(chunk_type=chunk_type, data=data, crc=stored_crc))
        offset = crc_end

        if chunk_type == b"IEND":
            if length != 0:
                raise PngFormatError(f"IEND chunk must have length 0, got {length}.")
            if offset != total_len:
                trailing = raw[offset:]
                if not (allow_trailing_zip and trailing.startswith(b"PK\x03\x04")):
                    raise PngFormatError(
                        f"Unexpected {total_len - offset} trailing byte(s) after IEND chunk."
                    )
            found_iend = True
            break

    if not chunks:
        raise PngFormatError("PNG contains no chunks.")
    if chunks[0].chunk_type != b"IHDR":
        raise PngFormatError(
            f"PNG must start with an IHDR chunk, found {chunks[0].type_name}."
        )
    if not found_iend:
        raise PngFormatError("PNG is missing required IEND chunk.")

    return chunks


def build_png(chunks: Sequence[PngChunk]) -> bytes:
    """Serialize PNG chunks to bytes, recalculating CRCs and placing IEND last."""
    if not chunks:
        raise PngFormatError("Cannot build PNG from an empty chunk list.")

    body_chunks: list[PngChunk] = []
    for chunk in chunks:
        if chunk.chunk_type == b"IEND":
            if chunk.length != 0:
                raise PngFormatError(
                    f"IEND chunk must have empty data, got {chunk.length} bytes."
                )
            continue
        body_chunks.append(PngChunk.create(chunk.chunk_type, chunk.data))

    if not body_chunks or body_chunks[0].chunk_type != b"IHDR":
        raise PngFormatError("PNG must begin with an IHDR chunk.")

    iend_chunk = PngChunk.create(b"IEND", b"")
    parts = [PNG_SIGNATURE, *(c.to_bytes() for c in body_chunks), iend_chunk.to_bytes()]
    return b"".join(parts)


def insert_chunk_before_iend(
    chunks: Sequence[PngChunk], new_chunk: PngChunk
) -> list[PngChunk]:
    """Return a new chunk list with `new_chunk` inserted immediately before IEND."""
    if new_chunk.chunk_type in (b"IHDR", b"IEND"):
        raise ValueError(
            f"Cannot insert critical boundary chunk {new_chunk.type_name} before IEND."
        )

    body_chunks: list[PngChunk] = []
    for chunk in chunks:
        if chunk.chunk_type == b"IEND":
            if chunk.length != 0:
                raise PngFormatError(
                    f"IEND chunk must have empty data, got {chunk.length} bytes."
                )
            continue
        body_chunks.append(chunk)

    if not body_chunks or body_chunks[0].chunk_type != b"IHDR":
        raise PngFormatError("Chunk list must begin with an IHDR chunk.")

    validated_new = PngChunk.create(new_chunk.chunk_type, new_chunk.data)
    return [*body_chunks, validated_new, PngChunk.create(b"IEND", b"")]


STRIPPABLE_METADATA_CHUNKS: frozenset[bytes] = frozenset(
    {b"tEXt", b"zTXt", b"iTXt", b"eXIf", b"tIME"}
)


def strip_metadata_chunks(
    chunks: Sequence[PngChunk],
    *,
    remove_types: frozenset[bytes] = STRIPPABLE_METADATA_CHUNKS,
) -> list[PngChunk]:
    """Remove non-visual metadata chunks (EXIF, timestamps, text) while keeping pixels intact."""
    return [chunk for chunk in chunks if chunk.chunk_type not in remove_types]


def _validate_text_keyword(keyword: str) -> bytes:
    try:
        kw_bytes = keyword.encode("latin-1")
    except UnicodeEncodeError as exc:
        raise ValueError("tEXt keyword must be encodable in Latin-1.") from exc

    if not (1 <= len(kw_bytes) <= 79):
        raise ValueError("tEXt keyword length must be between 1 and 79 bytes.")
    if kw_bytes.startswith(b" ") or kw_bytes.endswith(b" ") or b"  " in kw_bytes:
        raise ValueError(
            "tEXt keyword must not have leading, trailing, or consecutive spaces."
        )
    for byte in kw_bytes:
        if not (0x20 <= byte <= 0x7E or 0xA1 <= byte <= 0xFF):
            raise ValueError(
                f"tEXt keyword contains invalid PNG character byte 0x{byte:02X}."
            )
    return kw_bytes


def make_text_chunk(keyword: str, text: str | bytes) -> PngChunk:
    """Build a spec-compliant PNG tEXt chunk with a calculated CRC-32."""
    kw_bytes = _validate_text_keyword(keyword)
    if isinstance(text, str):
        try:
            text_bytes = text.encode("latin-1")
        except UnicodeEncodeError as exc:
            raise ValueError("tEXt string payload must be encodable in Latin-1.") from exc
    else:
        text_bytes = bytes(text)

    if b"\x00" in text_bytes:
        raise ValueError("tEXt chunk payload must not contain NUL bytes.")

    return PngChunk.create(b"tEXt", kw_bytes + b"\x00" + text_bytes)


def parse_text_chunk(chunk: PngChunk) -> tuple[str, bytes]:
    """Parse a PNG tEXt chunk into (keyword, raw_text_bytes)."""
    if chunk.chunk_type != b"tEXt":
        raise PngFormatError(f"Expected tEXt chunk, got {chunk.type_name}.")
    sep = chunk.data.find(b"\x00")
    if sep <= 0:
        raise PngFormatError("Malformed tEXt chunk: missing keyword NUL separator.")
    keyword = chunk.data[:sep].decode("latin-1")
    text_bytes = chunk.data[sep + 1 :]
    return keyword, text_bytes


def parse_ihdr(chunk: PngChunk) -> dict[str, int | str]:
    """Parse an IHDR chunk into image metadata fields."""
    if chunk.chunk_type != b"IHDR" or chunk.length != 13:
        raise PngFormatError(
            f"Invalid IHDR chunk (type={chunk.type_name}, length={chunk.length})."
        )
    width, height, bit_depth, color_type, compression, filter_method, interlace = (
        struct.unpack(">IIBBBBB", chunk.data)
    )
    return {
        "width": width,
        "height": height,
        "bit_depth": bit_depth,
        "color_type": color_type,
        "color_type_name": _COLOR_TYPES.get(color_type, f"Unknown({color_type})"),
        "compression": compression,
        "filter_method": filter_method,
        "interlace": interlace,
    }
