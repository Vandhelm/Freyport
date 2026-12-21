"""Builds Blueprint graph nodes as T3D text, ready to paste into a graph editor.

Unreal's Python API can create assets, variables and widget trees but not
graph nodes, so each Blueprint's logic is described here in Python, exported
as text and pasted (Ctrl+V) into its Event Graph. Pins that keep their
default value can be left out: the editor recreates them on paste.
Widget events such as "On Clicked (Button)" cannot be pasted (the editor
turns them into empty custom events), so they are added by hand.

Pure Python (no `unreal` import).
"""
import uuid

# --- class / struct paths --------------------------------------------------------------
def native_class(module, name):
    return "/Script/CoreUObject.Class'/Script/%s.%s'" % (module, name)


def bp_class(generated_class_path, widget=False):
    kind = "/Script/UMG.WidgetBlueprintGeneratedClass" if widget else "/Script/Engine.BlueprintGeneratedClass"
    return "%s'%s'" % (kind, generated_class_path)


MATH = native_class("Engine", "KismetMathLibrary")
STRING = native_class("Engine", "KismetStringLibrary")
TEXT_LIB = native_class("Engine", "KismetTextLibrary")
USER_WIDGET = native_class("UMG", "UserWidget")
ACTOR = native_class("Engine", "Actor")
LINEAR_COLOR = "/Script/CoreUObject.ScriptStruct'/Script/CoreUObject.LinearColor'"


# --- pin types ---------------------------------------------------------------------------
def pin_type(category, sub_object=None, sub_category=None):
    s = 'PinType.PinCategory="%s",' % category
    if sub_category:
        s += 'PinType.PinSubCategory="%s",' % sub_category
    if sub_object:
        s += 'PinType.PinSubCategoryObject="%s",' % sub_object.replace('"', '\\"')
    return s


EXEC = pin_type("exec")
BOOL = pin_type("bool")
INT = pin_type("int")
FLOAT = pin_type("real", sub_category="float")
STR = pin_type("string")
TEXT = pin_type("text")
COLOR = pin_type("struct", LINEAR_COLOR)


def OBJECT(cls_path):
    return pin_type("object", cls_path)


TARGET = 'PinFriendlyName=NSLOCTEXT("K2Node", "Target", "Target"),'


class Pin:
    """Handle on one pin of a node, used to declare links: graph.link(a.out, b.inp)."""

    def __init__(self, node, name):
        self.node, self.name = node, name


class Node:
    def __init__(self, graph, cls, body, x, y):
        self.graph, self.cls, self.body, self.x, self.y = graph, cls, body, x, y
        self.pins = []            # (name, direction, type, default, extra)
        self.user_pins = []       # UserDefinedPin lines (custom event / function params)
        self.key = None

    def pin(self, name, direction, typ, default=None, extra=""):
        self.pins.append((name, direction, typ, default, extra))
        return self

    def __getitem__(self, name):
        if not any(p[0] == name for p in self.pins):
            raise KeyError("node %s has no pin %s" % (self.cls, name))
        return Pin(self, name)


