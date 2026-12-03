"""Render the menu bar app's images from its one SVG source (U1067).

    .venv/bin/python scripts/app_art.py render   # rewrite every image
    .venv/bin/python scripts/app_art.py check    # exit 1 if any differs

`app/Art/mark.svg` holds the mark once; its `icon` group is the app icon and
its `menubar` group the black on clear template the menu bar tints. Every PNG
the app uses is rendered here, never drawn by hand per size.

The renderer is the standard library alone, so it gives the same bytes on
Linux and on the Mac with no package version to drift: a scanline rasterizer
over the small SVG subset the mark uses (`rect` with `rx`, `circle` filled or
stroked, `path` of absolute M, L, H, V, Z and circular A, `use` with translate
and a uniform scale), exact horizontal coverage and sixteen sub rows a pixel,
then a PNG written with zlib. It uses only arithmetic and square roots, which
IEEE rounds the same on every machine, and no trigonometry, which it does not.
An image is compared by its header and decompressed rows, so the pixels must
match byte for byte while the deflate stream, which the linked zlib decides,
may differ.
"""

from __future__ import annotations

import argparse
import re
import struct
import sys
import zlib
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "app" / "Art"
SOURCE = ART / "mark.svg"
ICONSET = ART / "AppIcon.iconset"
VIEW = 1024.0
SUBROWS = 16
SVG = "{http://www.w3.org/2000/svg}"
XLINK = "{http://www.w3.org/1999/xlink}href"

# The menu bar image is 18 points tall, at 1x and 2x (the suffix kept apart,
# since the repository scan reads a name and an at sign as an address).
RETINA = "@2x"
MENU_BAR = {"MenuBarMark.png": 18, f"MenuBarMark{RETINA}.png": 36}
# Every image iconutil needs to build an .icns, named as it expects.
ICON_SIZES = {
    f"icon_{points}x{points}{suffix}.png": points * scale
    for points in (16, 32, 128, 256, 512)
    for suffix, scale in (("", 1), (RETINA, 2))
}


def targets() -> dict[Path, tuple[str, int]]:
    """Each image's path, with the group it draws and its size in pixels."""
    made = {ART / name: ("menubar", size) for name, size in MENU_BAR.items()}
    made.update({ICONSET / name: ("icon", size) for name, size in ICON_SIZES.items()})
    return made


# Shapes, in pixel space. Each answers the spans it covers on one scanline.


@dataclass(frozen=True)
class Ring:
    """A filled disc when `inner` is 0, else the band between two radii."""

    cx: float
    cy: float
    inner: float
    outer: float

    def spans(self, y: float) -> list[tuple[float, float]]:
        dy = y - self.cy
        if abs(dy) >= self.outer:
            return []
        half = (self.outer * self.outer - dy * dy) ** 0.5
        if abs(dy) >= self.inner:
            return [(self.cx - half, self.cx + half)]
        hole = (self.inner * self.inner - dy * dy) ** 0.5
        return [(self.cx - half, self.cx - hole), (self.cx + hole, self.cx + half)]


@dataclass(frozen=True)
class RoundRect:
    x: float
    y: float
    width: float
    height: float
    radius: float

    def spans(self, y: float) -> list[tuple[float, float]]:
        if y < self.y or y >= self.y + self.height:
            return []
        r = self.radius
        # How far the scanline sits inside a corner's band, zero outside one.
        dy = max(self.y + r - y, y - (self.y + self.height - r), 0.0)
        inset = r - (r * r - dy * dy) ** 0.5 if dy > 0 else 0.0
        return [(self.x + inset, self.x + self.width - inset)]


@dataclass(frozen=True)
class Arc:
    """A circular arc from `start` to `end` about a centre, clockwise on screen
    (angle increasing with y down) when `sweep` is 1."""

    start: tuple[float, float]
    end: tuple[float, float]
    cx: float
    cy: float
    r: float
    sweep: int


def _diamond(x: float, y: float) -> float:
    """A stand in for the angle of (x, y), in [0, 4), rising as it does."""
    if y >= 0:
        return y / (x + y) if x >= 0 else 1 - x / (-x + y)
    return 2 - y / (-x - y) if x < 0 else 3 + x / (x - y)


