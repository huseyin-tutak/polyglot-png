"""Command-line interface for polyglot-png."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import getpass
import json
from pathlib import Path
import sys
from typing import Sequence

from .bundler import BundleError, bundle_project
from .cover_gen import generate_auto_cover, parse_dimensions
from .lsb import LsbError, extract_lsb
from .packer import (
    POLYGLOT_KEYWORD,
    PngInspection,
    PolyglotError,
    extract_bytes,
    extract_file,
    inspect_png,
    pack_bytes,
    verify_polyglot,
)
from .png_chunks import PngFormatError
from .watcher import watch_and_rebuild

_ANSI_RESET = "\033[0m"
_ANSI_BOLD = "\033[1m"
_CHUNK_COLORS: dict[str, str] = {
    "SIG": "\033[37m",
    "IHDR": "\033[96m",
    "IDAT": "\033[94m",
    "tEXt": "\033[92m",
    "IEND": "\033[91m",
    "ZIP": "\033[95m",
    "PLTE": "\033[93m",
    "tRNS": "\033[93m",
}


def _resolve_password(raw_pw: str | None, *, confirm: bool = False) -> str | None:
    if raw_pw is None:
        return None
    if raw_pw != "":
        return raw_pw
    pw = getpass.getpass("Password: ")
    if not pw:
        raise ValueError("Password must not be empty.")
    if confirm:
        pw2 = getpass.getpass("Confirm password: ")
        if pw != pw2:
            raise ValueError("Passwords do not match.")
    return pw


def _parse_meta_pairs(items: list[str] | None) -> dict[str, str] | None:
    if not items:
        return None
    out: dict[str, str] = {}
    for item in items:
        if "=" not in item:
            raise ValueError(f"Invalid --meta entry {item!r}; expected KEY=VALUE.")
        k, v = item.split("=", 1)
        k = k.strip()
        if not k:
            raise ValueError(f"Empty metadata key in {item!r}.")
        out[k] = v.strip()
    return out


def _resolve_pack_inputs(
    inputs: list[Path], *, auto_cover: bool
) -> tuple[Path | None, Path]:
    if auto_cover:
        if len(inputs) != 1:
            raise ValueError(
                "With --auto-cover, provide exactly 1 input path (<app.html> or <project_dir>)."
            )
        return None, inputs[0]
    if len(inputs) != 2:
        raise ValueError(
            "Provide <cover.png> and <app.html> (or pass --auto-cover with a single HTML/dir path)."
        )
    return inputs[0], inputs[1]


def _render_xray_bar(info: PngInspection, *, use_color: bool, width: int = 64) -> str:
    """Render a proportional terminal X-Ray chunk map bar."""
    total = max(info.total_bytes, 1)
    segments: list[tuple[str, str]] = [("SIG", "SIG")]
    for chunk in info.chunks:
        chunk_bytes = chunk.length + 12
        label = (
            "tEXt*"
            if "polyglot" in chunk.detail or "ENCRYPTED" in chunk.detail
            else chunk.chunk_type
        )
        fill_len = max(len(label), int(round((chunk_bytes / total) * width)))
        if fill_len > len(label) + 2:
            pad = fill_len - len(label) - 2
            left = pad // 2
            right = pad - left
            text = ("#" * left) + f" {label} " + ("#" * right)
        else:
            text = label
        segments.append((chunk.chunk_type, text))

    if info.zip_entries:
        segments.append(("ZIP", f"ZIP:{len(info.zip_entries)}"))

    parts: list[str] = []
    for ctype, text in segments:
        token = f"[{text}]"
        if use_color:
            color = _CHUNK_COLORS.get(ctype, "\033[90m")
            parts.append(f"{_ANSI_BOLD}{color}{token}{_ANSI_RESET}")
        else:
            parts.append(token)
    return "".join(parts)


def _add_pack_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "inputs",
        nargs="+",
        type=Path,
        metavar="PATH",
        help="<cover.png> <app.html|dir>, or just <app.html|dir> when --auto-cover is set.",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        required=True,
        help="Output path for the generated polyglot .png file.",
    )
    parser.add_argument(
        "--auto-cover",
        action="store_true",
        help="Generate a deterministic geometric PNG cover automatically (zero external dependencies).",
    )
    parser.add_argument(
        "--cover-size",
        default="512x320",
        help="Dimensions WxH for --auto-cover (default: 512x320).",
    )
    parser.add_argument(
        "-c",
        "--compress",
        action="store_true",
        help="Compress embedded HTML with zlib deflate (decoded natively via DecompressionStream).",
    )
    parser.add_argument(
        "--strip",
        action="store_true",
        help="Strip non-visual metadata chunks (EXIF, tIME, text) from the cover PNG.",
    )
    parser.add_argument(
        "-p",
        "--password",
        nargs="?",
        const="",
        default=None,
        help="Encrypt embedded HTML with AES-256-GCM lock screen (prompts securely if omitted).",
    )
    parser.add_argument(
        "-b",
        "--bundle",
        action="store_true",
        help="Bundle local CSS, JS, and images referenced by the HTML into a single self-contained page.",
    )
    parser.add_argument(
        "--sha256",
        action="store_true",
        help="Embed a SHA-256 integrity manifest (polyglot-meta chunk) verified by `verify`.",
    )
    parser.add_argument(
        "--meta",
        action="append",
        metavar="KEY=VALUE",
        help="Attach custom metadata (e.g. --meta title='My App' --meta author='Jane'); implies --sha256.",
    )
    parser.add_argument(
        "--sign-key",
        default=None,
        help="Sign the embedded HTML with an HMAC-SHA256 authorship signature stored in polyglot-meta.",
    )
    parser.add_argument(
        "--lsb",
        default=None,
        help="Hide an extra secret message inside RGB pixel LSBs (survives tEXt/EXIF chunk stripping).",
    )
    parser.add_argument(
        "--zip",
        dest="triple_zip",
        action="store_true",
        help="Experimental Triple Polyglot: append an offset-adjusted ZIP archive (PNG + HTML + ZIP).",
    )
    parser.add_argument(
        "--keyword",
        default=POLYGLOT_KEYWORD,
        help=f"Custom tEXt chunk keyword (default: {POLYGLOT_KEYWORD!r}).",
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="polyglot-png",
        description="Pack, watch, inspect, verify, and extract self-contained HTML apps inside valid PNG files.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    pack_parser = subparsers.add_parser(
        "pack",
        help="Combine a cover PNG (or --auto-cover) and an HTML file/project into a polyglot PNG.",
    )
    _add_pack_options(pack_parser)

    watch_parser = subparsers.add_parser(
        "watch",
        help="Watch source files and automatically rebuild the polyglot PNG on changes.",
    )
    _add_pack_options(watch_parser)
    watch_parser.add_argument(
        "--interval",
        type=float,
        default=0.5,
        help="Polling interval in seconds (default: 0.5).",
    )

    inspect_parser = subparsers.add_parser(
        "inspect",
        help="Display the PNG X-Ray chunk map and embedded polyglot payload details.",
    )
    inspect_parser.add_argument("image", type=Path, help="Path to the .png file to inspect.")
    inspect_parser.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="Output inspection details as JSON.",
    )
    inspect_parser.add_argument(
        "-p",
        "--password",
        nargs="?",
        const="",
        default=None,
        help="Optional password to also inspect decrypted HTML size.",
    )
    inspect_parser.add_argument(
        "--sign-key",
        default=None,
        help="Optional HMAC-SHA256 signing key to verify authorship.",
    )
    color_group = inspect_parser.add_mutually_exclusive_group()
    color_group.add_argument(
        "--color",
        dest="color",
        action="store_true",
        default=None,
        help="Force ANSI color output for the terminal X-Ray bar.",
    )
    color_group.add_argument(
        "--no-color",
        dest="color",
        action="store_false",
        help="Disable ANSI color output.",
    )
    inspect_parser.add_argument(
        "--keyword",
        default=POLYGLOT_KEYWORD,
        help=f"tEXt chunk keyword to check for polyglot payload (default: {POLYGLOT_KEYWORD!r}).",
    )

    verify_parser = subparsers.add_parser(
        "verify",
        help="Verify PNG structure, chunk CRCs, SHA-256 manifest, HMAC signature, and HTML integrity.",
    )
    verify_parser.add_argument("image", type=Path, help="Path to the polyglot .png file.")
    verify_parser.add_argument(
        "-p",
        "--password",
        nargs="?",
        const="",
        default=None,
        help="Optional password to verify AES-256-GCM decryption and authentication tag.",
    )
    verify_parser.add_argument(
        "--sign-key",
        default=None,
        help="Optional HMAC-SHA256 signing key to verify cryptographic authorship.",
    )
    verify_parser.add_argument(
        "--keyword",
        default=POLYGLOT_KEYWORD,
        help=f"tEXt chunk keyword to verify (default: {POLYGLOT_KEYWORD!r}).",
    )

    extract_parser = subparsers.add_parser(
        "extract",
        help="Losslessly extract the embedded HTML application from a polyglot PNG.",
    )
    extract_parser.add_argument("image", type=Path, help="Path to the polyglot .png file.")
    extract_parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Output path for the extracted .html file (prints to stdout if omitted).",
    )
    extract_parser.add_argument(
        "-p",
        "--password",
        nargs="?",
        const="",
        default=None,
        help="Password to decrypt an AES-256-GCM locked polyglot PNG.",
    )
    extract_parser.add_argument(
        "--keyword",
        default=POLYGLOT_KEYWORD,
        help=f"tEXt chunk keyword containing the payload (default: {POLYGLOT_KEYWORD!r}).",
    )

    lsb_parser = subparsers.add_parser(
        "lsb-extract",
        help="Extract a pixel-level LSB steganography payload hidden inside RGB pixels.",
    )
    lsb_parser.add_argument("image", type=Path, help="Path to the .png file.")
    lsb_parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Optional output file (writes raw bytes to stdout if omitted).",
    )

    return parser


def _execute_pack(
    cover_path: Path | None,
    html_path: Path,
    output_path: Path,
    *,
    auto_cover: bool,
    cover_size: tuple[int, int],
    bundle: bool,
    compress: bool,
    strip_metadata: bool,
    password: str | None,
    include_sha256: bool,
    metadata: dict[str, str] | None,
    sign_key: str | None,
    lsb_payload: str | None,
    triple_zip: bool,
    keyword: str,
) -> tuple[int, int, list[str]]:
    should_bundle = bundle or html_path.is_dir()
    html_bytes = bundle_project(html_path) if should_bundle else html_path.read_bytes()

    if auto_cover or cover_path is None:
        cover_bytes = generate_auto_cover(
            html_bytes, width=cover_size[0], height=cover_size[1]
        )
    else:
        cover_bytes = cover_path.read_bytes()

    polyglot_bytes = pack_bytes(
        cover_bytes,
        html_bytes,
        keyword=keyword,
        compress=compress,
        strip_metadata=strip_metadata,
        password=password,
        include_sha256=include_sha256,
        metadata=metadata,
        sign_key=sign_key,
        lsb_payload=lsb_payload,
        triple_zip=triple_zip,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(polyglot_bytes)

    flags: list[str] = []
    if auto_cover:
        flags.append(f"auto-cover:{cover_size[0]}x{cover_size[1]}")
    if should_bundle:
        flags.append("bundled")
    if compress:
        flags.append("deflate")
    if password is not None:
        flags.append("AES-256-GCM")
    if sign_key is not None:
        flags.append("HMAC-SHA256")
    elif include_sha256 or metadata:
        flags.append("sha256")
    if lsb_payload is not None:
        flags.append("LSB")
    if triple_zip:
        flags.append("PNG+HTML+ZIP")
    if strip_metadata:
        flags.append("stripped")
    return len(html_bytes), len(polyglot_bytes), flags


def _cmd_pack(args: argparse.Namespace) -> int:
    cover_path, html_path = _resolve_pack_inputs(args.inputs, auto_cover=args.auto_cover)
    cover_size = parse_dimensions(args.cover_size)
    password = _resolve_password(args.password, confirm=True)
    meta = _parse_meta_pairs(args.meta)

    html_len, out_len, flags = _execute_pack(
        cover_path,
        html_path,
        args.output,
        auto_cover=args.auto_cover,
        cover_size=cover_size,
        bundle=args.bundle,
        compress=args.compress,
        strip_metadata=args.strip,
        password=password,
        include_sha256=args.sha256,
        metadata=meta,
        sign_key=args.sign_key,
        lsb_payload=args.lsb,
        triple_zip=args.triple_zip,
        keyword=args.keyword,
    )
    flag_note = f" [{', '.join(flags)}]" if flags else ""
    cover_label = str(cover_path) if cover_path is not None else "auto-cover"
    print(
        f"Packed {cover_label} + {html_path} ({html_len} bytes) -> "
        f"{args.output} ({out_len} bytes){flag_note}"
    )
    return 0


def _cmd_watch(args: argparse.Namespace) -> int:
    cover_path, html_path = _resolve_pack_inputs(args.inputs, auto_cover=args.auto_cover)
    cover_size = parse_dimensions(args.cover_size)
    password = _resolve_password(args.password, confirm=True)
    meta = _parse_meta_pairs(args.meta)

    watch_targets: list[Path] = []
    if cover_path is not None:
        watch_targets.append(cover_path)
    if args.bundle and html_path.is_file():
        watch_targets.append(html_path.parent)
    else:
        watch_targets.append(html_path)

    def _rebuild() -> int:
        _, out_len, _ = _execute_pack(
            cover_path,
            html_path,
            args.output,
            auto_cover=args.auto_cover,
            cover_size=cover_size,
            bundle=args.bundle,
            compress=args.compress,
            strip_metadata=args.strip,
            password=password,
            include_sha256=args.sha256,
            metadata=meta,
            sign_key=args.sign_key,
            lsb_payload=args.lsb,
            triple_zip=args.triple_zip,
            keyword=args.keyword,
        )
        return out_len

    print(f"Watching {', '.join(str(p) for p in watch_targets)} (Ctrl+C to stop)...")
    watch_and_rebuild(watch_targets, args.output, _rebuild, interval=args.interval)
    return 0


def _cmd_inspect(args: argparse.Namespace) -> int:
    password = _resolve_password(args.password, confirm=False)
    info = inspect_png(
        args.image.read_bytes(),
        keyword=args.keyword,
        password=password,
        sign_key=args.sign_key,
    )
    if args.as_json:
        print(json.dumps(asdict(info), indent=2))
        return 0

    use_color = sys.stdout.isatty() if args.color is None else bool(args.color)
    print(f"File: {args.image} ({info.total_bytes} bytes)")
    print(
        f"Image: {info.width}x{info.height}, {info.bit_depth}-bit {info.color_type_name} "
        f"(color_type={info.color_type})"
    )
    print(f"X-Ray: {_render_xray_bar(info, use_color=use_color)}")
    print(f"Chunks ({len(info.chunks)}):")
    for chunk in info.chunks:
        suffix = f"  {chunk.detail}" if chunk.detail else ""
        print(
            f"  [{chunk.index:02d}] {chunk.chunk_type}  "
            f"length={chunk.length:>9}  crc=0x{chunk.crc:08X}{suffix}"
        )
    if info.has_polyglot_payload:
        if info.encrypted and info.payload_html_bytes is None:
            print(
                f"Polyglot payload: PRESENT [ENCRYPTED AES-256-GCM] "
                f"(chunk={info.payload_chunk_bytes} bytes, compression={info.compression})"
            )
        else:
            enc_tag = " [ENCRYPTED AES-256-GCM]" if info.encrypted else ""
            print(
                f"Polyglot payload: PRESENT{enc_tag} "
                f"(html={info.payload_html_bytes} bytes, chunk={info.payload_chunk_bytes} bytes, "
                f"compression={info.compression})"
            )
    else:
        print("Polyglot payload: NONE")
    if info.metadata:
        sha_status = (
            "VERIFIED" if info.sha256_verified is True else
            "MISMATCH" if info.sha256_verified is False else "PRESENT"
        )
        sig_note = ""
        if info.signature_verified is True:
            sig_note = ", HMAC-SHA256: VERIFIED"
        elif info.signature_verified is False:
            sig_note = ", HMAC-SHA256: INVALID"
        print(f"Metadata: {info.metadata} (SHA-256: {sha_status}{sig_note})")
    if info.zip_entries:
        print(f"Triple Polyglot ZIP: PRESENT ({', '.join(info.zip_entries)})")
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    password = _resolve_password(args.password, confirm=False)
    result = verify_polyglot(
        args.image.read_bytes(),
        keyword=args.keyword,
        password=password,
        sign_key=args.sign_key,
    )
    if result.ok and result.inspection is not None:
        info = result.inspection
        print(f"[OK] Valid PNG signature, chunk framing, and CRC-32 ({len(info.chunks)} chunks)")
        if info.encrypted and info.payload_html_bytes is None:
            print(
                f"[OK] Encrypted polyglot envelope verified "
                f"(AES-256-GCM, chunk={info.payload_chunk_bytes} bytes, compression={info.compression})"
            )
        else:
            enc_tag = "AES-256-GCM decrypted, " if info.encrypted else ""
            print(
                f"[OK] Embedded HTML payload verified "
                f"({enc_tag}{info.payload_html_bytes} bytes, compression={info.compression})"
            )
        if info.sha256_verified is True and info.metadata:
            print(f"[OK] SHA-256 integrity verified ({info.metadata['sha256'][:16]}...)")
        if info.signature_verified is True:
            print("[OK] HMAC-SHA256 authorship signature verified")
        for warning in result.warnings:
            print(f"[WARN] {warning}")
        return 0

    for error in result.errors:
        print(f"[FAIL] {error}", file=sys.stderr)
    for warning in result.warnings:
        print(f"[WARN] {warning}", file=sys.stderr)
    return 1


def _cmd_extract(args: argparse.Namespace) -> int:
    password = _resolve_password(args.password, confirm=False)
    if args.output is not None:
        out_path = extract_file(
            args.image, args.output, keyword=args.keyword, password=password
        )
        print(f"Extracted embedded HTML ({out_path.stat().st_size} bytes) -> {out_path}")
    else:
        html_bytes = extract_bytes(
            args.image.read_bytes(), keyword=args.keyword, password=password
        )
        sys.stdout.buffer.write(html_bytes)
    return 0


def _cmd_lsb_extract(args: argparse.Namespace) -> int:
    payload = extract_lsb(args.image.read_bytes())
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(payload)
        print(f"Extracted LSB payload ({len(payload)} bytes) -> {args.output}")
    else:
        sys.stdout.buffer.write(payload)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point returning a process exit code."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "pack":
            return _cmd_pack(args)
        if args.command == "watch":
            return _cmd_watch(args)
        if args.command == "inspect":
            return _cmd_inspect(args)
        if args.command == "verify":
            return _cmd_verify(args)
        if args.command == "extract":
            return _cmd_extract(args)
        if args.command == "lsb-extract":
            return _cmd_lsb_extract(args)
    except (FileNotFoundError, BundleError, LsbError, PngFormatError, PolyglotError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    parser.error(f"Unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
