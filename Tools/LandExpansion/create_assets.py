"""Creates the land expansion assets in /Game/LandExpansion.

  Sounds/S_Land*        imported from Intermediate/LandSounds (run gen_sounds.py first)
  Curves/C_Land*        animation curves (sampled from the formulas below, editable in the editor)
  M_LandGhost           hologram of a hex for sale on the water: dashed edge that fills with the
                        deposit, a "+" in the middle, white flash when bought
  M_LandSplash          one-shot ground effect: water foam ring (Mode 0), gold sparkle burst
                        (Mode 1) or dust ring (Mode 2), animated from its Start time
  BP_LandShake          small camera shake
  BP_LandSplash         plays M_LandSplash once and goes away
  BP_LandExpansion      a group of hex tiles for sale. Stand on its pad to pay (like the plot
                        upgrade pad); once paid, the tiles burst out of the water one after the
                        other (overshoot, twist, squash, foam, sparkles, rising notes, camera
                        kicks), their grass springs up, the group's crop plots drop from the sky,
                        then a fanfare. The level script Tools/LevelGen/expansions.py places them.
                        With no tiles it is a plain purchase pad: the progression pads of
                        Tools/LevelGen/progression.py buy a plot, a shelf or the checkout (Drops)
                        that way. Label and Icon are shown on the pad; UnlockCrops are added to
                        the game mode's UnlockedCrops (the seed menus) once the purchase lands.
                        Drops have no collision until they land, which is how customers tell a
                        shelf or a checkout that is not bought yet.

Usage (editor closed on this project):
  python Tools/LandExpansion/gen_sounds.py
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<project>/Tools/LandExpansion/create_assets.py"
"""
import math
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal  # noqa: E402
from bpkit import handles  # noqa: E402
from bpkit import (B, EAL, G, KML, KAL, KSL, GS, ACT, SC, MC, TXT, T_REAL, T_INT, T_BOOL, T_VEC, T_ROT,  # noqa: E402
                   T_ACTOR, out, ensure_dir, array_of, pin_in, pin_out, ex, then, link, chain, call_on,
                   get_on, cast, event, ev_graph, clear_graph, new_fn, ret, compile_check, make_bp, add_var,
                   add_comp, comp, cdo, hlsl_material, saved, save_all, tools)

DIR = "/Game/LandExpansion"
SND = DIR + "/Sounds"
CRV = DIR + "/Curves"
LAND = DIR + "/BP_LandExpansion"
LAND_C = LAND + ".BP_LandExpansion_C"
SPLASH = DIR + "/BP_LandSplash"
SPLASH_C = SPLASH + ".BP_LandSplash_C"
SHAKE = DIR + "/BP_LandShake"
SHAKE_C = SHAKE + ".BP_LandShake_C"
CHAR_C = "/Game/Characters/Common/BP_CharacterBase.BP_CharacterBase_C"
PAD_MAT = "/Game/FarmCrops/Upgrade/M_UpgradePad"
TEXT_MAT = "/Game/FarmCrops/Upgrade/M_UpgradePriceText"
FONT = "/Game/UI/Fonts/LuckiestGuy/Font_LuckiestGuy_DF"
BADGE_MAT = "/Game/FarmCrops/UI/M_CropBadge"          # crop icon (texture parameter Tex), as on the shelf signs
GAMEMODE_C = "/Game/TopDown/Blueprints/BP_TopDownGameMode.BP_TopDownGameMode_C"
CROP_C = "/Game/FarmCrops/Blueprints/PDA_Crop.PDA_Crop_C"
SOUND_DIR = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                                         "Intermediate", "LandSounds"))
SOUNDS = ["S_LandCoin", "S_LandKaChing", "S_LandRise", "S_LandPop", "S_LandThud", "S_LandFanfare"]

T_NAME = B.get_basic_type_by_name("name")
T_COLOR = B.get_struct_type(unreal.LinearColor.static_struct())
T_CURVE = B.get_object_reference_type(unreal.CurveFloat.static_class())
T_STR = B.get_basic_type_by_name("string")
T_TEX = B.get_object_reference_type(unreal.Texture2D.static_class())
T_CROP = B.get_object_reference_type(unreal.load_class(None, CROP_C))
T_MID = B.get_object_reference_type(unreal.MaterialInstanceDynamic.static_class())

# ---- timing (seconds) and sizes (cm); copied on BP_LandExpansion's defaults, tweakable per instance
LAND_T = 0.42           # a tile lands this long after it starts rising
DROP_LAND = 0.38        # a plot lands this long after it starts falling
TUNING = {
    "Lead": 0.45,        # pad pop and ka-ching before the first tile
    "Stagger": 0.17,     # between two tiles
    "Land": LAND_T,
    "Depth": 520.0,      # tiles start this far under their place (fully under the water)
    "DropHeight": 1500.0,
    "DropLand": DROP_LAND,
    "DropGap": 0.22,     # between two dropping plots
    "PadRadius": 62.0,   # the player stands on the pad within this distance
    "PadDelay": 0.35,    # time on the pad before paying starts
}
POP_PITCHES = [2 ** (s / 12.0) for s in (0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24)]   # major pentatonic


# ------------------------------------------------------------------ curves
def rise(u):
    """Height offset in Depth units: -1 under water -> overshoots above -> lands at LAND_T -> small hop."""
    if u <= 0:
        return -1.0
    if u < 0.28:
        p = u / 0.28
        return -1.0 + 1.12 * (1.0 - (1.0 - p) ** 2.2)
    if u < LAND_T:
        p = (u - 0.28) / (LAND_T - 0.28)
        return 0.12 * (1.0 - p * p)
    if u < LAND_T + 0.12:
        return 0.025 * math.sin(math.pi * (u - LAND_T) / 0.12)
    return 0.0


def twist(u):
    """Yaw offset (deg): the tile unscrews out of the water."""
    p = min(max(u / LAND_T, 0.0), 1.0)
    return 40.0 * (1.0 - p) ** 3


def squash(u):
    """>0 squashes (flatter, wider), <0 stretches. Stretch on the way up, jelly wobble on landing."""
    if u < 0.28:
        return -0.10 * math.sin(math.pi * max(u, 0.0) / 0.28)
    if u < LAND_T:
        return 0.0
    v = u - LAND_T
    return 0.2 * math.exp(-6.0 * v) * math.sin(28.0 * v)


def grow(u):
    """Grass and flowers spring up (elastic) once the tile has landed."""
    if u <= LAND_T:
        return 0.0
    p = min((u - LAND_T) / 0.6, 1.0)
    if p >= 1.0:
        return 1.0
    return 2 ** (-10 * p) * math.sin((10 * p - 0.75) * (2 * math.pi / 3)) + 1.0


def drop(u):
    """Plot height in DropHeight units: falls with gravity, lands at DROP_LAND, small bounce."""
    if u <= 0:
        return 1.0
    if u < DROP_LAND:
        return 1.0 - (u / DROP_LAND) ** 2
    if u < DROP_LAND + 0.12:
        return 0.03 * math.sin(math.pi * (u - DROP_LAND) / 0.12)
    return 0.0


CURVES = {"C_LandRise": (rise, 1.2), "C_LandTwist": (twist, 1.0), "C_LandSquash": (squash, 2.0),
          "C_LandGrow": (grow, 1.5), "C_LandDrop": (drop, 1.0)}


def curves():
    """The keys of a CurveFloat are not reachable from Python: each curve is sampled every 10 ms
    into a "time,value" CSV and imported (linear keys)."""
    ensure_dir(CRV)
    os.makedirs(SOUND_DIR, exist_ok=True)
    tasks = []
    for name, (fn, length) in CURVES.items():
        csv = os.path.join(SOUND_DIR, "..", name + ".csv")
        with open(csv, "w") as f:
            for i in range(int(length / 0.01) + 1):
                f.write(f"{i * 0.01:.3f},{fn(i * 0.01):.5f}\n")
        t = unreal.AssetImportTask()
        t.filename = os.path.abspath(csv)
        t.destination_path = CRV
        t.destination_name = name
        t.automated = True
        t.replace_existing = True
        t.save = False
        fac = unreal.CSVImportFactory()
        st = fac.get_editor_property("automated_import_settings")
        st.set_editor_property("import_type", unreal.CSVImportType.ECSV_CURVE_FLOAT)
        st.set_editor_property("import_curve_interp_mode", unreal.RichCurveInterpMode.RCIM_LINEAR)
        fac.set_editor_property("automated_import_settings", st)
        t.factory = fac
        tasks.append(t)
    tools.import_asset_tasks(tasks)
    for name, (fn, length) in CURVES.items():
        c = unreal.load_asset(f"{CRV}/{name}")
        if c is None:
            raise RuntimeError(f"curve import failed {name}")
        probe = LAND_T + 0.055
        out(f"curve {name}: f({probe:.3f})={c.get_float_value(probe):.3f} expected {fn(probe):.3f}")
        saved.add(f"{CRV}/{name}")


