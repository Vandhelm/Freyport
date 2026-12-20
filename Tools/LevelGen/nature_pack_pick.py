"""Picks flowers, mushrooms and grass out of the low-poly nature pack GLB.

The pack (low-poly-nature-pack-1000-game-assets.zip, source/Nature_Library_1087.glb)
holds 1087 vertex-coloured meshes. Only 6 variants of each kind below are kept,
spread over the triangle counts and leaning towards the fuller clusters, which
read best from the top-down camera. They are written, each at the origin, into
Intermediate/NaturePack/NaturePick.glb for nature_pack_import.py.

System Python 3.11 with numpy:
  python Tools/LevelGen/nature_pack_pick.py <path to Nature_Library_1087.glb>
"""
import json
import os
import re
import struct
import sys
from collections import defaultdict

import numpy as np

KINDS = ["flower_daisy", "flower_lavender", "flower_tulip",
         "grass_dry", "grass_meadow", "grass_reed",
         "mushroom_fly_agaric", "mushroom_forest", "mushroom_lavender"]
QUANTILES = [0.97, 0.88, 0.78, 0.65, 0.5, 0.35]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                   "Intermediate", "NaturePack", "NaturePick.glb")

CT = {5126: np.float32, 5123: np.uint16, 5125: np.uint32, 5121: np.uint8}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def load(path):
    b = open(path, "rb").read()
    ln = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + ln])
    data = b[20 + ln + 8:]

    def acc(i):
        a = j["accessors"][i]
        bv = j["bufferViews"][a["bufferView"]]
        off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        n, dt = NC[a["type"]], np.dtype(CT[a["componentType"]])
        stride = bv.get("byteStride", 0)
        if stride and stride != dt.itemsize * n:
            raw = np.frombuffer(data, np.uint8, count=stride * a["count"], offset=off)
            arr = raw.reshape(-1, stride)[:, :dt.itemsize * n].copy().view(dt).reshape(-1, n)
        else:
            arr = np.frombuffer(data, dt, count=a["count"] * n, offset=off).reshape(-1, n)
        if a.get("normalized") and dt != np.float32:
            return arr / np.iinfo(dt).max
        return arr
    return j, acc


def main(src):
    j, acc = load(src)
    groups = defaultdict(list)
    for i, n in enumerate(j["nodes"]):
        m = re.match(r"(.+)_\d+$", n.get("name", ""))
        if "mesh" in n and m and m.group(1) in KINDS:
            groups[m.group(1)].append(i)

    def tri_count(ni):
        return sum(j["accessors"][p["indices"]]["count"] // 3
                   for p in j["meshes"][j["nodes"][ni]["mesh"]]["primitives"])

    picked = []
    for kind in KINDS:
        ranked = sorted(groups[kind], key=lambda ni: (tri_count(ni), j["nodes"][ni]["name"]))
        for q in QUANTILES:
            ni = ranked[min(len(ranked) - 1, int(q * len(ranked)))]
            if ni not in picked:
                picked.append(ni)

    blob, views, accessors, meshes, nodes = bytearray(), [], [], [], []

    def add(arr, typ, ct, target, minmax=False):
        while len(blob) % 4:
            blob.append(0)
        views.append(dict(buffer=0, byteOffset=len(blob), byteLength=arr.nbytes, target=target))
        blob.extend(arr.tobytes())
        a = dict(bufferView=len(views) - 1, componentType=ct, count=len(arr), type=typ)
        if minmax:
            a["min"], a["max"] = arr.min(0).tolist(), arr.max(0).tolist()
        accessors.append(a)
        return len(accessors) - 1

    for ni in picked:
        prims = []
        for p in j["meshes"][j["nodes"][ni]["mesh"]]["primitives"]:
            pos = acc(p["attributes"]["POSITION"]).astype(np.float32)
            nrm = acc(p["attributes"]["NORMAL"]).astype(np.float32)
            col = acc(p["attributes"]["COLOR_0"]).astype(np.float32)
            if col.shape[1] == 3:
                col = np.hstack([col, np.ones((len(col), 1), np.float32)])
            idx = acc(p["indices"]).reshape(-1).astype(np.uint32)
            prims.append(dict(material=0, indices=add(idx, "SCALAR", 5125, 34963), attributes=dict(
                POSITION=add(pos, "VEC3", 5126, 34962, True), NORMAL=add(nrm, "VEC3", 5126, 34962),
                COLOR_0=add(col, "VEC4", 5126, 34962))))
        name = "SM_" + "".join(w.capitalize() for w in j["nodes"][ni]["name"].split("_"))
        meshes.append(dict(name=name, primitives=prims))
        nodes.append(dict(name=name, mesh=len(meshes) - 1))
    while len(blob) % 4:
        blob.append(0)

    doc = dict(asset=dict(version="2.0", generator="Freyport nature_pack_pick"), scene=0,
               scenes=[dict(nodes=list(range(len(nodes))))], nodes=nodes, meshes=meshes,
               materials=[dict(name="NatureVertexColor", pbrMetallicRoughness=dict(
                   baseColorFactor=[1, 1, 1, 1], metallicFactor=0, roughnessFactor=0.9))],
               accessors=accessors, bufferViews=views, buffers=[dict(byteLength=len(blob))])
    jb = json.dumps(doc).encode()
    jb += b" " * ((4 - len(jb) % 4) % 4)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(jb) + 8 + len(blob)))
        f.write(struct.pack("<II", len(jb), 0x4E4F534A) + jb)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))
    print(f"{len(nodes)} meshes -> {os.path.abspath(OUT)}")


if __name__ == "__main__":
    main(sys.argv[1])
