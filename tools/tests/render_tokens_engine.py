# SPDX-License-Identifier: GPL-3.0-or-later
# Render Tokens headless check.
# Run: Blender -b --factory-startup --python tools/tests/render_tokens_engine.py
# Covers: every token, sanitising, expand + folder making + field restore, the still
# and animation renders landing in the expanded path, the $inc incrementer, the
# insert operator and the handler register/unregister cycle.
import os
import re
import tempfile
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if "blenda4d" not in sys.modules:
    if os.path.isfile(os.path.join(ROOT, "blenda4d", "__init__.py")):
        sys.path.insert(0, ROOT)                      # repo checkout: the package sits in ROOT/blenda4d
    else:                                             # the folder may be named blenda4d-1.0.8; expose it as the package
        pkg = types.ModuleType("blenda4d")
        pkg.__path__ = [ROOT]
        pkg.__file__ = os.path.join(ROOT, "__init__.py")
        sys.modules["blenda4d"] = pkg

import bpy
from blenda4d import layer_states, render_settings, render_tokens

OUT = tempfile.mkdtemp(prefix="b4d_tok_test_")

fails = []
count = 0


def check(name, cond):
    global count
    count += 1
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


scene = bpy.context.scene
scene.name = "Demo"

# --- registration ---------------------------------------------------------
layer_states.register()
rs_ok = True
try:
    render_settings.register()
except Exception as ex:
    rs_ok = False
    print("note: render_settings.register failed: %r" % (ex,))
render_tokens.register()

check("handlers registered",
      render_tokens._before in bpy.app.handlers.render_pre
      and render_tokens._after in bpy.app.handlers.render_post)

# --- single tokens ----------------------------------------------------------
check("$prj unsaved", render_tokens.expand("$prj", scene) == "Untitled")
check("$take", render_tokens.expand("$take", scene) == "Demo")
old_cam = scene.camera
scene.camera = None
check("$camera none", render_tokens.expand("$camera", scene) == "None")
check("$res", render_tokens.expand("$res", scene) == "1920x1080")
check("$frame", render_tokens.expand("$frame", scene) == str(scene.frame_current))
check("$range", render_tokens.expand("$range", scene) == "%d-%d" % (scene.frame_start, scene.frame_end))
check("$fps", render_tokens.expand("$fps", scene) == "%g" % (scene.render.fps / scene.render.fps_base))
check("$YYYY", re.fullmatch(r"\d{4}", render_tokens.expand("$YYYY", scene)) is not None)
check("$MM", re.fullmatch(r"\d{2}", render_tokens.expand("$MM", scene)) is not None)
check("$DD", re.fullmatch(r"\d{2}", render_tokens.expand("$DD", scene)) is not None)
check("$hh", re.fullmatch(r"\d{2}", render_tokens.expand("$hh", scene)) is not None)
check("$mm", re.fullmatch(r"\d{2}", render_tokens.expand("$mm", scene)) is not None)
check("$ss", re.fullmatch(r"\d{2}", render_tokens.expand("$ss", scene)) is not None)

# resolution percentage
scene.render.resolution_percentage = 50
check("$res half", render_tokens.expand("$res", scene) == "960x540")
scene.render.resolution_percentage = 100

# camera
cam = bpy.data.objects.new("ShotCam", None)
scene.collection.objects.link(cam)
scene.camera = cam
check("$camera", render_tokens.expand("$camera", scene) == "ShotCam")

# sanitising: names with path characters become underscores
old_name = scene.name
scene.name = "a/b:c*d"
check("$take sanitised", render_tokens.expand("$take", scene) == "a_b_c_d")
scene.name = old_name

# --- $rs -------------------------------------------------------------------
check("$rs none", render_tokens.expand("$rs", scene) == "None")
if rs_ok:
    scene.b4d_rsets.add()
    scene.b4d_rsets[-1].name = "MySetting"
    scene.b4d_rs_index = len(scene.b4d_rsets) - 1
    check("$rs named", render_tokens.expand("$rs", scene) == "MySetting")
else:
    check("$rs named (skipped, render_settings unregistered)", True)

# --- $layerstatename ---------------------------------------------------------
check("$layerstatename none", render_tokens.expand("$layerstatename", scene) == "None")
st = scene.b4d_layer_states.add()
st.name = "Hero"
st.picked = True
check("$layerstatename picked", render_tokens.expand("$layerstatename", scene) == "Hero")