# ------------------------------------------------------------------ sounds
def sounds():
    ensure_dir(SND)
    tasks = []
    for name in SOUNDS:
        f = os.path.join(SOUND_DIR, name + ".wav")
        if not os.path.exists(f):
            raise RuntimeError(f"missing {f}: run gen_sounds.py first")
        t = unreal.AssetImportTask()
        t.filename = f
        t.destination_path = SND
        t.destination_name = name
        t.automated = True
        t.replace_existing = True
        t.save = False
        tasks.append(t)
    tools.import_asset_tasks(tasks)
    for name in SOUNDS:
        s = unreal.load_asset(f"{SND}/{name}")
        if s is None:
            raise RuntimeError(f"import failed {name}")
        saved.add(f"{SND}/{name}")
    out("sounds ok")


# ------------------------------------------------------------------ materials
GHOST_HLSL = r"""
// hex for sale, lying on the water. The plane spans [-50, 50]: its edges are the hex's flat sides.
float2 p = LP.xy / 50.0;
float d = max(abs(p.x), max(abs(dot(p, float2(0.5, 0.8660254))), abs(dot(p, float2(-0.5, 0.8660254)))));
float aa = max(fwidth(d), 0.002) * 1.5;
float show = saturate((T - ShowTime) * 2.5);
float grow = lerp(0.6, 1.0, 1.0 - pow(1.0 - show, 3.0));
d /= grow;
float inside = 1.0 - smoothstep(0.95 - aa, 0.95 + aa, d);
float band = smoothstep(0.84 - aa, 0.84 + aa, d) * inside;
float ang = atan2(p.y, p.x) / 6.2831853 + 0.5;
float dash = step(0.42, frac(ang * 30.0 - T * 0.5));
float filled = step(ang, Fill) * step(0.001, Fill);
float pulse = 0.5 + 0.5 * sin(T * 3.0 + (WP.x + WP.y) * 0.003);
float3 cyan = float3(0.30, 0.78, 1.0);
float3 gold = float3(1.0, 0.76, 0.18);
float3 c = cyan * (0.55 + 0.25 * Active);
float a = inside * (0.10 + 0.05 * pulse + 0.10 * Active + 0.12 * Fill);
float scan = smoothstep(0.75, 1.0, sin((p.x + p.y) * 9.0 - T * 3.0)) * 0.07;
a += scan * inside;
float2 ap = abs(float2(p.x + p.y, p.y - p.x) * 0.70710678) / grow;   // upright on screen (camera yaw 45)
float plusd = max(min(ap.x, ap.y) - 0.055, max(ap.x, ap.y) - 0.24);
float plus = (1.0 - smoothstep(-aa, aa, plusd)) * inside;
c = lerp(c, float3(1.0, 1.0, 1.0), plus * 0.9);
a = max(a, plus * (0.40 + 0.25 * pulse));
float3 ec = filled > 0.5 ? gold : float3(1.0, 1.0, 1.0);
float ea = filled > 0.5 ? 1.0 : dash * (0.55 + 0.3 * pulse + 0.15 * Active);
c = lerp(c, ec, band);
a = lerp(a, ea, band);
float bt = T - BuyTime;
float flash = bt >= 0.0 ? exp(-bt * 5.0) : 0.0;
c = lerp(c, float3(1.0, 1.0, 1.0), flash);
a = saturate(a + flash * inside * 0.8);
return float4(c * I, saturate(a) * show);
"""

SPLASH_HLSL = r"""
// one-shot ground effect on a plane spanning [-50, 50]
float2 p = LP.xy / 50.0;
float r = length(p);
float aa = max(fwidth(r), 0.002) * 1.5;
float age = saturate((T - Start) / Dur);
float e = 1.0 - pow(1.0 - age, 3.0);
float3 c = Tint.rgb;
float a = 0.0;
if (Mode < 0.5) {
    // water foam: a thick ring rushing out, a thinner one behind it, droplets on the front
    float R1 = lerp(0.45, 0.97, e);
    float w1 = lerp(0.11, 0.012, age);
    float ring1 = 1.0 - smoothstep(w1 - aa, w1 + aa, abs(r - R1));
    float R2 = lerp(0.30, 0.78, 1.0 - pow(1.0 - age, 2.0));
    float w2 = lerp(0.05, 0.008, age);
    float ring2 = 1.0 - smoothstep(w2 - aa, w2 + aa, abs(r - R2));
    float drops = 0.0;
    for (int k = 0; k < 16; k++) {
        float an = k * 0.3926991 + 0.4 * sin(k * 12.9898);
        float rr = R1 + 0.05 + 0.10 * e * frac(k * 0.618);
        float2 dp = p - float2(cos(an), sin(an)) * rr;
        float sz = 0.028 * (1.0 - age) * (0.6 + 0.4 * frac(k * 0.37));
        drops = max(drops, 1.0 - smoothstep(sz - aa, sz + aa, length(dp)));
    }
    a = (ring1 + 0.6 * ring2 + drops) * pow(1.0 - age, 1.3);
} else if (Mode < 1.5) {
    // gold sparkle burst: four-point stars flying out, a soft flash in the middle
    float stars = 0.0;
    for (int k = 0; k < 12; k++) {
        float an = k * 0.5235988 + 0.35 * sin(k * 7.13);
        float dist = (0.12 + 0.80 * (1.0 - pow(1.0 - age, 2.0))) * (0.7 + 0.3 * frac(k * 0.618));
        float2 q = abs(p - float2(cos(an), sin(an)) * dist);
        float sz = 0.11 * (1.0 - age) * (0.7 + 0.3 * frac(k * 0.41)) * (0.75 + 0.25 * sin(T * 30.0 + k));
        float sd = sqrt(q.x / max(sz, 1e-4)) + sqrt(q.y / max(sz, 1e-4));
        stars = max(stars, 1.0 - smoothstep(0.8, 1.0, sd));
    }
    float glow = exp(-r * r * 14.0) * pow(1.0 - age, 4.0);
    c = lerp(Tint.rgb, float3(1.0, 1.0, 0.92), saturate(stars * 0.6 + glow));
    a = saturate(stars + glow * 0.8);
} else {
    // dust: soft wide ring and clods thrown out
    float R1 = lerp(0.35, 0.95, e);
    float ring = exp(-pow((r - R1) / lerp(0.16, 0.05, age), 2.0));
    float clods = 0.0;
    for (int k = 0; k < 10; k++) {
        float an = k * 0.6283185 + 0.5 * sin(k * 3.7);
        float2 dp = p - float2(cos(an), sin(an)) * (R1 + 0.06 * frac(k * 0.73));
        float sz = 0.04 * (1.0 - age);
        clods = max(clods, 1.0 - smoothstep(sz - aa, sz + aa, length(dp)));
    }
    a = (ring * 0.6 + clods) * pow(1.0 - age, 1.5);
}
a *= 1.0 - smoothstep(0.97, 1.0, r);
return float4(c * I, saturate(a));
"""


def materials():
    hlsl_material(f"{DIR}/M_LandGhost", GHOST_HLSL,
                  [("Fill", 0.0), ("Active", 0.0), ("BuyTime", -1000.0), ("ShowTime", -1000.0), ("I", 1.6)],
                  "LandGhost")
    hlsl_material(f"{DIR}/M_LandSplash", SPLASH_HLSL,
                  [("Start", -1000.0), ("Dur", 0.9), ("Mode", 0.0), ("I", 1.5), ("Tint", (1.0, 1.0, 1.0, 1.0))],
                  "LandSplash")
    out("materials ok")


