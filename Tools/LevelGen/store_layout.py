"""Where the storages of the shop stand on the hex grid (no Unreal dependency).

Rule: one storage per cell. Each storage gets its own island cell that is neither a road
nor taken by anything else. The customers only walk on the road, so the road comes to each
storage: layout.SHOP_DOORS gives every storage cell a neighbouring road tile whose road runs
into it (a dead end). The point where a customer is served is put at the end of that dead
end, just inside the road tile, and the storage stands behind it, facing the camera.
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
# uu from the cell centre to the service point, towards the door tile. The shared edge is
# at ~267 and the road of a dead end stops short of it, so the point goes well into the door.
DOOR_REACH = 400.0
# the checkout is reached from the side: deeper, it would stand outside its own cell
DOOR_REACH_BY_CELL = {CHECKOUT_CELL: 300.0}


def neighbours(c):
    return [(c[0] + dq, c[1] + dr) for dq, dr in L.DIRS]


def service_point(cell):
    """World (x, y) where a customer is served: on the road of the cell's door tile."""
    cx, cy = L.to_world(*cell)
    dx, dy = L.to_world(*L.SHOP_DOORS[cell])
    k = DOOR_REACH_BY_CELL.get(cell, DOOR_REACH) / math.hypot(dx - cx, dy - cy)
    return cx + (dx - cx) * k, cy + (dy - cy) * k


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
    """Raises if two entries share a cell, or a cell is off the island, a road, or has no door."""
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
        door = L.SHOP_DOORS.get(c)
        if door is None or door not in roads or door not in neighbours(c):
            raise ValueError(f"{name}: cell {c} has no road door next to it (layout.SHOP_DOORS)")


check({**STORAGE_CELLS, "Checkout": CHECKOUT_CELL})
