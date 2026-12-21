"""The progression of /Game/Maps/Lvl_Medieval: everything the player builds is bought on a pad.

The island starts bare: roads, the trash bin and one pad. Each purchase lands (it drops from the sky,
see BP_LandExpansion) and shows the next pads, like a shop game: the first raised bed, then the
carrot shelf, then the checkout (customers come once it is there), then more plots and the seeds of
a new crop with its first plot, its shelf, and so on. STEPS is that tree, in order:

  name      the pad and what it buys (actor labels Pad_<name>, and CropPlot_<name> for a plot)
  kind      "plot" (a new BP_CropPlot on `cell`), "shelf" (store_layout.STORAGE_CELLS) or "checkout"
  requires  the step bought before this pad shows up
  unlock    crops the seed menus offer from this purchase on (Carrot is unlocked at the start,
            see Tools/Progression/create_assets.py): the player then plants what they need on any
            plot that suits the crop
  pad       the cell the pad stands in, moved PAD_INSET towards what it buys. Shelves: their road
            door (layout.SHOP_DOORS). A pad never stands where something can be built before it
            is bought.

The land for sale (expansions.py) also waits for a step (its `requires`).

HIRES are the crew (Tools/Crew/create_assets.py): a worker stands hidden at its post and its pad, on
the spot of an earlier pad (gone once bought), drops it in. The pad carries the tag `name`, which
the Upgrade menu (Tools/Crew/build_menu.py) looks for to hire from the HUD.

Rebuilt from scratch on every run: the pads and plots in the folder "Progression" and the old loose
plots go away, the shelves and the checkout are reused by label (spawned when missing) and moved to
their cell. build_level.py calls main() after the tiles (the grass tufts keep clear of the plots).

Usage (editor closed on this project):
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<project>/Tools/LevelGen/progression.py"
then road_nav.py when the road changed.
"""
import math
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L  # noqa: E402
import store_layout as S  # noqa: E402

MAP_PATH = "/Game/Maps/Lvl_Medieval"
FOLDER = "Progression"
SHOP_FOLDER = "Shop"
PAD_C = "/Game/LandExpansion/BP_LandExpansion.BP_LandExpansion_C"
PLOT_C = "/Game/FarmCrops/Blueprints/BP_CropPlot.BP_CropPlot_C"
CHECKOUT_C = "/Game/Storage/Blueprints/BP_Checkout.BP_Checkout_C"
SHELF_DIR = "/Game/Storage/Blueprints/"
DATA = "/Game/FarmCrops/Data/"
PAD_INSET = 0.30          # pad distance from its cell's centre, in HEX, towards what it buys

PLOT_LABELS = {"RaisedBed": "RAISED BED", "Field": "FIELD", "Trellis": "TRELLIS", "Bed": "GARDEN BED"}

C = L.cell
STREET, FIRST, LANE, SECOND = L.STREET_ROW, L.FIRST_ROW, L.LANE_ROW, L.SECOND_ROW


def seeds(crop, k, plot, cost, requires):
    """New seeds: the crop's first plot, right below its shelf (column k), pad on the street."""
    return dict(name=f"Seeds_{crop}", kind="plot", plot=plot, cell=C(k, FIRST), pad=C(k, STREET), cost=cost,
                unlock=[crop], requires=requires)


def shelf(crop, kind, cost):
    return dict(name=f"Shelf_{crop}", kind="shelf", shelf=kind, crop=crop, cost=cost, requires=f"Seeds_{crop}")


def more(name, k, plot, cost, requires):
    """One more plot in the second row (column k), pad on the lane above it."""
    return dict(name=name, kind="plot", plot=plot, cell=C(k, SECOND), pad=C(k, LANE), cost=cost, requires=requires)