# ------------------------------------------------------------------ camera shake
def shake():
    path = SHAKE
    if not EAL.does_asset_exist(path):
        f = unreal.BlueprintFactory()
        f.set_editor_property("parent_class", unreal.LegacyCameraShake)
        tools.create_asset("BP_LandShake", DIR, unreal.Blueprint, f)
    bp = unreal.load_asset(path)
    B.compile_blueprint(bp)
    d = cdo(bp)
    Osc = getattr(unreal, "FOscillator", None) or getattr(unreal, "Oscillator")
    d.set_editor_property("oscillation_duration", 0.28)
    d.set_editor_property("oscillation_blend_in_time", 0.02)
    d.set_editor_property("oscillation_blend_out_time", 0.18)
    d.set_editor_property("loc_oscillation", unreal.VOscillator(
        x=Osc(amplitude=1.5, frequency=31.0), y=Osc(amplitude=1.5, frequency=27.0), z=Osc(amplitude=6.0, frequency=24.0)))
    d.set_editor_property("rot_oscillation", unreal.ROscillator(
        pitch=Osc(amplitude=0.5, frequency=22.0), yaw=Osc(), roll=Osc(amplitude=0.35, frequency=19.0)))
    compile_check(bp)


# ------------------------------------------------------------------ BP_LandSplash
def splash_bp():
    bp = make_bp(SPLASH, unreal.Actor)
    m = add_comp(bp, unreal.StaticMeshComponent, "Splash")
    m.set_editor_property("static_mesh", unreal.load_asset("/Engine/BasicShapes/Plane"))
    m.set_editor_property("override_materials", [unreal.load_asset(f"{DIR}/M_LandSplash")])
    m.set_collision_profile_name("NoCollision")
    m.set_editor_property("cast_shadow", False)
    m.set_editor_property("can_ever_affect_navigation", False)
    m.set_editor_property("translucency_sort_priority", 3)
    B.compile_blueprint(bp)
    g, ex0, entry = new_fn(bp, "Play", ins=[("Size", T_REAL), ("Mode", T_REAL), ("Tint", T_COLOR)])
    mid = call_on(g, "/Script/Engine.PrimitiveComponent:CreateDynamicMaterialInstance", g.v("Splash"),
                  ElementIndex=0, SourceMaterial=f"{DIR}/M_LandSplash.M_LandSplash")
    midp = pin_out(mid)
    s1 = call_on(g, "/Script/Engine.MaterialInstanceDynamic:SetScalarParameterValue", midp,
                 ParameterName="Start", Value=g.now())
    s2 = call_on(g, "/Script/Engine.MaterialInstanceDynamic:SetScalarParameterValue", midp,
                 ParameterName="Mode", Value=pin_out(entry, "Mode"))
    s3 = call_on(g, "/Script/Engine.MaterialInstanceDynamic:SetVectorParameterValue", midp,
                 ParameterName="Tint", Value=pin_out(entry, "Tint"))
    sz = g.f("Divide_DoubleDouble", A=pin_out(entry, "Size"), B=100.0)
    sc = g.call(f"{ACT}:SetActorScale3D", NewScale3D=pin_out(g.call(f"{KML}:MakeVector", y=450, X=sz, Y=sz, Z=1.0)))
    life = g.call(f"{ACT}:SetLifeSpan", InLifespan=1.2)
    chain(ex0, mid, s1, s2, s3, sc, life)
    compile_check(bp)


# ------------------------------------------------------------------ BP_LandExpansion
FUNCS = {
    "IsAvailable": ([], [("Result", T_BOOL)]),
    "ApplyAvail": ([("Avail", T_BOOL)], []),
    "RefreshText": ([], []),
    "SetGhostParam": ([("Name", T_NAME), ("Value", T_REAL)], []),
    "SetHidden": ([("Actors", array_of(T_ACTOR)), ("Hidden", T_BOOL)], []),
    "Shake": ([("Scale", T_REAL)], []),
    "SpawnSplash": ([("Location", T_VEC), ("Size", T_REAL), ("Mode", T_REAL), ("Tint", T_COLOR)], []),
    "GrowDecor": ([("Tile", T_ACTOR), ("Scale", T_REAL)], []),
    "Init": ([], []),
    "DepositStep": ([], []),
    "UpdatePad": ([("DeltaSeconds", T_REAL)], []),
    "Buy": ([], []),
    "AnimateTile": ([("Index", T_INT), ("T", T_REAL), ("DeltaSeconds", T_REAL)], []),
    "AnimateDrop": ([("Index", T_INT), ("T", T_REAL), ("DeltaSeconds", T_REAL)], []),
    "Finish": ([], []),
    "Animate": ([("DeltaSeconds", T_REAL)], []),
    "SetupLabel": ([], []),
    "ApplyUnlocks": ([], []),
}

WHITE = "(R=1.0,G=1.0,B=1.0,A=1.0)"
GOLD = "(R=1.0,G=0.72,B=0.15,A=1.0)"
DUST = "(R=0.36,G=0.20,B=0.08,A=1.0)"
FOAM = "(R=0.85,G=0.97,B=1.0,A=1.0)"


def snd(name):
    return f"{SND}/{name}.{name}"


