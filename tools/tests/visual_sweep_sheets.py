# Contact sheets for visual_sweep_ui.py: one row per entry (Solid selected | Rendered selected | Rendered, nothing
# selected), four entries to a sheet, with the entry's name and any error printed over the row. Look at every sheet.
#   python3 tools/tests/visual_sweep_sheets.py <B4D_OUT>
import json
import os
import sys

from PIL import Image, ImageDraw

OUT = sys.argv[1]
SH = os.path.join(OUT, "shots")
PER, CELL = 4, (620, 365)
res = {f"{i + 1:03d}": r for i, r in enumerate(json.load(open(os.path.join(OUT, "results.json"))))}
rows = {}
for f in sorted(os.listdir(SH)):
    rows.setdefault(f[:3], []).append(f)
keys = sorted(rows)
os.makedirs(os.path.join(OUT, "sheets"), exist_ok=True)
for s in range(0, len(keys), PER):
    sheet = Image.new("RGB", (CELL[0] * 3, (CELL[1] + 22) * PER), (20, 20, 20))
    d = ImageDraw.Draw(sheet)
    for j, k in enumerate(keys[s:s + PER]):
        y = j * (CELL[1] + 22)
        r = res.get(k, {})
        note = r.get("error") or ""
        if r and not r.get("undo_ok", True):
            note += f"  UNDO left {r.get('undo_count')}"
        d.text((6, y + 4), f"{k}  {r.get('name', '?')}   {note}", fill=(255, 90, 90) if note else (235, 235, 235))
        for c, f in enumerate(rows[k][:3]):
            im = Image.open(os.path.join(SH, f)).convert("RGB")
            im.thumbnail(CELL)
            sheet.paste(im, (c * CELL[0], y + 22))
    sheet.save(os.path.join(OUT, "sheets", f"sheet_{s // PER + 1:02d}.png"))
print(len(keys), "entries,", (len(keys) + PER - 1) // PER, "sheets in", os.path.join(OUT, "sheets"))
