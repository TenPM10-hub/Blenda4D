"""A Modern slider's drag redraws the viewport, with the object's new shape, on every move (Dec 16, 2026: a Capsule's
Height Segments changed in the field but the viewport stayed as it was until the camera moved). Runs in a normal Blender,
without simulated input, which would redraw everything and hide the fault:
    Blender --factory-startup --python tools/tests/sliders_live_ui.py
Prints "SLIDERS LIVE PASS|FAIL" and the time one step of a drag takes."""
import bpy, os, importlib.util, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["B4D_STEPS"] = ""
spec = importlib.util.spec_from_file_location("try_ui", os.path.join(ROOT, "tools", "try_ui.py"))
ui = importlib.util.module_from_spec(spec); spec.loader.exec_module(ui)
done = ui.PLAN.pop()
st = {"draws": 0, "pts": None}
def seen():
    ob = bpy.data.objects.get("Capsule")
    if ob is None: return
    st["draws"] += 1
    dg = bpy.context.evaluated_depsgraph_get()
    st["pts"] = len(ob.evaluated_get(dg).data.vertices)
def win(): return bpy.context.window_manager.windows[0]
def setup():
    bpy.context.preferences.view.ui_scale = 1.33
    from blenda4d import style; style.choose("MODERN")
    with bpy.context.temp_override(window=win()):
        bpy.ops.blenda4d.add_primitive(kind="capsule")
    bpy.types.SpaceView3D.draw_handler_add(seen, (), "WINDOW", "POST_PIXEL")
def page():
    bpy.context.window_manager.b4d_am_tab = "OBJECT"
    for a in win().screen.areas: a.tag_redraw()
def find():
    from blenda4d import sliders
    for k, t in sliders._cells.items():
        for c in t["list"]:
            if c[3].startswith("Height Seg"):
                st["target"] = c[4]; print("T target", c[3], c[0], c[4], flush=True); return
    print("T target NONE", [c[3] for t in sliders._cells.values() for c in t["list"]], flush=True)
class Fake: pass
def make(way, v):
    def go():
        from blenda4d import sliders
        C = sliders.BLENDA4D_OT_dot_slider
        f = Fake(); f.owner, f.prop, f.index = sliders._resolve(st["target"])
        st["d0"], st["p0"] = st["draws"], st["pts"]
        if way == "old":
            setattr(f.owner, f.prop, v) if f.index < 0 else None
            for a in win().screen.areas:
                if a.type == "PROPERTIES": a.tag_redraw()
        else:
            C._set(f, v)
            with bpy.context.temp_override(window=win(), screen=win().screen):
                C._live(bpy.context)
    return go
def report(way):
    return lambda: print("T", way, "draws", st["d0"], "->", st["draws"], "points", st["p0"], "->", st["pts"], flush=True)
N = lambda k: [lambda: None] * k
ui.PLAN += N(4) + [setup] + N(8) + [page] + N(6) + [find] + N(2)
def judge():
    ok = st["draws"] > st["d0"] and st["pts"] != st["p0"]
    print("SLIDERS LIVE", "PASS" if ok else "FAIL", "draws", st["d0"], "->", st["draws"], "points", st["p0"], "->", st["pts"], flush=True)
ui.PLAN += [make("new", 12)] + N(5) + [judge]
def speed():
    import time
    from blenda4d import sliders
    f = Fake(); f.owner, f.prop, f.index = sliders._resolve(st["target"])
    t = time.perf_counter()
    for i in range(60):
        sliders.BLENDA4D_OT_dot_slider._set(f, 4 + i)
        with bpy.context.temp_override(window=win(), screen=win().screen, area=next(a for a in win().screen.areas if a.type == "VIEW_3D")):
            bpy.ops.wm.redraw_timer(type="DRAW_WIN", iterations=1)
    print("T speed per step ms", round((time.perf_counter() - t) / 60 * 1000, 1), "points", st["pts"], flush=True)
ui.PLAN += [speed, lambda: bpy.ops.wm.quit_blender()]