def land_bp():
    ensure_dir(DIR)
    bp = make_bp(LAND, unreal.Actor)
    # --- components
    add_comp(bp, unreal.SceneComponent, "Root")
    pad = add_comp(bp, unreal.StaticMeshComponent, "DepositPad", parent=handles(bp)["Root"])
    pad.set_editor_property("static_mesh", unreal.load_asset("/Engine/BasicShapes/Plane"))
    pad.set_editor_property("override_materials", [unreal.load_asset(PAD_MAT)])
    pad.set_editor_property("relative_location", unreal.Vector(0, 0, 4))
    pad.set_editor_property("relative_scale3d", unreal.Vector(1.25, 1.25, 1))
    pad.set_editor_property("translucency_sort_priority", 2)
    pad.set_collision_profile_name("NoCollision")
    pad.set_editor_property("cast_shadow", False)
    pad.set_editor_property("can_ever_affect_navigation", False)
    txt = add_comp(bp, unreal.TextRenderComponent, "PriceText", parent=handles(bp)["Root"])
    txt.set_editor_property("font", unreal.load_asset(FONT))
    txt.set_editor_property("text_material", unreal.load_asset(TEXT_MAT))
    txt.set_editor_property("world_size", 30.0)
    txt.set_editor_property("horizontal_alignment", unreal.HorizTextAligment.EHTA_CENTER)
    txt.set_editor_property("vertical_alignment", unreal.VerticalTextAligment.EVRTA_TEXT_CENTER)
    txt.set_editor_property("relative_location", unreal.Vector(0, 0, 6))
    txt.set_editor_property("relative_rotation", unreal.Rotator(roll=135.0, pitch=90.0, yaw=0.0))
    txt.set_editor_property("translucency_sort_priority", 4)
    txt.set_editor_property("cast_shadow", False)
    txt.set_editor_property("text", unreal.Text("50"))
    # what the pad buys: a name above the price, the crop icon below it (both read from the camera,
    # which looks along +X +Y: up the screen is +X +Y)
    lab = add_comp(bp, unreal.TextRenderComponent, "LabelText", parent=handles(bp)["Root"])
    lab.set_editor_property("font", unreal.load_asset(FONT))
    lab.set_editor_property("text_material", unreal.load_asset(TEXT_MAT))
    lab.set_editor_property("world_size", 15.0)
    lab.set_editor_property("horizontal_alignment", unreal.HorizTextAligment.EHTA_CENTER)
    lab.set_editor_property("vertical_alignment", unreal.VerticalTextAligment.EVRTA_TEXT_CENTER)
    lab.set_editor_property("relative_location", unreal.Vector(LABEL_OFFSET, LABEL_OFFSET, 6))
    lab.set_editor_property("relative_rotation", unreal.Rotator(roll=135.0, pitch=90.0, yaw=0.0))
    lab.set_editor_property("translucency_sort_priority", 4)
    lab.set_editor_property("cast_shadow", False)
    lab.set_editor_property("text", unreal.Text(""))
    icon = add_comp(bp, unreal.StaticMeshComponent, "IconPlane", parent=handles(bp)["Root"])
    icon.set_editor_property("static_mesh", unreal.load_asset("/Engine/BasicShapes/Plane"))
    icon.set_editor_property("override_materials", [unreal.load_asset(BADGE_MAT)])
    icon.set_editor_property("relative_location", unreal.Vector(-ICON_OFFSET, -ICON_OFFSET, 5))
    icon.set_editor_property("relative_rotation", unreal.Rotator(roll=0.0, pitch=0.0, yaw=ICON_YAW))
    icon.set_editor_property("relative_scale3d", unreal.Vector(ICON_SIZE, ICON_SIZE, 1))
    icon.set_editor_property("translucency_sort_priority", 4)
    icon.set_collision_profile_name("NoCollision")
    icon.set_editor_property("cast_shadow", False)
    icon.set_editor_property("can_ever_affect_navigation", False)
    # --- variables
    for n, t in [("Cost", T_INT), ("Tiles", array_of(T_ACTOR)), ("Ghosts", array_of(T_ACTOR)),
                 ("Drops", array_of(T_ACTOR)), ("HideOnBuy", array_of(T_ACTOR)), ("Requires", T_ACTOR),
                 ("StartOwned", T_BOOL), ("Label", T_STR), ("Icon", T_TEX), ("UnlockCrops", array_of(T_CROP))]:
        add_var(bp, n, t, editable=True, category="Land")
    for n in TUNING:
        add_var(bp, n, T_REAL, editable=True, category="Land|Tuning")
    for n in ("RiseCurve", "TwistCurve", "SquashCurve", "GrowCurve", "DropCurve"):
        add_var(bp, n, T_CURVE, editable=True, category="Land|Tuning")
    add_var(bp, "PopPitches", array_of(T_REAL), editable=True, category="Land|Tuning")
    for n, t in [("Bought", T_BOOL), ("Done", T_BOOL), ("ShownAvail", T_BOOL), ("Holding", T_BOOL),
                 ("BuyTime", T_REAL), ("Deposited", T_INT), ("Fill", T_REAL), ("PadTime", T_REAL),
                 ("HoldTime", T_REAL), ("CoinTimer", T_REAL), ("StepAmount", T_INT),
                 ("TilesEnd", T_REAL), ("FanfareAt", T_REAL), ("EndAt", T_REAL), ("GroupCenter", T_VEC),
                 ("BaseLocs", array_of(T_VEC)), ("BaseRots", array_of(T_ROT)), ("BaseScales", array_of(T_VEC)),
                 ("DropLocs", array_of(T_VEC)), ("DropScales", array_of(T_VEC)), ("IconMID", T_MID)]:
        add_var(bp, n, t, category="Land|State")
    B.compile_blueprint(bp)
    # --- function signatures first, so functions can call each other
    for gname in [str(n) for n in B.list_graph_names(bp)]:        # functions of an older version
        if gname not in FUNCS and gname not in ("EventGraph", "UserConstructionScript"):
            B.remove_function_graph(bp, gname)
            out(f"removed old function {gname}")
    for name, (ins, outs) in FUNCS.items():
        new_fn(bp, name, ins, outs)
    for name in ("IsAvailable",):                     # read like a value, no exec pins
        unreal.BlueprintGraphEditor.get_graph_editor(B.find_graph(bp, name)).set_is_pure_function(True)
    B.compile_blueprint(bp)
    d = cdo(bp)
    d.set_editor_property("Cost", 50)
    for k, v in TUNING.items():
        d.set_editor_property(k, v)
    for v, c in (("RiseCurve", "C_LandRise"), ("TwistCurve", "C_LandTwist"), ("SquashCurve", "C_LandSquash"),
                 ("GrowCurve", "C_LandGrow"), ("DropCurve", "C_LandDrop")):
        d.set_editor_property(v, unreal.load_asset(f"{CRV}/{c}"))
    d.set_editor_property("PopPitches", POP_PITCHES)
    # --- bodies
    for build in (f_is_available, f_apply_avail, f_refresh_text, f_set_ghost_param, f_set_hidden, f_shake,
                  f_spawn_splash, f_grow_decor, f_setup_label, f_apply_unlocks, f_init,
                  f_deposit_step, f_update_pad, f_buy, f_animate_tile, f_animate_drop, f_finish, f_animate,
                  event_graph):
        out(f"  graph {build.__name__}")
        build(bp)
    compile_check(bp)


def me(name):
    return f"{LAND_C}:{name}"


def foreach(g, array_pin, y=0):
    n = g.macro("ForEachLoop", y=y, Array=array_pin)
    return n, pin_out(n, "Array Element"), pin_out(n, "Array Index")


def curve(g, var, t_pin, y=300):
    return pin_out(call_on(g, "/Script/Engine.CurveFloat:GetFloatValue", g.v(var, y), y=y, InTime=t_pin))


def sound(g, name, volume=1.0, pitch=1.0, y=0):
    return g.call(f"{GS}:PlaySound2D", y=y, Sound=snd(name), VolumeMultiplier=volume, PitchMultiplier=pitch)


def hide(g, actor_pin, hidden, y=0):
    return call_on(g, f"{ACT}:SetActorHiddenInGame", actor_pin, y=y, bNewHidden=hidden)


def collide(g, actor_pin, on, y=0):
    return call_on(g, f"{ACT}:SetActorEnableCollision", actor_pin, y=y, bNewActorEnableCollision=on)


def vis(g, comp_name, on, y=0):
    return call_on(g, f"{SC}:SetVisibility", g.v(comp_name, y + 150), y=y, bNewVisibility=on)


WATER_Z = -78.0          # just above the water plane (z -80)
TILE_TOP = 266.67        # a tile's actor sits at its foot, its lawn is this much higher


def water_at(g, loc, y=300):
    """loc moved down (or up) to the water surface."""
    br = g.call(f"{KML}:BreakVector", y=y, InVec=loc)
    return g.vec(pin_out(br, "X"), pin_out(br, "Y"), WATER_Z, y)


def i2f(g, ipin, y=300):
    return g.f("Conv_IntToDouble", y=y, InInt=ipin)


OWNED_TAG = "LandOwned"    # tag of a bought expansion, read by the ones that require it
LABEL_OFFSET = 28.0        # label this far up the screen from the pad centre (cm, along +X and +Y)
ICON_OFFSET = 33.0         # icon this far down the screen
ICON_SIZE = 0.66           # icon plane scale (the plane is 1 m wide, the badge icons are padded)
ICON_YAW = 225.0           # icon upright for the camera


def tag_owned(g, y=0):
    return g.call(f"{KAL}:Array_Add", y=y, TargetArray=g.v("Tags", y + 150), NewItem=OWNED_TAG)


def f_is_available(bp):
    g, ex0, _ = new_fn(bp, "IsAvailable")
    req = g.v("Requires")
    b = g.branch(pin_out(g.call(f"{KSL}:IsValid", y=300, Object=req)))
    chain(ex0, b)
    r1 = ret(g, Result=pin_out(call_on(g, f"{ACT}:ActorHasTag", g.v("Requires", 450), y=450, Tag=OWNED_TAG)))
    link(then(b, "then"), ex(r1))
    r2 = ret(g, y=600, Result=True)
    link(then(b, "else"), ex(r2))


def f_apply_avail(bp):
    g, ex0, entry = new_fn(bp, "ApplyAvail")
    av = pin_out(entry, "Avail")
    s = g.setv("ShownAvail", ShownAvail=av)
    h = g.call(me("SetHidden"), Actors=g.v("Ghosts"), Hidden=g.f("Not_PreBool", A=av))
    v1 = call_on(g, f"{SC}:SetVisibility", g.v("DepositPad"), bNewVisibility=av)
    v2 = call_on(g, f"{SC}:SetVisibility", g.v("PriceText"), bNewVisibility=av)
    v3 = call_on(g, f"{SC}:SetVisibility", g.v("LabelText"), bNewVisibility=av)
    has_icon = pin_out(g.call(f"{KSL}:IsValid", y=450, Object=g.v("Icon", 600)))
    v4 = call_on(g, f"{SC}:SetVisibility", g.v("IconPlane"), bNewVisibility=g.f("BooleanAND", A=av, B=has_icon))
    b = g.branch(av)
    chain(ex0, s, h, v1, v2, v3, v4, b)
    sp = g.call(me("SetGhostParam"), Name="ShowTime", Value=g.now())
    link(then(b, "then"), ex(sp))
    chain(sp, g.call(me("RefreshText")))


