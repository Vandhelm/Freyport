"""Helpers to build Blueprints, their graphs and unlit materials from Python (UE 5.8 commandlet).

Run the scripts that use it with the editor closed on this project:
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<project>/Tools/LandExpansion/<script>.py"
"""
import unreal

B = unreal.BlueprintEditorLibrary
GE = unreal.BlueprintGraphEditor
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
SDL = unreal.SubobjectDataBlueprintFunctionLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()

KML = "/Script/Engine.KismetMathLibrary"
KAL = "/Script/Engine.KismetArrayLibrary"
KSL = "/Script/Engine.KismetSystemLibrary"
GS = "/Script/Engine.GameplayStatics"
ACT = "/Script/Engine.Actor"
SC = "/Script/Engine.SceneComponent"
PC = "/Script/Engine.PrimitiveComponent"
MC = "/Script/Engine.MeshComponent"
TXT = "/Script/Engine.KismetTextLibrary"

T_REAL = B.get_basic_type_by_name("real")
T_INT = B.get_basic_type_by_name("int")
T_BOOL = B.get_basic_type_by_name("bool")
T_VEC = B.get_struct_type(unreal.Vector.static_struct())
T_ROT = B.get_struct_type(unreal.Rotator.static_struct())
T_ACTOR = B.get_object_reference_type(unreal.Actor.static_class())

saved = set()


def out(s):
    unreal.log_warning("OUT " + str(s))


def ensure_dir(p):
    if not EAL.does_directory_exist(p):
        EAL.make_directory(p)


def array_of(t):
    return B.get_array_type(t)


# ------------------------------------------------------------------ graph building
class G:
    """A BlueprintGraphEditor with left-to-right auto layout."""

    def __init__(self, ge):
        self.ge = ge
        self.x = 0

    def at(self, n, x=None, y=0):
        if x is None:
            x = self.x
            self.x += 260
        B.set_node_pos(n, unreal.IntPoint(int(x), int(y)))
        return n

    def call(self, path, y=0, **pins):
        n = self.ge.add_call_function_node(path)
        if n is None:
            raise RuntimeError(f"cannot create call {path}")
        self.at(n, y=y)
        self.set(n, **pins)
        return n

    def get(self, member, cls="", y=300):
        n = self.ge.add_get_member_variable_node(member, cls)
        if n is None:
            raise RuntimeError(f"cannot get {member}")
        return self.at(n, y=y)

    def setv(self, member, cls="", y=0, **pins):
        n = self.ge.add_set_member_variable_node(member, cls)
        if n is None:
            raise RuntimeError(f"cannot set {member}")
        self.at(n, y=y)
        self.set(n, **pins)
        return n

    def branch(self, cond, y=0):
        n = self.at(self.ge.add_branch_node(), y=y)
        link(cond, pin_in(n, "Condition"))
        return n

    def macro(self, name, y=0, **pins):
        n = self.ge.add_macro_node(
            f"/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:{name}")
        if n is None:
            raise RuntimeError(f"cannot create macro {name}")
        self.at(n, y=y)
        self.set(n, **pins)
        return n

    def set(self, n, **pins):
        # links first: wildcard and promotable pins only get their type once wired
        items = sorted(pins.items(), key=lambda kv: not isinstance(kv[1], unreal.BlueprintGraphPin))
        for k, v in items:
            k = k.replace("__", " ")
            if isinstance(v, unreal.BlueprintGraphPin):
                link(v, pin_in(n, k))
            else:
                if isinstance(v, bool):
                    v = "true" if v else "false"
                if not pin_in(n, k).set_pin_value(str(v)):
                    raise RuntimeError(f"cannot set {k}={v} on {B.get_node_title(n)}")

    # -- small value helpers (return output pins)
    def v(self, member, y=300):
        n = self.get(member, y=y)
        return pin_out(n, member)

    def f(self, op, y=300, **pins):
        return pin_out(self.call(f"{KML}:{op}", y=y, **pins))

    def vec(self, x, y_, z, y=300):
        return pin_out(self.call(f"{KML}:MakeVector", y=y, X=x, Y=y_, Z=z))

    def now(self, y=300):
        return pin_out(self.call(f"{GS}:GetTimeSeconds", y=y))

    def pawn(self, y=300):
        return pin_out(self.call(f"{GS}:GetPlayerPawn", y=y, PlayerIndex=0))

    def self_ref(self, y=300):
        n = self.ge.create_node_from_name("Variables|Getareferencetoself", unreal.Vector2D(0, 0), [])
        return pin_out(self.at(n, y=y), "self")

    def aget(self, array_pin, index, y=300):
        """Array element (by copy)."""
        n = self.call(f"{KAL}:Array_Get", y=y, TargetArray=array_pin, Index=index)
        return pin_out(n, "Item")

    def alen(self, array_pin, y=300):
        return pin_out(self.call(f"{KAL}:Array_Length", y=y, TargetArray=array_pin))


