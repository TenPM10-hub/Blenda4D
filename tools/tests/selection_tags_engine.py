# Headless test: several Point / Edge / Polygon Selection tags on one object, Store Selection in Edit Mode, a tag's
# Select Elements, the tags surviving save and reopen, and moving (and copying) tags of every kind to another object.
#   BLENDER_USER_CONFIG=<scratch> Blender -b --factory-startup --python tools/tests/selection_tags_engine.py
import os
import sys
import tempfile

import bmesh
import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import blenda4d  # noqa: E402

blenda4d.register()
blenda4d.switch.set_mode(True)
from blenda4d import field_tags as ft, om_menu, tag_move  # noqa: E402

FAIL = []
C = bpy.context


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what, flush=True)
    if not cond:
        FAIL.append(what)


def cube(name, loc):
    bpy.ops.mesh.primitive_cube_add(size=2, location=loc)
    ob = C.active_object
    ob.name = name
    for k in [k for k in ob.keys() if k.startswith("b4d")]:
        del ob[k]
    return ob


def only(ob):
    for o in C.view_layer.objects:
        o.select_set(False)
    ob.select_set(True)
    C.view_layer.objects.active = ob


def sel_keys(ob, kind=None):
    return [ft.key_of(t) for _i, t in ft.entries(ob) if t.kind in ft.MULTI and (kind is None or t.kind == kind)]


a = cube("A", (0, 0, 0))
b = cube("B", (4, 0, 0))
s = None
bpy.ops.mesh.primitive_uv_sphere_add(location=(0, 4, 0))
s = C.active_object
s.name = "S"

# --- several from the Tags menu -------------------------------------------------------------------------------------
only(a)
for _ in range(3):
    bpy.ops.blenda4d.om_tag(key="POLY_SEL")
bpy.ops.blenda4d.om_tag(key="EDGE_SEL")
check(len(sel_keys(a, "POLY_SEL")) == 3, "three Polygon Selection tags on one object")
check(len(sel_keys(a, "EDGE_SEL")) == 1, "and an Edge Selection tag beside them")
names = [t.name for _i, t in ft.entries(a, "POLY_SEL")]
check(names == ["Polygon Selection", "Polygon Selection.1", "Polygon Selection.2"], f"each its own name {names}")
shown = [k for _icon, k in om_menu.tags(a)]
check(all(k in shown for k in sel_keys(a)), "every one shows in the object's row")
check(not any(k in ("POLY_SEL", "EDGE_SEL") for k in shown), "the menu entries themselves are not shown as tags")

# remove one of the three
k1 = sel_keys(a, "POLY_SEL")[1]
om_menu.remove(C, a, k1)
check(len(sel_keys(a, "POLY_SEL")) == 2 and k1 not in sel_keys(a), "taking one off leaves the others")

# --- Store Selection in Edit Mode -----------------------------------------------------------------------------------
only(a)
bpy.ops.object.mode_set(mode="EDIT")
C.tool_settings.mesh_select_mode = (False, True, False)          # edges
bm = bmesh.from_edit_mesh(a.data)
bm.edges.ensure_lookup_table()
for e in bm.edges:
    e.select = False
for e in bm.verts:
    e.select = False
for e in bm.faces:
    e.select = False
for i in (0, 1, 2):
    bm.edges[i].select = True
bmesh.update_edit_mesh(a.data)
C.window_manager.b4d_am_subject = ""
before = len(sel_keys(a, "EDGE_SEL"))
r = bpy.ops.blenda4d.store_selection()
check(r == {"FINISHED"}, "Store Selection runs in Edit Mode")
check(len(sel_keys(a, "EDGE_SEL")) == before + 1, "edges selected: a new Edge Selection tag")
new_key = C.window_manager.b4d_am_subject.rpartition(":")[2]
check(new_key in sel_keys(a, "EDGE_SEL"), "its page shows")
_i, et = ft.entry(a, new_key)

# polygons, into the shown Polygon Selection tag (overwrite) ...
C.tool_settings.mesh_select_mode = (False, False, True)
bm = bmesh.from_edit_mesh(a.data)
bm.faces.ensure_lookup_table()
for f in bm.faces:
    f.select = False
bm.faces[0].select = True
bm.faces[3].select = True
bmesh.update_edit_mesh(a.data)
pk = sel_keys(a, "POLY_SEL")[0]
C.window_manager.b4d_am_subject = f"OTAG:{a.name}:{pk}"
n_before = len(sel_keys(a, "POLY_SEL"))
bpy.ops.blenda4d.store_selection()
check(len(sel_keys(a, "POLY_SEL")) == n_before, "with a Polygon Selection tag shown, it stores into that tag")
_i, pt = ft.entry(a, pk)
bpy.ops.object.mode_set(mode="OBJECT")
at = a.data.attributes.get(et.name)
check(at is not None and at.domain == "EDGE" and at.data_type == "BOOLEAN", "the edges kept as a true/false edge attribute")
check(at is not None and [i for i, d in enumerate(at.data) if d.value] == [0, 1, 2], "exactly the three edges")
ap = a.data.attributes.get(pt.name)
check(ap is not None and [i for i, d in enumerate(ap.data) if d.value] == [0, 3], "exactly the two polygons")

# --- Select Elements / Deselect Elements -----------------------------------------------------------------------------
for p in a.data.polygons:
    p.select = False