def f_refresh_text(bp):
    g, ex0, _ = new_fn(bp, "RefreshText")
    left = g.f("Subtract_IntInt", A=g.v("Cost"), B=g.v("Deposited"))
    st = call_on(g, "/Script/Engine.TextRenderComponent:K2_SetText", g.v("PriceText"),
                 Value=pin_out(g.call(f"{TXT}:Conv_IntToText", y=450, Value=left)))
    chain(ex0, st)


def f_set_ghost_param(bp):
    g, ex0, entry = new_fn(bp, "SetGhostParam")
    lp, el, _ = foreach(g, g.v("Ghosts"))
    chain(ex0, lp)
    c, as_ = cast(g, unreal.StaticMeshActor.static_class(), el)
    link(then(lp, "LoopBody"), ex(c))
    smc = get_on(g, "StaticMeshComponent", "/Script/Engine.StaticMeshActor", as_, y=450)
    s = call_on(g, f"{MC}:SetScalarParameterValueOnMaterials", smc,
                ParameterName=pin_out(entry, "Name"), ParameterValue=pin_out(entry, "Value"))
    chain(c, s)


def f_set_hidden(bp):
    g, ex0, entry = new_fn(bp, "SetHidden")
    lp, el, _ = foreach(g, pin_out(entry, "Actors"))
    chain(ex0, lp)
    h = hide(g, el, pin_out(entry, "Hidden"))
    link(then(lp, "LoopBody"), ex(h))


def f_shake(bp):
    g, ex0, entry = new_fn(bp, "Shake")
    cm = pin_out(g.call(f"{GS}:GetPlayerCameraManager", y=300, PlayerIndex=0))
    s = call_on(g, "/Script/Engine.PlayerCameraManager:StartCameraShake", cm,
                ShakeClass=SHAKE_C, Scale=pin_out(entry, "Scale"))
    chain(ex0, s)


def f_spawn_splash(bp):
    g, ex0, entry = new_fn(bp, "SpawnSplash")
    n = None
    for a in g.ge.list_available_nodes([]):
        if a.endswith("Game|SpawnActorfromClass"):
            n = g.ge.create_node_from_name(a, unreal.Vector2D(0, 0), [])
            break
    if n is None:
        raise RuntimeError("no SpawnActorFromClass node")
    g.at(n)
    if not pin_in(n, "Class").set_pin_value(SPLASH_C):
        raise RuntimeError("cannot set spawn class")
    xf = pin_out(g.call(f"{KML}:MakeTransform", y=450, Location=pin_out(entry, "Location")))
    link(xf, pin_in(n, "SpawnTransform"))
    chain(ex0, n)
    pl = call_on(g, f"{SPLASH_C}:Play", pin_out(n), Size=pin_out(entry, "Size"), Mode=pin_out(entry, "Mode"),
                 Tint=pin_out(entry, "Tint"))
    chain(n, pl)


def f_grow_decor(bp):
    g, ex0, entry = new_fn(bp, "GrowDecor")
    comps = call_on(g, f"{ACT}:GetComponentsByTag", pin_out(entry, "Tile"), y=300,
                    ComponentClass="/Script/Engine.SceneComponent", Tag="LandGrow")
    lp, el, _ = foreach(g, pin_out(comps))
    chain(ex0, lp)
    s = pin_out(entry, "Scale")
    sc = call_on(g, f"{SC}:SetWorldScale3D", el, NewScale=g.vec(1.0, 1.0, s))
    link(then(lp, "LoopBody"), ex(sc))


def f_setup_label(bp):
    """Label text, and the icon's material instance when there is an icon."""
    g, ex0, _ = new_fn(bp, "SetupLabel")
    st = call_on(g, "/Script/Engine.TextRenderComponent:K2_SetText", g.v("LabelText"),
                 Value=pin_out(g.call(f"{TXT}:Conv_StringToText", y=450, InString=g.v("Label", 600))))
    b = g.branch(pin_out(g.call(f"{KSL}:IsValid", y=300, Object=g.v("Icon", 450))))
    chain(ex0, st, b)
    mid = call_on(g, "/Script/Engine.PrimitiveComponent:CreateDynamicMaterialInstance", g.v("IconPlane"),
                  ElementIndex=0)
    keep = g.setv("IconMID", IconMID=pin_out(mid))
    tex = call_on(g, "/Script/Engine.MaterialInstanceDynamic:SetTextureParameterValue", pin_out(keep, "Output_Get"),
                  ParameterName="Tex", Value=g.v("Icon"))
    link(then(b, "then"), ex(mid))
    chain(mid, keep, tex)


def f_apply_unlocks(bp):
    """UnlockCrops join the game mode's UnlockedCrops: the seed menus offer them from now on."""
    g, ex0, _ = new_fn(bp, "ApplyUnlocks")
    c, gm = cast(g, unreal.load_class(None, GAMEMODE_C), pin_out(g.call(f"{GS}:GetGameMode", y=300)))
    chain(ex0, c)
    lp, el, _ = foreach(g, g.v("UnlockCrops"))
    link(then(c), ex(lp))
    add = g.call(f"{KAL}:Array_AddUnique", TargetArray=get_on(g, "UnlockedCrops", GAMEMODE_C, gm, y=450), NewItem=el)
    link(then(lp, "LoopBody"), ex(add))


