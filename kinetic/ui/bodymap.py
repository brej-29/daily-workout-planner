"""Faceted front/back body map drawn in SVG.

Each muscle group from the exercise catalog maps to one or more polygons.
Primary muscles glow, secondary muscles tint, and a ``heat`` mode colours
every group by training volume for the progress page. The right side of each
figure mirrors the left around the figure's centre line.
"""
from __future__ import annotations

from html import escape

# Left-side polygons for the FRONT figure (centre x = 55). Mirrored automatically.
FRONT = {
    "neck": [[(51, 27), (59, 27), (60, 33), (50, 33)]],
    "traps": [[(50, 31), (42, 36), (50, 35)]],
    "shoulders": [[(41, 36), (32, 40), (29, 51), (36, 50), (42, 41)]],
    "chest": [[(43, 38), (54.4, 39), (54.4, 53), (45, 54), (38.5, 48), (40, 41)]],
    "biceps": [[(29, 53), (36, 51), (35.5, 66), (29, 68), (27.5, 60)]],
    "forearms": [[(27.5, 70), (35, 68), (32.5, 88), (26, 89), (25, 80)]],
    "abdominals": [[(46, 56), (54.4, 56), (54.4, 86), (48, 82)], [(39.5, 52), (45, 56), (47, 83), (41.5, 78), (39, 64)]],
    "abductors": [[(39, 82), (44, 87), (42.5, 99), (37.5, 95)]],
    "adductors": [[(48.5, 92), (54, 95), (52, 117), (47.5, 110)]],
    "quadriceps": [[(38, 98), (46, 95), (48, 110), (51, 121), (48.5, 139), (40.5, 139), (36.5, 120)]],
    "calves": [[(39.5, 146), (47.5, 146), (46.5, 173), (42.5, 178), (38.5, 163)]],
}
FRONT_BASE = [
    [(50, 4), (60, 4), (64, 14), (60, 26), (50, 26), (46, 14)],  # head (left half drawn whole)
    [(26, 90), (32, 90), (31, 98), (25, 97)],  # hand
    [(40.5, 140), (48.5, 140), (47.5, 145), (39.5, 145)],  # knee
    [(42.5, 179), (46.5, 174), (48, 183), (40, 184)],  # foot
]
BACK = {
    "neck": [[(51, 27), (59, 27), (60, 31), (50, 31)]],
    "traps": [[(55, 29), (42, 36), (50, 42), (55, 54)]],
    "shoulders": [[(41, 36), (32, 40), (29, 51), (36, 50), (42, 40)]],
    "triceps": [[(29, 53), (36, 51), (36, 66), (29.5, 68), (27.5, 60)]],
    "forearms": [[(27.5, 70), (35, 68), (32.5, 88), (26, 89), (25, 80)]],
    "middle back": [[(50, 43), (55, 55), (55, 62), (48, 60), (45, 47)]],
    "lats": [[(42, 41), (45, 48), (48, 61), (47, 74), (41, 77), (38.5, 58), (40, 46)]],
    "lower back": [[(48, 63), (55, 64), (55, 82), (48, 80)]],
    "glutes": [[(40, 83), (55, 86), (55, 103), (43, 105), (38.5, 95)]],
    "abductors": [[(38, 80), (41, 81), (38.5, 93), (36.5, 89)]],
    "hamstrings": [[(38.5, 107), (53, 107), (51, 139), (41, 139), (37.5, 122)]],
    "calves": [[(39, 146), (50, 146), (49, 162), (44.5, 177), (38.5, 163)]],
}
BACK_BASE = [
    [(50, 4), (60, 4), (64, 14), (60, 26), (50, 26), (46, 14)],
    [(26, 90), (32, 90), (31, 98), (25, 97)],
    [(41, 140), (51, 140), (50, 145), (39, 145)],
    [(43, 178), (49, 163), (49, 183), (41, 184)],
]


def _poly(pts, dx: float, mirror: bool) -> str:
    if mirror:
        pts = [(110 - x, y) for x, y in pts]
    return " ".join(f"{x + dx:.1f},{y:.1f}" for x, y in pts)


def _figure(groups: dict, base: list, dx: float, cls_for, style_for) -> str:
    out = []
    for poly in base:
        out.append(f"<polygon class='base' points='{_poly(poly, dx, False)}'/>")
        if poly is not base[0]:
            out.append(f"<polygon class='base' points='{_poly(poly, dx, True)}'/>")
    for muscle, polys in groups.items():
        cls = cls_for(muscle)
        style = style_for(muscle)
        for poly in polys:
            for mirror in (False, True):
                out.append(f"<polygon class='m {cls}' style='{style}' points='{_poly(poly, dx, mirror)}'><title>{escape(muscle)}</title></polygon>")
    return "".join(out)


def body_svg(primary=(), secondary=(), color: str = "#FF5B23", heat: dict | None = None, labels: bool = False) -> str:
    prim, sec = set(primary), set(secondary) - set(primary)

    if heat:
        top = max(heat.values()) or 1

        def cls_for(m):
            return "h" if heat.get(m) else ""

        def style_for(m):
            v = heat.get(m, 0) / top
            if not v:
                return ""
            return f"fill:{color};fill-opacity:{0.18 + 0.82 * v:.2f};stroke:#FFD0B8;stroke-opacity:{0.2 + 0.6 * v:.2f}"
    else:
        def cls_for(m):
            return "p" if m in prim else ("s" if m in sec else "")

        def style_for(m):
            return f"--c:{color}" if (m in prim or m in sec) else ""

    lab = ""
    if labels:
        lab = ("<text x='55' y='196' text-anchor='middle' style='font:600 6px JetBrains Mono,monospace;letter-spacing:.2em;fill:#918C84'>FRONT</text>"
               "<text x='165' y='196' text-anchor='middle' style='font:600 6px JetBrains Mono,monospace;letter-spacing:.2em;fill:#918C84'>BACK</text>")
    return (
        "<svg class='k-body' viewBox='18 0 184 200' xmlns='http://www.w3.org/2000/svg'>"
        + _figure(FRONT, FRONT_BASE, 0, cls_for, style_for)
        + _figure(BACK, BACK_BASE, 110, cls_for, style_for)
        + lab + "</svg>"
    )
