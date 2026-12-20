"""Unit tests for polyglot_png.bundler (`pack --bundle`)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image
import pytest

from polyglot_png.bundler import BundleError, bundle_project


def test_bundle_project_inlines_css_js_images_and_css_urls(tmp_path: Path) -> None:
    app_dir = tmp_path / "mini_site"
    assets_dir = app_dir / "assets"
    assets_dir.mkdir(parents=True)

    # Create a small PNG icon/image inside assets/
    logo_path = assets_dir / "logo.png"
    Image.new("RGBA", (8, 8), (0, 200, 120, 255)).save(logo_path, format="PNG")

    (app_dir / "style.css").write_text(
        "body { background-image: url('./assets/logo.png'); color: #fff; }\n",
        encoding="utf-8",
    )
    (app_dir / "app.js").write_text(
        'const tricky = "</script>"; console.log("Türkçe bundle");\n',
        encoding="utf-8",
    )
    (app_dir / "index.html").write_text(
        '<!DOCTYPE html><html><head>'
        '<link rel="stylesheet" href="style.css">'
        '<link rel="icon" href="assets/logo.png">'
        '<link rel="stylesheet" href="https://example.com/external.css">'
        '</head><body>'
        '<img src="assets/logo.png" alt="logo">'
        '<script src="app.js"></script>'
        '</body></html>',
        encoding="utf-8",
    )

    bundled = bundle_project(app_dir).decode("utf-8")

    # Local CSS, JS, and PNGs should be inlined
    assert "<style>" in bundled
    assert "data:image/png;base64," in bundled
    assert 'src="app.js"' not in bundled
    assert 'href="style.css"' not in bundled
    assert "<\\/script>" in bundled
    assert "Türkçe bundle" in bundled
    # External URLs must remain untouched
    assert 'href="https://example.com/external.css"' in bundled


def test_bundle_project_blocks_path_traversal_and_missing_assets(tmp_path: Path) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_text("top-secret", encoding="utf-8")

    app_dir = tmp_path / "site"
    app_dir.mkdir()
    (app_dir / "index.html").write_text(
        '<script src="../secret.txt"></script>', encoding="utf-8"
    )
    with pytest.raises(BundleError, match="escapes bundle root"):
        bundle_project(app_dir)

    (app_dir / "index.html").write_text(
        '<link rel="stylesheet" href="missing.css">', encoding="utf-8"
    )
    with pytest.raises(BundleError, match="not found"):
        bundle_project(app_dir)