class Graph:
    """Collects nodes and links, then serialises them with text()."""

    def __init__(self, prefix):
        self.prefix = prefix
        self.nodes = []
        self.links = []

    def _add(self, cls, body, x, y):
        n = Node(self, cls, body, x, y)
        self.nodes.append(n)
        return n

    def link(self, a, b):
        self.links.append((a, b))

    def chain(self, *nodes):
        """Links the exec pins of nodes in order (then -> execute)."""
        for a, b in zip(nodes, nodes[1:]):
            self.link(a["then"], b["execute"])

    # --- events ----------------------------------------------------------------------
    def event(self, parent_cls, name, x, y, outputs=()):
        n = self._add("K2Node_Event", 'EventReference=(MemberParent="%s",MemberName="%s")\n   bOverrideFunction=True'
                      % (parent_cls.replace('"', '\\"'), name), x, y)
        n.pin("then", "out", EXEC)
        for pname, typ in outputs:
            n.pin(pname, "out", typ)
        return n

    def custom_event(self, name, x, y, params=()):
        n = self._add("K2Node_CustomEvent", 'CustomFunctionName="%s"\n   bIsEditable=True' % name, x, y)
        n.pin("then", "out", EXEC)
        for pname, typ in params:
            n.pin(pname, "out", typ)
            cat = typ.split('PinCategory="')[1].split('"')[0]
            n.user_pins.append('CustomProperties UserDefinedPin (PinName="%s",PinType=(PinCategory="%s"),DesiredPinDirection=EGPD_Output)'
                               % (pname, cat))
        return n

    # --- variables ---------------------------------------------------------------------
    def get(self, member, typ, x, y):
        n = self._add("K2Node_VariableGet", 'VariableReference=(MemberName="%s",bSelfContext=True)' % member, x, y)
        return n.pin(member, "out", typ)

    def set(self, member, typ, x, y):
        n = self._add("K2Node_VariableSet", 'VariableReference=(MemberName="%s",bSelfContext=True)' % member, x, y)
        return (n.pin("execute", "in", EXEC).pin("then", "out", EXEC)
                .pin(member, "in", typ).pin("Output_Get", "out", typ))

    # --- calls ---------------------------------------------------------------------------
    def call(self, owner_cls, function, x, y, inputs=(), output=None, pure=False, target=False):
        """Calls a function. owner_cls=None calls one of this Blueprint (e.g. a custom event).

        inputs: (name, type) or (name, type, default); output: return value type;
        target=True adds the Target pin (calling a method on another object).
        """
        if owner_cls:
            body = 'FunctionReference=(MemberParent="%s",MemberName="%s")' % (owner_cls.replace('"', '\\"'), function)
        else:
            body = 'FunctionReference=(MemberName="%s",bSelfContext=True)' % function
        if pure:
            body = "bDefaultsToPureFunc=True\n   " + body
        n = self._add("K2Node_CallFunction", body, x, y)
        if not pure:
            n.pin("execute", "in", EXEC).pin("then", "out", EXEC)
        if target:
            n.pin("self", "in", OBJECT(owner_cls), extra=TARGET)
        for inp in inputs:
            name, typ = inp[0], inp[1]
            n.pin(name, "in", typ, inp[2] if len(inp) > 2 else None)
        if output:
            n.pin("ReturnValue", "out", output)
        return n

    def call_dispatcher(self, name, x, y):
        n = self._add("K2Node_CallDelegate", 'DelegateReference=(MemberName="%s",bSelfContext=True)' % name, x, y)
        return n.pin("execute", "in", EXEC).pin("then", "out", EXEC)

    def create_widget(self, widget_class, x, y):
        n = self._add("/Script/UMGEditor.K2Node_CreateWidget", "", x, y)
        n.pin("execute", "in", EXEC).pin("then", "out", EXEC)
        n.pin("Class", "in", pin_type("class", widget_class), default=widget_class.split("'")[1])
        n.pin("OwningPlayer", "in", OBJECT(native_class("Engine", "PlayerController")))
        n.pin("ReturnValue", "out", OBJECT(widget_class))
        return n

    # --- output ---------------------------------------------------------------------------
    def text(self):
        for i, n in enumerate(self.nodes):
            n.key = "%s_%s_%d" % (n.cls.rsplit(".", 1)[-1], self.prefix, i)
        pin_ids = {(id(n), p[0]): uuid.uuid4().hex.upper() for n in self.nodes for p in n.pins}
        linked = {}
        for a, b in self.links:
            linked.setdefault((id(a.node), a.name), []).append(b)
            linked.setdefault((id(b.node), b.name), []).append(a)

        out = []
        for n in self.nodes:
            cls = n.cls if n.cls.startswith("/Script/") else "/Script/BlueprintGraph." + n.cls
            out.append('Begin Object Class=%s Name="%s"' % (cls, n.key))
            if n.body:
                out.append("   " + n.body)
            out += ["   NodePosX=%d" % n.x, "   NodePosY=%d" % n.y, "   NodeGuid=%s" % uuid.uuid4().hex.upper()]
            for name, direction, typ, default, extra in n.pins:
                s = '   CustomProperties Pin (PinId=%s,PinName="%s",%s' % (pin_ids[(id(n), name)], name, extra)
                if direction == "out":
                    s += 'Direction="EGPD_Output",'
                s += typ
                if default is not None:
                    key = "DefaultObject" if name == "Class" else "DefaultValue"
                    s += '%s="%s",' % (key, default)
                others = linked.get((id(n), name))
                if others:
                    s += "LinkedTo=(" + "".join("%s %s," % (o.node.key, pin_ids[(id(o.node), o.name)]) for o in others) + "),"
                out.append(s + ")")
            out += ["   " + u for u in n.user_pins]
            out.append("End Object")
        return "\n".join(out) + "\n"
