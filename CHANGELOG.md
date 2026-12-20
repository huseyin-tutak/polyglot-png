# Changelog

All notable changes to `polyglot-png` are documented in this file.

## [0.2.0] — 2026-12-20

### Added
- **PNG Chunk Engine (`png_chunks.py`):** Signature validation, chunk parser/serializer, IEEE 802.3 CRC-32 calculation, `IEND` boundary enforcement, `tEXt` helpers, and non-visual metadata stripping (`--strip`).
- **HTML Polyglot Packer & Extractor (`packer.py`):** Pure-ASCII HTML5 breakout shell with `document.open()/write()/close()`, lossless UTF-8 round-trip extraction, `zlib` deflate compression (`--compress` / `DecompressionStream`), and `verify` integrity command.
- **Pure-Stdlib AES-256-GCM Lock Screen (`crypto.py`):** NIST SP 800-38D verified AES-256-GCM + PBKDF2-HMAC-SHA256 (`--password`), 100% interoperable with Browser Web Crypto API.
- **Cryptographic Integrity & Authorship:** SHA-256 manifest (`--sha256` / `--meta`) and HMAC-SHA256 authorship signatures (`--sign-key`).
- **Multi-File Bundler (`bundler.py`):** Automatic CSS/JS/image inlining via `pack --bundle`.
- **Procedural Cover Generator (`cover_gen.py`):** Pure-stdlib deterministic geometric identicon PNG generation (`--auto-cover`).
- **Live Watch Mode (`watcher.py`):** `polyglot-png watch` auto-rebuilds on source changes.
- **Pixel-Level LSB Steganography (`lsb.py`):** RGB bit-0 `PGLS` payload embedding (`--lsb` / `lsb-extract`) that survives `tEXt`/EXIF chunk stripping.
- **Experimental Triple Polyglot (`triple_zip.py`):** Single file valid as `.png`, `.html`, and `.zip` (`--zip`).
- **Zero-Install Offline PWA Web Studio (`web/`):** EN/TR language switcher, Cover Designer (4 themes), live split-pane editor, size budget bar, PNG X-Ray chunk map, LSB Bit-Plane viewer, AES-256-GCM lock/unlock, and Social Media Re-Encode Simulator.
- **Templates & Demos (`examples/`):** Interactive Developer Business Card (`demo_polyglot.png`), Self-Saving Living Notebook (`living_notebook.png`), Neon Snake Game (`demo_snake.png`), and Encrypted Note Vault.
- **CI/CD & Packaging:** `python -m polyglot_png`, PEP 561 `py.typed`, GitHub Actions CI (Python 3.11–3.13 + headless Chromium E2E), GitHub Pages auto-deploy, and Release/PyPI workflow.
