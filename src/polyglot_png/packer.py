"""HTML polyglot wrapper, injector, extractor, inspector, and verifier."""

from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
import hashlib
import hmac
import json
from pathlib import Path
from typing import Mapping
import zlib

from .crypto import DecryptionError, decrypt_envelope, encrypt_envelope
from .lsb import embed_lsb
from .png_chunks import (
    PngChunk,
    PngFormatError,
    build_png,
    insert_chunk_before_iend,
    make_text_chunk,
    parse_chunks,
    parse_ihdr,
    parse_text_chunk,
    strip_metadata_chunks,
)
from .triple_zip import append_zip_polyglot, inspect_trailing_zip

POLYGLOT_KEYWORD: str = "polyglot-png"
POLYGLOT_META_KEYWORD: str = "polyglot-meta"

# Pure-ASCII HTML5 polyglot bootstrap shell:
_SHELL_PREFIX: bytes = (
    "-->\"'></title></textarea></style></xmp></noscript></iframe></script>"
    "<style>html{visibility:hidden!important}</style>"
    "<script>(function(){"
    'var p="'
).encode("ascii")

_SHELL_SUFFIX: bytes = (
    '";'
    "function b(){"
    "var s=atob(p),a=new Uint8Array(s.length);"
    "for(var i=0;i<s.length;i++)a[i]=s.charCodeAt(i);"
    'var h=new TextDecoder("utf-8").decode(a);'
    "document.open();document.write(h);document.close();"
    "}"
    "if(document.body){"
    "while(document.body.firstChild)document.body.removeChild(document.body.firstChild);"
    "}"
    'if(document.readyState==="loading"){'
    'document.addEventListener("DOMContentLoaded",b,{once:true});'
    "}else{setTimeout(b,0);}"
    "})();</script><!--"
).encode("ascii")

_SHELL_DEFLATE_SUFFIX: bytes = (
    '";'
    "function b(){"
    "var s=atob(p),a=new Uint8Array(s.length);"
    "for(var i=0;i<s.length;i++)a[i]=s.charCodeAt(i);"
    'new Response(new Blob([a]).stream().pipeThrough(new DecompressionStream("deflate")))'
    ".text().then(function(h){"
    "document.open();document.write(h);document.close();"
    "});"
    "}"
    "if(document.body){"
    "while(document.body.firstChild)document.body.removeChild(document.body.firstChild);"
    "}"
    'if(document.readyState==="loading"){'
    'document.addEventListener("DOMContentLoaded",b,{once:true});'
    "}else{setTimeout(b,0);}"
    "})();</script><!--"
).encode("ascii")

