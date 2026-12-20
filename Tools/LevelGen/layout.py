"""Layout du level medieval (sans dependance a Unreal).

Grille hexagonale en coordonnees axiales (q, r). Les angles sont exprimes dans le
repere Unreal (degres, 0 = +X, 90 = +Y, sens du yaw). Chaque tuile hex KayKit fait
2 m de plat a plat ; le tout est mis a l'echelle par SCALE.

build_layout() renvoie une liste de placements :
    {"asset": nom, "q": q, "r": r, "yaw": deg, "z": offset_z, "kind": "tile"|"prop"}
"""
import random

SCALE = 8.0 / 3.0           # 1 tuile = 5,33 m de plat a plat (2/3 de la taille initiale)
HEX = 200.0 * SCALE         # distance entre centres voisins (uu)
TILE_HEIGHT = 100.0 * SCALE
RADIUS = 3                  # rayon de l'ile (en tuiles), autour de CENTER
CENTER = (2, 4)             # cellule centrale : entre le magasin et les parcelles
SEED = 1207

# Directions voisines : index k -> angle 60*k (repere Unreal)
DIRS = [(1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1)]

# Bords relies par la route pour chaque tuile, a yaw 0 (repere Unreal).
ROAD_TILES = {
    "A": {0}, "B": {0, 180}, "C": {0, 60}, "D": {0, 120},
    "E": {0, 60, 180}, "F": {0, 180, 300}, "G": {0, 120, 240},
    "H": {0, 60, 120}, "I": {0, 60, 120, 240}, "J": {0, 60, 180, 240},
    "K": {0, 60, 120, 180}, "L": {60, 120, 180, 240, 300},
    "M": {0, 60, 120, 180, 240, 300},
}


def dist(q, r):
    return max(abs(q), abs(r), abs(q + r))


def to_world(q, r):
    return (HEX * (q + 0.5 * r), HEX * (0.8660254 * r))


def on_island(q, r):
    return dist(q - CENTER[0], r - CENTER[1]) <= RADIUS


def island_cells():
    cq, cr = CENTER
    return [(q, r) for q in range(cq - RADIUS, cq + RADIUS + 1)
            for r in range(cr - RADIUS, cr + RADIUS + 1) if on_island(q, r)]


CENTER_WORLD = to_world(*CENTER)


def dir_index(a, b):
    d = (b[0] - a[0], b[1] - a[1])
    return DIRS.index(d)


def match(pieces, needed):
    """Trouve (piece, yaw) dont les bords tournes == needed."""
    for name, edges in pieces.items():
        for k in range(6):
            yaw = 60 * k
            if {(e + yaw) % 360 for e in edges} == needed:
                return name, yaw
    raise ValueError(f"Aucune piece pour {sorted(needed)}")


def line(start, k, n):
    q, r = start
    dq, dr = DIRS[k]
    return [(q + dq * i, r + dr * i) for i in range(n)]


ROAD_EXIT = (5, 1)          # bord est : les clients arrivent par la

# Cellule d'un meuble du magasin -> cellule de route voisine dont la route entre dans la
# sienne (une impasse vers le meuble) : les clients ne marchent que sur la route, le point
# ou ils se servent est pose au bout de cette impasse (voir store_layout.py).
SHOP_DOORS = {
    (0, 4): (0, 3),     # Carrot
    (1, 3): (1, 2),     # Corn
    (2, 4): (2, 3),     # Pumpkin
    (1, 5): (1, 4),     # Tomato
    (-1, 4): (0, 3),    # caisse
}


def road_links():
    """Cellule de route -> angles (deg, repere Unreal) des bords relies par la route."""
    paths = [
        line((1, 1), 0, 7),                               # chemin principal -> est
        line((4, 1), 2, 5),                               # vers le magasin (nord-ouest)
        line((0, 5), 3, 2),                               # sous le magasin
        line((2, 1), 2, 3),                               # devant Corn, Carrot et la caisse
    ]
    links = {}
    for p in paths:
        p = [c for c in p if on_island(*c)]
        for a, b in zip(p, p[1:]):
            links.setdefault(a, set()).add(60 * dir_index(a, b))
            links.setdefault(b, set()).add(60 * dir_index(b, a))
    # la route principale quitte l'ile vers l'est
    links[ROAD_EXIT].add(0)
    # une impasse vers chaque meuble du magasin
    for shop, door in SHOP_DOORS.items():
        links[door].add(60 * dir_index(door, shop))
    return links


def build_layout():
    """Ile plate : des routes et de l'herbe, sans relief ni arbres."""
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
        if (q, r) in SHOP_DOORS:      # sol du magasin : tuile simple, peinte en plancher
            out.append({"asset": "hex_forest", "q": q, "r": r, "yaw": 0, "kind": "tile",
                        "floor": True})
            continue
        out.append({"asset": "hex_forest_detail" if rng.random() < 0.3 else "hex_forest",
                    "q": q, "r": r, "yaw": rng.randrange(6) * 60, "kind": "tile"})
    return out


PLAYER_START_CELL = (2, 1)
