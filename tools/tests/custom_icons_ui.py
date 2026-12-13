# Real window (event_simulate): custom icons in the Object Manager. The Group null gets a picture and a Custom colour,
# the Cube an own picture file coloured by its Display Color, a Target tag a picture and colour; then clicks on the
# Attribute Manager's Icon rows (Icon Color, Load Preset...) and View > Show Custom Icons off and on.
#   BLENDER_USER_CONFIG=<scratch> BLENDER_USER_SCRIPTS=<scratch> C4DKIT_NO_SESSION=1 B4D_OUT=<folder> Blender \
#       --factory-startup --enable-event-simulate --window-geometry 100 60 1700 1000 --python tools/tests/custom_icons_ui.py
import importlib.util
import os

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["B4D_STEPS"] = ""
spec = importlib.util.spec_from_file_location("try_ui", os.path.join(ROOT, "tools", "try_ui.py"))
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)
done = ui.PLAN.pop()
W = lambda: bpy.context.window_manager.windows[0]          # noqa: E731
OUT = os.environ.get("B4D_OUT", "/tmp")
FAIL = []
st = {}
N = lambda n=3: [lambda: None] * n                         # noqa: E731
CLICKS = {}                                                 # name -> (x, y) in window pixels, y from the bottom
for part in os.environ.get("B4D_CLICKS", "").split(";"):
    if "=" in part:
        k, v = part.split("=")
        x, y = v.split(",")
        CLICKS[k] = (int(x), 1000 - int(y))                # given as screenshot pixels (y from the top)


def check(c, what):
    print(("B4D ok   " if c else "B4D FAIL ") + what, flush=True)
    if not c:
        FAIL.append(what)


def redraw():
    for a in W().screen.areas:
        a.tag_redraw()


def make_png():
    path = os.path.join(OUT, "goal.png")                   # a white ring on transparency: a rig "goal"
    img = bpy.data.images.new("src", 96, 96, alpha=True)
    px = []
    for y in range(96):
        for x in range(96):
            d = ((x - 48) ** 2 + (y - 48) ** 2) ** 0.5
            px += [1, 1, 1, 1] if 22 < d < 42 or d < 10 else [0, 0, 0, 0]
    img.pixels = px
    img.filepath_raw, img.file_format = path, "PNG"
    img.save()
    bpy.data.images.remove(img)
    st["png"] = path


def setup():
    make_png()
    g = bpy.data.objects["Group"]
    g.b4d_icon.file = "null"
    g.b4d_icon.color = "CUSTOM"
    g.b4d_icon.rgb = (1.0, 0.45, 0.1)
    c = bpy.data.objects["Cube"]
    c.b4d_icon.file = st["png"]
    c.color = (0.1, 0.9, 0.2, 1.0)
    c.b4d_icon.color = "DISPLAY"
    s = bpy.data.objects["Sphere"]
    ui.select("Sphere")
    with bpy.context.temp_override(window=W()):
        bpy.ops.blenda4d.om_tag(key="TARGET")
    from blenda4d import custom_icons as ci
    t = ci.tag_settings(s, "TARGET", create=True)
    t.file = "s_star"
    t.tint, t.rgb = True, (1.0, 0.9, 0.1)
    redraw()


def check_rows():
    from blenda4d import custom_icons as ci, managers
    g, c, s = (bpy.data.objects[n] for n in ("Group", "Cube", "Sphere"))
    gi, cc = ci.object_icon(g), ci.object_icon(c)
    check(bool(gi) and managers.type_icon_kw(g) == {"icon_value": gi}, "the Group row shows its own icon")
    check(bool(cc) and managers.type_icon_kw(c) == {"icon_value": cc}, "the Cube row shows its own picture")
    check(c.b4d_icon.image is not None and c.b4d_icon.image.packed_file is not None, "the Cube's picture is inside the file")
    check(bool(ci.tag_icon(s, "TARGET", "CON_TRACKTO")), "the Sphere's Target tag shows its own icon")
    st["g_icon"] = gi


def show_group():
    ui.select("Group")
    bpy.context.window_manager.b4d_am_subject = ""
    redraw()


def show_tag():
    ui.select("Sphere")
    bpy.context.window_manager.b4d_am_subject = "OTAG:Sphere:TARGET"
    redraw()


def click(name):
    def f():
        if name not in CLICKS:
            print("B4D SKIP click", name, flush=True)
            return
        x, y = CLICKS[name]
        ui.ev("MOUSEMOVE", "NOTHING", x, y)
        ui.ev("LEFTMOUSE", "PRESS", x, y)
        ui.ev("LEFTMOUSE", "RELEASE", x, y)
    return f


def hover(name):
    return lambda: name in CLICKS and ui.ev("MOUSEMOVE", "NOTHING", *CLICKS[name])


def after_none():
    if "none" in CLICKS:
        check(bpy.data.objects["Group"].b4d_icon.color == "NONE", "clicking None in Icon Color takes the colour off")


def after_custom():
    if "custom" in CLICKS:
        check(bpy.data.objects["Group"].b4d_icon.color == "CUSTOM", "clicking Custom puts it back")


def after_preset():
    if "picture" in CLICKS:
        f = bpy.data.objects["Group"].b4d_icon.file
        check(f not in ("", "null"), f"picking a picture in Load Preset sets it ({f})")


def custom_off():
    # View > Show Custom Icons is one of Blenda's preferences, which a bare test copy runs without: stand in for it
    from blenda4d import custom_icons as ci
    st["shown"] = ci.shown
    ci.shown = lambda: False
    from blenda4d import managers
    print("B4D KW off", managers.type_icon_kw(bpy.data.objects["Group"]), ci.object_icon(bpy.data.objects["Group"]), flush=True)
    redraw()


def custom_on():
    from blenda4d import custom_icons as ci, settings
    check(ci.object_icon(bpy.data.objects["Group"]) is None, "Show Custom Icons off: usual icons")
    ci.shown = st["shown"]
    redraw()


def finish():
    from blenda4d import custom_icons as ci
    check(bool(ci.object_icon(bpy.data.objects["Group"])), "on again: the icons come back")
    print("B4D RESULT", "all passed" if not FAIL else f"{len(FAIL)} failed: {FAIL}", flush=True)


steps = [*N(4), setup, *N(4), check_rows, show_group, *N(3), lambda: ui.shot("0_group_icon_rows")]
steps += [hover("none"), click("none"), *N(3), after_none, lambda: ui.shot("1_icon_color_none"),
          click("custom"), *N(3), after_custom]
steps += [click("load_preset"), *N(4), lambda: ui.shot("2_load_preset_popup"), hover("picture"), *N(2),
          click("picture"), *N(4), after_preset, lambda: ui.shot("3_picked_picture")]
steps += [show_tag, *N(3), lambda: ui.shot("4_tag_icon_rows")]
steps += [custom_off, *N(3), redraw, *N(3), lambda: ui.shot("5_custom_icons_off"), custom_on, *N(3), redraw, *N(3), finish,
          lambda: ui.shot("6_custom_icons_on"), done, lambda: bpy.ops.wm.quit_blender()]
ui.PLAN += steps