_SHELL_ENCRYPTED_SUFFIX: bytes = (
    '";'
    "function b(){"
    'var st=document.querySelectorAll("style");for(var k=0;k<st.length;k++)st[k].remove();'
    'document.documentElement.style.visibility="visible";'
    'document.head.innerHTML="<meta charset=utf-8><meta name=viewport content=width=device-width,initial-scale=1>'
    "<title>polyglot-png \\u2014 Kilitli Uygulama</title>"
    "<style>*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;"
    "padding:20px;background:#070b14;color:#f8fafc;font-family:system-ui,-apple-system,sans-serif}"
    "form{width:100%;max-width:380px;background:#0f172a;border:1px solid rgba(56,189,248,.3);"
    "border-radius:18px;padding:24px;box-shadow:0 24px 60px rgba(0,0,0,.5)}"
    "h1{margin:0 0 6px;font-size:19px}p{margin:0 0 16px;font-size:13px;color:#94a3b8}"
    "input{width:100%;padding:11px 12px;border-radius:10px;border:1px solid rgba(148,163,184,.3);"
    "background:#080d1a;color:#f8fafc;font-size:14px;margin-bottom:12px}"
    "button{width:100%;padding:11px;border:none;border-radius:10px;font-weight:700;font-size:14px;"
    "background:linear-gradient(135deg,#38bdf8,#a855f7);color:#fff;cursor:pointer}"
    '#e{margin-top:10px;min-height:18px;font-size:12px;color:#fda4af}</style>";'
    'document.body.innerHTML="<form id=f><h1>\\uD83D\\uDD12 Kilitli Polyglot PNG</h1>'
    "<p>Bu g\\u00f6rselin i\\u00e7indeki uygulama AES-256-GCM ile \\u015fifrelenmi\\u015ftir.</p>"
    "<input id=w type=password placeholder=Parola... autocomplete=off autofocus required>"
    '<button type=submit>Kilidi A\\u00e7</button><div id=e></div></form>";'
    'document.getElementById("f").addEventListener("submit",async function(ev){'
    "ev.preventDefault();"
    'var e=document.getElementById("e"),pw=document.getElementById("w").value;'
    'e.textContent="\\u00c7\\u00f6z\\u00fcl\\u00fcyor...";'
    "try{"
    "var s=atob(p),r=new Uint8Array(s.length);"
    "for(var i=0;i<s.length;i++)r[i]=s.charCodeAt(i);"
    "var ad=r.slice(0,2),fl=r[1],sa=r.slice(2,18),iv=r.slice(18,30),ct=r.slice(30);"
    'var bk=await crypto.subtle.importKey("raw",new TextEncoder().encode(pw),"PBKDF2",false,["deriveKey"]);'
    'var ky=await crypto.subtle.deriveKey({name:"PBKDF2",salt:sa,iterations:150000,hash:"SHA-256"},'
    'bk,{name:"AES-GCM",length:256},false,["decrypt"]);'
    'var pt=new Uint8Array(await crypto.subtle.decrypt({name:"AES-GCM",iv:iv,additionalData:ad},ky,ct));'
    "var h=(fl&1)?await new Response(new Blob([pt]).stream().pipeThrough("
    'new DecompressionStream("deflate"))).text():new TextDecoder("utf-8").decode(pt);'
    "document.open();document.write(h);document.close();"
    '}catch(_){e.textContent="Parola hatal\\u0131 veya veri bozulmu\\u015f.";}'
    "});"
    "}"
    "if(document.body){"
    "while(document.body.firstChild)document.body.removeChild(document.body.firstChild);"
    "}"
    'if(document.readyState==="loading"){'
    'document.addEventListener("DOMContentLoaded",b,{once:true});'
    "}else{setTimeout(b,0);}"
    "})();</script><!--"
).encode("ascii")


class PolyglotError(ValueError):
    """Base error for polyglot packing and extraction failures."""


class PolyglotPayloadNotFoundError(PolyglotError):
    """Raised when a PNG file does not contain an embedded polyglot HTML payload."""


class PolyglotPasswordRequiredError(PolyglotError):
    """Raised when an encrypted polyglot PNG is extracted without a password."""


@dataclass(frozen=True, slots=True)
class ChunkSummary:
    """Human-readable summary of a single PNG chunk."""

    index: int
    chunk_type: str
    length: int
    crc: int
    detail: str = ""


@dataclass(frozen=True, slots=True)
class PngInspection:
    """Structured inspection result for a PNG or polyglot PNG."""

    total_bytes: int
    width: int
    height: int
    bit_depth: int
    color_type: int
    color_type_name: str
    chunks: list[ChunkSummary]
    has_polyglot_payload: bool
    payload_chunk_bytes: int | None
    payload_html_bytes: int | None
    compression: str | None = None
    encrypted: bool = False
    metadata: dict[str, str] | None = None
    sha256_verified: bool | None = None
    signature_verified: bool | None = None
    zip_entries: list[str] | None = None


@dataclass(frozen=True, slots=True)
class VerificationResult:
    """Result of verifying a polyglot PNG file's structural and payload integrity."""

    ok: bool
    errors: list[str]
    warnings: list[str]
    inspection: PngInspection | None = None


