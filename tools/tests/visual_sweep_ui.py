# Visual sweep (Joseph, Dec 5: "ALWAYS DO A VISUAL CHECK"): every Create menu entry, every create-column entry, every
# Simulate entry and every Object Manager tag is added the way the menus add it, in a window, and the whole window is
# photographed three ways: Solid with the new thing selected, Rendered selected, Rendered with nothing selected.
# Each entry also gets an undo check and its file saved for the reopen check (visual_sweep_reopen.py).
# Look at EVERY sheet before calling anything done; the numbers are extra.
#   B4D_OUT=<scratch> BLENDER_USER_CONFIG=<scratch>/config Blender --factory-startup --window-geometry 100 60 1700 1000 \
#       --python tools/tests/visual_sweep_ui.py
#   then: python3 tools/tests/visual_sweep_sheets.py <scratch>
# B4D_ONLY=<substring> limits the sweep to entries whose name contains it.
import json
import os
import sys
import traceback

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
OUT = os.environ.get("B4D_OUT", "/tmp/b4d_sweep")
ONLY = os.environ.get("B4D_ONLY", "").lower()
os.makedirs(os.path.join(OUT, "shots"), exist_ok=True)
os.makedirs(os.path.join(OUT, "files"), exist_ok=True)
import blenda4d  # noqa: E402

blenda4d.register()
from blenda4d import bars, menus, om_menu  # noqa: E402

RESULTS = []
SIM_FRAMES = 24


def win():
    return bpy.context.window_manager.windows[0]


def view3d():
    w = win()
    area = max((a for a in w.screen.areas if a.type == "VIEW_3D"), key=lambda a: a.width * a.height)
    return w, area, next(r for r in area.regions if r.type == "WINDOW")


def run_op(idname, props):
    w, area, reg = view3d()
    mod, name = idname.split(".")
    with bpy.context.temp_override(window=w, screen=w.screen, area=area, region=reg):
        return getattr(getattr(bpy.ops, mod), name)("EXEC_DEFAULT", **props)


def shot(name):
    w = win()
    with bpy.context.temp_override(window=w, screen=w.screen, area=w.screen.areas[0]):
        bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=2)
        bpy.ops.screen.screenshot(filepath=os.path.join(OUT, "shots", name + ".png"))


def shading(kind):
    _, area, _ = view3d()
    sh = area.spaces.active.shading
    sh.type = kind
    sh.use_scene_world_render = False          # studio light in Rendered, so nothing extra joins the scene
    sh.use_scene_lights_render = True


def clear():
    sc = bpy.context.scene
    sc.frame_set(1)
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for coll in (bpy.data.meshes, bpy.data.curves, bpy.data.lights, bpy.data.cameras, bpy.data.particles):
        for d in list(coll):
            if d.users == 0:
                coll.remove(d)
    if sc.rigidbody_world:
        try:
            run_op("rigidbody.world_remove", {})
        except Exception:
            pass
    shading("SOLID")


def cube():
    run_op("blenda4d.add_primitive", {"kind": "cube"})
    ob = bpy.context.view_layer.objects.active
    ob.name = "Cube"
    return ob


def select_only(obs):
    for o in bpy.context.scene.objects:
        o.select_set(False)
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0] if obs else None


def frame_all():
    w, area, reg = view3d()
    keep = [o for o in bpy.context.selected_objects]
    act = bpy.context.view_layer.objects.active
    select_only(list(bpy.context.scene.objects))
    with bpy.context.temp_override(window=w, screen=w.screen, area=area, region=reg):
        bpy.ops.view3d.view_axis(type="FRONT")
        bpy.ops.view3d.view_orbit(angle=0.45, type="ORBITUP")
        bpy.ops.view3d.view_orbit(angle=0.6, type="ORBITLEFT")
        bpy.ops.view3d.view_all()
        bpy.ops.view3d.zoom(delta=-2)
    select_only(keep)
    if act:
        bpy.context.view_layer.objects.active = act


def entries():
    """(name, needs a cube first, idname, props) for everything the menus can add."""
    seen, out = set(), []

    def put(name, base, op, props):
        if not op or op in ("wm.tool_set_by_id",):
            return
        key = (op, json.dumps(props, sort_keys=True, default=str))
        if key in seen:
            return
        seen.add(key)
        if ONLY and ONLY not in name.lower():
            return
        out.append((name, base, op, dict(props)))

    for it in menus.MAIN["Create"]:
        if isinstance(it, tuple) and it[0] != "menu" and it != menus.SEP:
            put("Create - " + it[0], False, it[1], it[2])
    for group, members in bars.GROUPS.items():
        base = group not in ("null", "splines", "shapes", "text", "camera", "lights", "environment")
        for i, (label, icon, op, props) in enumerate(members):
            if op is not None:
                put(f"{group} - {label}", base, "blenda4d.create", {"group": group, "index": i})
    for it in menus.MAIN["MoClone"]:
        if isinstance(it, tuple) and it[0] != "menu" and it != menus.SEP:
            put("MoClone - " + it[0], True, it[1], it[2])
    for it in menus.MAIN["Simulate"]:
        if isinstance(it, tuple) and it[0] != "menu" and it != menus.SEP:
            put("Simulate - " + it[0], True, it[1], it[2])
    for key, t in om_menu.TAGS.items():
        put(f"Tag - {t[1]}", True, "blenda4d.om_tag", {"key": key})
    return out


