# Real clicks (event_simulate): two Polygon Selection tags from the Tags menu on one object, Store Selection from the
# Edit Mode right-click menu, and tags dragged in the Object Manager from one object's row onto another's.
#   BLENDER_USER_CONFIG=<scratch> C4DKIT_NO_SESSION=1 B4D_OUT=<folder> Blender --factory-startup --enable-event-simulate \
#       --window-geometry 100 60 1700 1000 --python tools/tests/selection_tags_ui.py
import importlib.util
import os

import bmesh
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


def check(c, what):
    print(("B4D ok   " if c else "B4D FAIL ") + what, flush=True)
    if not c:
        FAIL.append(what)


def redraw():
    for a in W().screen.areas:
        a.tag_redraw()


def sel_keys(name, kind):
    from blenda4d import field_tags as ft
    ob = bpy.data.objects[name]
    return [ft.key_of(t) for _i, t in ft.entries(ob, kind)]


def add_tag(name, key):
    ui.select(name)
    with bpy.context.temp_override(window=W()):
        bpy.ops.blenda4d.om_tag(key=key)
    redraw()


def cell(name, key):
    """The middle of the tag's cell on the object's row, in window pixels."""
    from blenda4d import managers
    ob = bpy.data.objects[name]
    k = [t[2] for t in managers._tags(ob)].index(key)
    r = ui.om_region()
    area = next(a for a in W().screen.areas if r in a.regions[:])
    with bpy.context.temp_override(window=W(), area=area, region=r):
        x0, x1 = managers.tag_cell(bpy.context, r, managers.visible_rows(bpy.context), ob, k)
    return r.x + int((x0 + x1) / 2), ui.row_y(ui.row_index(name))


def view_center():
    a = max((a for a in W().screen.areas if a.type == "VIEW_3D"), key=lambda a: a.width * a.height)
    return a.x + a.width // 2, a.y + a.height // 2


def enter_edges():
    ui.select("Cube")
    with bpy.context.temp_override(window=W()):
        bpy.ops.object.mode_set(mode="EDIT")
    bpy.context.tool_settings.mesh_select_mode = (False, True, False)
    ob = bpy.data.objects["Cube"]
    bm = bmesh.from_edit_mesh(ob.data)
    for s in (bm.verts, bm.edges, bm.faces):
        for e in s:
            e.select = False
    bm.edges.ensure_lookup_table()
    for i in (0, 1, 2, 3):
        bm.edges[i].select = True
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)
    bpy.context.window_manager.b4d_am_subject = ""
    st["edges_before"] = len(sel_keys("Cube", "EDGE_SEL"))
    redraw()


def right_click():
    x, y = view_center()
    st["xy"] = (x, y)
    ui.ev("MOUSEMOVE", "NOTHING", x, y)
    ui.ev("RIGHTMOUSE", "PRESS", x, y)
    ui.ev("RIGHTMOUSE", "RELEASE", x, y)


def click_store():
    """The Store Selection line of the open menu, found in the menu's own region."""
    menu = None
    # the open menu is a temporary region of the window; walk the screen's regions for one of type TEMPORARY
    for a in W().screen.areas:
        for r in a.regions:
            if r.type == "TEMPORARY":
                menu = r
    st["menu"] = menu
    print("B4D MENU", None if menu is None else (menu.x, menu.y, menu.width, menu.height), flush=True)


STORE_LINE = (586, 1000 - 928)     # the Store Selection line in the open Commands menu (from its screenshot, 1700x1000)


def hover_store():
    ui.ev("MOUSEMOVE", "NOTHING", *STORE_LINE)


def click_line():
    ui.ev("LEFTMOUSE", "PRESS", *STORE_LINE)
    ui.ev("LEFTMOUSE", "RELEASE", *STORE_LINE)


def after_store():
    ob = bpy.data.objects["Cube"]
    n = len(sel_keys("Cube", "EDGE_SEL"))
    check(n == st["edges_before"] + 1, f"Store Selection from the right-click menu made an Edge Selection tag ({n})")
    from blenda4d import field_tags as ft
    t = ft.entries(ob, "EDGE_SEL")[-1][1] if n else None
    with bpy.context.temp_override(window=W()):
        bpy.ops.object.mode_set(mode="OBJECT")
    at = ob.data.attributes.get(t.name) if t else None
    check(at is not None and [i for i, d in enumerate(at.data) if d.value] == [0, 1, 2, 3], "it keeps the four edges")
    ui.select("Cube")
    redraw()