# Nothing but the first loop shows up before the checkout: no other way to spend the start money.
STEPS = [
    # the first loop: grow carrots, shelve them, sell them (50 coins at the start)
    dict(name="RaisedBed1", kind="plot", plot="RaisedBed_1", cell=C(1, FIRST), pad=C(1, STREET), cost=10),
    dict(name="Shelf_Carrot", kind="shelf", shelf="SignShelf", crop="Carrot", cost=15, requires="RaisedBed1"),
    dict(name="Checkout", kind="checkout", cost=20, requires="Shelf_Carrot"),
    # then: more carrots by the entrance, or corn next door
    dict(name="RaisedBed2", kind="plot", plot="RaisedBed_1", cell=C(0, FIRST), pad=C(0, STREET), cost=30,
         requires="Checkout"),
    seeds("Corn", 2, "Field_1", 60, "Checkout"),
    shelf("Corn", "Gondola", 50),
    more("RaisedBed3", 1, "RaisedBed_1", 80, "Shelf_Corn"),
    more("Field2", 2, "Field_1", 120, "Shelf_Corn"),
    # tomatoes climb a trellis
    seeds("Tomato", 3, "Trellis_1", 150, "Shelf_Corn"),
    shelf("Tomato", "BulkBin", 120),
    more("Trellis2", 3, "Trellis_1", 200, "Shelf_Tomato"),
    # pumpkins: big, few per plot, well paid
    seeds("Pumpkin", 4, "Bed_1", 250, "Shelf_Tomato"),
    shelf("Pumpkin", "PumpkinBin", 200),
    more("Bed2", 4, "Bed_1", 300, "Shelf_Pumpkin"),
    # strawberries, then potatoes
    seeds("Strawberry", 5, "RaisedBed_1", 350, "Shelf_Pumpkin"),
    shelf("Strawberry", "BulkBin", 280),
    more("RaisedBed4", 5, "RaisedBed_1", 350, "Shelf_Strawberry"),
    seeds("Potato", 6, "Bed_1", 450, "Shelf_Strawberry"),
    shelf("Potato", "SignShelf", 350),
    more("Bed3", 6, "Bed_1", 450, "Shelf_Potato"),
]

CREW_DIR = "/Game/Characters/Crew/"
WORKER_HALF_HEIGHT = 100.0   # capsule half height (96) and a little air
# the crew, hired once the shop runs: pad_at reuses the spot of that step's pad, the worker stands
# at `post` ("cashier": the checkout's cashier spot, else a cell)
HIRES = [
    dict(name="Hire_Cashier", worker="BP_Worker_Cashier", label="CASHIER", cost=80, requires="Checkout",
         pad_at="Checkout", post="cashier"),
    dict(name="Hire_Carrier", worker="BP_Worker_Carrier", label="CARRIER", cost=150, requires="Shelf_Corn",
         pad_at="Shelf_Corn", post=C(2, STREET)),
]

actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
lib = unreal.EditorAssetLibrary


def out(s):
    unreal.log_warning("[LevelGen] " + str(s))


def neighbours(c):
    return [(c[0] + dq, c[1] + dr) for dq, dr in L.DIRS]


def target_cell(st):
    if st["kind"] == "plot":
        return st["cell"]
    if st["kind"] == "checkout":
        return S.CHECKOUT_CELL
    return S.STORAGE_CELLS[st["name"]]


def pad_cell(st):
    return st.get("pad") or L.SHOP_DOORS[target_cell(st)]


def ancestors(name, by_name):
    seen = []
    while by_name[name].get("requires"):
        name = by_name[name]["requires"]
        seen.append(name)
    return seen


def validate(expansion_cells=()):
    by_name = {st["name"]: st for st in STEPS}
    if len(by_name) != len(STEPS):
        raise RuntimeError("two steps share a name")
    island = set(L.island_cells())
    roads = set(L.road_links())
    built = {}
    for st in STEPS:
        req = st.get("requires")
        if req and (req not in by_name or STEPS.index(by_name[req]) > STEPS.index(st)):
            raise RuntimeError(f"{st['name']}: requires {req}, which must come before it")
        c = target_cell(st)
        if c in built:
            raise RuntimeError(f"{st['name']} and {built[c]} share cell {c}")
        if c not in island or c in roads:
            raise RuntimeError(f"{st['name']}: cell {c} is not free island ground")
        built[c] = st["name"]
    for st in STEPS:
        p = pad_cell(st)
        if p not in island:
            raise RuntimeError(f"{st['name']}: pad cell {p} is off the island")
        if target_cell(st) not in neighbours(p):
            raise RuntimeError(f"{st['name']}: pad cell {p} does not touch {target_cell(st)}")
        # something built on the pad's cell must come after this purchase
        if p in built and st["name"] not in ancestors(built[p], by_name):
            raise RuntimeError(f"{st['name']}: its pad stands on {built[p]}'s cell, which can be bought first")
        if p in expansion_cells:
            raise RuntimeError(f"{st['name']}: pad cell {p} is land for sale")
    # pads sharing a cell must not overlap
    spots = {}
    for st in STEPS:
        loc = pad_xy(st)
        for other, o in spots.items():
            if math.hypot(loc[0] - o[0], loc[1] - o[1]) < 140:
                raise RuntimeError(f"pads {st['name']} and {other} overlap")
        spots[st["name"]] = loc
    return by_name


