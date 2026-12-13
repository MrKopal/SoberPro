"""Original offline artwork. All paths share a 40-unit drawing square."""

import math
from PyQt6.QtCore import QRectF
from PyQt6.QtSvg import QSvgRenderer


def path(d, width=2, solid=False):
    return f'<path d="{d}" stroke-width="{width}" fill="{"INK" if solid else "none"}"/>'


def dot(r=2, x=20, y=20):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="INK" stroke="none"/>'


def ring(r=18, width=2):
    return f'<circle cx="20" cy="20" r="{r}" stroke-width="{width}"/>'


def radial(shape, count=4):
    return "".join(
        f'<g transform="rotate({360 * i / count} 20 20)">{shape}</g>' for i in range(count)
    )


def star(n, inner):
    points = []
    for i in range(2 * n):
        r = inner if i % 2 else 19
        a = i * math.pi / n
        points.append(f"{20 + r * math.sin(a):.2f} {20 - r * math.cos(a):.2f}")
    return "M" + "L".join(points) + "Z"


def pixels(*rows):
    return "".join(
        f'<rect x="{4 * x + 2}" y="{4 * y + 2}" width="4" height="4" fill="INK" stroke="none"/>'
        for y, row in enumerate(rows)
        for x, bit in enumerate(row)
        if bit == "#"
    )


arms = radial(path("M20 2V14", 3))
plus = path("M2 20H38M20 2V38")
corners = radial(path("M4 13V4H13", 3))
chevron = path("M7 25L20 12L33 25", 3)
diamond = path("M20 2L38 20L20 38L2 20Z")
heart = "M20 36C16 31 2 22 2 13C2 4 14 0 20 11C26 0 38 4 38 13C38 22 24 31 20 36Z"
petal = path("M20 17C8 -3 32 -3 20 17Z")

