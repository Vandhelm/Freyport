"""Writes main_menu_layout.t3d: the WBP_MainMenu widget tree (title top left, Play and Quit
as a list of soft text buttons on the left, over the live island) in the UMG designer clipboard format.

Usage: python gen_layout.py, copy the file to the clipboard, select the WBP_MainMenu root
in the designer Hierarchy panel and press Ctrl+V.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "ArtDirection"))
from palette import linear, AZURE, APPLE, CHERRY, NAVY, WHITE, SKY_HAZE, SAND
W = "/Game/UI/MainMenu/WBP_MainMenu.WBP_MainMenu:WidgetTree"
FONT = "/Script/Engine.Font'/Game/UI/Fonts/LuckiestGuy/Font_LuckiestGuy.Font_LuckiestGuy'"

def lc(h, a=1.0):
    r, g, b = linear(h)
    return "(R=%.6f,G=%.6f,B=%.6f,A=%.6f)" % (r, g, b, a)

def shade(h, k):
    h = h.lstrip("#"); c = [int(h[i:i+2], 16) for i in (0, 2, 4)]
    c = [min(255, int(round(x + (255 - x) * k))) if k > 0 else int(round(x * (1 + k))) for x in c]
    return "#%02X%02X%02X" % tuple(c)

def brush(h, radius=28):
    return ("(TintColor=(SpecifiedColor=%s),DrawAs=RoundedBox,OutlineSettings=(CornerRadii=(X=%d,Y=%d,Z=%d,W=%d),"
            "Color=(SpecifiedColor=%s),Width=5.000000,RoundingType=FixedRadius))") % (lc(h), radius, radius, radius, radius, lc(NAVY))

def font(size, outline):
    return 'Font=(FontObject="%s",TypefaceFontName="Regular",OutlineSettings=(OutlineSize=%d,OutlineColor=%s),Size=%d)' % (FONT, outline, lc(NAVY), size)

out = []
def obj(cls, name, path, props, subs=""):
    out.append('Begin Object Class=%s Name="%s" ExportPath="%s\'%s\'"' % (cls, name, cls, path))
    out.append(subs.rstrip("\n")) if subs else None
    for p in props:
        out.append("   " + p)
    out.append("End Object")

def slot_block(cls, sname, parent_path, parent_cls, parent_name, child_cls, child, props):
    p = "%s.%s" % (parent_path, sname)
    s = ['   Begin Object Class=%s Name="%s" ExportPath="%s\'%s\'"' % (cls, sname, cls, p), "   End Object",
         '   Begin Object Name="%s" ExportPath="%s\'%s\'"' % (sname, cls, p)]
    s += ["      " + x for x in props]
    s += ['      Parent="%s\'%s\'"' % (parent_cls, parent_name), '      Content="%s\'%s\'"' % (child_cls, child), "   End Object"]
    return "\n".join(s) + "\n"

CP, CPS = "/Script/UMG.CanvasPanel", "/Script/UMG.CanvasPanelSlot"
VB, VBS = "/Script/UMG.VerticalBox", "/Script/UMG.VerticalBoxSlot"
BT, BTS = "/Script/UMG.Button", "/Script/UMG.ButtonSlot"
IM, TB = "/Script/UMG.Image", "/Script/UMG.TextBlock"

ROBOTO = "/Script/Engine.Font'/Engine/EngineFonts/Roboto.Roboto'"

def soft_font(size):
    return 'Font=(FontObject="%s",TypefaceFontName="Regular",Size=%d)' % (ROBOTO, size)

def soft_brush(alpha):
    return ("(TintColor=(SpecifiedColor=(R=1.000000,G=1.000000,B=1.000000,A=%.3f)),DrawAs=RoundedBox,"
            "OutlineSettings=(CornerRadii=(X=14,Y=14,Z=14,W=14),RoundingType=FixedRadius))") % alpha

root = W + ".Root"
canvas_children = [
    ("TitleText", TB, ["LayoutData=(Offsets=(Left=0.000000,Top=0.000000,Right=0.000000,Bottom=0.000000),Anchors=(Minimum=(X=0.060000,Y=0.090000),Maximum=(X=0.060000,Y=0.090000)))", "bAutoSize=True"]),
    ("MenuBox", VB, ["LayoutData=(Offsets=(Left=-24.000000,Top=0.000000,Right=0.000000,Bottom=0.000000),Anchors=(Minimum=(X=0.060000,Y=0.480000),Maximum=(X=0.060000,Y=0.480000)))", "bAutoSize=True"]),
]
subs = ""
for i, (n, c, props) in enumerate(canvas_children):
    subs += slot_block(CPS, "CanvasPanelSlot_%d" % i, root, CP, "Root", c, n, props)
props = ['Slots(%d)="%s\'CanvasPanelSlot_%d\'"' % (i, CPS, i) for i in range(len(canvas_children))] + ["bIsVariable=False", "bExpandedInDesigner=True"]
obj(CP, "Root", root, props, subs)
out.append('Begin Object Class=/Script/UMGEditor.WidgetSlotPair Name="WidgetSlotPair_0" ExportPath="/Script/UMGEditor.WidgetSlotPair\'/Engine/Transient.WidgetSlotPair_0\'"\n   WidgetName="Root"\nEnd Object')

# title: white, no hard outline, a soft navy shadow
obj(TB, "TitleText", W + ".TitleText", [
    'Text=NSLOCTEXT("MainMenu", "Title", "Freyport")',
    "ColorAndOpacity=(SpecifiedColor=%s)" % lc(WHITE),
    'Font=(FontObject="%s",TypefaceFontName="Regular",Size=120)' % FONT,
    "ShadowOffset=(X=0.000000,Y=5.000000)",
    "ShadowColorAndOpacity=%s" % lc(NAVY, 0.35),
    "bIsVariable=False",
])

# menu: a vertical list of text buttons, a light white stroke behind the hovered one
vb = W + ".MenuBox"
buttons = (("PlayButton", "Play"), ("QuitButton", "Quit"))
subs = ""
for i, (n, _) in enumerate(buttons):
    subs += slot_block(VBS, "VerticalBoxSlot_%d" % i, vb, VB, "MenuBox", BT, n, ["HorizontalAlignment=HAlign_Fill", "Padding=(Bottom=10.000000)"])
obj(VB, "MenuBox", vb, ['Slots(%d)="%s\'VerticalBoxSlot_%d\'"' % (i, VBS, i) for i in range(len(buttons))] + ["bIsVariable=False", "bExpandedInDesigner=True"], subs)

for n, label in buttons:
    lbl = n.replace("Button", "Label")
    bp = W + "." + n
    subs = slot_block(BTS, "ButtonSlot_0", bp, BT, n, TB, lbl, [
        "Padding=(Left=24.000000,Top=8.000000,Right=220.000000,Bottom=8.000000)", "HorizontalAlignment=HAlign_Left"])
    obj(BT, n, bp, [
        "WidgetStyle=(Normal=%s,Hovered=%s,Pressed=%s,NormalPadding=(Left=0.000000,Top=0.000000,Right=0.000000,Bottom=0.000000),PressedPadding=(Left=0.000000,Top=1.000000,Right=0.000000,Bottom=0.000000))"
        % (soft_brush(0.0), soft_brush(0.28), soft_brush(0.4)),
        'Slots(0)="%s\'ButtonSlot_0\'"' % BTS,
        "bIsVariable=True",
        "bExpandedInDesigner=True",
    ], subs)
    obj(TB, lbl, W + "." + lbl, [
        'Text=NSLOCTEXT("MainMenu", "%s", "%s")' % (label, label),
        "ColorAndOpacity=(SpecifiedColor=%s)" % lc(WHITE),
        soft_font(34),
        "ShadowOffset=(X=0.000000,Y=2.000000)",
        "ShadowColorAndOpacity=%s" % lc(NAVY, 0.45),
        "bIsVariable=False",
    ])

open(os.path.join(HERE, "main_menu_layout.t3d"), "w", newline="\r\n").write("\n".join(out) + "\n")
