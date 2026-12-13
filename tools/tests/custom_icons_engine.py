# Background check of custom Object Manager icons (custom_icons.py): picture names, own picture files packed into the
# .blend, colouring, tags, tags moving with their icon, presets, Show Custom Icons, save and reopen.
#   BLENDER_USER_CONFIG=<scratch> C4DKIT_NO_SESSION=1 Blender -b --factory-startup --python tools/tests/custom_icons_engine.py
import os
import sys
import tempfile

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import blenda4d  # noqa: E402

blenda4d.register()
blenda4d.switch.set_mode(True)
from blenda4d import custom_icons as ci, managers, om_menu, settings, tag_move  # noqa: E402

fails = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails.append(what)


def made(ob=None, key=None, usual=None):
    """The pixels of the icon made for `ob` (or its tag `key`), or None. Without a window Blender gives no icon
    numbers, so the check looks at the picture that was made (the real-click test checks the rows themselves)."""
    n = len(ci._made)
    if key is None:
        ci.object_icon(ob)
    else:
        ci.tag_icon(ob, key, usual)
    tok = [k for k in ci._made][-1] if ci._made else None
    if tok is None or (ci._made.get(tok) is None):
        return None
    ps = list(ci._pcoll[0].values()) if ci._pcoll[0] else []
    want = None
    for i, k in enumerate(ci._made):
        if k == want:
            pass
    # the preview made for the newest cache key is the last one created
    return list(ps[-1].image_pixels_float) if ps and len(ci._made) >= n else None


tmp = tempfile.mkdtemp()
png = os.path.join(tmp, "goal.png")                       # a white disc on transparency, 128 x 96
img = bpy.data.images.new("src", 128, 96, alpha=True)
px = []
for y in range(96):
    for x in range(128):
        inside = (x - 64) ** 2 + (y - 48) ** 2 < 40 ** 2
        px += [1, 1, 1, 1] if inside else [0, 0, 0, 0]
img.pixels = px
img.filepath_raw, img.file_format = png, "PNG"
img.save()
bpy.data.images.remove(img)

bpy.ops.mesh.primitive_cube_add()
cube = bpy.context.active_object
bpy.ops.object.empty_add()
null = bpy.context.active_object
null.name = "Goal"

check(ci.object_icon(cube) is None, "nothing set: the usual icon")
cube.b4d_icon.file = "s_star"
check(ci._source(cube.b4d_icon, None) == ("FILE", ci._picture_path("s_star")), "a picture name picks that picture")
check(made(cube) is not None, "and an icon is made from it")

null.b4d_icon.file = png
check(null.b4d_icon.image is not None and null.b4d_icon.image.packed_file is not None, "an own picture is packed into the file")
check(null.b4d_icon.file == "goal.png", "the field shows the file's name")
n0 = len(ci._made)
made(null)
null.b4d_icon.color = "CUSTOM"
null.b4d_icon.rgb = (1.0, 0.0, 0.0)
p = made(null)
check(len(ci._made) == n0 + 2, "Custom colour makes a new icon")
mid = (32 * 64 + 32) * 4
check(p is not None and p[mid] > 0.9 and p[mid + 1] < 0.1 and p[mid + 3] > 0.9, "white turns red, alpha kept")
check(p is not None and p[3] < 0.01, "the corner stays transparent")
null.b4d_icon.color = "DISPLAY"
null.color = (0.0, 0.0, 1.0, 1.0)
p = made(null)
check(p is not None and p[mid + 2] > 0.9 and p[mid] < 0.1, "Display Color follows the object's colour")

cube2 = cube
cube2.b4d_icon.file = ""
cube2.b4d_icon.color = "CUSTOM"
check(ci.tintable(cube2) and made(cube2) is not None, "colouring the usual icon works without a picture")

_shown = ci.shown
ci.shown = lambda: False
check(ci.object_icon(null) is None, "Show Custom Icons off: the usual icon")
ci.shown = _shown
check(null.b4d_icon.color == "DISPLAY" and null.b4d_icon.image is not None, "the settings are kept meanwhile")

# tags
om_menu.add(bpy.context, null, "TARGET") if om_menu.has(null, "TARGET") is False else None
check(om_menu.has(null, "TARGET"), "Target tag on the null")
s = ci.tag_settings(null, "TARGET", create=True)
s.file = png
s.tint, s.rgb = True, (0.0, 1.0, 0.0)
p = made(null, "TARGET", "CON_TRACKTO")
check(p is not None and p[mid + 1] > 0.5 and p[mid] < 0.2, "a tag gets its own icon and colour (green)")
bpy.ops.mesh.primitive_uv_sphere_add()
sph = bpy.context.active_object
new = tag_move.move(bpy.context, null, "TARGET", sph)
st = ci.tag_settings(sph, "TARGET")
check(new == "TARGET" and st is not None and st.file == "goal.png" and st.image is not None and st.tint, "a moved tag keeps its icon")
check(ci.tag_settings(null, "TARGET") is None, "and the old object no longer holds it")
om_menu.remove(bpy.context, sph, "TARGET")
check(ci.tag_settings(sph, "TARGET") is None, "removing the tag removes its icon settings")

# presets
bpy.context.view_layer.objects.active = null
for o in bpy.context.selected_objects:
    o.select_set(False)
null.select_set(True)
null.b4d_icon.color = "CUSTOM"
r = bpy.ops.blenda4d.icon_preset_save(name="Test Goal")
print("SAVE", r, ci._preset_dir())
check(r == {"FINISHED"} and "Test Goal" in ci.user_presets(), "Save Preset writes a preset")
bpy.context.view_layer.objects.active = cube
cube.select_set(True)
null.select_set(False)
cube.b4d_icon.file, cube.b4d_icon.color = "", "NONE"
bpy.ops.blenda4d.icon_preset_apply(preset="Test Goal")
check(cube.b4d_icon.image is not None and cube.b4d_icon.color == "CUSTOM", "Load Preset puts it on another object")
os.remove(os.path.join(ci._preset_dir(), "Test Goal.json"))
os.remove(os.path.join(ci._preset_dir(), "Test Goal.png"))

# save and reopen
path = os.path.join(tmp, "icons.blend")
bpy.ops.wm.save_as_mainfile(filepath=path)
os.remove(png)                                            # the picture is inside the file now
bpy.ops.wm.open_mainfile(filepath=path)
null = bpy.data.objects["Goal"]
check(null.b4d_icon.image is not None and made(null) is not None, "after reopening (picture file deleted) the icon is still made")

print("RESULT", "PASS" if not fails else f"{len(fails)} failed: {fails}", flush=True)
