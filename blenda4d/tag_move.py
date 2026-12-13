# SPDX-License-Identifier: GPL-3.0-or-later
"""Any tag from one object to another (C4D): dragged in the Object Manager onto another object's row it moves there
with its settings; with Cmd/Ctrl held the first object keeps it too (a copy).

A tag is Blender's own feature shown as a tag, so moving one means making the same feature on the other object and
copying its settings across, then taking it off the first object:
  material tags           managers.move_tag (the material and the tag's own settings)
  field tags              the tag's entry and its fields; what it keeps (a stored selection, a painted Vertex Map or
                          Vertex Color) comes along when the other object has the same points, edges or polygons
  Blender constraints and vertex groups / colour attributes shown as tags (nothing_hidden.py)   made again, copied
  every other tag         put on through its own Tags menu entry, then the Blender modifiers and constraints it made
                          and its Blenda settings (b4d_body, b4d_xtag) copied from the first object
A generator's own selections stay with the generator (they belong to its Selections page)."""
import bpy

# more_tags: a tag's settings on b4d_xtag start with these (its on/off flag is set by putting the tag on)
XTAG_PREFIX = {"DISPLAY": "disp_", "COMPOSITING": "comp_", "MOTION_BLUR": "blur_", "STOP": "stop_", "VIBRATE": ("vib_", "seed"),
               "MOTION_CAMERA": "mcam_", "ALIGN_PATH": "path_", "BOOLEAN": "bool_", "SDS_WEIGHT": "sds_",
               "ANNOTATION": "note_", "TODO": "todo", "USER_DATA": "ud_"}
XTAG_FLAGS = {"display_on", "comp_on", "blur_on", "stop_on", "vib_on", "mcam_on", "path_on", "note_on", "todo_on", "ud_on"}


def copy_rna(a, b, src=None, dst=None, depth=0, skip=()):
    """Every setting of a onto b, nested settings too (a modifier's cloth settings, ...). A pointer at the first object
    itself points at the other object instead."""
    if depth > 4 or a is None or b is None:
        return
    for p in a.bl_rna.properties:
        k = p.identifier
        if k in {"rna_type", "name", "is_override_data_editable", "show_expanded"} or k in skip:
            continue
        try:
            if p.type == "POINTER":
                v = getattr(a, k)
                if p.is_readonly:
                    if v is not None and not isinstance(v, bpy.types.ID):
                        copy_rna(v, getattr(b, k), src, dst, depth + 1)
                    continue
                setattr(b, k, dst if (src is not None and v == src) else v)
            elif p.type == "COLLECTION":
                fa, fb = getattr(a, k), getattr(b, k)
                if hasattr(fb, "add") and hasattr(fb, "clear") and not len(fb):
                    for it in fa:
                        copy_rna(it, fb.add(), src, dst, depth + 1)
            elif not p.is_readonly:
                setattr(b, k, getattr(a, k))
        except (AttributeError, TypeError, ValueError, RuntimeError):
            pass


def _same_count(a, b, domain):
    seq = {"POINT": "vertices", "EDGE": "edges", "FACE": "polygons", "CORNER": "loops"}[domain]
    return len(getattr(a.data, seq)) == len(getattr(b.data, seq))


def _copy_attribute(src, dst, name, new_name=None):
    """A mesh attribute of the same name onto the other mesh, when it has the same points / edges / polygons."""
    a = src.data.attributes.get(name)
    if a is None or dst.type != "MESH" or not _same_count(src, dst, a.domain):
        return False
    old = dst.data.attributes.get(new_name or name)
    if old is not None:
        dst.data.attributes.remove(old)
    b = dst.data.attributes.new(new_name or name, a.data_type, a.domain)
    field = "color" if a.data_type in {"FLOAT_COLOR", "BYTE_COLOR"} else "vector" if a.data_type in {"FLOAT_VECTOR", "FLOAT2"} else "value"
    vals = [0] * (len(a.data) * (4 if field == "color" else 3 if a.data_type == "FLOAT_VECTOR" else 2 if a.data_type == "FLOAT2" else 1))
    a.data.foreach_get(field, vals)
    b.data.foreach_set(field, vals)
    return True


def _field_tag(context, src, key, dst, copy):
    from . import field_tags as ft
    _i, t = ft.entry(src, key)
    if t is None:
        return None
    kind = t.kind
    if not ft._fits(dst, kind):
        return None
    if kind in ft.MULTI:
        n, nkey = ft.new_selection(dst, kind, t.name)
    else:
        if ft.has(dst, kind):
            return None
        n = dst.b4d_ftags.add()
        n.kind = kind
        n.name = t.name
        n["_was"] = n.name
        nkey = kind
    copy_rna(t, n, src, dst, skip=("kind", "uid", "fields"))
    for f in t.fields:
        it = n.fields.add()
        copy_rna(f, it)
    if kind in ft.MULTI and src.type == "MESH":
        _copy_attribute(src, dst, t.name, n.name)
    elif kind == "VERTEX_MAP" and t.name in src.vertex_groups and len(src.data.vertices) == len(dst.data.vertices):
        g = src.vertex_groups[t.name]
        h = dst.vertex_groups.get(n.name) or dst.vertex_groups.new(name=n.name)
        for v in src.data.vertices:
            for e in v.groups:
                if e.group == g.index:
                    h.add([v.index], e.weight, "REPLACE")
    elif kind == "VERTEX_COLOR":
        if not _copy_attribute(src, dst, t.name, n.name):
            from . import tag_paint
            tag_paint.target(dst, kind, n)
    if not copy:
        ft.remove(context, src, key)
    ft._touch(dst)
    return nkey