def pad_xy(st):
    px, py = L.to_world(*pad_cell(st))
    tx, ty = L.to_world(*target_cell(st))
    d = math.hypot(tx - px, ty - py)
    return px + (tx - px) / d * PAD_INSET * L.HEX, py + (ty - py) / d * PAD_INSET * L.HEX


def ground_z(x, y, world):
    """Top of the tile under (x, y): the roads are sunk a little under the lawn."""
    hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, 400), unreal.Vector(x, y, -400),
                                                 unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [],
                                                 unreal.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if not isinstance(hit[0], unreal.HitResult) else hit[0]
    if hit is None:
        return 0.0
    try:
        t = hit.to_tuple()
        if not t[0]:          # blocking hit
            return 0.0
        return float(t[4].z)  # Location
    except Exception:
        return 0.0


def rerun(a):
    try:
        a.rerun_construction_scripts()
    except Exception:
        pass


def clear_old():
    doomed = []
    for a in actors.get_all_level_actors():
        folder = str(a.get_folder_path())
        if folder.startswith(FOLDER):
            doomed.append(a)
        elif a.get_class().get_name() == "BP_CropPlot_C" and not folder.startswith("Expansions"):
            doomed.append(a)          # the plots of the old map: every plot is bought now
    if doomed:
        actors.destroy_actors(doomed)
    out(f"removed {len(doomed)} old progression actors and plots")


def place(a, cell, yaw, folder, label):
    x, y = L.to_world(*cell)
    a.set_actor_location(unreal.Vector(x, y, S.FLOOR_TOP), False, True)
    a.set_actor_rotation(unreal.Rotator(0.0, 0.0, yaw), True)
    a.set_folder_path(folder)
    a.set_actor_label(label)
    return a


def make_target(st, by_label):
    kind, name = st["kind"], st["name"]
    if kind == "plot":
        a = actors.spawn_actor_from_class(unreal.load_class(None, PLOT_C), unreal.Vector(0, 0, 0))
        a.set_editor_property("Plot", lib.load_asset(DATA + "DA_Plot_" + st["plot"]))
        a.set_editor_property("Crop", None)
        place(a, st["cell"], 0.0, FOLDER, f"CropPlot_{name}")
    elif kind == "checkout":
        a = by_label.get("Checkout") or actors.spawn_actor_from_class(unreal.load_class(None, CHECKOUT_C),
                                                                     unreal.Vector(0, 0, 0))
        place(a, S.CHECKOUT_CELL, S.YAW, SHOP_FOLDER, "Checkout")
    else:
        cls = unreal.load_class(None, f"{SHELF_DIR}BP_Shelf_{st['shelf']}.BP_Shelf_{st['shelf']}_C")
        a = by_label.get(name)
        if a is not None and a.get_class() != cls:
            actors.destroy_actor(a)
            a = None
        if a is None:
            a = actors.spawn_actor_from_class(cls, unreal.Vector(0, 0, 0))
        a.set_editor_property("Crop", lib.load_asset(DATA + "DA_" + st["crop"]))
        place(a, S.STORAGE_CELLS[name], S.YAW, SHOP_FOLDER, name)
    rerun(a)
    return a


def label_of(st):
    if st["kind"] == "checkout":
        return "CHECKOUT"
    if st["kind"] == "shelf":
        return "SHELF"                      # the crop icon says which one
    if st.get("unlock"):
        return st["unlock"][0].upper()      # new seeds: the crop's name and icon
    return PLOT_LABELS[st["plot"].rsplit("_", 1)[0]]


