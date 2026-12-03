"""The menu bar app's images are rendered from one SVG, byte for byte (U1067)."""

from __future__ import annotations

import importlib.util
import plistlib
import struct
import sys
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "app_art.py"


def _load():
    spec = importlib.util.spec_from_file_location("app_art_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    # Its dataclasses resolve their annotations through sys.modules.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


art = _load()


@pytest.fixture(scope="module")
def made() -> dict[Path, bytes]:
    return art.rendered()


def _pixels(data: bytes) -> tuple[int, int, list[tuple[int, int, int, int]]]:
    """An 8 bit RGBA PNG with filter 0 rows, as app_art writes it."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width, height, depth, kind = struct.unpack(">IIBB", data[16:26])
    assert (depth, kind) == (8, 6)
    at, idat = 8, b""
    while at < len(data):
        (length,) = struct.unpack(">I", data[at : at + 4])
        if data[at + 4 : at + 8] == b"IDAT":
            idat += data[at + 8 : at + 8 + length]
        at += 12 + length
    raw = zlib.decompress(idat)
    stride = width * 4 + 1
    assert all(raw[row * stride] == 0 for row in range(height))
    pixels = [
        tuple(raw[row * stride + 1 + x * 4 : row * stride + 5 + x * 4])
        for row in range(height)
        for x in range(width)
    ]
    return width, height, pixels


def test_every_committed_image_rebuilds_from_the_svg_byte_for_byte(made):
    assert art.stale(made) == [], (
        "run .venv/bin/python scripts/app_art.py render and commit the images"
    )


def test_rendering_twice_gives_the_same_bytes(made):
    again = art.render(art.SOURCE.read_text(), "menubar", 36)
    assert again == made[art.ART / f"MenuBarMark{art.RETINA}.png"]


def test_the_menu_bar_images_are_black_on_clear_at_18_points(made):
    for name, size in (("MenuBarMark.png", 18), (f"MenuBarMark{art.RETINA}.png", 36)):
        width, height, pixels = _pixels(made[art.ART / name])
        assert (width, height) == (size, size)
        assert {p[:3] for p in pixels} == {(0, 0, 0)}, f"{name} is not black alone"
        alphas = {p[3] for p in pixels}
        assert 0 in alphas and 255 in alphas, f"{name} has no clear or no solid pixel"
        # The corners lie outside the disc.
        assert pixels[0][3] == 0 and pixels[-1][3] == 0


def test_the_iconset_has_every_size_iconutil_needs(made):
    icons = {path.name: data for path, data in made.items() if path.parent == art.ICONSET}
    expected = {
        f"icon_{p}x{p}{suffix}.png": p * scale
        for p in (16, 32, 128, 256, 512)
        for suffix, scale in (("", 1), (art.RETINA, 2))
    }
    assert set(icons) == set(expected)
    for name, size in expected.items():
        width, height, pixels = _pixels(icons[name])
        assert (width, height) == (size, size), name
        # Coloured, on a rounded square with clear corners, as macOS's grid has.
        assert pixels[0][3] == 0, name
        assert pixels[(size // 2) * size + size // 2][3] == 255, name
    _, _, big = _pixels(icons[f"icon_512x512{art.RETINA}.png"])
    assert len({p[:3] for p in big if p[3] == 255}) > 4, "the app icon is not in colour"


def test_a_changed_svg_changes_the_images():
    source = art.SOURCE.read_text()
    changed = source.replace('fill="#e4572e"', 'fill="#2e57e4"')
    assert changed != source
    assert art.render(changed, "icon", 64) != art.render(source, "icon", 64)
    assert art.render(changed, "menubar", 18) == art.render(source, "menubar", 18)


def test_check_names_an_image_that_differs(tmp_path, monkeypatch, capsys):
    target = tmp_path / "MenuBarMark.png"
    target.write_bytes(b"not the render")
    monkeypatch.setattr(art, "ICONSET", tmp_path / "AppIcon.iconset")
    monkeypatch.setattr(art, "ROOT", tmp_path)
    monkeypatch.setattr(art, "targets", lambda: {target: ("menubar", 18)})
    assert art.main(["check"]) == 1
    assert "MenuBarMark.png" in capsys.readouterr().out
    assert art.main(["render"]) == 0
    assert art.main(["check"]) == 0


def test_a_stray_file_in_the_iconset_is_stale(tmp_path, monkeypatch):
    iconset = tmp_path / "AppIcon.iconset"
    iconset.mkdir()
    (iconset / "icon_9x9.png").write_bytes(b"")
    monkeypatch.setattr(art, "ICONSET", iconset)
    assert art.stale({}) == [iconset / "icon_9x9.png"]


@pytest.mark.parametrize(
    "fragment",
    [
        '<path id="x" d="M 0 0 C 1 1 2 2 3 3 Z"/>',
        '<path id="x" d="m 0 0 l 1 1 z"/>',
        '<path id="x" fill-rule="evenodd" d="M 0 0 L 1 1 Z"/>',
        '<ellipse id="x" cx="1" cy="1" rx="1" ry="2"/>',
    ],
)
def test_svg_outside_the_subset_is_refused(fragment):
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024"><g id="menubar">'
        + fragment.replace('id="x" ', 'fill="#000000" ')
        + "</g></svg>"
    )
    with pytest.raises(ValueError):
        art.layers(svg, "menubar", 18)


def test_the_plist_names_the_icon_and_bundle_sh_places_it():
    plist = plistlib.loads((ROOT / "app" / "Bundle" / "Info.plist").read_bytes())
    assert plist["CFBundleIconFile"] == "AppIcon"
    script = (ROOT / "app" / "scripts" / "bundle.sh").read_text()
    assert (
        'iconutil -c icns Art/AppIcon.iconset -o "$app/Contents/Resources/AppIcon.icns"' in script
    )
    assert 'cp Art/MenuBarMark*.png "$app/Contents/Resources/"' in script
    # Placed before the signature, which seals the resources.
    assert script.index("iconutil") < script.index("codesign --force")


def test_the_swift_mark_reads_the_name_the_script_writes():
    swift = (ROOT / "app" / "Sources" / "CrateEngine" / "MenuBarMark.swift").read_text()
    assert 'resourceName = "MenuBarMark"' in swift
    assert {name.split(art.RETINA)[0].removesuffix(".png") for name in art.MENU_BAR} == {
        "MenuBarMark"
    }
