"""Where the storages of the shop stand on the hex grid (no Unreal dependency).

Rule: one storage per cell. Each storage gets its own island cell that is neither a road
nor taken by anything else, and that touches a road tile: the customers only walk on the
road, so every storage is pushed from its cell centre towards the closest road path.
"""
import math

import layout as L

# actor label -> cell (q, r)
STORAGE_CELLS = {
    "Shelf_Carrot": (0, 4),
    "Shelf_Corn": (1, 3),
    "Shelf_Pumpkin": (2, 4),
    "Shelf_Tomato": (1, 5),
}
CHECKOUT_CELL = (-1, 4)

YAW = 135.0          # every storage faces the game camera
ROAD_PUSH = 110.0    # uu from the cell centre towards the road (the cell inradius is ~267)


def neighbours(c):
    return [(c[0] + dq, c[1] + dr) for dq, dr in L.DIRS]


def road_segments():
    """Road paths as world segments, centre to centre of linked road tiles."""
    links = L.road_links()
    segs = set()
    for c, edges in links.items():
        for e in edges:
            n = (c[0] + L.DIRS[e // 60][0], c[1] + L.DIRS[e // 60][1])
            segs.add(tuple(sorted((c, n))))
    return [(L.to_world(*a), L.to_world(*b)) for a, b in segs]


def closest_on_segment(p, a, b):
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)))
    return ax + t * dx, ay + t * dy


def placement(cell):
    """World (x, y) of a storage in its cell: centre pushed towards the closest road path."""
    cx, cy = L.to_world(*cell)
    best = min((closest_on_segment((cx, cy), a, b) for a, b in road_segments()),
               key=lambda q: math.hypot(q[0] - cx, q[1] - cy))
    d = math.hypot(best[0] - cx, best[1] - cy)
    k = min(ROAD_PUSH, d) / d if d else 0.0
    return cx + (best[0] - cx) * k, cy + (best[1] - cy) * k


def cell_of(x, y):
    """World position -> axial cell (cube rounding)."""
    r = y / (L.HEX * 0.8660254)
    q = x / L.HEX - 0.5 * r
    s = -q - r
    rq, rr, rs = round(q), round(r), round(s)
    dq, dr, ds = abs(rq - q), abs(rr - r), abs(rs - s)
    if dq > dr and dq > ds:
        rq = -rr - rs
    elif dr > ds:
        rr = -rq - rs
    return rq, rr


def check(cells):
    """Raises if two entries share a cell, or a cell is off the island, a road, or off the road."""
    roads = L.road_links()
    seen = {}
    for name, c in cells.items():
        if c in seen:
            raise ValueError(f"{name} and {seen[c]} share cell {c}: one storage per cell")
        seen[c] = name
        if not L.on_island(*c):
            raise ValueError(f"{name}: cell {c} is off the island")
        if c in roads:
            raise ValueError(f"{name}: cell {c} is a road")
        if not any(n in roads for n in neighbours(c)):
            raise ValueError(f"{name}: cell {c} does not touch the road")


check({**STORAGE_CELLS, "Checkout": CHECKOUT_CELL})
