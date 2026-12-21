"""Gives every customer a random KayKit Mystery character and colour variant instead of the white mannequin.

Adds to BP_Customer:
- LookMeshes / LookMat0..2: one entry per look (a character in one colour variant),
  materials in the mesh's slot order;
- CharFirst / CharCount: where each character's looks start in those arrays and how
  many there are, so every character is equally likely whatever its number of variants;
- LookChar / LookIndex: the character and look drawn for this customer;
- ApplyRandomLook, called from the construction script: picks a character, then one
  of its variants, and sets the mesh and its materials.
The animation blueprint (ABP_Player), scale, outline and capsule stay as they were:
the Mystery characters share the mannequin's skeleton.

Usage (editor closed on this project):
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<project>/Tools/CharacterSetup/customer_looks.py"
"""
import os
import sys

import unreal

sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "LandExpansion"))
from bpkit import (B, GE, KAL, KML, G, add_var, array_of, cdo, chain, compile_check, link, new_fn,  # noqa: E402
                   out, pin_in, pin_out, save_all)

CUSTOMER = "/Game/Characters/Customer/BP_Customer"
CUSTOMER_C = CUSTOMER + ".BP_Customer_C"
ROOT = "/Game/KayKit/Characters/Mystery/"
GLASS = ROOT + "Materials/MI_KayKit_Glass"
SKMC = "/Script/Engine.SkeletalMeshComponent"
PC = "/Script/Engine.PrimitiveComponent"

# folder: (meshes, variants, {material slot: part of the instance name})
CHARACTERS = {
    "Lorekeeper": (["Lorekeeper"], ["A"], {"lorekeeper": "", "glass": None}),
    "Cleric": (["Cleric"], ["A", "B"], {"cleric": "", "glass": None}),
    "PlantWarrior": (["PlantWarrior"], ["A", "B"], {"plantcreatures": ""}),
    "ToySoldier": (["ToySoldier"], ["A"], {"toy_soldier": ""}),
    "Hoarder": (["Hoarder"], ["A", "B"], {"hoarder": ""}),
    "AvianSwordsman": (["AvianSwordsman"], ["A", "B"], {"avian_swordsman": ""}),
    "Marksman": (["Marksman"], ["Forest", "Desert", "Snow"],
                 {"marksman": "Body", "marksman_ghillie": "Ghillie", "marksman_ghillie_facenet": "FaceNet"}),
    "MagicalGirl": (["MagicalGirl"], ["A", "B", "C", "D"], {"magicalgirl": ""}),
    "Farmer": (["Farmer_A", "Farmer_B"], ["A", "B"], {"farmer": ""}),
}
MAX_SLOTS = 3

T_SKM = B.get_object_reference_type(unreal.SkeletalMesh.static_class())
T_MAT = B.get_object_reference_type(unreal.MaterialInterface.static_class())
T_INT = B.get_basic_type_by_name("int")


def looks():
    """Flat list of (mesh, [material per slot]) plus each character's first index and count."""
    flat, first, count = [], [], []
    glass = unreal.load_asset(GLASS)
    for folder, (meshes, variants, parts) in CHARACTERS.items():
        for mesh_name in meshes:
            mesh = unreal.load_asset(f"{ROOT}{folder}/SK_{mesh_name}")
            slots = [str(m.get_editor_property("material_slot_name")) for m in mesh.get_editor_property("materials")]
            if len(slots) > MAX_SLOTS:
                raise RuntimeError(f"{mesh_name} has {len(slots)} slots")
            first.append(len(flat))
            for v in variants:
                mats = []
                for s in slots:
                    part = parts[s]
                    if part is None:
                        mats.append(glass)
                        continue
                    mi = unreal.load_asset(f"{ROOT}{folder}/MI_" + "_".join(x for x in (folder, part, v) if x))
                    if mi is None:
                        raise RuntimeError(f"missing material for {mesh_name} {s} {v}")
                    mats.append(mi)
                mats += [None] * (MAX_SLOTS - len(mats))
                flat.append((mesh, mats))
            count.append(len(variants))
    return flat, first, count