def pin_in(n, name):
    p = B.find_input_pin(n, name)
    if not p or not p.is_valid():
        raise RuntimeError(f"no input pin {name} on {B.get_node_title(n)}: "
                           + ", ".join(str(x.get_pin_name()) for x in B.list_all_pins(n)))
    return p


def pin_out(n, name="ReturnValue"):
    p = B.find_output_pin(n, name)
    if not p or not p.is_valid():
        raise RuntimeError(f"no output pin {name} on {B.get_node_title(n)}: "
                           + ", ".join(str(x.get_pin_name()) for x in B.list_all_pins(n)))
    return p


def ex(n):
    p = B.find_execute_pin(n)
    if not p or not p.is_valid():
        p = B.find_input_pin(n, "Exec")
    if not p or not p.is_valid():
        raise RuntimeError(f"no exec in on {B.get_node_title(n)}")
    return p


def then(n, name="then"):
    return pin_out(n, name)


def link(a, b):
    if not a.try_create_connection(b):
        raise RuntimeError(f"link failed {a.get_pin_name()} -> {b.get_pin_name()} "
                           f"({B.get_node_title(a.get_owning_node())} -> {B.get_node_title(b.get_owning_node())})")


def chain(*items):
    """Exec wiring: each item is a node (then -> execute) or an explicit pin."""
    prev = None
    for it in items:
        if prev is not None:
            src = prev if isinstance(prev, unreal.BlueprintGraphPin) else then(prev)
            dst = it if isinstance(it, unreal.BlueprintGraphPin) else ex(it)
            link(src, dst)
        prev = it


def call_on(g, path, target, y=0, **pins):
    n = g.call(path, y=y, **pins)
    link(target, pin_in(n, "self"))
    return n


def get_on(g, member, cls, target, y=300):
    n = g.get(member, cls, y=y)
    link(target, pin_in(n, "self"))
    return pin_out(n, member)


def cast(g, target_cls, obj_pin, y=0):
    n = g.ge.create_node_from_name("Utilities|Casting|CastToObject", unreal.Vector2D(0, 0), [])
    if not g.ge.retarget_node_class(n, unreal.Object.static_class(), target_cls):
        raise RuntimeError("cast retarget failed")
    g.at(n, y=y)
    link(obj_pin, pin_in(n, "Object"))
    as_pin = [p for p in B.list_all_pins(n) if str(p.get_pin_name()).startswith("As")][0]
    return n, as_pin


def event(g, name):
    """Find or create an override event (ReceiveTick -> 'EventTick')."""
    for n in g.ge.list_all_nodes():
        if B.get_node_title(n).replace(" ", "") == "Event" + name:
            return n
    for a in g.ge.list_available_nodes([]):
        if a.endswith("|Event" + name):
            n = g.ge.create_node_from_name(a, unreal.Vector2D(0, 0), [])
            if n:
                return g.at(n)
    raise RuntimeError(f"no event {name}")


