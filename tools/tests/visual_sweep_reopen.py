# Reopen check for visual_sweep_ui.py: every saved file opens again (with Blenda on) and holds the same objects,
# parents and modifiers it was saved with.
#   B4D_OUT=<scratch> BLENDER_USER_CONFIG=<scratch>/config Blender -b --factory-startup --python tools/tests/visual_sweep_reopen.py
import json
import os
import sys

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
OUT = os.environ.get("B4D_OUT", "/tmp/b4d_sweep")
import blenda4d  # noqa: E402

blenda4d.register()
bad = 0
for r in json.load(open(os.path.join(OUT, "results.json"))):
    if not r.get("file"):
        continue
    try:
        bpy.ops.wm.open_mainfile(filepath=r["file"])
        got = sorted([o.name, o.type, o.parent.name if o.parent else "", [m.type for m in getattr(o, "modifiers", ())]]
                     for o in bpy.context.scene.objects)
        ok = got == sorted(r["objects"])
    except Exception as e:  # noqa: BLE001
        ok, got = False, repr(e)
    if not ok:
        bad += 1
        print("FAIL reopen", r["name"], "saved", r["objects"], "got", got, flush=True)
    else:
        print("ok   reopen", r["name"], flush=True)
print("REOPEN", "ALL OK" if not bad else f"{bad} FAILED", flush=True)
