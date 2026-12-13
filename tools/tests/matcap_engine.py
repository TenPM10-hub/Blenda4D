# Background check of Matcap materials (matcap.py): Blender's matcaps are found, a Matcap material is built and
# packed, Flip and Brightness work, it renders lit with no lights in EEVEE and Cycles, and survives save and reopen.
#   BLENDER_USER_CONFIG=<scratch> C4DKIT_NO_SESSION=1 B4D_OUT=<folder> Blender -b --factory-startup \
#       --python tools/tests/matcap_engine.py
import os
import sys
import tempfile

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import blenda4d  # noqa: E402

blenda4d.register()
blenda4d.switch.set_mode(True)
from blenda4d import matcap  # noqa: E402

OUT = os.environ.get("B4D_OUT") or tempfile.mkdtemp()
fails = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails.append(what)


caps = matcap.built_in()
check(len(caps) >= 20, f"Blender's matcaps are listed ({len(caps)})")
names = [n for n, _p in caps]
check("brush_thumbnail_preview" not in names, "Blender's brush preview picture is left out")

r = bpy.ops.blenda4d.matcap_new(path=dict(caps)["red_wax"])
check(r == {"FINISHED"}, "New Material > Matcap makes a material")
mat = bpy.data.materials[bpy.context.window_manager.b4d_material]
check(mat.name.startswith("Matcap Red Wax") and matcap.nodes(mat) is not None, f"named for its matcap ({mat.name})")
img = matcap.nodes(mat)["tex"].image
check(img.packed_file is not None, "the matcap picture is packed into the file")
mat.b4d_matcap_flip = True
check(tuple(matcap.nodes(mat)["place"].inputs[1].default_value)[0] < 0, "Flip mirrors the picture")
mat.b4d_matcap_flip = False

# render: a sphere with no lights at all, world black
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob)
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32)
sph = bpy.context.active_object
bpy.ops.object.shade_smooth()
sph.data.materials.append(mat)
bpy.ops.object.camera_add(location=(0, -5, 0), rotation=(1.5708, 0, 0))
sc = bpy.context.scene
sc.camera = bpy.context.active_object
sc.world = sc.world or bpy.data.worlds.new("W")
sc.world.use_nodes = True
bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Strength"].default_value = 0.0
sc.render.resolution_x = sc.render.resolution_y = 200


def render(engine, name):
    try:
        sc.render.engine = engine
    except TypeError:
        return None
    if engine == "CYCLES":
        sc.cycles.samples = 8
        sc.cycles.device = "CPU"
    path = os.path.join(OUT, name + ".png")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path)
    px = list(im.pixels)
    w = im.size[0]
    centre = px[(100 * w + 100) * 4: (100 * w + 100) * 4 + 3]
    corner = px[0:3]
    bpy.data.images.remove(im)
    return centre, corner


for eng, nm in (("BLENDER_EEVEE", "matcap_eevee"), ("BLENDER_EEVEE_NEXT", "matcap_eevee"), ("CYCLES", "matcap_cycles")):
    res = render(eng, nm)
    if res is None:
        continue
    c, k = res
    check(c[0] > 0.2 and c[0] > c[2], f"{eng}: the ball is lit red with no lights ({[round(v, 2) for v in c]})")
    check(max(k) < 0.05, f"{eng}: the background stays dark")

# the Asset Browser's Matcaps folder
from blenda4d import particles_presets as pp, assets  # noqa: E402
mrows = [r for r in pp.rows() if r["catalog"] == "Presets/Matcaps"]
check(len(mrows) == len(caps), f"the Matcaps folder holds every built-in matcap ({len(mrows)})")
check("Presets/Matcaps" in pp.folders(), "the Matcaps folder is listed")
check(all(r["preview"] and os.path.exists(r["preview"]) for r in mrows), "each has a round preview picture")
pv = bpy.data.images.load(mrows[0]["preview"])
px = list(pv.pixels)
check(px[3] < 0.01 and px[(128 * 256 + 128) * 4 + 3] > 0.99, "the preview is round: corner clear, middle solid")
bpy.data.images.remove(pv)
row = next(r for r in mrows if r["id"] == "matcap_clay_studio")
before = len(bpy.data.materials)
got = assets.place(bpy.context, row, target=sph)
check(got is not None and matcap.nodes(got) is not None and sph.active_material == got,
      "placing it from the Asset Browser puts a Matcap material on the object")
assets.place(bpy.context, row, target=sph)
check(len(bpy.data.materials) == before + 1, "placing the same matcap again reuses its material")
sph.data.materials.clear()
sph.data.materials.append(mat)
mat.b4d_matcap_pick = "toon_light"
check(mat[matcap.MARK] == "toon_light", "the Material Editor's matcap grid changes the picture")
check(mat.name.startswith("Matcap Toon Light"), f"and the material's given name follows it ({mat.name})")
mat.b4d_matcap_pick = "red_wax"

matcap.nodes(mat)["emit"].inputs["Strength"].default_value = 2.0
mname = mat.name
path = os.path.join(OUT, "matcap.blend")
bpy.ops.wm.save_as_mainfile(filepath=path)
bpy.ops.wm.open_mainfile(filepath=path)
m = bpy.data.materials.get(mname)
check(m is not None and matcap.nodes(m) is not None, "after reopening it is still a matcap material")
check(m is not None and abs(matcap.nodes(m)["emit"].inputs["Strength"].default_value - 2.0) < 1e-4, "and keeps its Brightness")

print("RESULT", "PASS" if not fails else f"{len(fails)} failed: {fails}", flush=True)