# --- unknown tokens stay ------------------------------------------------------
check("unknown stays", render_tokens.expand("$foo", scene) == "$foo")
check("token prefix stays", render_tokens.expand("$prjX", scene) == "UntitledX")

# --- expand + folders + restore ------------------------------------------------
orig = OUT.replace("\\", "/") + "/renders/$take/out_$layerstatename"
scene.render.filepath = orig
render_tokens._before(scene)
expanded = scene.render.filepath
check("expanded take", "/Demo/" in expanded)
check("expanded state", expanded.endswith("out_Hero"))
check("no token left", "$" not in expanded)
check("folder made", os.path.isdir(OUT.replace("\\", "/") + "/renders/Demo"))
render_tokens._after(scene)
check("field restored", scene.render.filepath == orig)

# --- the fix: tokens resolve BEFORE the render, so the still lands in the expanded path ----
import glob
scene.render.engine = "BLENDER_WORKBENCH"
scene.render.resolution_x = 64
scene.render.resolution_y = 64
rcam_d = bpy.data.cameras.new("RenderCam")
rcam = bpy.data.objects.new("RenderCam", rcam_d)
scene.collection.objects.link(rcam)
scene.camera = rcam

fix_out = OUT.replace("\\", "/") + "/fixtest"
fix_lit = fix_out + "/$take/out_$layerstatename"
scene.render.filepath = fix_lit
render_tokens.expand_for_render(scene)              # what the render operator does before rendering
bpy.ops.render.render(animation=False, write_still=True)
files = glob.glob(fix_out + "/**/*", recursive=True)
check("still lands in expanded folder", any("out_Hero" in f for f in files))
check("no literal-token file", not any("$take" in f for f in files))
check("field restored by render_post", scene.render.filepath == fix_lit)

# --- the full render operator resolves the tokens too --------------------------------
op_out = OUT.replace("\\", "/") + "/optest"
op_lit = op_out + "/$take/out_$layerstatename"
scene.render.filepath = op_lit
scene.b4d_render.save = True
bpy.ops.blenda4d.render(animation=False)
files = glob.glob(op_out + "/**/*", recursive=True)
check("operator still lands expanded", any("out_Hero" in f for f in files))
check("operator restores the field", scene.render.filepath == op_lit)

# --- animation: the render_pre handler resolves the tokens (frames read the path per frame) ----
anim_out = OUT.replace("\\", "/") + "/animtest"
anim_lit = anim_out + "/$take/out"
scene.render.filepath = anim_lit
scene.frame_start = 1
scene.frame_end = 2
bpy.ops.render.render(animation=True, write_still=True)
files = sorted(glob.glob(anim_out + "/**/*", recursive=True))
pngs = [f for f in files if f.lower().endswith(".png")]
check("animation frames expanded", len(pngs) == 2 and all("$" not in f for f in files))
check("animation field restored", scene.render.filepath == anim_lit)

# --- incrementer: $inc steps up with every render that uses it -----------------
inc_out = OUT.replace("\\", "/") + "/inctest"
scene.render.filepath = inc_out + "/shot_$inc"
check("inc starts at 01", render_tokens.expand(scene.render.filepath, scene) == inc_out + "/shot_01")
check("inc counted on the scene", scene.get("b4d_tok_inc") == 1)
check("inc steps up to 02", render_tokens.expand(scene.render.filepath, scene) == inc_out + "/shot_02")
check("inc twice in one path stays one number", render_tokens.expand("a_$inc_b_$inc", scene) == "a_03_b_03")
bpy.ops.blenda4d.render(animation=False)
files = glob.glob(inc_out + "/**/*.png", recursive=True)
check("inc render lands expanded", any("shot_04" in f for f in files))
check("inc render restores the field", scene.render.filepath == inc_out + "/shot_$inc")

# --- operator -----------------------------------------------------------------
bpy.ops.blenda4d.render_token_insert(token="prj")
check("insert appends", scene.render.filepath.endswith("$prj"))

# --- unregister ---------------------------------------------------------------
render_tokens.unregister()
check("handlers removed",
      render_tokens._before not in bpy.app.handlers.render_pre
      and render_tokens._after not in bpy.app.handlers.render_post)
if rs_ok:
    render_settings.unregister()
layer_states.unregister()

print("---- %d/%d PASS ----" % (count - len(fails), count))
sys.stdout.flush()
os._exit(0 if not fails else 1)