def icon_of(st):
    crop = st.get("crop") or (st.get("unlock") or [None])[0]
    return lib.load_asset(DATA + "DA_" + crop).get_editor_property("BadgeIcon") if crop else None


def post_xy(h):
    if h["post"] == "cashier":
        checkout = unreal.get_default_object(unreal.load_class(None, CHECKOUT_C))
        off = checkout.get_editor_property("CashierOffset")
        a = math.radians(S.YAW)
        x, y = L.to_world(*S.CHECKOUT_CELL)
        return x + off.x * math.cos(a) - off.y * math.sin(a), y + off.x * math.sin(a) + off.y * math.cos(a), S.YAW + 180
    x, y = L.to_world(*h["post"])
    return x, y, S.YAW


def hire(h, by_name, pads, world):
    """A crew pad: the worker waits hidden at its post until the pad drops it in."""
    wx, wy, yaw = post_xy(h)
    cls = unreal.load_class(None, f"{CREW_DIR}{h['worker']}.{h['worker']}_C")
    w = actors.spawn_actor_from_class(cls, unreal.Vector(wx, wy, ground_z(wx, wy, world) + WORKER_HALF_HEIGHT),
                                      unreal.Rotator(0.0, 0.0, yaw))
    w.set_folder_path(FOLDER)
    w.set_actor_label(f"Crew_{h['name']}")
    x, y = pad_xy(by_name[h["pad_at"]])
    pad = actors.spawn_actor_from_class(unreal.load_class(None, PAD_C), unreal.Vector(x, y, ground_z(x, y, world)))
    pad.set_folder_path(FOLDER)
    pad.set_actor_label(f"Pad_{h['name']}")
    pad.set_editor_property("Cost", h["cost"])
    pad.set_editor_property("Drops", [w])
    pad.set_editor_property("Label", h["label"])
    pad.set_editor_property("Requires", pads[h["requires"]])
    pad.set_editor_property("tags", [h["name"]])
    pads[h["name"]] = pad
    out(f"{h['name']}: {h['label']} for {h['cost']}, pad where {h['pad_at']}'s was, after {h['requires']}")


def main(expansion_cells=()):
    by_name = validate(expansion_cells)
    clear_old()
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    by_label = {a.get_actor_label(): a for a in actors.get_all_level_actors()}
    pads = {}
    for st in STEPS:
        target = make_target(st, by_label)
        x, y = pad_xy(st)
        pad = actors.spawn_actor_from_class(unreal.load_class(None, PAD_C), unreal.Vector(x, y, ground_z(x, y, world)))
        pad.set_folder_path(FOLDER)
        pad.set_actor_label(f"Pad_{st['name']}")
        pad.set_editor_property("Cost", st["cost"])
        pad.set_editor_property("Drops", [target])
        pad.set_editor_property("Label", label_of(st))
        pad.set_editor_property("Icon", icon_of(st))
        pad.set_editor_property("UnlockCrops", [lib.load_asset(DATA + "DA_" + c) for c in st.get("unlock", [])])
        if st.get("requires"):
            pad.set_editor_property("Requires", pads[st["requires"]])
        pads[st["name"]] = pad
        out(f"{st['name']}: {label_of(st)} for {st['cost']} at {target_cell(st)}, pad in {pad_cell(st)}"
            + (f" after {st['requires']}" if st.get("requires") else ""))
    for h in HIRES:
        hire(h, by_name, pads, world)
    # the player starts next to the first pad
    sx, sy = L.to_world(*L.PLAYER_START_CELL)
    for a in actors.get_all_level_actors():
        if isinstance(a, unreal.PlayerStart):
            a.set_actor_location(unreal.Vector(sx, sy, 120), False, False)
    return pads


if __name__ == "__main__":
    import expansions
    level_editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not level_editor.load_level(MAP_PATH):
        raise RuntimeError(f"cannot load {MAP_PATH}")
    main({c for e in expansions.EXPANSIONS for c in e["cells"]})
    expansions.main()          # the land for sale waits for progression pads
    if not level_editor.save_current_level():
        raise RuntimeError("level not saved")