@dataclass(frozen=True)
class Path_:
    """Closed contours of lines and arcs, filled by the nonzero rule."""

    lines: tuple[tuple[float, float, float, float], ...]
    arcs: tuple[Arc, ...]

    def spans(self, y: float) -> list[tuple[float, float]]:
        crossings: list[tuple[float, int]] = []
        for x0, y0, x1, y1 in self.lines:
            if y0 == y1 or not (min(y0, y1) <= y < max(y0, y1)):
                continue
            crossings.append((x0 + (y - y0) * (x1 - x0) / (y1 - y0), 1 if y1 > y0 else -1))
        for arc in self.arcs:
            dy = y - arc.cy
            if abs(dy) >= arc.r:
                continue
            half = (arc.r * arc.r - dy * dy) ** 0.5
            for x in (arc.cx - half, arc.cx + half):
                if _on_arc(arc, x - arc.cx, dy):
                    # Clockwise, the right side of a circle runs downward.
                    down = (x > arc.cx) == (arc.sweep == 1)
                    crossings.append((x, 1 if down else -1))
        crossings.sort()
        made: list[tuple[float, float]] = []
        winding = 0
        for index, (x, step) in enumerate(crossings):
            winding += step
            if winding != 0 and index + 1 < len(crossings):
                made.append((x, crossings[index + 1][0]))
        return made


def _on_arc(arc: Arc, dx: float, dy: float) -> bool:
    begin = _diamond(arc.start[0] - arc.cx, arc.start[1] - arc.cy)
    finish = _diamond(arc.end[0] - arc.cx, arc.end[1] - arc.cy)
    here = _diamond(dx, dy)
    if arc.sweep == 1:
        return (here - begin) % 4 <= (finish - begin) % 4
    return (begin - here) % 4 <= (begin - finish) % 4


# Reading the SVG.


@dataclass(frozen=True)
class Transform:
    """A uniform scale then a translation, all the mark needs."""

    scale: float = 1.0
    tx: float = 0.0
    ty: float = 0.0

    def then(self, outer: Transform) -> Transform:
        return Transform(
            self.scale * outer.scale,
            self.tx * outer.scale + outer.tx,
            self.ty * outer.scale + outer.ty,
        )

    def point(self, x: float, y: float) -> tuple[float, float]:
        return (x * self.scale + self.tx, y * self.scale + self.ty)


def parse_transform(text: str | None) -> Transform:
    made = Transform()
    # SVG applies the rightmost first, so read them right to left.
    for name, args in reversed(re.findall(r"(\w+)\s*\(([^)]*)\)", text or "")):
        values = [float(v) for v in re.split(r"[\s,]+", args.strip())]
        if name == "translate":
            step = Transform(1.0, values[0], values[1] if len(values) > 1 else 0.0)
        elif name == "scale" and (len(values) == 1 or values[0] == values[1]):
            step = Transform(values[0])
        else:
            raise ValueError(f"transform {name}({args}) is outside the subset this renderer draws")
        made = made.then(step)
    return made


def parse_path(d: str, at: Transform) -> Path_:
    tokens = re.findall(r"[MLHVAZ]|-?\d*\.?\d+(?:e-?\d+)?", d)
    if re.search(r"[mlhvaqtcsz]|[QTCS]", d):
        raise ValueError("path commands beyond absolute M, L, H, V, A and Z are outside the subset")
    lines: list[tuple[float, float, float, float]] = []
    arcs: list[Arc] = []
    index = 0
    command = ""
    x = y = sx = sy = 0.0

    def number() -> float:
        nonlocal index
        index += 1
        return float(tokens[index - 1])

    def line_to(nx: float, ny: float) -> None:
        nonlocal x, y
        lines.append((*at.point(x, y), *at.point(nx, ny)))
        x, y = nx, ny

    while index < len(tokens):
        if tokens[index].isalpha():
            command = tokens[index]
            index += 1
        if command == "M":
            x, y = sx, sy = number(), number()
            command = "L"
        elif command == "L":
            line_to(number(), number())
        elif command == "H":
            line_to(number(), y)
        elif command == "V":
            line_to(x, number())
        elif command == "Z":
            if (x, y) != (sx, sy):
                line_to(sx, sy)
            x, y = sx, sy
            command = ""
        elif command == "A":
            rx, ry, rotation = number(), number(), number()
            large, sweep, nx, ny = int(number()), int(number()), number(), number()
            if rx != ry or rotation != 0:
                raise ValueError("only circular arcs with no rotation are in the subset")
            arcs.append(_arc(at, (x, y), (nx, ny), rx, large, sweep))
            x, y = nx, ny
        else:
            raise ValueError(f"unexpected path token {tokens[index]!r}")
    return Path_(tuple(lines), tuple(arcs))


