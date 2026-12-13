# Real window (event_simulate): New Material > Matcap... in the Material Manager opens the matcap grid, a click on one
# makes a Matcap material, its page shows in the Attribute Manager, and the Sphere wears it in the rendered view.
#   BLENDER_USER_CONFIG=<scratch> C4DKIT_NO_SESSION=1 B4D_OUT=<folder> B4D_CLICKS="matcap=x,y" Blender \
#       --factory-startup --enable-event-simulate --window-geometry 100 60 1700 1000 --python tools/tests/matcap_ui.py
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
FAIL = []
st = {}
N = lambda n=3: [lambda: None] * n                         # noqa: E731
CLICKS = {}
for part in os.environ.get("B4D_CLICKS", "").split(";"):
    if "=" in part:
        k, v = part.split("=")
        x, y = v.split(",")
        CLICKS[k] = (int(x), 1000 - int(y))


def check(c, what):
    print(("B4D ok   " if c else "B4D FAIL ") + what, flush=True)
    if not c:
        FAIL.append(what)


def redraw():
    for a in W().screen.areas:
        a.tag_redraw()


def open_grid():
    st["mats"] = set(bpy.data.materials.keys())
    mm = next((a for a in W().screen.areas for r in a.regions if r.type == "WINDOW"
               and __import__("blenda4d").roles.role(a) == "MATERIALS"), None)
    area = mm or max(W().screen.areas, key=lambda a: a.width * a.height)
    print("B4D MM area", mm is not None, flush=True)
    region = next(r for r in area.regions if r.type == "WINDOW")
    with bpy.context.temp_override(window=W(), area=area, region=region):
        bpy.ops.wm.call_menu(name="BLENDA4D_MT_mm_new")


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


def after_pick():
    from blenda4d import matcap
    new = set(bpy.data.materials.keys()) - st["mats"]
    mats = [bpy.data.materials[n] for n in new if matcap.nodes(bpy.data.materials[n]) is not None]
    if "matcap" in CLICKS:
        check(len(mats) == 1, f"a click in the grid makes a Matcap material ({[m.name for m in mats]})")
    st["mat"] = mats[0] if mats else None


def wear():
    mat = st.get("mat")
    if mat is None:
        from blenda4d import matcap
        bpy.ops.blenda4d.matcap_new(path=dict(matcap.built_in())["pearl"])
        mat = st["mat"] = bpy.data.materials[bpy.context.window_manager.b4d_material]
    sph = bpy.data.objects["Sphere"]
    sph.data.materials.clear()
    sph.data.materials.append(mat)
    bpy.context.window_manager.b4d_material = mat.name
    ui.select("Sphere")
    from blenda4d import matpage
    matpage.show(bpy.context, mat)
    for a in W().screen.areas:
        if a.type == "VIEW_3D":
            a.spaces[0].shading.type = "RENDERED"
    redraw()


def picked_toon():
    mat = st.get("mat")
    if "toon" in CLICKS and mat is not None:
        check(mat.get("b4d_matcap") == "toon_light", f"a click in the editor's grid changes the matcap ({mat.get('b4d_matcap')})")


def finish():
    print("B4D RESULT", "all passed" if not FAIL else f"{len(FAIL)} failed: {FAIL}", flush=True)


steps = [*N(4), open_grid, *N(3), lambda: ui.shot("0_new_material_menu"), hover("matcap_item"), *N(2),
         click("matcap_item"), *N(4), lambda: ui.shot("1_matcap_grid"), hover("matcap"), *N(2), click("matcap"),
         *N(4), after_pick, lambda: ui.shot("2_after_pick"), wear, *N(12), lambda: ui.shot("3_matcap_page_rendered"),
         hover("picker"), *N(2), click("picker"), *N(6), lambda: ui.shot("4_picker_popup"), hover("toon"), *N(2),
         click("toon"), *N(6), picked_toon, lambda: ui.shot("5_after_toon"), finish, done, lambda: bpy.ops.wm.quit_blender()]
ui.PLAN += steps