def _spy():
    from blenda4d import tag_move, managers
    if getattr(tag_move, "_spied", False):
        return
    real = tag_move.move

    def move(context, src, key, dst, copy=False):
        out = real(context, src, key, dst, copy)
        print("B4D MOVE", src.name, key, "->", dst.name, "copy", copy, "=>", out, flush=True)
        return out
    tag_move.move = move
    tag_move._spied = True


def drag(src, key, dst, label):
    def press():
        _spy()
        from blenda4d import managers
        print("B4D TAGS", src, [t[2] for t in managers._tags(bpy.data.objects[src])], flush=True)
        x, y = cell(src, key)
        print("B4D PRESS", key, x, y, flush=True)
        st["d"] = (x, y, ui.row_y(ui.row_index(dst)))
        ui.ev("MOUSEMOVE", "NOTHING", x, y)
        ui.ev("LEFTMOUSE", "PRESS", x, y)
    out = [press, lambda: None, lambda: None]
    for k in range(1, 7):
        out.append(lambda k=k: ui.ev("MOUSEMOVE", "NOTHING", st["d"][0] + k, st["d"][1] + (st["d"][2] - st["d"][1]) * k // 6))
    out += [lambda: ui.shot(label + "_1_dragging"),
            lambda: ui.ev("LEFTMOUSE", "RELEASE", st["d"][0] + 6, st["d"][2]), lambda: None,
            lambda: print("B4D AFTER", repr(bpy.context.window_manager.b4d_am_subject), flush=True),
            lambda: ui.shot(label + "_2_dropped")]
    return out


N = lambda n=3: [lambda: None] * n                         # noqa: E731


def check_two():
    keys = sel_keys("Cube", "POLY_SEL")
    check(len(keys) == 2, f"two Polygon Selection tags on the Cube ({len(keys)})")
    from blenda4d import managers
    shown = [t[2] for t in managers._tags(bpy.data.objects["Cube"])]
    check(all(k in shown for k in keys), "both show in the Cube's row")
    st["poly"] = keys[0]


def check_moved_target():
    from blenda4d import om_menu
    check(om_menu.has(bpy.data.objects["Sphere"], "TARGET"), "the Target tag dragged onto the Sphere is on the Sphere")
    check(not om_menu.has(bpy.data.objects["Cube"], "TARGET"), "and no longer on the Cube")


def check_moved_poly():
    check(st["poly"] not in sel_keys("Cube", "POLY_SEL"), "the dragged Polygon Selection tag left the Cube")
    check(len(sel_keys("Sphere", "POLY_SEL")) == 1, "and is on the Sphere")
    check(len(sel_keys("Cube", "POLY_SEL")) == 1, "the Cube keeps its other one")


def finish():
    print("B4D RESULT", "all passed" if not FAIL else f"{len(FAIL)} failed: {FAIL}", flush=True)


def editable(name):
    ui.select(name)
    with bpy.context.temp_override(window=W()):
        bpy.ops.blenda4d.make_editable()
    for o in bpy.data.objects:                       # Make Editable may rename: keep the plain name
        if o.name.startswith(name) and o.type == "MESH" and o.get("b4d_type") is None and o.name != name:
            o.name = name
    print("B4D EDITABLE", name, bpy.data.objects[name].type, bpy.data.objects[name].get("b4d_type"), flush=True)


steps = [*N(4), lambda: editable("Cube"), lambda: editable("Sphere"), *N(2), lambda: add_tag("Cube", "TARGET"),
         lambda: add_tag("Cube", "POLY_SEL"), lambda: add_tag("Cube", "POLY_SEL"), *N(3), check_two,
         lambda: ui.shot("0_two_polygon_selection_tags")]
_poly_drag = []
steps += [lambda: ui.select("Cube"), *N(2), lambda: _poly_drag.extend(drag("Cube", st["poly"], "Sphere", "1_polygon_selection"))]
steps += [lambda i=i: _poly_drag[i]() for i in range(14)] + [check_moved_poly]
steps += [lambda: ui.select("Cube"), *N(2)] + drag("Cube", "TARGET", "Sphere", "2_target") + [check_moved_target]
steps += [enter_edges, *N(3), lambda: ui.shot("3_edges_selected"), right_click, *N(3),
          lambda: ui.shot("4_right_click_menu"), hover_store, *N(2), lambda: ui.shot("5_store_hovered"), click_line, *N(3),
          after_store, *N(3), lambda: ui.shot("6_edge_selection_tag")]
steps += [finish, done, lambda: bpy.ops.wm.quit_blender()]
ui.PLAN += steps