def wrap_html_payload(
    html_payload: bytes | str,
    *,
    compress: bool = False,
    password: str | None = None,
) -> bytes:
    """Wrap raw HTML bytes in an ASCII-safe browser bootstrap shell (plain, deflate, or AES-256-GCM)."""
    raw_html = (
        html_payload.encode("utf-8") if isinstance(html_payload, str) else bytes(html_payload)
    )
    if password is not None:
        inner = zlib.compress(raw_html, level=9) if compress else raw_html
        envelope = encrypt_envelope(inner, password, compressed=compress)
        encoded_b64 = base64.b64encode(envelope)
        return _SHELL_PREFIX + encoded_b64 + _SHELL_ENCRYPTED_SUFFIX

    if compress:
        compressed = zlib.compress(raw_html, level=9)
        encoded_b64 = base64.b64encode(compressed)
        return _SHELL_PREFIX + encoded_b64 + _SHELL_DEFLATE_SUFFIX

    encoded_b64 = base64.b64encode(raw_html)
    return _SHELL_PREFIX + encoded_b64 + _SHELL_SUFFIX


def is_encrypted_wrapped_payload(wrapped: bytes) -> bool:
    """Return True if a wrapped polyglot shell uses AES-256-GCM encryption."""
    return wrapped.startswith(_SHELL_PREFIX) and wrapped.endswith(_SHELL_ENCRYPTED_SUFFIX)