def ev_graph(bp):
    return G(GE.get_graph_editor(B.find_event_graph(bp)))


def clear_graph(g, keep=()):
    doomed = [n for n in g.ge.list_all_nodes() if B.get_node_title(n).replace(" ", "") not in keep]
    if doomed:
        g.ge.remove_nodes(doomed)


def new_fn(bp, name, ins=(), outs=(), pure=False):
    """(Re)creates a function graph; returns (G, entry exec pin, entry node)."""
    graph = B.find_graph(bp, name)
    if graph is not None:
        ge = GE.get_graph_editor(graph)
        ex0 = ge.find_graph_entry_pin()
        entry = ex0.get_owning_node()
        keep = [n for n in ge.list_all_nodes() if n == entry or B.get_node_title(n) == "Return Node"][:2]
        ge.remove_nodes([n for n in ge.list_all_nodes() if n not in keep])
    else:
        graph = B.add_function_graph(bp, name)
        ge = GE.get_graph_editor(graph)
        for pn, pt in ins:
            ge.add_graph_input_parameter(pn, pt)
        for pn, pt in outs:
            ge.add_graph_output_parameter(pn, pt)
        ex0 = ge.find_graph_entry_pin()
        entry = ex0.get_owning_node()
    for n in ge.list_all_nodes():
        if B.get_node_title(n) == "Return Node":
            B.set_node_pos(n, unreal.IntPoint(0, -600))
    g = G(ge)
    g.x = 300
    return g, ex0, entry


def ret(g, y=0, **pins):
    r = g.at(g.ge.add_return_node(), y=y)
    g.set(r, **pins)
    return r


def compile_check(bp):
    okc = B.compile_blueprint(bp)
    bad = []
    for gname in B.list_graph_names(bp):
        graph = B.find_graph(bp, gname)
        try:
            ge = GE.get_graph_editor(graph)
        except Exception:
            continue
        for n in list(ge.list_nodes_with_errors()):
            bad.append(f"{gname}:{B.get_node_title(n)}")
    status = bp.get_editor_property("status")
    out(f"[{bp.get_name()}] compiled={okc} status={status} errors={bad}")
    if bad or status == unreal.BlueprintStatus.BS_ERROR:
        raise RuntimeError(f"{bp.get_name()} does not compile: {bad}")
    saved.add(bp.get_path_name().split(".")[0])


# ------------------------------------------------------------------ blueprint assets
def make_bp(path, parent):
    if EAL.does_asset_exist(path):
        return unreal.load_asset(path)
    bp = B.create_blueprint_asset_with_parent(path, parent)
    out(f"created {path}")
    return bp


def add_var(bp, name, t, editable=False, spawn=False, category="Land"):
    if name not in [str(n) for n in B.list_member_variable_names(bp)]:
        ge = GE.get_graph_editor(B.find_event_graph(bp))
        if not ge.add_member_variable(name, t, ""):
            raise RuntimeError(f"cannot add var {name}")
    B.set_blueprint_variable_instance_editable(bp, name, editable or spawn)
    if spawn:
        B.set_blueprint_variable_expose_on_spawn(bp, name, True)
    B.set_blueprint_variable_category(bp, name, unreal.Text(category))


def handles(bp):
    sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    out_ = {}
    for h in sub.k2_gather_subobject_data_for_blueprint(bp):
        out_[str(SDL.get_variable_name(SDL.get_data(h)))] = h
    return out_


def comp(bp, name):
    h = handles(bp).get(name)
    return SDL.get_associated_object(SDL.get_data(h)) if h else None