def f_init(bp):
    g, ex0, _ = new_fn(bp, "Init")
    sl = g.call(me("SetupLabel"))
    # remember where every tile and plot belongs
    lp, el, _ = foreach(g, g.v("Tiles"))
    chain(ex0, sl, lp)
    a1 = g.call(f"{KAL}:Array_Add", TargetArray=g.v("BaseLocs"), NewItem=pin_out(call_on(g, f"{ACT}:K2_GetActorLocation", el, y=450)))
    a2 = g.call(f"{KAL}:Array_Add", TargetArray=g.v("BaseRots"), NewItem=pin_out(call_on(g, f"{ACT}:K2_GetActorRotation", el, y=450)))
    a3 = g.call(f"{KAL}:Array_Add", TargetArray=g.v("BaseScales"), NewItem=pin_out(call_on(g, f"{ACT}:GetActorScale3D", el, y=450)))
    gc = g.setv("GroupCenter", GroupCenter=g.f("Add_VectorVector", A=g.v("GroupCenter", 600),
                                                    B=pin_out(call_on(g, f"{ACT}:K2_GetActorLocation", el, y=750))))
    link(then(lp, "LoopBody"), ex(a1))
    chain(a1, a2, a3, gc)
    dl, de, _ = foreach(g, g.v("Drops"))
    link(then(lp, "Completed"), ex(dl))
    d1 = g.call(f"{KAL}:Array_Add", TargetArray=g.v("DropLocs"), NewItem=pin_out(call_on(g, f"{ACT}:K2_GetActorLocation", de, y=450)))
    d2 = g.call(f"{KAL}:Array_Add", TargetArray=g.v("DropScales"), NewItem=pin_out(call_on(g, f"{ACT}:GetActorScale3D", de, y=450)))
    link(then(dl, "LoopBody"), ex(d1))
    chain(d1, d2)
    # timeline: tiles, then plots, then the fanfare
    nt = i2f(g, g.alen(g.v("Tiles")))
    nd = g.alen(g.v("Drops"))
    cen = g.setv("GroupCenter", GroupCenter=g.f("Divide_VectorFloat", A=g.v("GroupCenter"),
                                                     B=g.f("FMax", A=nt, B=1.0)))
    link(then(dl, "Completed"), ex(cen))
    te = g.setv("TilesEnd", TilesEnd=g.f("Add_DoubleDouble", A=g.f("Add_DoubleDouble", A=g.v("Lead"), B=g.v("Land")),
                                          B=g.f("Multiply_DoubleDouble", A=g.v("Stagger"), B=g.f("FMax", B=0.0, A=g.f("Subtract_DoubleDouble", A=nt, B=1.0)))))
    tep = pin_out(te, "Output_Get")
    drop_end = g.f("Add_DoubleDouble", A=g.f("Add_DoubleDouble", A=tep, B=g.f("Add_DoubleDouble", A=0.15, B=g.v("DropLand"))),
                   B=g.f("Multiply_DoubleDouble", A=g.v("DropGap"), B=g.f("Subtract_DoubleDouble", A=i2f(g, nd), B=1.0)))
    last = g.f("SelectFloat", A=drop_end, B=tep, bPickA=g.f("Greater_IntInt", A=nd, B=0))
    fa = g.setv("FanfareAt", FanfareAt=g.f("Add_DoubleDouble", A=last, B=0.15))
    ea = g.setv("EndAt", EndAt=g.f("Add_DoubleDouble", A=last, B=1.6))
    chain(cen, te, fa, ea)
    # owned from the start, or hidden until bought
    b = g.branch(g.v("StartOwned"))
    chain(ea, b)
    o1 = g.setv("Bought", Bought=True)
    o2 = g.setv("Done", Done=True)
    o3 = g.call(me("SetHidden"), Actors=g.v("Ghosts"), Hidden=True)
    o4 = g.call(me("SetHidden"), Actors=g.v("HideOnBuy"), Hidden=True)
    o5 = vis(g, "DepositPad", False)
    o6 = vis(g, "PriceText", False)
    o7 = g.call(f"{ACT}:SetActorTickEnabled", bEnabled=False)
    o8 = tag_owned(g)
    o9 = vis(g, "LabelText", False)
    o10 = vis(g, "IconPlane", False)
    o11 = g.call(me("ApplyUnlocks"))
    link(then(b, "then"), ex(o1))
    chain(o1, o2, o3, o4, o5, o6, o7, o8, o9, o10, o11)
    g.x = 3000
    h1 = g.call(me("SetHidden"), y=900, Actors=g.v("Tiles", 1050), Hidden=True)
    h2 = g.call(me("SetHidden"), y=900, Actors=g.v("Drops", 1050), Hidden=True)
    l1, t1, _ = foreach(g, g.v("Tiles", 1050), y=900)
    c1 = collide(g, t1, False, y=900)
    l2, t2, _ = foreach(g, g.v("Drops", 1050), y=900)
    c2 = collide(g, t2, False, y=900)
    a0 = g.call(me("ApplyAvail"), y=900, Avail=pin_out(g.call(me("IsAvailable"), y=1050), "Result"))
    link(then(b, "else"), ex(h1))
    chain(h1, h2, l1)
    link(then(l1, "LoopBody"), ex(c1))
    link(then(l1, "Completed"), ex(l2))
    link(then(l2, "LoopBody"), ex(c2))
    link(then(l2, "Completed"), ex(a0))


def f_deposit_step(bp):
    g, ex0, _ = new_fn(bp, "DepositStep")
    c, who = cast(g, unreal.load_object(None, CHAR_C), g.pawn(450))
    chain(ex0, c)
    cost = g.v("Cost", 600)
    step = g.f("Max", A=1, B=g.f("Divide_IntInt", B=30, A=g.f("Add_IntInt", A=cost, B=29)))
    rest = g.f("Subtract_IntInt", A=g.v("Cost", 750), B=g.v("Deposited", 750))
    amount = g.f("Min", B=get_on(g, "Money", CHAR_C, who, y=450), A=g.f("Min", A=step, B=rest))
    keep = g.setv("StepAmount", StepAmount=amount)
    link(then(c), ex(keep))
    amount = pin_out(keep, "Output_Get")
    b = g.branch(g.f("Greater_IntInt", A=amount, B=0))
    chain(keep, b)
    pay = call_on(g, f"{CHAR_C}:AddMoney", who, Amount=g.f("Subtract_IntInt", A=0, B=amount))
    link(then(b, "then"), ex(pay))
    dep = g.setv("Deposited", Deposited=g.f("Add_IntInt", A=g.v("Deposited", 600), B=amount))
    ratio = g.f("SafeDivide", A=i2f(g, pin_out(dep, "Output_Get")), B=i2f(g, g.v("Cost", 600)))
    tick = sound(g, "S_LandCoin", 0.55, g.f("Add_DoubleDouble", A=0.85, B=g.f("Multiply_DoubleDouble", A=ratio, B=0.8)))
    rt = g.call(me("RefreshText"))
    full = g.branch(g.f("GreaterEqual_IntInt", A=pin_out(dep, "Output_Get"), B=g.v("Cost", 450)))
    chain(pay, dep, tick, rt, full)
    link(then(full, "then"), ex(g.call(me("Buy"))))


def f_update_pad(bp):
    g, ex0, entry = new_fn(bp, "UpdatePad")
    dt = pin_out(entry, "DeltaSeconds")
    padloc = pin_out(call_on(g, f"{SC}:K2_GetComponentLocation", g.v("DepositPad", 750), y=600))
    pawnloc = pin_out(call_on(g, f"{ACT}:K2_GetActorLocation", g.pawn(900), y=750))
    on = g.f("Less_DoubleDouble", y=450, B=g.v("PadRadius", 600),
             A=g.f("Vector_Distance2D", y=600, v1=pawnloc, v2=padloc))
    b0 = g.branch(on)
    chain(ex0, b0)
    inc = g.setv("PadTime", PadTime=g.f("Add_DoubleDouble", A=g.v("PadTime", 450), B=dt))
    link(then(b0, "then"), ex(inc))
    g.x = 600
    rst = g.setv("PadTime", y=900, PadTime=0.0)
    link(then(b0, "else"), ex(rst))
    g.x = 1200
    hold = g.setv("Holding", Holding=g.f("Greater_DoubleDouble", A=g.v("PadTime", 450), B=g.v("PadDelay", 450)))
    link(then(inc), ex(hold))
    link(then(rst), ex(hold))
    active = g.f("SelectFloat", y=450, A=1.0, B=0.0, bPickA=on)
    act1 = call_on(g, f"{MC}:SetScalarParameterValueOnMaterials", g.v("DepositPad"), ParameterName="Active",
                   ParameterValue=active)
    act2 = g.call(me("SetGhostParam"), Name="Active", Value=active)
    br = g.branch(pin_out(hold, "Output_Get"))
    chain(hold, act1, act2, br)
    ht = g.setv("HoldTime", HoldTime=g.f("Add_DoubleDouble", A=g.v("HoldTime", 450), B=dt))
    ct = g.setv("CoinTimer", CoinTimer=g.f("Subtract_DoubleDouble", A=g.v("CoinTimer", 450), B=dt))
    link(then(br, "then"), ex(ht))
    tb = g.branch(g.f("LessEqual_DoubleDouble", A=pin_out(ct, "Output_Get"), B=0.0))
    chain(ht, ct, tb)
    nxt = g.f("FMax", A=0.035, B=g.f("Subtract_DoubleDouble", A=0.11,
                                       B=g.f("Multiply_DoubleDouble", A=pin_out(ht, "Output_Get"), B=0.05)))
    rt = g.setv("CoinTimer", CoinTimer=nxt)
    ds = g.call(me("DepositStep"))
    link(then(tb, "then"), ex(rt))
    chain(rt, ds)
    g.x = 1800
    z1 = g.setv("HoldTime", y=1200, HoldTime=0.0)
    z2 = g.setv("CoinTimer", y=1200, CoinTimer=0.0)
    link(then(br, "else"), ex(z1))
    chain(z1, z2)
    g.x = 4400
    target = g.f("SafeDivide", y=450, A=i2f(g, g.v("Deposited", 750), 600), B=i2f(g, g.v("Cost", 900), 750))
    fi = g.setv("Fill", Fill=g.f("FInterpTo", Current=g.v("Fill", 450), Target=target, DeltaTime=dt, InterpSpeed=12.0))
    fill = pin_out(fi, "Output_Get")
    p1 = call_on(g, f"{MC}:SetScalarParameterValueOnMaterials", g.v("DepositPad"), ParameterName="Fill",
                 ParameterValue=fill)
    p2 = g.call(me("SetGhostParam"), Name="Fill", Value=fill)
    chain(fi, p1, p2)
    for p in (then(tb, "else"), then(ds), then(z2)):
        link(p, ex(fi))