def safe(name):
    return "".join(c if c.isalnum() else "_" for c in name)[:60]


def snapshot():
    return sorted((o.name, o.type, o.parent.name if o.parent else "", tuple(m.type for m in getattr(o, "modifiers", ())))
                  for o in bpy.context.scene.objects)


STATE = {}


def step_add(e):
    name, base, op, props = e
    r = {"name": name, "op": op, "props": props, "error": "", "result": ""}
    RESULTS.append(r)
    try:
        clear()
        if base:
            c = cube()
            select_only([c])
        before = len(bpy.context.scene.objects)
        STATE["before"] = before
        w, area, reg = view3d()
        with bpy.context.temp_override(window=w, screen=w.screen, area=area, region=reg):
            bpy.ops.ed.undo_push(message="before")
        r["result"] = str(run_op(op, props))
        with bpy.context.temp_override(window=w, screen=w.screen, area=area, region=reg):
            bpy.ops.ed.undo_push(message=name)          # a menu click pushes this step
        r["added"] = len(bpy.context.scene.objects) - before
        STATE["after"] = snapshot()
        STATE["n"] = len(bpy.context.scene.objects)
        r["objects"] = [list(s[:3]) + [list(s[3])] for s in STATE["after"]]
    except Exception:
        r["error"] = traceback.format_exc().strip().splitlines()[-1]
        traceback.print_exc()


def step_play(e):
    sc = bpy.context.scene
    for f in range(1, SIM_FRAMES + 1):
        sc.frame_set(f)
    frame_all()


def step_shot(e, tag, kind, selected):
    shading(kind)
    if not selected:
        keep = (list(bpy.context.selected_objects), bpy.context.view_layer.objects.active)
        STATE["keep"] = keep
        select_only([])
    shot(f"{len(RESULTS):03d}_{safe(e[0])}_{tag}")


def step_restore(e):
    keep = STATE.pop("keep", None)
    if keep:
        select_only(keep[0])
        if keep[1]:
            bpy.context.view_layer.objects.active = keep[1]
    shading("SOLID")


def step_undo(e):
    r = RESULTS[-1]
    if r["error"]:
        return
    try:
        w, area, reg = view3d()
        with bpy.context.temp_override(window=w, screen=w.screen, area=area, region=reg):
            bpy.ops.ed.undo()
            undone = len(bpy.context.scene.objects)
            bpy.ops.ed.redo()
        r["undo_count"] = undone
        r["undo_ok"] = undone == STATE.get("before")
        r["redo_same"] = snapshot() == STATE.get("after")
    except Exception:
        r["undo_error"] = traceback.format_exc().strip().splitlines()[-1]


def step_save(e):
    r = RESULTS[-1]
    if r["error"]:
        return
    path = os.path.join(OUT, "files", f"{len(RESULTS):03d}_{safe(e[0])}.blend")
    try:
        bpy.ops.wm.save_as_mainfile(filepath=path, copy=True, check_existing=False)
        r["file"] = path
    except Exception:
        r["save_error"] = traceback.format_exc().strip().splitlines()[-1]
    with open(os.path.join(OUT, "results.json"), "w") as fh:
        json.dump(RESULTS, fh, indent=1, default=str)


W = lambda: None  # noqa: E731
PLAN = [lambda: None] * 6
for e in entries():
    PLAN += [lambda e=e: step_add(e), W, lambda e=e: step_play(e), W, W,
             lambda e=e: step_shot(e, "a_solid_sel", "SOLID", True), W,
             lambda e=e: step_shot(e, "b_render_sel", "RENDERED", True), W, W, W,
             lambda e=e: step_shot(e, "b_render_sel", "RENDERED", True),
             lambda e=e: step_shot(e, "c_render_none", "RENDERED", False), lambda e=e: step_restore(e),
             lambda e=e: step_undo(e), lambda e=e: step_save(e)]
PLAN += [lambda: open(os.path.join(OUT, "done.txt"), "w").write(str(len(RESULTS))), lambda: bpy.ops.wm.quit_blender()]
print("B4D SWEEP entries", len(entries()), flush=True)
_i = [0]


def tick():
    try:
        PLAN[_i[0]]()
    except Exception:
        traceback.print_exc()
    _i[0] += 1
    return 0.5 if _i[0] < len(PLAN) else None


bpy.app.timers.register(tick, first_interval=2.0)