def add_comp(bp, cls, name, parent=None):
    o = comp(bp, name)
    if o:
        return o
    sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    hs = sub.k2_gather_subobject_data_for_blueprint(bp)
    parent = parent or (hs[1] if len(hs) > 1 else hs[0])
    h, fail = sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=parent, new_class=cls,
                                                                  blueprint_context=bp))
    if not fail.is_empty():
        raise RuntimeError(f"add {name}: {fail}")
    sub.rename_subobject(h, unreal.Text(name))
    return SDL.get_associated_object(SDL.get_data(h))


def cdo(bp):
    return unreal.get_default_object(B.generated_class(bp))


# ------------------------------------------------------------------ materials
def material(path, blend=unreal.BlendMode.BLEND_TRANSLUCENT, two_sided=False, ddt=False):
    d, name = path.rsplit("/", 1)
    if EAL.does_asset_exist(path):
        m = unreal.load_asset(path)
        MEL.delete_all_material_expressions(m)
    else:
        m = tools.create_asset(name, d, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("blend_mode", blend)
    m.set_editor_property("two_sided", two_sided)
    m.set_editor_property("disable_depth_test", ddt)
    return m


def custom(m, code, inputs, otype, x, y, desc):
    cu = MEL.create_material_expression(m, unreal.MaterialExpressionCustom, x, y)
    cu.set_editor_property("code", code)
    cu.set_editor_property("output_type", otype)
    cu.set_editor_property("description", desc)
    ins = []
    for n in inputs:
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", n)
        ins.append(ci)
    cu.set_editor_property("inputs", ins)
    return cu


def scalar(m, name, v, x, y):
    e = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, x, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("default_value", v)
    return e


def vparam(m, name, v, x, y):
    e = MEL.create_material_expression(m, unreal.MaterialExpressionVectorParameter, x, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("default_value", unreal.LinearColor(*v))
    return e


def conn(a, ao, b, bi):
    if not MEL.connect_material_expressions(a, ao, b, bi):
        raise RuntimeError(f"cannot connect {ao} -> {bi}")


def hlsl_material(path, code, params, desc, blend=unreal.BlendMode.BLEND_TRANSLUCENT, ddt=False):
    """Unlit material whose colour/opacity come from one custom HLSL node returning float4.
    Inputs LP (local position), T (time) and WP (world position) are always wired; params is
    a list of (name, default) scalars or (name, (r, g, b, a)) vectors."""
    m = material(path, blend=blend, ddt=ddt)
    lp = MEL.create_material_expression(m, unreal.MaterialExpressionLocalPosition, -900, 0)
    t = MEL.create_material_expression(m, unreal.MaterialExpressionTime, -900, 120)
    wp = MEL.create_material_expression(m, unreal.MaterialExpressionWorldPosition, -900, 240)
    names = [p[0] for p in params]
    cu = custom(m, code, ["LP", "T", "WP"] + names, unreal.CustomMaterialOutputType.CMOT_FLOAT4, -550, 0, desc)
    conn(lp, "", cu, "LP")
    conn(t, "", cu, "T")
    conn(wp, "", cu, "WP")
    for i, (k, v) in enumerate(params):
        e = vparam(m, k, v, -900, 380 + 120 * i) if isinstance(v, tuple) else scalar(m, k, v, -900, 380 + 120 * i)
        conn(e, "", cu, k)
    rgb = MEL.create_material_expression(m, unreal.MaterialExpressionComponentMask, -250, 0)
    for c, on in zip("rgba", (True, True, True, False)):
        rgb.set_editor_property(c, on)
    a = MEL.create_material_expression(m, unreal.MaterialExpressionComponentMask, -250, 150)
    for c, on in zip("rgba", (False, False, False, True)):
        a.set_editor_property(c, on)
    conn(cu, "", rgb, "")
    conn(cu, "", a, "")
    MEL.connect_material_property(rgb, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(a, "", unreal.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(m)
    saved.add(path)
    return m


def save_all():
    for p in sorted(saved):
        EAL.save_asset(p, only_if_is_dirty=False)
    out("SAVED " + ", ".join(sorted(saved)))