def f_buy(bp):
    g, ex0, _ = new_fn(bp, "Buy")
    s1 = g.setv("Bought", Bought=True)
    s2 = g.setv("BuyTime", BuyTime=g.now())
    s3 = g.setv("Holding", Holding=False)
    s4 = g.call(me("SetGhostParam"), Name="BuyTime", Value=pin_out(s2, "Output_Get"))
    s5 = g.call(me("SetGhostParam"), Name="Fill", Value=1.0)
    s6 = vis(g, "PriceText", False)
    s6b = vis(g, "LabelText", False)
    s6c = vis(g, "IconPlane", False)
    s7 = sound(g, "S_LandKaChing", 0.9)
    s8 = g.call(me("Shake"), Scale=0.35)
    padloc = pin_out(call_on(g, f"{SC}:K2_GetComponentLocation", g.v("DepositPad", 600), y=450))
    s9 = g.call(me("SpawnSplash"), Location=g.f("Add_VectorVector", A=padloc, B=g.vec(0, 0, 8.0, 600)),
                Size=420.0, Mode=1.0, Tint=GOLD)
    chain(ex0, s1, s2, s3, s4, s5, s6, s6b, s6c, s7, s8, s9)


def f_animate_tile(bp):
    g, ex0, entry = new_fn(bp, "AnimateTile")
    idx, T, dt = pin_out(entry, "Index"), pin_out(entry, "T"), pin_out(entry, "DeltaSeconds")
    u = g.f("Subtract_DoubleDouble", A=g.f("Subtract_DoubleDouble", A=T, B=g.v("Lead")),
            B=g.f("Multiply_DoubleDouble", A=i2f(g, idx), B=g.v("Stagger")))
    prev = g.f("Subtract_DoubleDouble", A=u, B=dt)
    go = g.branch(g.f("GreaterEqual_DoubleDouble", A=u, B=0.0))
    chain(ex0, go)
    tile = g.aget(g.v("Tiles"), idx)
    base = g.aget(g.v("BaseLocs"), idx)
    start = g.branch(g.f("Less_DoubleDouble", A=prev, B=0.0))
    link(then(go, "then"), ex(start))
    # -- breaks the surface: show it, its ghost goes, foam and bubbles
    sh = hide(g, tile, False, y=-400)
    gv = g.branch(pin_out(g.call(f"{KAL}:Array_IsValidIndex", y=-250, TargetArray=g.v("Ghosts", -100), IndexToTest=idx)), y=-400)
    gh = hide(g, g.aget(g.v("Ghosts", -100), idx, -250), True, y=-400)
    water = water_at(g, base, -250)
    sp = g.call(me("SpawnSplash"), y=-400, Location=water, Size=700.0, Mode=0.0, Tint=FOAM)
    rs = sound(g, "S_LandRise", 0.45, g.f("Add_DoubleDouble", y=-250, A=0.95, B=g.f("Multiply_DoubleDouble", A=i2f(g, idx), B=0.04)), y=-400)
    link(then(start, "then"), ex(sh))
    chain(sh, gv)
    link(then(gv, "then"), ex(gh))
    chain(gh, sp)
    link(then(gv, "else"), ex(sp))
    chain(sp, rs)
    # -- transform from the curves
    g.x += 200
    loc = g.f("Add_VectorVector", A=base, B=g.vec(0, 0, g.f("Multiply_DoubleDouble", A=g.v("Depth"), B=curve(g, "RiseCurve", u))))
    rot = g.call(f"{KML}:BreakRotator", y=450, InRot=g.aget(g.v("BaseRots"), idx))
    yaw = g.f("Add_DoubleDouble", A=pin_out(rot, "Yaw"), B=curve(g, "TwistCurve", u))
    newrot = pin_out(g.call(f"{KML}:MakeRotator", y=450, Roll=pin_out(rot, "Roll"), Pitch=pin_out(rot, "Pitch"), Yaw=yaw))
    sq = curve(g, "SquashCurve", u)
    wide = g.f("Add_DoubleDouble", A=1.0, B=g.f("Multiply_DoubleDouble", A=sq, B=0.5))
    scale = g.f("Multiply_VectorVector", A=g.aget(g.v("BaseScales"), idx),
                B=g.vec(wide, wide, g.f("Subtract_DoubleDouble", A=1.0, B=sq)))
    mv = call_on(g, f"{ACT}:K2_SetActorLocationAndRotation", tile, NewLocation=loc, NewRotation=newrot,
                 bSweep=False, bTeleport=True)
    ss = call_on(g, f"{ACT}:SetActorScale3D", tile, NewScale3D=scale)
    gr = g.call(me("GrowDecor"), Tile=tile, Scale=g.f("FMax", A=curve(g, "GrowCurve", u), B=0.01))
    link(then(start, "else"), ex(mv))
    link(then(rs), ex(mv))
    chain(mv, ss, gr)
    # -- lands: collision on, foam ring, sparkles, a rising note, a camera kick
    land = g.v("Land")
    crossed = g.f("BooleanAND", A=g.f("Less_DoubleDouble", A=prev, B=land),
                  B=g.f("GreaterEqual_DoubleDouble", A=u, B=g.v("Land")))
    lb = g.branch(crossed)
    chain(gr, lb)
    c1 = collide(g, tile, True)
    s1 = g.call(me("SpawnSplash"), Location=water_at(g, base), Size=1250.0,
                Mode=0.0, Tint=FOAM)
    s2 = g.call(me("SpawnSplash"), Location=g.f("Add_VectorVector", A=base, B=g.vec(0, 0, TILE_TOP + 12.0)), Size=560.0,
                Mode=1.0, Tint=GOLD)
    pitches = g.v("PopPitches")
    pi = g.f("Min", A=idx, B=g.f("Subtract_IntInt", A=g.alen(g.v("PopPitches")), B=1))
    ps = sound(g, "S_LandPop", 0.8, g.aget(pitches, pi))
    kk = g.call(me("Shake"), Scale=0.45)
    first = g.branch(g.f("EqualEqual_IntInt", A=idx, B=0))
    hb = g.call(me("SetHidden"), Actors=g.v("HideOnBuy"), Hidden=True)
    link(then(lb, "then"), ex(c1))
    chain(c1, s1, s2, ps, kk, first)
    link(then(first, "then"), ex(hb))