def _nh_tag(context, src, key, dst, copy):
    from . import nothing_hidden as nh
    thing = nh._find(src, key)
    if thing is None or key == nh.DRIVERS:
        return None
    kind = key.partition("|")[0]
    if kind == "NHC":
        c = dst.constraints.new(thing.type)
        c.name = thing.name
        copy_rna(thing, c, src, dst)
    elif kind == "NHV":
        if dst.type != "MESH" or len(src.data.vertices) != len(dst.data.vertices):
            return None
        h = dst.vertex_groups.get(thing.name) or dst.vertex_groups.new(name=thing.name)
        for v in src.data.vertices:
            for e in v.groups:
                if e.group == thing.index:
                    h.add([v.index], e.weight, "REPLACE")
    elif kind == "NHA":
        if not _copy_attribute(src, dst, thing.name):
            return None
    else:
        return None
    if not copy:
        nh._remove(context, src, key)
    nh._sync_tags(context.scene)
    return key


def _generic(context, src, key, dst, copy):
    from . import om_menu
    mods = {m.name for m in getattr(dst, "modifiers", ())}
    cons = {c.name for c in getattr(dst, "constraints", ())}
    if not om_menu.add(context, dst, key):
        return None
    # the Blender modifiers and constraints putting it on made: their settings from the first object's same ones
    for coll in ("modifiers", "constraints"):
        before = mods if coll == "modifiers" else cons
        new = [m for m in getattr(dst, coll, ()) if m.name not in before]
        theirs = list(getattr(src, coll, ()))
        for m in new:
            match = next((s for s in theirs if s.type == m.type and s.name == m.name), None) \
                or next((s for s in theirs if s.type == m.type), None)
            if match is not None:
                theirs.remove(match)
                copy_rna(match, m, src, dst, skip=("type",))
    if getattr(src, "rigid_body", None) is not None and getattr(dst, "rigid_body", None) is not None:
        copy_rna(src.rigid_body, dst.rigid_body, src, dst, skip=("type",))
    if hasattr(src, "b4d_body") and key in _dyn_keys():
        from . import dynamics
        copy_rna(src.b4d_body, dst.b4d_body, src, dst, skip=("tagged",))
        dynamics.sync(dst, context.scene)
    pre = XTAG_PREFIX.get(key)
    if pre and hasattr(src, "b4d_xtag"):
        pre = pre if isinstance(pre, tuple) else (pre,)
        a, b = src.b4d_xtag, dst.b4d_xtag
        for p in a.bl_rna.properties:
            k = p.identifier
            if k.startswith(pre) and k not in XTAG_FLAGS and not p.is_readonly:
                try:
                    if p.type == "COLLECTION":                     # a To Do list: its lines
                        fb = getattr(b, k)
                        fb.clear()
                        for it in getattr(a, k):
                            copy_rna(it, fb.add())
                    else:
                        setattr(b, k, getattr(a, k))
                except (AttributeError, TypeError, ValueError):
                    pass
    if not copy:
        om_menu.remove(context, src, key)
    return key


def _dyn_keys():
    try:
        from . import dynamics
        return set(dynamics.KEYS)
    except (ImportError, AttributeError):
        return set()


def move(context, src, key, dst, copy=False):
    """The tag `key` of src onto dst (copy: src keeps it). The tag's key on dst, or None when dst cannot take it."""
    from . import field_tags as ft, managers, om_menu
    if src is None or dst is None or (src == dst and not copy):
        return None
    if isinstance(key, int):
        return len(dst.material_slots) - 1 if managers.move_tag(context, src, key, dst, copy=copy) else None
    if key.startswith("GSEL|"):
        return None                                    # a generator's own: it goes with the part
    from . import custom_icons
    icon = custom_icons.snapshot(src, key)             # the tag's own icon, read before the tag leaves src
    try:
        if ft.kind_of(key) in ft.SPECS:
            out = _field_tag(context, src, key, dst, copy)
        elif key.startswith(("NHC|", "NHV|", "NHA|")):
            out = _nh_tag(context, src, key, dst, copy)
        else:
            out = _generic(context, src, key, dst, copy)
    finally:
        managers.tags_changed()
    custom_icons.restore(dst, out, icon)               # the tag's own icon goes with it
    dst.update_tag()
    src.update_tag()
    return out