def _arc(
    at: Transform,
    start: tuple[float, float],
    end: tuple[float, float],
    r: float,
    large: int,
    sweep: int,
) -> Arc:
    """An SVG endpoint arc as its centre (SVG 1.1, F.6.5, with rx equal to ry)."""
    hx, hy = (start[0] - end[0]) / 2, (start[1] - end[1]) / 2
    room = max(0.0, (r * r - hx * hx - hy * hy) / (hx * hx + hy * hy))
    factor = room**0.5 * (-1 if large == sweep else 1)
    cx = factor * hy + (start[0] + end[0]) / 2
    cy = -factor * hx + (start[1] + end[1]) / 2
    return Arc(at.point(*start), at.point(*end), *at.point(cx, cy), r * at.scale, sweep)


@dataclass(frozen=True)
class Layer:
    shape: Ring | RoundRect | Path_
    colour: tuple[int, int, int]


def _colour(text: str) -> tuple[int, int, int]:
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", text):
        raise ValueError(f"colour {text!r} is not #rrggbb")
    return (int(text[1:3], 16), int(text[3:5], 16), int(text[5:7], 16))


# The attributes each element may carry; any other would draw in a browser and
# not here, so an edit that uses one is refused rather than rendered wrong.
ALLOWED = {
    "g": {"id", "display"},
    "rect": {"x", "y", "width", "height", "rx", "fill"},
    "circle": {"cx", "cy", "r", "fill", "stroke", "stroke-width"},
    "path": {"id", "d", "fill", "fill-rule"},
    "use": {"href", XLINK, "transform", "fill"},
}


def _allowed(el: ElementTree.Element) -> str:
    tag = el.tag.removeprefix(SVG)
    if tag not in ALLOWED:
        raise ValueError(f"element {tag!r} is outside the subset this renderer draws")
    extra = set(el.attrib) - ALLOWED[tag]
    if extra:
        raise ValueError(
            f"{tag} attribute(s) {sorted(extra)} are outside the subset this renderer draws"
        )
    return tag


def layers(svg_text: str, group: str, size: int) -> list[Layer]:
    """The group's shapes in paint order, scaled to `size` pixels."""
    root = ElementTree.fromstring(svg_text)
    if root.get("viewBox") != "0 0 1024 1024":
        raise ValueError("the mark's viewBox must be 0 0 1024 1024")
    defs = {el.get("id"): el for el in root.iter() if el.get("id")}
    found = defs.get(group)
    if found is None:
        raise ValueError(f"no group {group!r} in the mark")
    _allowed(found)
    scale = Transform(size / VIEW)
    made = []
    for el in found:
        tag = _allowed(el)
        at = parse_transform(el.get("transform")).then(scale)
        fill = el.get("fill")
        if tag == "use":
            href = el.get("href") or el.get(XLINK) or ""
            el = defs[href.removeprefix("#")]
            tag = _allowed(el)
            fill = el.get("fill") or fill
        if tag == "rect":
            x, y = at.point(float(el.get("x", 0)), float(el.get("y", 0)))
            k = at.scale
            shape = RoundRect(
                x,
                y,
                float(el.get("width")) * k,
                float(el.get("height")) * k,
                float(el.get("rx", 0)) * k,
            )
        elif tag == "circle":
            cx, cy = at.point(float(el.get("cx")), float(el.get("cy")))
            r = float(el.get("r")) * at.scale
            if fill == "none":
                half = float(el.get("stroke-width")) * at.scale / 2
                shape, fill = Ring(cx, cy, r - half, r + half), el.get("stroke")
            else:
                shape = Ring(cx, cy, 0.0, r)
        elif tag == "path":
            if el.get("fill-rule", "nonzero") != "nonzero":
                raise ValueError("only the nonzero fill rule is in the subset")
            shape = parse_path(el.get("d"), at)
        else:
            raise ValueError(f"element {tag!r} cannot be drawn on its own")
        made.append(Layer(shape, _colour(fill or "")))
    return made


