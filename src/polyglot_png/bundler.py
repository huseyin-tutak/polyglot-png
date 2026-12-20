"""Single-file HTML project bundler (pure stdlib) for `polyglot-png pack --bundle`."""

from __future__ import annotations

import base64
import mimetypes
from pathlib import Path
import re
from urllib.parse import unquote

_EXTERNAL_PREFIXES = (
    "http://",
    "https://",
    "//",
    "data:",
    "blob:",
    "mailto:",
    "tel:",
    "javascript:",
    "#",
)

_LINK_TAG_RE = re.compile(r"<link\b([^>]*?)/?>", re.IGNORECASE | re.DOTALL)
_SCRIPT_SRC_RE = re.compile(
    r"<script\b([^>]*?)\bsrc\s*=\s*([\"'])([^\"']+)\2([^>]*?)>\s*</script>",
    re.IGNORECASE | re.DOTALL,
)
_ASSET_ATTR_RE = re.compile(
    r"(<(?:img|source|audio|video)\b[^>]*?\bsrc\s*=\s*)([\"'])([^\"']+)\2",
    re.IGNORECASE | re.DOTALL,
)
_CSS_URL_RE = re.compile(r"url\(\s*([\"']?)([^)\"']+)\1\s*\)", re.IGNORECASE)
_ATTR_RE = re.compile(r"([a-zA-Z0-9_-]+)\s*=\s*([\"'])(.*?)\2", re.DOTALL)


class BundleError(ValueError):
    """Raised when bundling a multi-file HTML directory fails."""


def _is_external_ref(ref: str) -> bool:
    stripped = ref.strip().lower()
    return not stripped or stripped.startswith(_EXTERNAL_PREFIXES)


def _resolve_local_asset(ref: str, base_dir: Path, root_dir: Path) -> Path:
    clean_ref = unquote(ref.strip().split("#", 1)[0].split("?", 1)[0])
    target = (base_dir / clean_ref).resolve()
    root_resolved = root_dir.resolve()
    if not target.is_relative_to(root_resolved):
        raise BundleError(
            f"Asset reference {ref!r} escapes bundle root directory {root_resolved}."
        )
    if not target.is_file():
        raise BundleError(f"Referenced local asset not found: {ref!r} ({target}).")
    return target


def _file_to_data_uri(asset_path: Path) -> str:
    mime, _ = mimetypes.guess_type(asset_path.name)
    if not mime:
        mime = "application/octet-stream"
    b64 = base64.b64encode(asset_path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _inline_css_urls(css_text: str, css_dir: Path, root_dir: Path) -> str:
    def _replace_url(match: re.Match[str]) -> str:
        raw_ref = match.group(2).strip()
        if _is_external_ref(raw_ref):
            return match.group(0)
        asset = _resolve_local_asset(raw_ref, css_dir, root_dir)
        return f'url("{_file_to_data_uri(asset)}")'

    return _CSS_URL_RE.sub(_replace_url, css_text)


def _parse_attrs(attr_text: str) -> dict[str, str]:
    return {m.group(1).lower(): m.group(3) for m in _ATTR_RE.finditer(attr_text)}


def bundle_project(entry_path: Path | str) -> bytes:
    """Bundle a static HTML project folder (or entry HTML file) into a single UTF-8 HTML document."""
    src = Path(entry_path).resolve()
    if src.is_dir():
        html_file = src / "index.html"
        root_dir = src
    elif src.is_file():
        html_file = src
        root_dir = src.parent
    else:
        raise FileNotFoundError(f"Bundle path does not exist: {src}")

    if not html_file.is_file():
        raise BundleError(f"Entry HTML file not found: {html_file}")

    html = html_file.read_text(encoding="utf-8")
    base_dir = html_file.parent

    # 1. Inline <link rel="stylesheet" href="..."> and <link rel="icon" href="...">
    def _replace_link(match: re.Match[str]) -> str:
        attrs_raw = match.group(1)
        attrs = _parse_attrs(attrs_raw)
        rel = attrs.get("rel", "").lower()
        href = attrs.get("href", "")
        if not href or _is_external_ref(href):
            return match.group(0)

        rel_tokens = set(rel.split())
        if "stylesheet" in rel_tokens:
            css_path = _resolve_local_asset(href, base_dir, root_dir)
            css_text = css_path.read_text(encoding="utf-8")
            inlined_css = _inline_css_urls(css_text, css_path.parent, root_dir)
            safe_css = re.sub(r"</style", r"<\/style", inlined_css, flags=re.IGNORECASE)
            media = attrs.get("media")
            media_attr = f' media="{media}"' if media else ""
            return f"<style{media_attr}>\n{safe_css}\n</style>"

        if "icon" in rel_tokens or "apple-touch-icon" in rel_tokens:
            icon_path = _resolve_local_asset(href, base_dir, root_dir)
            data_uri = _file_to_data_uri(icon_path)
            return match.group(0).replace(href, data_uri, 1)

        return match.group(0)

    html = _LINK_TAG_RE.sub(_replace_link, html)

    # 2. Inline <script src="..."></script>
    def _replace_script(match: re.Match[str]) -> str:
        before_attrs = match.group(1)
        src_ref = match.group(3)
        after_attrs = match.group(4)
        if _is_external_ref(src_ref):
            return match.group(0)

        js_path = _resolve_local_asset(src_ref, base_dir, root_dir)
        js_text = js_path.read_text(encoding="utf-8")
        safe_js = re.sub(r"</script", r"<\/script", js_text, flags=re.IGNORECASE)
        combined_attrs = f"{before_attrs} {after_attrs}".strip()
        attr_str = f" {combined_attrs}" if combined_attrs else ""
        return f"<script{attr_str}>\n{safe_js}\n</script>"

    html = _SCRIPT_SRC_RE.sub(_replace_script, html)

    # 3. Inline <img src="...">, <source src="...">, etc.
    def _replace_asset(match: re.Match[str]) -> str:
        prefix, quote, ref = match.group(1), match.group(2), match.group(3)
        if _is_external_ref(ref):
            return match.group(0)
        asset = _resolve_local_asset(ref, base_dir, root_dir)
        return f"{prefix}{quote}{_file_to_data_uri(asset)}{quote}"

    html = _ASSET_ATTR_RE.sub(_replace_asset, html)
    return html.encode("utf-8")