def f_animate_drop(bp):
    g, ex0, entry = new_fn(bp, "AnimateDrop")
    idx, T, dt = pin_out(entry, "Index"), pin_out(entry, "T"), pin_out(entry, "DeltaSeconds")
    start_at = g.f("Add_DoubleDouble", A=g.f("Add_DoubleDouble", A=g.v("TilesEnd"), B=0.15),
                   B=g.f("Multiply_DoubleDouble", A=i2f(g, idx), B=g.v("DropGap")))
    u = g.f("Subtract_DoubleDouble", A=T, B=start_at)
    prev = g.f("Subtract_DoubleDouble", A=u, B=dt)
    go = g.branch(g.f("GreaterEqual_DoubleDouble", A=u, B=0.0))
    chain(ex0, go)
    plot = g.aget(g.v("Drops"), idx)
    base = g.aget(g.v("DropLocs"), idx)
    start = g.branch(g.f("Less_DoubleDouble", A=prev, B=0.0))
    link(then(go, "then"), ex(start))
    sh = hide(g, plot, False, y=-400)
    link(then(start, "then"), ex(sh))
    loc = g.f("Add_VectorVector", A=base, B=g.vec(0, 0, g.f("Multiply_DoubleDouble", A=g.v("DropHeight"), B=curve(g, "DropCurve", u))))
    sq = curve(g, "SquashCurve", g.f("Add_DoubleDouble", A=u, B=g.f("Subtract_DoubleDouble", A=g.v("Land"), B=g.v("DropLand"))))
    wide = g.f("Add_DoubleDouble", A=1.0, B=g.f("Multiply_DoubleDouble", A=sq, B=0.5))
    scale = g.f("Multiply_VectorVector", A=g.aget(g.v("DropScales"), idx),
                B=g.vec(wide, wide, g.f("Subtract_DoubleDouble", A=1.0, B=sq)))
    mv = call_on(g, f"{ACT}:K2_SetActorLocation", plot, NewLocation=loc, bSweep=False, bTeleport=True)
    ss = call_on(g, f"{ACT}:SetActorScale3D", plot, NewScale3D=scale)
    link(then(start, "else"), ex(mv))
    chain(sh, mv, ss)
    crossed = g.f("BooleanAND", A=g.f("Less_DoubleDouble", A=prev, B=g.v("DropLand")),
                  B=g.f("GreaterEqual_DoubleDouble", A=u, B=g.v("DropLand")))
    lb = g.branch(crossed)
    chain(ss, lb)
    c1 = collide(g, plot, True)
    s1 = g.call(me("SpawnSplash"), Location=g.f("Add_VectorVector", A=base, B=g.vec(0, 0, 8.0)), Size=760.0,
                Mode=2.0, Tint=DUST)
    s2 = g.call(me("SpawnSplash"), Location=g.f("Add_VectorVector", A=base, B=g.vec(0, 0, 16.0)), Size=600.0,
                Mode=1.0, Tint=GOLD)
    th = sound(g, "S_LandThud", 0.9, g.f("Add_DoubleDouble", A=1.0, B=g.f("Multiply_DoubleDouble", A=i2f(g, idx), B=0.06)))
    kk = g.call(me("Shake"), Scale=0.7)
    link(then(lb, "then"), ex(c1))
    chain(c1, s1, s2, th, kk)


def f_finish(bp):
    g, ex0, _ = new_fn(bp, "Finish")
    lp, tile, i = foreach(g, g.v("Tiles"))
    chain(ex0, lp)
    mv = call_on(g, f"{ACT}:K2_SetActorLocationAndRotation", tile, NewLocation=g.aget(g.v("BaseLocs"), i),
                 NewRotation=g.aget(g.v("BaseRots"), i), bSweep=False, bTeleport=True)
    ss = call_on(g, f"{ACT}:SetActorScale3D", tile, NewScale3D=g.aget(g.v("BaseScales"), i))
    sh = hide(g, tile, False)
    co = collide(g, tile, True)
    gr = g.call(me("GrowDecor"), Tile=tile, Scale=1.0)
    link(then(lp, "LoopBody"), ex(mv))
    chain(mv, ss, sh, co, gr)
    dl, plot, j = foreach(g, g.v("Drops"))
    link(then(lp, "Completed"), ex(dl))
    dm = call_on(g, f"{ACT}:K2_SetActorLocation", plot, NewLocation=g.aget(g.v("DropLocs"), j), bSweep=False, bTeleport=True)
    ds = call_on(g, f"{ACT}:SetActorScale3D", plot, NewScale3D=g.aget(g.v("DropScales"), j))
    dh = hide(g, plot, False)
    dc = collide(g, plot, True)
    link(then(dl, "LoopBody"), ex(dm))
    chain(dm, ds, dh, dc)
    gh = g.call(me("SetHidden"), Actors=g.v("Ghosts"), Hidden=True)
    hb = g.call(me("SetHidden"), Actors=g.v("HideOnBuy"), Hidden=True)
    pv = vis(g, "DepositPad", False)
    dn = g.setv("Done", Done=True)
    tg = tag_owned(g)          # only now: the groups that require this one show up once it is in place
    uc = g.call(me("ApplyUnlocks"))
    tk = g.call(f"{ACT}:SetActorTickEnabled", bEnabled=False)
    link(then(dl, "Completed"), ex(gh))
    chain(gh, hb, pv, dn, tg, uc, tk)


def f_animate(bp):
    g, ex0, entry = new_fn(bp, "Animate")
    dt = pin_out(entry, "DeltaSeconds")
    T = g.f("Subtract_DoubleDouble", A=g.now(), B=g.v("BuyTime"))
    # the pad swells and pops
    pb = g.branch(g.f("Less_DoubleDouble", A=T, B=0.3))
    chain(ex0, pb)
    k = g.f("Add_DoubleDouble", A=1.25, B=g.f("Multiply_DoubleDouble", A=T, B=3.0))
    ps = call_on(g, f"{SC}:SetRelativeScale3D", g.v("DepositPad"), NewScale3D=g.vec(k, k, 1.0))
    link(then(pb, "then"), ex(ps))
    pv = vis(g, "DepositPad", False)
    link(then(pb, "else"), ex(pv))
    g.x += 200
    lp, _, i = foreach(g, g.v("Tiles"))
    link(then(ps), ex(lp))
    link(then(pv), ex(lp))
    at = g.call(me("AnimateTile"), Index=i, T=T, DeltaSeconds=dt)
    link(then(lp, "LoopBody"), ex(at))
    dl, _, j = foreach(g, g.v("Drops"))
    link(then(lp, "Completed"), ex(dl))
    ad = g.call(me("AnimateDrop"), Index=j, T=T, DeltaSeconds=dt)
    link(then(dl, "LoopBody"), ex(ad))
    # fanfare once everything is in place
    fan = g.v("FanfareAt")
    crossed = g.f("BooleanAND", A=g.f("Less_DoubleDouble", A=g.f("Subtract_DoubleDouble", A=T, B=dt), B=fan),
                  B=g.f("GreaterEqual_DoubleDouble", A=T, B=g.v("FanfareAt")))
    fb = g.branch(crossed)
    link(then(dl, "Completed"), ex(fb))
    f1 = sound(g, "S_LandFanfare", 0.9)
    f2 = g.call(me("Shake"), Scale=0.9)
    f3 = g.call(me("SpawnSplash"), Location=g.f("Add_VectorVector", A=g.v("GroupCenter"), B=g.vec(0, 0, TILE_TOP + 20.0)),
                Size=1800.0, Mode=1.0, Tint=GOLD)
    link(then(fb, "then"), ex(f1))
    chain(f1, f2, f3)
    eb = g.branch(g.f("GreaterEqual_DoubleDouble", A=T, B=g.v("EndAt")))
    link(then(f3), ex(eb))
    link(then(fb, "else"), ex(eb))
    link(then(eb, "then"), ex(g.call(me("Finish"))))


def event_graph(bp):
    g = ev_graph(bp)
    clear_graph(g)
    bpn = event(g, "BeginPlay")
    init = g.call(me("Init"))
    chain(bpn, init)
    g.x = 0
    tick = g.at(event(g, "Tick"), x=0, y=400)
    dt = pin_out(tick, "DeltaSeconds")
    g.x = 300
    b = g.branch(g.v("Bought", 550), y=400)
    chain(tick, b)
    nd = g.branch(g.f("Not_PreBool", y=550, A=g.v("Done", 700)), y=400)
    link(then(b, "then"), ex(nd))
    an = g.call(me("Animate"), y=400, DeltaSeconds=dt)
    link(then(nd, "then"), ex(an))
    g.x = 600
    av = pin_out(g.call(me("IsAvailable"), y=1000), "Result")
    ch = g.branch(g.f("NotEqual_BoolBool", y=1000, A=av, B=g.v("ShownAvail", 1150)), y=800)
    link(then(b, "else"), ex(ch))
    ap = g.call(me("ApplyAvail"), y=800, Avail=av)
    link(then(ch, "then"), ex(ap))
    sb = g.branch(g.v("ShownAvail", 950), y=800)
    link(then(ch, "else"), ex(sb))
    chain(ap, sb)
    up = g.call(me("UpdatePad"), y=800, DeltaSeconds=dt)
    link(then(sb, "then"), ex(up))


STEPS = [sounds, curves, materials, shake, splash_bp, land_bp]

if __name__ == "__main__":
    ONLY = os.environ.get("ONLY", "")
    try:
        ensure_dir(DIR)
        for k, step in enumerate(STEPS):
            if ONLY and step.__name__ not in ONLY.split(","):
                continue
            out(f"--- {step.__name__}")
            step()
        save_all()
    except Exception:
        out(traceback.format_exc())
        out("NOT SAVED")