def unwrap_html_payload_with_meta(
    wrapped: bytes, *, password: str | None = None
) -> tuple[bytes, str, bool]:
    """Recover original HTML bytes, compression mode ('none'|'deflate'), and encrypted flag."""
    if wrapped.startswith(_SHELL_PREFIX) and wrapped.endswith(_SHELL_SUFFIX):
        b64_payload = wrapped[len(_SHELL_PREFIX) : len(wrapped) - len(_SHELL_SUFFIX)]
        try:
            return base64.b64decode(b64_payload, validate=True), "none", False
        except (binascii.Error, ValueError) as exc:
            raise PolyglotError("Corrupted Base64 payload inside polyglot chunk.") from exc

    if wrapped.startswith(_SHELL_PREFIX) and wrapped.endswith(_SHELL_DEFLATE_SUFFIX):
        b64_payload = wrapped[
            len(_SHELL_PREFIX) : len(wrapped) - len(_SHELL_DEFLATE_SUFFIX)
        ]
        try:
            compressed = base64.b64decode(b64_payload, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise PolyglotError("Corrupted Base64 payload inside polyglot chunk.") from exc
        try:
            return zlib.decompress(compressed), "deflate", False
        except zlib.error as exc:
            raise PolyglotError(
                "Corrupted deflate-compressed payload inside polyglot chunk."
            ) from exc

    if wrapped.startswith(_SHELL_PREFIX) and wrapped.endswith(_SHELL_ENCRYPTED_SUFFIX):
        b64_payload = wrapped[
            len(_SHELL_PREFIX) : len(wrapped) - len(_SHELL_ENCRYPTED_SUFFIX)
        ]
        try:
            envelope = base64.b64decode(b64_payload, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise PolyglotError("Corrupted Base64 payload inside encrypted polyglot chunk.") from exc
        if password is None:
            raise PolyglotPasswordRequiredError(
                "This polyglot PNG is AES-256-GCM encrypted; provide a password to decrypt it."
            )
        try:
            inner, is_compressed = decrypt_envelope(envelope, password)
        except DecryptionError as exc:
            raise PolyglotError(str(exc)) from exc
        if is_compressed:
            try:
                return zlib.decompress(inner), "deflate", True
            except zlib.error as exc:
                raise PolyglotError(
                    "Corrupted deflate stream inside decrypted polyglot payload."
                ) from exc
        return inner, "none", True

    raise PolyglotError(
        "Embedded polyglot chunk does not match the expected bootstrap shell format."
    )


def unwrap_html_payload(wrapped: bytes, *, password: str | None = None) -> bytes:
    """Recover the exact original HTML bytes from a wrapped polyglot shell."""
    html_bytes, _, _ = unwrap_html_payload_with_meta(wrapped, password=password)
    return html_bytes


def _is_text_keyword(chunk: PngChunk, keyword: str) -> bool:
    if chunk.chunk_type != b"tEXt":
        return False
    try:
        chunk_keyword, _ = parse_text_chunk(chunk)
    except ValueError:
        return False
    return chunk_keyword == keyword


def pack_bytes(
    png_data: bytes,
    html_payload: bytes | str,
    *,
    keyword: str = POLYGLOT_KEYWORD,
    replace_existing: bool = True,
    compress: bool = False,
    strip_metadata: bool = False,
    password: str | None = None,
    include_sha256: bool = False,
    metadata: Mapping[str, str] | None = None,
    sign_key: str | None = None,
    lsb_payload: bytes | str | None = None,
    triple_zip: bool = False,
) -> bytes:
    """Embed an HTML application into a PNG byte stream and return valid polyglot PNG bytes."""
    if triple_zip and password is not None:
        raise ValueError(
            "Cannot combine triple_zip (--zip) with password encryption (--password) "
            "because the trailing ZIP archive stores plaintext files."
        )

    raw_html = (
        html_payload.encode("utf-8") if isinstance(html_payload, str) else bytes(html_payload)
    )
    working_png = embed_lsb(png_data, lsb_payload) if lsb_payload is not None else png_data

    chunks = parse_chunks(working_png, verify_crc=True, allow_trailing_zip=True)
    if strip_metadata:
        chunks = strip_metadata_chunks(chunks)
    elif replace_existing:
        chunks = [
            c
            for c in chunks
            if not _is_text_keyword(c, keyword) and not _is_text_keyword(c, POLYGLOT_META_KEYWORD)
        ]

    if include_sha256 or metadata or sign_key is not None:
        meta_obj: dict[str, str] = {}
        if metadata:
            meta_obj.update({str(k): str(v) for k, v in metadata.items()})
        meta_obj["sha256"] = hashlib.sha256(raw_html).hexdigest()
        if sign_key is not None:
            if not sign_key:
                raise ValueError("Signing key must not be empty.")
            meta_obj["hmac_sha256"] = hmac.new(
                sign_key.encode("utf-8"), raw_html, hashlib.sha256
            ).hexdigest()
        meta_json = json.dumps(meta_obj, ensure_ascii=True, separators=(",", ":")).encode("ascii")
        meta_chunk = make_text_chunk(POLYGLOT_META_KEYWORD, meta_json)
        chunks = insert_chunk_before_iend(chunks, meta_chunk)

    wrapped = wrap_html_payload(raw_html, compress=compress, password=password)
    text_chunk = make_text_chunk(keyword, wrapped)
    updated_chunks = insert_chunk_before_iend(chunks, text_chunk)
    png_out = build_png(updated_chunks)

    if triple_zip:
        readme_note = (
            "polyglot-png Triple Polyglot Archive (PNG + HTML + ZIP)\n"
            "- Open as .png  -> Standard image viewer\n"
            "- Open as .html -> Live web application in browser\n"
            "- Open as .zip  -> Source archive (index.html)\n"
        ).encode("utf-8")
        return append_zip_polyglot(
            png_out,
            {"index.html": raw_html, "README.txt": readme_note},
        )

    return png_out


def pack_file(
    png_path: Path | str,
    html_path: Path | str,
    output_path: Path | str,
    *,
    keyword: str = POLYGLOT_KEYWORD,
    replace_existing: bool = True,
    compress: bool = False,
    strip_metadata: bool = False,
    password: str | None = None,
    include_sha256: bool = False,
    metadata: Mapping[str, str] | None = None,
    sign_key: str | None = None,
    lsb_payload: bytes | str | None = None,
    triple_zip: bool = False,
) -> Path:
    """Pack a cover PNG file and an HTML file into a polyglot PNG on disk."""
    src_png = Path(png_path)
    src_html = Path(html_path)
    dst_png = Path(output_path)

    polyglot_bytes = pack_bytes(
        src_png.read_bytes(),
        src_html.read_bytes(),
        keyword=keyword,
        replace_existing=replace_existing,
        compress=compress,
        strip_metadata=strip_metadata,
        password=password,
        include_sha256=include_sha256,
        metadata=metadata,
        sign_key=sign_key,
        lsb_payload=lsb_payload,
        triple_zip=triple_zip,
    )
    dst_png.parent.mkdir(parents=True, exist_ok=True)
    dst_png.write_bytes(polyglot_bytes)
    return dst_png


def extract_bytes(
    png_data: bytes,
    *,
    keyword: str = POLYGLOT_KEYWORD,
    password: str | None = None,
) -> bytes:
    """Losslessly extract the embedded HTML payload bytes from a polyglot PNG."""
    chunks = parse_chunks(png_data, verify_crc=True, allow_trailing_zip=True)
    for chunk in chunks:
        if chunk.chunk_type != b"tEXt":
            continue
        chunk_keyword, text_bytes = parse_text_chunk(chunk)
        if chunk_keyword == keyword:
            return unwrap_html_payload(text_bytes, password=password)
    raise PolyglotPayloadNotFoundError(
        f"No embedded polyglot HTML payload found (expected tEXt keyword {keyword!r})."
    )


def extract_file(
    png_path: Path | str,
    output_path: Path | str,
    *,
    keyword: str = POLYGLOT_KEYWORD,
    password: str | None = None,
) -> Path:
    """Extract the embedded HTML payload from a polyglot PNG to a file on disk."""
    src_png = Path(png_path)
    dst_html = Path(output_path)

    html_bytes = extract_bytes(src_png.read_bytes(), keyword=keyword, password=password)
    dst_html.parent.mkdir(parents=True, exist_ok=True)
    dst_html.write_bytes(html_bytes)
    return dst_html


def inspect_png(
    png_data: bytes,
    *,
    keyword: str = POLYGLOT_KEYWORD,
    password: str | None = None,
    sign_key: str | None = None,
) -> PngInspection:
    """Inspect a PNG byte stream, listing all chunks, metadata, SHA-256, HMAC, and ZIP stats."""
    chunks = parse_chunks(png_data, verify_crc=True, allow_trailing_zip=True)
    ihdr = parse_ihdr(chunks[0])

    summaries: list[ChunkSummary] = []
    has_payload = False
    payload_chunk_bytes: int | None = None
    payload_html_bytes: int | None = None
    decoded_html: bytes | None = None
    compression: str | None = None
    encrypted = False
    meta_dict: dict[str, str] | None = None

    for idx, chunk in enumerate(chunks):
        detail = ""
        if chunk.chunk_type == b"tEXt":
            chunk_keyword, text_bytes = parse_text_chunk(chunk)
            detail = f'keyword="{chunk_keyword}"'
            if chunk_keyword == POLYGLOT_META_KEYWORD:
                try:
                    parsed_meta = json.loads(text_bytes.decode("ascii"))
                    if isinstance(parsed_meta, dict):
                        meta_dict = {str(k): str(v) for k, v in parsed_meta.items()}
                        notes: list[str] = []
                        if "sha256" in meta_dict:
                            notes.append(f"sha256={meta_dict['sha256'][:12]}...")
                        if "hmac_sha256" in meta_dict:
                            notes.append("signed=HMAC-SHA256")
                        if notes:
                            detail += f" ({', '.join(notes)})"
                except (UnicodeDecodeError, json.JSONDecodeError):
                    detail += " (malformed metadata JSON)"
            elif chunk_keyword == keyword and not has_payload:
                has_payload = True
                payload_chunk_bytes = chunk.length
                if is_encrypted_wrapped_payload(text_bytes) and password is None:
                    encrypted = True
                    b64_part = text_bytes[
                        len(_SHELL_PREFIX) : len(text_bytes) - len(_SHELL_ENCRYPTED_SUFFIX)
                    ]
                    raw_env = base64.b64decode(b64_part, validate=True)
                    compression = "deflate" if (len(raw_env) >= 2 and (raw_env[1] & 1)) else "none"
                    detail += f" (ENCRYPTED AES-256-GCM, compression={compression})"
                else:
                    decoded, comp_mode, is_enc = unwrap_html_payload_with_meta(
                        text_bytes, password=password
                    )
                    decoded_html = decoded
                    payload_html_bytes = len(decoded)
                    compression = comp_mode
                    encrypted = is_enc
                    enc_label = "ENCRYPTED AES-256-GCM, " if is_enc else ""
                    detail += (
                        f" ({enc_label}polyglot HTML: {payload_html_bytes} bytes, "
                        f"compression={comp_mode})"
                    )
        summaries.append(
            ChunkSummary(
                index=idx,
                chunk_type=chunk.type_name,
                length=chunk.length,
                crc=chunk.crc,
                detail=detail,
            )
        )

    sha256_verified: bool | None = None
    if meta_dict and "sha256" in meta_dict and decoded_html is not None:
        actual = hashlib.sha256(decoded_html).hexdigest()
        sha256_verified = actual.lower() == meta_dict["sha256"].lower()

    signature_verified: bool | None = None
    if sign_key is not None and decoded_html is not None:
        expected_sig = meta_dict.get("hmac_sha256") if meta_dict else None
        if expected_sig is None:
            signature_verified = False
        else:
            actual_sig = hmac.new(
                sign_key.encode("utf-8"), decoded_html, hashlib.sha256
            ).hexdigest()
            signature_verified = hmac.compare_digest(actual_sig.lower(), expected_sig.lower())

    zip_entries = inspect_trailing_zip(png_data)

    return PngInspection(
        total_bytes=len(png_data),
        width=int(ihdr["width"]),
        height=int(ihdr["height"]),
        bit_depth=int(ihdr["bit_depth"]),
        color_type=int(ihdr["color_type"]),
        color_type_name=str(ihdr["color_type_name"]),
        chunks=summaries,
        has_polyglot_payload=has_payload,
        payload_chunk_bytes=payload_chunk_bytes,
        payload_html_bytes=payload_html_bytes,
        compression=compression,
        encrypted=encrypted,
        metadata=meta_dict,
        sha256_verified=sha256_verified,
        signature_verified=signature_verified,
        zip_entries=zip_entries,
    )


def verify_polyglot(
    png_data: bytes,
    *,
    keyword: str = POLYGLOT_KEYWORD,
    password: str | None = None,
    sign_key: str | None = None,
) -> VerificationResult:
    """Verify PNG structure, chunk CRCs, bootstrap shell integrity, SHA-256, HMAC, and HTML."""
    errors: list[str] = []
    warnings: list[str] = []

    try:
        chunks = parse_chunks(png_data, verify_crc=True, allow_trailing_zip=True)
    except PngFormatError as exc:
        return VerificationResult(ok=False, errors=[f"Invalid PNG structure: {exc}"], warnings=[])

    if not any(chunk.chunk_type == b"IDAT" for chunk in chunks):
        errors.append("PNG contains no IDAT image data chunk.")

    polyglot_indices: list[int] = []
    decoded_html: bytes | None = None
    expected_sha256: str | None = None
    expected_hmac: str | None = None

    for idx, chunk in enumerate(chunks):
        if chunk.chunk_type != b"tEXt":
            continue
        try:
            chunk_keyword, text_bytes = parse_text_chunk(chunk)
        except PngFormatError as exc:
            errors.append(f"Malformed tEXt chunk at index {idx}: {exc}")
            continue
        if chunk_keyword == POLYGLOT_META_KEYWORD:
            try:
                parsed_meta = json.loads(text_bytes.decode("ascii"))
                if isinstance(parsed_meta, dict):
                    if "sha256" in parsed_meta:
                        expected_sha256 = str(parsed_meta["sha256"])
                    if "hmac_sha256" in parsed_meta:
                        expected_hmac = str(parsed_meta["hmac_sha256"])
            except (UnicodeDecodeError, json.JSONDecodeError):
                errors.append(f"Malformed polyglot-meta JSON chunk at index {idx}.")
        elif chunk_keyword == keyword:
            polyglot_indices.append(idx)
            if not text_bytes.isascii():
                errors.append(f"Polyglot chunk at index {idx} contains non-ASCII bytes.")
            if not text_bytes.endswith(b"<!--"):
                warnings.append(
                    f"Polyglot chunk at index {idx} does not end with '<!--'; "
                    "trailing IEND bytes may be visible in browsers."
                )
            if is_encrypted_wrapped_payload(text_bytes) and password is None:
                b64_part = text_bytes[
                    len(_SHELL_PREFIX) : len(text_bytes) - len(_SHELL_ENCRYPTED_SUFFIX)
                ]
                try:
                    raw_env = base64.b64decode(b64_part, validate=True)
                    if len(raw_env) < 46 or raw_env[0] != 1:
                        errors.append("Encrypted polyglot envelope header is malformed.")
                except (binascii.Error, ValueError):
                    errors.append("Corrupted Base64 inside encrypted polyglot chunk.")
            else:
                try:
                    decoded_html, _, _ = unwrap_html_payload_with_meta(
                        text_bytes, password=password
                    )
                except PolyglotError as exc:
                    errors.append(f"Polyglot payload decode failed: {exc}")

    if not polyglot_indices:
        errors.append(
            f"No polyglot tEXt chunk with keyword {keyword!r} found."
        )
    else:
        if len(polyglot_indices) > 1:
            warnings.append(
                f"Multiple ({len(polyglot_indices)}) polyglot tEXt chunks found."
            )
        if polyglot_indices[-1] != len(chunks) - 2:
            warnings.append(
                "Polyglot tEXt chunk is not immediately before IEND; "
                "later chunks may interfere with browser rendering."
            )

    if decoded_html is not None:
        if len(decoded_html.strip()) == 0:
            warnings.append("Embedded HTML payload is empty.")
        try:
            decoded_html.decode("utf-8")
        except UnicodeDecodeError:
            warnings.append("Embedded HTML payload is not valid UTF-8.")
        if expected_sha256 is not None:
            actual_sha256 = hashlib.sha256(decoded_html).hexdigest()
            if actual_sha256.lower() != expected_sha256.lower():
                errors.append(
                    f"SHA-256 integrity mismatch: expected={expected_sha256}, actual={actual_sha256}."
                )
        if sign_key is not None:
            if expected_hmac is None:
                errors.append("No HMAC-SHA256 authorship signature found in polyglot-meta chunk.")
            else:
                actual_hmac = hmac.new(
                    sign_key.encode("utf-8"), decoded_html, hashlib.sha256
                ).hexdigest()
                if not hmac.compare_digest(actual_hmac.lower(), expected_hmac.lower()):
                    errors.append("HMAC-SHA256 authorship signature mismatch (invalid key or tampered HTML).")
    elif sign_key is not None:
        errors.append(
            "Cannot verify HMAC-SHA256 signature on an encrypted PNG without providing --password."
        )

    zip_entries = inspect_trailing_zip(png_data)
    if zip_entries is not None:
        warnings.append(
            f"Triple polyglot mode detected: trailing ZIP archive after IEND ({len(zip_entries)} file(s))."
        )

    inspection: PngInspection | None = None
    if not errors:
        inspection = inspect_png(png_data, keyword=keyword, password=password, sign_key=sign_key)

    return VerificationResult(
        ok=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        inspection=inspection,
    )