# Cross, Dot and Ring use the original pixel-aligned, outlined painter.
CATEGORIES = {
    "Classic": {
        "Cross": "",
        "Plus": plus,
        "Pinpoint": arms + dot(),
        "Bold": radial(path("M20 3V16", 6)),
        "Scope": ring(13) + plus,
        "Split T": path("M2 20H15M25 20H38M20 25V38", 4),
        "Compass": radial(path("M16 2H24L20 15Z", 1, True)),
        "Diagonal": path("M6 6L34 34M34 6L6 34", 3),
        "Bracket": corners + dot(),
        "Boxed": arms + path("M15 15H25V25H15Z"),
    },
    "Minimal": {
        "Needle": path("M20 3V16M20 24V37M13 20H27", 1.5),
        "Dash": path("M3 20H16M24 20H37", 3),
        "Micro": path("M13 20H27M20 13V27"),
        "Peak": chevron,
        "Diamond": diamond,
        "Open T": path("M4 14H36M20 14V34"),
        "North": path("M20 4V15") + dot(),
        "Flanks": path("M14 11L5 20L14 29M26 11L35 20L26 29"),
        "Tripod": radial(path("M20 4V13"), 3),
        "Square": path("M10 10H30V30H10Z"),
    },
    "Dots": {
        "Dot": "",
        "Speck": dot(3),
        "Core": dot(9),
        "Hollow": ring(7, 4),
        "Orbit": dot(5) + radial(dot(2, 20, 5)),
        "Trinity": radial(dot(4, 20, 10), 3),
        "Ellipsis": dot(3) + dot(3, 7) + dot(3, 33),
        "Halo": radial(dot(2, 20, 5), 10),
        "Quads": radial(dot(4, 12, 12)),
        "Pip": dot(4) + path("M8 28Q20 39 32 28", 3),
    },
    "Circles": {
        "Ring": "",
        "Bullseye": ring() + dot(4),
        "Echo": ring() + ring(11),
        "Eclipse": ring(14, 8),
        "Gaps": radial(path("M7 12Q20 -3 33 12", 3)),
        "Radar": ring(16) + path("M20 20L31 9M9 20A11 11 0 0 1 20 9") + dot(),
        "Reticle": ring(15) + radial(path("M20 1V10", 3)) + dot(),
        "Crescent": path("M28 3A18 18 0 1 0 28 37Q6 20 28 3Z", 1, True),
        "Venn": radial(path("M20 20A9 9 0 1 1 20 19"), 2),
        "Lens": ring(16) + path("M9 16Q11 9 18 9", 3) + dot(),
    },
    "Tactical": {
        "Sight": corners + plus,
        "Range": chevron + path("M20 23V37M12 30H28M15 35H25"),
        "Delta": path("M20 3L38 34H2Z", 3) + dot(),
        "Hex": path("M20 2L36 11V29L20 38L4 29V11Z") + arms,
        "Ladder": path("M2 18H38M20 4V38M6 24H34M10 30H30M15 36H25"),
        "Fangs": radial(path("M13 4H27L20 12Z"), 3) + dot(),
        "Anchor": path("M2 14H13M27 14H38M20 20V37M11 28L20 19L29 28", 3),
        "Sector": radial(path("M6 15L13 3H27L34 15", 3), 2) + dot(),
        "Acquisition": path("M13 5H5V35H13M27 5H35V35H27", 3) + chevron,
        "Vector": radial(path("M3 12V3H12M3 3L14 14")) + ring(5),
    },
    "Cute": {
        "Heart": path(heart, 2.5),
        "Love": path(heart, 1, True),
        "Daisy": radial(petal, 6) + dot(3),
        "Bow": path("M17 17Q-5 -7 5 26L17 22M23 17Q45 -7 35 26L23 22M17 23L11 36M23 23L29 36", 2.5)
        + ring(4),
        "Kitten": path("M5 19L5 5L15 12Q20 10 25 12L35 5V19C43 42 -3 42 5 19Z")
        + dot(1.8, 13, 22)
        + dot(1.8, 27, 22)
        + path("M18 26L20 28L22 26"),
        "Paw": path("M10 27Q20 8 30 27Q37 39 20 34Q3 39 10 27Z", 1, True)
        + dot(4, 6, 17)
        + dot(4, 15, 8)
        + dot(4, 25, 8)
        + dot(4, 34, 17),
        "Twinkle": path(star(4, 6), 1, True) + dot(2, 32, 8),
        "Butterfly": path(
            "M20 20Q-2 -10 4 17L10 22Q2 41 16 32ZM20 20Q42 -10 36 17L30 22Q38 41 24 32Z"
        )
        + path("M20 12V28"),
        "Pixel love": pixels(
            ".........",
            ".##...##.",
            "####.####",
            "#########",
            ".#######.",
            "..#####..",
            "...###...",
            "....#....",
            ".........",
        ),
        "Smile": ring(17) + dot(2, 14, 16) + dot(2, 26, 16) + path("M12 24Q20 34 28 24", 2.5),
    },
    "Creative": {
        "Nova": path(star(5, 8)),
        "Crystal": diamond + path("M2 20H38L20 29L2 20L20 11L38 20"),
        "Snow": radial(path("M20 2V20M14 6L20 12L26 6"), 6),
        "Shuriken": path(star(8, 9), 1, True),
        "Spiral": path("M20 20C12 12 33 8 30 22C27 40 0 32 5 16C10 -4 39 1 38 24", 3),
        "Atom": radial('<ellipse cx="20" cy="20" rx="7" ry="18" stroke-width="1.6"/>', 3) + dot(),
        "Pixel": pixels(
            "...###...",
            "....#....",
            "....#....",
            "#...#...#",
            "####.####",
            "#...#...#",
            "....#....",
            "....#....",
            "...###...",
        ),
        "Bolt": path("M25 2L6 23H18L14 38L34 15H22Z", 1, True),
        "Cube": path("M20 2L36 11V29L20 38L4 29V11ZM4 11L20 20L36 11M20 20V38"),
        "Prism": radial(path("M20 2L35 29H5Z"), 2),
    },
}
PRESETS = {k: v for group in CATEGORIES.values() for k, v in group.items()}


def draw_svg(painter, content, color, rect, units=40):
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {units} {units}" '
        f'fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round">'
        f"{content.replace('INK', color)}</svg>"
    )
    QSvgRenderer(svg.encode()).render(painter, QRectF(rect))