# Rasterizing and writing.


def coverage_row(shape: Ring | RoundRect | Path_, row: int, size: int) -> list[float]:
    """Each pixel's covered fraction in one row: exact across, sampled down."""
    full = [0.0] * (size + 1)
    part = [0.0] * (size + 1)
    for sub in range(SUBROWS):
        for left, right in shape.spans(row + (sub + 0.5) / SUBROWS):
            left, right = max(left, 0.0), min(right, float(size))
            if right <= left:
                continue
            first, last = int(left), int(right)
            if first == last:
                part[first] += right - left
                continue
            part[first] += first + 1 - left
            full[first + 1] += 1.0
            full[last] -= 1.0
            part[last] += right - last
    made = []
    running = 0.0
    for x in range(size):
        running += full[x]
        made.append(min(1.0, (running + part[x]) / SUBROWS))
    return made


def render(svg_text: str, group: str, size: int) -> bytes:
    """The group drawn at `size` square pixels, as PNG bytes."""
    painted = layers(svg_text, group, size)
    pixels = bytearray()
    for row in range(size):
        # Premultiplied colour and alpha, painted over in order.
        rgb = [[0.0, 0.0, 0.0] for _ in range(size)]
        alpha = [0.0] * size
        for layer in painted:
            for x, cover in enumerate(coverage_row(layer.shape, row, size)):
                if cover <= 0.0:
                    continue
                keep = 1.0 - cover
                rgb[x] = [
                    c / 255 * cover + old * keep
                    for c, old in zip(layer.colour, rgb[x], strict=True)
                ]
                alpha[x] = cover + alpha[x] * keep
        pixels.append(0)
        for x in range(size):
            a = alpha[x]
            pixels.extend(round(c / a * 255) if a > 0 else 0 for c in rgb[x])
            pixels.append(round(a * 255))
    return png(size, size, bytes(pixels))


def png(width: int, height: int, raw: bytes) -> bytes:
    """An 8 bit RGBA PNG of rows already prefixed with filter type 0."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        )

    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def rendered(svg_text: str | None = None) -> dict[Path, bytes]:
    text = svg_text if svg_text is not None else SOURCE.read_text()
    return {path: render(text, group, size) for path, (group, size) in targets().items()}


def image(data: bytes) -> tuple[bytes, bytes]:
    """A PNG's header and its decompressed rows: the image itself, byte for
    byte, whichever zlib the interpreter links compressed it."""
    header = b""
    compressed = b""
    at = 8
    while at + 8 <= len(data):
        (length,) = struct.unpack(">I", data[at : at + 4])
        kind, body = data[at + 4 : at + 8], data[at + 8 : at + 8 + length]
        if kind == b"IHDR":
            header = body
        elif kind == b"IDAT":
            compressed += body
        at += 12 + length
    try:
        return header, zlib.decompress(compressed)
    except zlib.error:
        return header, b""


def same(path: Path, data: bytes) -> bool:
    if not path.is_file():
        return False
    committed = path.read_bytes()
    return committed == data or (data[:8] == committed[:8] and image(committed) == image(data))


def stale(made: dict[Path, bytes]) -> list[Path]:
    """Every image whose committed image differs, and any stray in the iconset."""
    differ = [path for path, data in made.items() if not same(path, data)]
    strays = sorted(set(ICONSET.glob("*")) - set(made)) if ICONSET.is_dir() else []
    return differ + strays


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("action", choices=("render", "check"))
    args = parser.parse_args(argv)
    made = rendered()
    if args.action == "check":
        found = stale(made)
        for path in found:
            print(f"differs from mark.svg: {path.relative_to(ROOT)}")
        return 1 if found else 0
    ICONSET.mkdir(parents=True, exist_ok=True)
    for path in sorted(set(ICONSET.glob("*")) - set(made)):
        path.unlink()
    for path, data in made.items():
        # An image already the same is left, so a render under another zlib
        # rewrites nothing.
        if not same(path, data):
            path.write_bytes(data)
            print(f"wrote {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
