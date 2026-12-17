"""Modern sliders at every interface scale: each number on the Cube's Object page gets its slider (Dec 16, 2026: at
scale 1.33 the coded pictures were misread and stayed on screen). Run once per scale:
    B4D_UISCALE=1.33 Blender --factory-startup --python tools/tests/sliders_scales_ui.py"""
import importlib.util, os, sys, bpy
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["B4D_STEPS"] = ""
spec = importlib.util.spec_from_file_location("try_ui", os.path.join(ROOT, "tools", "try_ui.py"))
ui = importlib.util.module_from_spec(spec); spec.loader.exec_module(ui)
done = ui.PLAN.pop()
SCALE = float(os.environ.get("B4D_UISCALE", "1.33"))


def setup():
    bpy.context.preferences.view.ui_scale = SCALE
    from blenda4d import style
    style.choose("MODERN")


def pick():
    ob = bpy.data.objects["Cube"]
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def page():
    bpy.context.window_manager.b4d_am_tab = "OBJECT"
    for a in bpy.context.screen.areas:
        a.tag_redraw()


def check():
    from blenda4d import sliders
    cells = {k: len(v["list"]) for k, v in sliders._cells.items() if v["list"]}
    found = {k: len(sliders._found.get(k, {})) for k in cells}
    ok = bool(cells) and all(found[k] == n for k, n in cells.items())
    print("SLIDERS SCALE %.2f" % SCALE, "PASS" if ok else "FAIL", "cells", list(cells.values()), "drawn", list(found.values()), flush=True)


N = lambda k: [lambda: None] * k
ui.PLAN += N(4) + [setup] + N(12) + [pick] + N(6) + [page] + N(6) + [page] + N(10) + [check, done, lambda: bpy.ops.wm.quit_blender()]
