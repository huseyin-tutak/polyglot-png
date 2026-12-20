<p align="right">
  <strong>🇬🇧 English</strong> | <a href="README.tr.md">🇹🇷 Türkçe</a>
</p>

# `polyglot-png` — A Live Web App Inside a Valid PNG Image

![polyglot-png live demo](examples/demo_polyglot.png)

> **This image is a working web application!**
> Download `examples/demo_polyglot.png`, rename its extension to `.html`, and open it in any browser — or drop it straight into the zero-install Web Studio (`web/index.html`) to run it live inside a sandboxed iframe.

`polyglot-png` is a **zero-runtime-dependency Python 3.11+ CLI** and **offline-capable PWA Web Studio** that embeds a self-contained HTML/CSS/JS application inside a spec-compliant PNG image without altering a single visible pixel.

---

## How It Works

```text
[ 8 B PNG Signature ] [ IHDR ] [ IDAT ... ] [ tEXt (polyglot-meta) ] [ tEXt (polyglot-png) ] [ IEND ] (+ optional ZIP)
```

* **Image Viewers & PNG Decoders:** Open the file as a 100% valid PNG image. Every chunk carries a valid IEEE 802.3 CRC-32 checksum, and `IEND` is properly placed at the end of the PNG stream.
* **Web Browsers (renamed to `.html`):** A pure-ASCII HTML5 bootstrap shell breaks out of any accidental tokenizer state caused by leading binary `IDAT` bytes, hides & wipes binary text nodes from `document.body`, decodes the Base64 (+ optional `DecompressionStream("deflate")` and `AES-256-GCM` lock screen) UTF-8 HTML payload, replaces the document cleanly via `document.open()/write()/close()`, and swallows trailing CRC + `IEND` (+ optional ZIP) bytes inside an unclosed `<!--` comment.
* **Archive Tools (`--zip` Triple Polyglot):** When renamed to `.zip`, the exact same file opens as a valid ZIP archive containing `index.html` and `README.txt` thanks to automatic Central Directory & EOCD offset adjustment.

---

## Key Features

- **Zero Runtime Dependencies:** Built strictly on Python 3.11+ stdlib (`struct`, `zlib`, `argparse`, `pathlib`, `hashlib`, `zipfile`, plus pure-stdlib NIST SP 800-38D AES-256-GCM).
- **Deflate Compression (`--compress`):** Python `zlib.compress` paired with native browser `DecompressionStream("deflate")` shrinks embedded apps by ~50–75%.
- **AES-256-GCM Password Lock Screen (`--password`):** `PBKDF2-HMAC-SHA256 + AES-256-GCM` encryption with full bidirectional Python CLI ↔ Browser Web Crypto API interoperability.
- **Multi-File Project Bundler (`--bundle`):** Automatically inlines local CSS (including `url(...)` assets), JS, and images from a static project folder into a single polyglot PNG.
- **Procedural Cover Generator (`--auto-cover`):** Synthesizes deterministic, dark-mode geometric identicon PNG covers purely in Python stdlib (no Pillow required).
- **Live Watch Mode (`watch`):** Watches source files/directories and automatically rebuilds the polyglot PNG on save.
- **SHA-256 Integrity Manifest (`--sha256` / `--meta`):** Embeds a verifiable `polyglot-meta` JSON manifest checked by `verify` and the Web Studio.
- **Pixel-Level LSB Steganography (`--lsb` / `lsb-extract`):** Hides an extra CRC-verified payload inside RGB least-significant bits — survives lossless `tEXt`/EXIF chunk stripping.
- **Experimental Triple Polyglot (`--zip`):** Single file acting simultaneously as a valid `.png`, live `.html`, and valid `.zip` archive.
- **Zero-Install Offline PWA Web Studio (`web/index.html`):** Bilingual (EN/TR), live split-pane HTML editor, real-time size budget bar, interactive PNG X-Ray chunk map, LSB Bit-Plane visualizer, and Social Media Re-Encode Simulator.

---

## Quick Start (CLI)

```bash
pip install -e ".[dev]"

# 1) Pack with deflate compression, metadata stripping, and SHA-256 manifest
polyglot-png pack examples/cover.png examples/business_card.html -o card.png --compress --strip --sha256

# 2) Pack with an AES-256-GCM password lock screen (prompts securely when omitted)
polyglot-png pack examples/cover.png examples/business_card.html -o secret.png --compress --password

# 3) Pack without a cover image using pure-stdlib procedural identicon generation
polyglot-png pack --auto-cover examples/living_notebook.html -o notebook.png --compress

# 4) Bundle a multi-file static site folder & watch for live changes
polyglot-png watch examples/cover.png ./my-site --bundle --compress -o dist/app.png

# 5) Experimental Triple Polyglot (PNG + HTML + ZIP) + pixel LSB secret
polyglot-png pack examples/cover.png examples/business_card.html -o triple.png --compress --zip --lsb "signed-2026"
polyglot-png lsb-extract triple.png

# 6) Inspect with terminal ANSI X-Ray bar, verify integrity, or extract losslessly
polyglot-png inspect card.png
polyglot-png verify card.png
polyglot-png extract card.png -o extracted.html
```

---

## Included Templates & Ready-to-Try Demos (`examples/`)

| File | Description |
| :--- | :--- |
| `examples/demo_polyglot.png` | Ready-to-try interactive developer business card (self-aware PNG cover!) |
| `examples/living_notebook.png` | Self-saving **Living Polyglot PNG** notebook that re-packs its updated notes into a fresh `.png` |
| `examples/business_card.html` | 3D-tilt developer card with vCard download and self-referencing PNG avatar |
| `examples/living_notebook.html` | Zero-backend, self-saving portable notebook template |
| `examples/snake_game.html` | Playable single-file Canvas Neon Snake game |
| `examples/encrypted_notes.html` | Offline `Web Crypto API (PBKDF2 + AES-256-GCM)` personal note vault |

---

## Security & Platform Notes

* **Sandbox Isolation:** The Web Studio executes decoded HTML payloads inside a restricted `<iframe sandbox="allow-scripts allow-downloads">` (explicitly omitting `allow-same-origin`) so untrusted polyglot files cannot access the studio's DOM, cookies, or storage.
* **Platform Behavior:** Local disk, direct file transfers, and GitHub Releases preserve PNG bytes exactly. Most social media platforms (X, WhatsApp, Instagram) re-encode uploaded PNGs and strip ancillary `tEXt` chunks — try the built-in **Social Media Simulator** in the Web Studio's X-Ray tab to see this in action.

---

## Testing

```bash
pytest
```

The test suite verifies strict Pillow image validity (`Image.verify()` + pixel-for-pixel comparisons), NIST SP 800-38D AES-256-GCM test vectors, deflate compression, metadata stripping, multi-file bundling, procedural cover generation, file watching, LSB steganography, Triple Polyglot ZIP integrity, and CLI end-to-end flows.

## License

[MIT](LICENSE)
