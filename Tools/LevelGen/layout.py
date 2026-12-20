"""Layout of the medieval level (no Unreal dependency).

Hex grid in axial coordinates (q, r). Angles are in the Unreal frame (degrees, 0 = +X, 90 = +Y,
yaw direction). A KayKit hex tile is 2 m flat to flat, scaled by SCALE.

The island reads like a little market town, seen from the game camera (screen up = world +X +Y):

            back lawn
    [Checkout][Carrot][Corn][Tomato][Pumpkin][Strawberry][Potato]   shop: one plank floor
  <=================== market street ===========================    customers come in from the left
            [bed  ]  [carrot][corn ][tomato][pumpkin][strawb.][potato]   first plot of each crop
                         lane (the player walks between the rows)
                     [carrot][corn ][tomato][pumpkin][strawb.][potato]   more plots later

Each crop has its column: its shelf right above the street, its plots right below, so the player
carries the harvest straight up across the street. The town grows from the left (the entrance and
the checkout) to the right, one crop at a time (progression.py), then onto the land for sale
(expansions.py).

Columns and rows: cell(k, j) is column k (left to right on screen) and row j (0 = the street,
+1 the shop, -1 the first plots, -2 the lane, -3 the second plots, +2 the back lawn).

build_layout() returns a list of placements:
    {"asset": name, "q": q, "r": r, "yaw": deg, "z": offset_z, "kind": "tile"|"prop"}
"""
import random

SCALE = 8.0 / 3.0           # 1 tile = 5.33 m flat to flat
HEX = 200.0 * SCALE         # distance between neighbouring centres (uu)
TILE_HEIGHT = 100.0 * SCALE
SEED = 1207

# Neighbour directions: index k -> angle 60*k (Unreal frame)
DIRS = [(1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1)]

# Sides joined by the road for each tile, at yaw 0 (Unreal frame).
ROAD_TILES = {
    "A": {0}, "B": {0, 180}, "C": {0, 60}, "D": {0, 120},
    "E": {0, 60, 180}, "F": {0, 180, 300}, "G": {0, 120, 240},
    "H": {0, 60, 120}, "I": {0, 60, 120, 240}, "J": {0, 60, 180, 240},
    "K": {0, 60, 120, 180}, "L": {60, 120, 180, 240, 300},
    "M": {0, 60, 120, 180, 240, 300},
}

# cell(k, j): one step right on screen is (-1, +1), one step up is (0, +1)
ORIGIN = (5, 1)             # cell(0, 0): the street in front of the checkout


def cell(k, j):
    return (ORIGIN[0] - k, ORIGIN[1] + k + j)


def column_row(c):
    k = ORIGIN[0] - c[0]
    return k, c[1] - ORIGIN[1] - k


SHOP_ROW, STREET_ROW, FIRST_ROW, LANE_ROW, SECOND_ROW, BACK_ROW = 1, 0, -1, -2, -3, 2
FIRST_COLUMN, LAST_COLUMN = -1, 7          # -1: the entrance; 7: lawn past the last crop
STREET_END = 6                              # the street stops at the last shelf
# corners left out so the island is not a plain parallelogram
CUT = {(-1, BACK_ROW), (7, BACK_ROW), (6, BACK_ROW), (7, SECOND_ROW), (-1, SECOND_ROW)}

ISLAND = {cell(k, j) for k in range(FIRST_COLUMN, LAST_COLUMN + 1)
          for j in range(SECOND_ROW, BACK_ROW + 1) if (k, j) not in CUT}


def dist(q, r):
    return max(abs(q), abs(r), abs(q + r))


def to_world(q, r):
    return (HEX * (q + 0.5 * r), HEX * (0.8660254 * r))


def on_island(q, r):
    return (q, r) in ISLAND


def island_cells():
    return sorted(ISLAND)


# bounding hexagon (navmesh, scatter grids): the middle of the island and how far it reaches
CENTER = cell(3, 0)
RADIUS = max(dist(q - CENTER[0], r - CENTER[1]) for q, r in ISLAND)
CENTER_WORLD = to_world(*CENTER)


def dir_index(a, b):
    d = (b[0] - a[0], b[1] - a[1])
    return DIRS.index(d)


def match(pieces, needed):
    """Finds (piece, yaw) whose turned sides == needed."""
    for name, edges in pieces.items():
        for k in range(6):
            yaw = 60 * k
            if {(e + yaw) % 360 for e in edges} == needed:
                return name, yaw
    raise ValueError(f"No piece for {sorted(needed)}")


ROAD_EXIT = cell(FIRST_COLUMN, STREET_ROW)  # left end: the customers come in here
EXIT_ANGLE = 300                             # the street leaves the island towards the left

# Shop cell -> the street cell in front of it (its door): the customers only walk on the road
# and on the shop floor; where they serve themselves is set by store_layout.py.
SHOP_COLUMNS = range(0, STREET_END + 1)      # 0 is the checkout, then one shelf per crop
SHOP_DOORS = {cell(k, SHOP_ROW): cell(k, STREET_ROW) for k in SHOP_COLUMNS}


def road_links():
    """Road cell -> angles (deg, Unreal frame) of the sides joined by the road."""
    street = [cell(k, STREET_ROW) for k in range(FIRST_COLUMN, STREET_END + 1)]
    links = {}
    for a, b in zip(street, street[1:]):
        links.setdefault(a, set()).add(60 * dir_index(a, b))
        links.setdefault(b, set()).add(60 * dir_index(b, a))
    links[ROAD_EXIT].add(EXIT_ANGLE)
    for shop, door in SHOP_DOORS.items():
        links[door].add(60 * dir_index(door, shop))
    return links


def build_layout():
    """Flat island: the street and lawn, no relief and no trees."""
    rng = random.Random(SEED)
    out = []
    links = road_links()
    for c, edges in links.items():
        name, yaw = match(ROAD_TILES, edges)
        variant = "_detail" if rng.random() < 0.35 else ""
        out.append({"asset": f"hex_forest_road{name}{variant}", "q": c[0], "r": c[1],
                    "yaw": yaw, "kind": "tile"})
    for q, r in island_cells():
        if (q, r) in links:
            continue
        if (q, r) in SHOP_DOORS:      # shop floor: plain tile, painted as planks
            out.append({"asset": "hex_forest", "q": q, "r": r, "yaw": 0, "kind": "tile",
                        "floor": True})
            continue
        out.append({"asset": "hex_forest_detail" if rng.random() < 0.3 else "hex_forest",
                    "q": q, "r": r, "yaw": rng.randrange(6) * 60, "kind": "tile"})
    return out


TRASH_CELL = cell(FIRST_COLUMN, FIRST_ROW)    # by the entrance, next to the first plots
PLAYER_START_CELL = cell(1, STREET_ROW)   # on the street, by the first pad (progression.py)
