"""Writes the Blueprint nodes of the title screen, in the graph editor clipboard format:
  main_menu_widget_graph.t3d      WBP_MainMenu: PLAY -> Open Level Lvl_Medieval, QUIT -> Quit Game
  main_menu_controller_graph.t3d  BP_MainMenuController: BeginPlay -> Load Level Instance Lvl_MenuBackdrop -> Create WBP_MainMenu -> Add to Viewport

Usage: python gen_graphs.py, copy a file to the clipboard, click the EventGraph and press Ctrl+V
(compile WBP_MainMenu after pasting its layout first, so PlayButton and QuitButton exist).
"""
import os, uuid
HERE = os.path.dirname(os.path.abspath(__file__))
g = lambda: uuid.uuid4().hex.upper()
def pin(pid, name, cat, out=False, extra="", links=()):
    s = 'CustomProperties Pin (PinId=%s,PinName="%s",' % (pid, name)
    if out: s += 'Direction="EGPD_Output",'
    s += 'PinType.PinCategory="%s",%s' % (cat, extra)
    if links: s += "LinkedTo=(%s)," % "".join("%s %s," % l for l in links)
    return "   " + s + ")"
def node(cls, name, x, y, props, pins):
    return "\n".join(['Begin Object Class=/Script/%s Name="%s"' % (cls if "." in cls else "BlueprintGraph." + cls, name)] + ["   " + p for p in props]
                     + ["   NodePosX=%d" % x, "   NodePosY=%d" % y, "   NodeGuid=" + g()] + pins + ["End Object"])

# ---- widget graph: Play / Quit
out = []
for i, (btn, y) in enumerate((("PlayButton", 0), ("QuitButton", 250))):
    ev, call = "K2Node_ComponentBoundEvent_%d" % i, "K2Node_CallFunction_%d" % i
    t, e = g(), g()
    out.append(node("K2Node_ComponentBoundEvent", ev, 0, y, [
        'DelegatePropertyName="OnClicked"',
        "DelegateOwnerClass=\"/Script/CoreUObject.Class'/Script/UMG.Button'\"",
        'ComponentPropertyName="%s"' % btn,
        "EventReference=(MemberParent=\"/Script/CoreUObject.Package'/Script/UMG'\",MemberName=\"OnButtonClickedEvent__DelegateSignature\")",
        "bInternalEvent=True",
        'CustomFunctionName="BndEvt__WBP_MainMenu_%s_%s_OnButtonClickedEvent__DelegateSignature"' % (btn, ev),
    ], [pin(t, "then", "exec", True, links=[(call, e)])]))
    if btn == "PlayButton":
        out.append(node("K2Node_CallFunction", call, 400, y, [
            "FunctionReference=(MemberParent=\"/Script/CoreUObject.Class'/Script/Engine.GameplayStatics'\",MemberName=\"OpenLevel\")"], [
            pin(e, "execute", "exec", links=[(ev, t)]),
            pin(g(), "then", "exec", True),
            pin(g(), "LevelName", "name", extra='DefaultValue="Lvl_Medieval",'),
            pin(g(), "bAbsolute", "bool", extra='DefaultValue="true",'),
        ]))
    else:
        out.append(node("K2Node_CallFunction", call, 400, y, [
            "FunctionReference=(MemberParent=\"/Script/CoreUObject.Class'/Script/Engine.KismetSystemLibrary'\",MemberName=\"QuitGame\")"], [
            pin(e, "execute", "exec", links=[(ev, t)]),
            pin(g(), "then", "exec", True),
        ]))
open(os.path.join(HERE, "main_menu_widget_graph.t3d"), "w", newline="\r\n").write("\n".join(out) + "\n")

# ---- controller graph: BeginPlay -> Load Level Instance Lvl_MenuBackdrop -> Create WBP_MainMenu -> Add to Viewport
WCLS = "/Script/UMGEditor.WidgetBlueprintGeneratedClass'/Game/UI/MainMenu/WBP_MainMenu.WBP_MainMenu_C'"
bt, le, lt, ce, ct, cself, cret, sp, ae, aself = (g() for _ in range(10))
out = [
    node("K2Node_Event", "K2Node_Event_0", 0, 0, [
        "EventReference=(MemberParent=\"/Script/CoreUObject.Class'/Script/Engine.Actor'\",MemberName=\"ReceiveBeginPlay\")", "bOverrideFunction=True"],
        [pin(bt, "then", "exec", True, links=[("K2Node_CallFunction_1", le)])]),
    node("K2Node_CallFunction", "K2Node_CallFunction_1", 250, 0, [
        "FunctionReference=(MemberParent=\"/Script/CoreUObject.Class'/Script/Engine.LevelStreamingDynamic'\",MemberName=\"LoadLevelInstance\")"], [
        pin(le, "execute", "exec", links=[("K2Node_Event_0", bt)]),
        pin(lt, "then", "exec", True, links=[("K2Node_CreateWidget_0", ce)]),
        pin(g(), "LevelName", "string", extra='DefaultValue="/Game/Maps/Lvl_MenuBackdrop",'),
    ]),
    node("K2Node_Self", "K2Node_Self_0", 450, 250, [], [
        pin(sp, "self", "object", True, links=[("K2Node_CreateWidget_0", cself)])]),
    node("UMGEditor.K2Node_CreateWidget", "K2Node_CreateWidget_0", 650, 0, [], [
        pin(ce, "execute", "exec", links=[("K2Node_CallFunction_1", lt)]),
        pin(ct, "then", "exec", True, links=[("K2Node_CallFunction_0", ae)]),
        pin(g(), "Class", "class", extra="PinType.PinSubCategoryObject=\"/Script/CoreUObject.Class'/Script/UMG.UserWidget'\",DefaultObject=\"%s\"," % WCLS),
        pin(cself, "OwningPlayer", "object", extra="PinType.PinSubCategoryObject=\"/Script/CoreUObject.Class'/Script/Engine.PlayerController'\",", links=[("K2Node_Self_0", sp)]),
        pin(cret, "ReturnValue", "object", True, extra="PinType.PinSubCategoryObject=\"%s\"," % WCLS, links=[("K2Node_CallFunction_0", aself)]),
    ]),
    node("K2Node_CallFunction", "K2Node_CallFunction_0", 1050, 0, [
        "FunctionReference=(MemberParent=\"/Script/CoreUObject.Class'/Script/UMG.UserWidget'\",MemberName=\"AddToViewport\")"], [
        pin(ae, "execute", "exec", links=[("K2Node_CreateWidget_0", ct)]),
        pin(g(), "then", "exec", True),
        pin(aself, "self", "object", extra="PinType.PinSubCategoryObject=\"/Script/CoreUObject.Class'/Script/UMG.UserWidget'\",", links=[("K2Node_CreateWidget_0", cret)]),
    ]),
]
open(os.path.join(HERE, "main_menu_controller_graph.t3d"), "w", newline="\r\n").write("\n".join(out) + "\n")
