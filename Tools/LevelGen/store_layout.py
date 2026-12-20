"""Where the storages of the shop stand on the hex grid (no Unreal dependency).

Rule: one storage per cell. Each storage gets its own island cell that is neither a road
nor taken by anything else, stands at the centre of it and faces the camera. The hex tile
of the cell is a plank floor (shop_floor.py). The customers only walk on the road and on the shop
floor, so the road comes to each storage: layout.SHOP_DOORS gives every storage cell a
neighbouring road tile whose road runs into it (a dead end), and the customer steps from
the end of it onto the floor.
"""
import layout as L

# actor label -> cell (q, r): left to right along the street, in the order they are unlocked
CROP_ORDER = ["Carrot", "Corn", "Tomato", "Pumpkin", "Strawberry", "Potato"]
STORAGE_CELLS = {f"Shelf_{crop}": L.cell(k + 1, L.SHOP_ROW) for k, crop in enumerate(CROP_ORDER)}
CHECKOUT_CELL = L.cell(0, L.SHOP_ROW)      # by the entrance, first thing the customers pass

YAW = 135.0          # every storage faces the game camera
FLOOR_TOP = 0.0      # the floor tiles are level with the lawn


def neighbours(c):
    return [(c[0] + dq, c[1] + dr) for dq, dr in L.DIRS]


def placement(cell):
    """World (x, y) of a storage: the centre of its cell."""
    return L.to_world(*cell)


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
