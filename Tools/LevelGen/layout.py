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
RADIUS = 9                  # rayon de l'ile (en tuiles)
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


def road_links():
    """Cellule de route -> angles (deg, repere Unreal) des bords relies par la route."""
    paths = [
        [(1, 0)] + line((1, 1), 0, 8),                    # chemin principal -> est
        line((4, 1), 2, 5),                               # vers le nord-ouest
        line((0, 5), 3, 6),                               # vers la foret (ouest)
        line((6, 1), 4, 6),                               # vers les montagnes (sud)
        line((3, 1), 4, 5),                               # chemin des collines
    ]
    links = {}
    for p in paths:
        for a, b in zip(p, p[1:]):
            links.setdefault(a, set()).add(60 * dir_index(a, b))
            links.setdefault(b, set()).add(60 * dir_index(b, a))
    # la route principale quitte l'ile vers l'est
    links[(8, 1)].add(0)
    return links


# Pas d'arbres sur l'ile : ils sont encore tires au sort (pour que rochers et
# montagnes gardent leur place) mais retires du placement final.
TREE_ASSETS = {"forest", "detail_forestA", "detail_forestB",
               "detail_treeA", "detail_treeB", "detail_treeC"}


def build_layout():
    rng = random.Random(SEED)
    cells = [(q, r) for q in range(-RADIUS, RADIUS + 1)
             for r in range(-RADIUS, RADIUS + 1) if dist(q, r) <= RADIUS]
    occupied = {}   # cellule -> raison (road / mountain)
    out = []

    def prop(asset, cell, yaw=0.0, jitter=0.0, scale=1.0):
        out.append({"asset": asset, "q": cell[0], "r": cell[1], "yaw": yaw,
                    "kind": "prop", "jitter": jitter, "scale": scale})

    # ---------- Routes ----------
    links = road_links()
    for c, edges in links.items():
        name, yaw = match(ROAD_TILES, edges)
        variant = "_detail" if rng.random() < 0.35 else ""
        out.append({"asset": f"hex_forest_road{name}{variant}", "q": c[0], "r": c[1],
                    "yaw": yaw, "kind": "tile"})
        occupied[c] = "road"

    # ---------- Montagnes au sud, foret a l'ouest ----------
    for cell in [(5, -6), (7, -6), (4, -5), (8, -7), (6, -7), (3, -6), (2, -7), (1, -8),
                 (4, -8), (0, -6)]:
        if cell in occupied or dist(*cell) > RADIUS:
            continue
        prop(rng.choice(["mountain", "mountain", "detail_hill"]), cell, rng.randrange(6) * 60)
        occupied[cell] = "mountain"

    for cell in cells:
        if cell in occupied:
            continue
        q, r = cell
        near_spawn = dist(q - 2, r - 1) <= 1
        west = q + 0.5 * r < -3.5
        south = r < -3 and q > -2
        roll = rng.random()
        if near_spawn:
            pass
        elif west and roll < 0.85:
            prop(rng.choice(["forest", "forest", "detail_forestA", "detail_forestB"]),
                 cell, rng.randrange(6) * 60)
        elif south and roll < 0.55:
            prop(rng.choice(["detail_hill", "detail_rocks", "detail_rocks", "mountain"]),
                 cell, rng.randrange(6) * 60)
        elif roll < 0.18:
            prop(rng.choice(["detail_forestA", "detail_forestB"]), cell, rng.randrange(6) * 60)
        elif roll < 0.42:
            prop(rng.choice(["detail_treeA", "detail_treeB", "detail_treeC"]), cell,
                 rng.uniform(0, 360), jitter=0.45, scale=rng.uniform(0.9, 1.25))
            if rng.random() < 0.5:
                prop(rng.choice(["detail_treeA", "detail_treeB", "detail_treeC",
                                 "detail_rocks_small"]),
                     cell, rng.uniform(0, 360), jitter=0.55, scale=rng.uniform(0.8, 1.1))
        elif roll < 0.5:
            prop("detail_rocks_small", cell, rng.uniform(0, 360), jitter=0.5)
        out.append({"asset": "hex_forest_detail" if rng.random() < 0.3 else "hex_forest",
                    "q": q, "r": r, "yaw": rng.randrange(6) * 60, "kind": "tile"})

    # tuiles d'herbe sous tout ce qui n'est pas une route
    for cell in cells:
        if occupied.get(cell) not in (None, "road"):
            out.append({"asset": "hex_forest", "q": cell[0], "r": cell[1],
                        "yaw": 0, "kind": "tile"})

    # decalage aleatoire deterministe des props "jitter"
    for p in out:
        j = p.get("jitter", 0.0)
        if j:
            p["dx"] = rng.uniform(-j, j) * HEX * 0.5
            p["dy"] = rng.uniform(-j, j) * HEX * 0.5
    return [p for p in out if p["asset"] not in TREE_ASSETS]


PLAYER_START_CELL = (2, 1)
