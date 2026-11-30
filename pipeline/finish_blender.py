#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""finish_blender.py —— GLB 收尾：焊接 → Planar 10° → 渲染四视角 + 描边 → blend/glb"""
import bpy, bmesh, os, sys, math, json
import numpy as np
from mathutils import Vector

def parse():
    a = sys.argv
    a = a[a.index("--") + 1:] if "--" in a else []
    def g(k, d, c=str):
        return c(a[a.index(k) + 1]) if k in a else d
    return {"glb": g("--glb", "", str), "name": g("--name", "char", str), "out": g("--out", ".", str),
            "decimate": g("--decimate", 0.0, float)}

def outline(path, ring=3, color=(0.03, 0.03, 0.05)):
    im = bpy.data.images.load(path)
    W, H = im.size
    px = np.empty(W * H * 4, dtype=np.float32); im.pixels.foreach_get(px)
    bpy.data.images.remove(im)
    a = px.reshape(H, W, 4); alpha = a[..., 3]
    mask = alpha > 0.3
    dil = mask.copy()
    for _ in range(ring):
        m = dil.copy()
        m[1:, :] |= dil[:-1, :]; m[:-1, :] |= dil[1:, :]
        m[:, 1:] |= dil[:, :-1]; m[:, :-1] |= dil[:, 1:]
        dil = m
    ringm = (dil & ~mask).astype(np.float32)
    o2 = a.copy()
    o2[..., :3] = o2[..., :3] * (1 - ringm[..., None]) + np.array(color)[None, None, :] * ringm[..., None]
    o2[..., 3] = np.maximum(alpha, ringm)
    comp = o2[..., :3] * o2[..., 3:4] + 1.0 * (1 - o2[..., 3:4])
    res = np.dstack([comp, np.ones((H, W, 1), np.float32)])
    img = bpy.data.images.new("o", width=W, height=H, alpha=True)
    img.pixels = res.reshape(-1); img.filepath_raw = path; img.file_format = "PNG"
    img.save(); bpy.data.images.remove(img)

def main():
    args = parse()
    out = args["out"]; os.makedirs(out, exist_ok=True)
    vdir = os.path.join(out, "renders"); os.makedirs(vdir, exist_ok=True)

    bpy.ops.wm.read_homefile(use_empty=True)
    scene = bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=args["glb"])
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("GLB 里没有网格")
    # 合并
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = args["name"]
    print("[finish] 导入 %d 面" % len(o.data.polygons), flush=True)

    # 焊接
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data); bm.free(); o.data.update()
    print("[finish] 焊接后 %d 面" % len(o.data.polygons), flush=True)

    # Planar 10°
    win = bpy.context.window or bpy.context.window_manager.windows[0]
    area = next((x for x in win.screen.areas if x.type == "VIEW_3D"), None)
    ctx = dict(window=win, screen=win.screen, area=area) if area else dict(window=win, screen=win.screen)
    bpy.context.view_layer.objects.active = o
    if args["decimate"] > 0:
        dm = o.modifiers.new("P", "DECIMATE")
        dm.decimate_type = "DISSOLVE"
        dm.angle_limit = math.radians(args["decimate"])
        with bpy.context.temp_override(**ctx, active_object=o, selected_objects=[o], object=o):
            bpy.ops.object.modifier_apply(modifier=dm.name)
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data); bm.free()
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.update()
    print("[finish] Planar %.0f° -> %d 面（法线已重算）" % (args["decimate"], len(o.data.polygons)), flush=True)

    # 材质转纯 Emission 平涂（贴图 -> Emission）
    for mat in list(bpy.data.materials):
        if not mat.use_nodes:
            continue
        nt = mat.node_tree
        tex = next((n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image), None)
        out_n = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if not tex or not out_n:
            continue
        for n in list(nt.nodes):
            if n not in (tex, out_n):
                nt.nodes.remove(n)
        em = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(tex.outputs["Color"], em.inputs["Color"])
        nt.links.new(em.outputs["Emission"], out_n.inputs["Surface"])
    print("[finish] 材质 -> Emission", flush=True)

    # 保存
    bp = os.path.join(out, args["name"] + ".blend")
    bpy.context.preferences.filepaths.use_file_compression = True
    bpy.ops.wm.save_as_mainfile(filepath=bp, compress=True)
    glbp = os.path.join(out, args["name"] + ".glb")
    o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.gltf(filepath=glbp, export_format="GLB", use_selection=True, export_apply=True)
    print("[finish] 保存 %.1f MB / GLB %.1f MB" % (os.path.getsize(bp) / 1048576, os.path.getsize(glbp) / 1048576), flush=True)

    # 渲染
    cam_d = bpy.data.cameras.new("CAM"); cam = bpy.data.objects.new("CAM", cam_d)
    scene.collection.objects.link(cam); scene.camera = cam
    cam.data.lens = 70
    w = bpy.data.worlds.new("W"); scene.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 24
    scene.render.resolution_x = 720; scene.render.resolution_y = 900
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    mn = Vector((1e9,) * 3); mx = Vector((-1e9,) * 3)
    for c in o.bound_box:
        q = o.matrix_world @ Vector(c)
        mn = Vector((min(mn[i], q[i]) for i in range(3)))
        mx = Vector((max(mx[i], q[i]) for i in range(3)))
    center = (mn + mx) / 2; size = max(mx - mn)
    for ang, tag in ((180, "front"), (135, "q"), (90, "side"), (0, "back")):
        aa = math.radians(ang); d = size * 2.6
        cam.location = (center.x + d * math.sin(aa), center.y - d * math.cos(aa), center.z + size * 0.02)
        cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
        rp = os.path.join(vdir, "%s_%s.png" % (args["name"], tag))
        scene.render.filepath = rp
        bpy.ops.render.render(write_still=True)
        outline(rp)
    print("[finish] 渲染完成", flush=True)

main()