def apply_random_look(bp):
    g, ex0, _ = new_fn(bp, "ApplyRandomLook")
    rnd = f"{KML}:RandomIntegerInRange"
    n_chars = pin_out(g.call(f"{KAL}:Array_Length", y=300, TargetArray=g.v("CharFirst", y=450)))
    # Random nodes are pure, so they would draw again for every pin reading them:
    # each draw is stored once (LookChar, then LookIndex) and only read afterwards.
    pick_char = g.setv("LookChar", y=0, LookChar=pin_out(
        g.call(rnd, y=300, Min=0, Max=g.f("Subtract_IntInt", y=450, A=n_chars, B=1))))
    c = g.v("LookChar", y=600)
    first = g.aget(g.v("CharFirst", y=600), c, y=600)
    cnt = g.aget(g.v("CharCount", y=750), c, y=750)
    v = pin_out(g.call(rnd, y=750, Min=0, Max=g.f("Subtract_IntInt", y=750, A=cnt, B=1)))
    pick = g.setv("LookIndex", y=0, LookIndex=g.f("Add_IntInt", y=600, A=first, B=v))
    idx = g.v("LookIndex", y=1050)
    mesh_comp = g.v("Mesh", y=900)
    set_mesh = g.call(f"{SKMC}:SetSkeletalMeshAsset", y=0, NewMesh=g.aget(g.v("LookMeshes", y=1050), idx, y=1050))
    link(mesh_comp, pin_in(set_mesh, "self"))
    nodes = [ex0, pick_char, pick, set_mesh]
    for k in range(MAX_SLOTS):
        sm = g.call(f"{PC}:SetMaterial", y=0, ElementIndex=k,
                    Material=g.aget(g.v(f"LookMat{k}", y=1200 + 150 * k), idx, y=1200 + 150 * k))
        link(mesh_comp, pin_in(sm, "self"))
        nodes.append(sm)
    chain(*nodes)


def construction_script(bp):
    graph = B.find_graph(bp, "UserConstructionScript")
    ge = GE.get_graph_editor(graph)
    entry_then = ge.find_graph_entry_pin()
    entry = entry_then.get_owning_node()
    parent = None
    others = []
    for n in ge.list_all_nodes():
        title = B.get_node_title(n)
        if n == entry:
            continue
        if title.startswith("Parent:"):
            parent = n
        elif title.replace(" ", "") == "ApplyRandomLook":
            ge.remove_nodes([n])  # rerun: rebuilt below
        else:
            others.append(title)
    if others:
        raise RuntimeError("unexpected nodes in BP_Customer's construction script: " + ", ".join(others))
    g = G(ge)
    g.x = 600
    call = g.call(CUSTOMER_C + ":ApplyRandomLook")
    # after the parent's (BP_CharacterBase) construction script when there is one
    link(pin_out(parent, "then") if parent is not None else entry_then, pin_in(call, "execute"))


def main():
    bp = unreal.load_asset(CUSTOMER)
    for name in ("CharFirst", "CharCount"):
        add_var(bp, name, array_of(T_INT), editable=True, category="Look")
    add_var(bp, "LookMeshes", array_of(T_SKM), editable=True, category="Look")
    add_var(bp, "LookChar", T_INT, category="Look")
    add_var(bp, "LookIndex", T_INT, category="Look")
    for k in range(MAX_SLOTS):
        add_var(bp, f"LookMat{k}", array_of(T_MAT), editable=True, category="Look")
    if B.find_graph(bp, "ApplyRandomLook") is None:
        new_fn(bp, "ApplyRandomLook")
    B.compile_blueprint(bp)

    flat, first, count = looks()
    d = cdo(bp)
    d.set_editor_property("LookMeshes", [m for m, _ in flat])
    for k in range(MAX_SLOTS):
        d.set_editor_property(f"LookMat{k}", [mats[k] for _, mats in flat])
    d.set_editor_property("CharFirst", first)
    d.set_editor_property("CharCount", count)
    out(f"{len(flat)} looks for {len(first)} characters")

    apply_random_look(bp)
    construction_script(bp)
    compile_check(bp)
    save_all()


main()