r = bpy.ops.blenda4d.ftag_select(name=a.name, key=pk, on=True)
check(r == {"FINISHED"} and [p.index for p in a.data.polygons if p.select] == [0, 3], "Select Elements brings them back (Model mode)")
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="DESELECT")
bpy.ops.blenda4d.ftag_select(name=a.name, key=pk, on=True)
bm = bmesh.from_edit_mesh(a.data)
check(sorted(f.index for f in bm.faces if f.select) == [0, 3], "and in Edit Mode")
bpy.ops.blenda4d.ftag_select(name=a.name, key=pk, on=False)
bm = bmesh.from_edit_mesh(a.data)
check(not any(f.select for f in bm.faces), "Deselect Elements takes them off")
bpy.ops.object.mode_set(mode="OBJECT")

# --- rename: the stored selection follows ------------------------------------------------------------------------
pt.name = "Front"
check(a.data.attributes.get("Front") is not None and a.data.attributes.get("Polygon Selection") is None, "renaming the tag renames what it keeps")

# --- save and reopen ------------------------------------------------------------------------------------------------
path = os.path.join(tempfile.mkdtemp(), "sel.blend")
keys_before = sorted(sel_keys(a))
bpy.ops.wm.save_as_mainfile(filepath=path)
bpy.ops.wm.open_mainfile(filepath=path)
a, b, s = (bpy.data.objects[n] for n in ("A", "B", "S"))
ft._load_keys()
check(sorted(sel_keys(a)) == keys_before, "the same tags after reopening")
check(all(k in [k2 for _i2, k2 in om_menu.tags(a)] for k in keys_before), "and they show again")
check(a.data.attributes.get("Front") is not None, "with what they keep")

# --- moving tags --------------------------------------------------------------------------------------------------
front = next(ft.key_of(t) for _i, t in ft.entries(a) if t.name == "Front")
nk = tag_move.move(C, a, front, b)
check(nk is not None and nk in sel_keys(b), "a Polygon Selection tag moves to another object")
check(front not in sel_keys(a) and a.data.attributes.get("Front") is None, "and leaves the first one")
fb = b.data.attributes.get("Front")
check(fb is not None and [i for i, d in enumerate(fb.data) if d.value] == [0, 3], "with its polygons (same mesh)")
ck = tag_move.move(C, b, nk, a, copy=True)
check(ck is not None and nk in sel_keys(b) and ck in sel_keys(a), "Cmd/Ctrl: a copy, both keep one")
sk = tag_move.move(C, b, nk, s)
check(sk is not None and sk in sel_keys(s), "onto a different mesh: the tag moves")
check(s.data.attributes.get("Front") is None, "but not the polygons (another mesh has other polygons)")

for key in ("TARGET", "PROTECTION", "VIBRATE", "DISPLAY", "RIGID", "CLOTH", "PHONG", "BOOLEAN", "DELTA_MUSH", "VERTEX_MAP"):
    src = cube(f"src_{key}", (0, -6, 0))
    dst = cube(f"dst_{key}", (4, -6, 0))
    only(src)
    ok = om_menu.add(C, src, key)
    check(ok and om_menu.has(src, key), f"{key}: on the first object")
    if key == "VIBRATE":
        src.b4d_xtag.vib_pos_amp = (7.0, 7.0, 7.0) if hasattr(src.b4d_xtag.vib_pos_amp, "__len__") else 7.0
    if key == "RIGID":
        src.b4d_body.mass = 42.0 if hasattr(src, "b4d_body") and hasattr(src.b4d_body, "mass") else 1.0
    if key == "CLOTH":
        cprop = next(p.identifier for p in src.b4d_body.bl_rna.properties
                     if p.type in {"FLOAT", "INT"} and p.identifier == "bendiness")
        cval = getattr(src.b4d_body, cprop) + 3
        setattr(src.b4d_body, cprop, cval)
    if key == "BOOLEAN":
        m = next(m for m in src.modifiers if m.type == "BOOLEAN")
        m.operation = "UNION"
    if key == "TARGET":
        c = om_menu._con(src, "TARGET")
        c.target = s
    got = tag_move.move(C, src, key, dst)
    check(got is not None and om_menu.has(dst, key) and not om_menu.has(src, key), f"{key}: moves to the other object")
    if key == "VIBRATE":
        v = dst.b4d_xtag.vib_pos_amp
        check((v[0] if hasattr(v, "__len__") else v) == 7.0, "VIBRATE: its settings go with it")
    if key == "RIGID" and hasattr(dst, "b4d_body") and hasattr(dst.b4d_body, "mass"):
        check(abs(dst.b4d_body.mass - 42.0) < 1e-6, "RIGID: its settings go with it")
    if key == "CLOTH":
        check(abs(getattr(dst.b4d_body, cprop) - cval) < 1e-5, f"CLOTH: its settings go with it ({cprop})")
    if key == "BOOLEAN":
        m = next((m for m in dst.modifiers if m.type == "BOOLEAN"), None)
        check(m is not None and m.operation == "UNION", "BOOLEAN: its settings go with it")
    if key == "TARGET":
        check(om_menu._con(dst, "TARGET").target == s, "TARGET: its target goes with it")

# a tag onto an object that cannot take it: nothing happens
bpy.ops.object.camera_add(location=(0, 0, 9))
cam = C.active_object
src = cube("src_cloth2", (8, 0, 0))
om_menu.add(C, src, "CLOTH")
check(tag_move.move(C, src, "CLOTH", cam) is None and om_menu.has(src, "CLOTH"), "a camera cannot take Cloth: it stays where it was")

print("\nRESULT", "PASS" if not FAIL else f"FAIL {len(FAIL)}: {FAIL}", flush=True)
sys.exit(1 if FAIL else 0)
