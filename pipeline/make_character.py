#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
make_character.py —— 一条命令：参考图 → 3D 角色

用法:
  python make_character.py --image 角色图.png --name 角色名 [--out 目录]
         [--steps 24] [--texture 2048] [--cascade 1024_cascade] [--no-finish]

流程:
  ① 图复制到 ComfyUI/input
  ② Pixal3DImageTo3D（单图，已验证路径）→ Remesh(水密) → GLB
  ③ Blender 收尾：焊接 → Planar 10° → blend/glb + 四视角渲染(带描边)
"""
import os, sys, json, time, shutil, uuid, argparse, subprocess, urllib.request, urllib.error

COMFY = "http://127.0.0.1:8189"
CIN = r"C:\ai\ComfyUI_windows_portable\ComfyUI\input"
COUT = r"C:\ai\ComfyUI_windows_portable\ComfyUI\output"
BLENDER = r"C:\Tools\blender-4.5.16-windows-x64\blender.exe"
HERE = os.path.dirname(os.path.abspath(__file__))
OP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
LOG = os.path.join(HERE, "make_character.log")

def log(m):
    s = "[%s] %s" % (time.strftime("%H:%M:%S"), m)
    print(s, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(s + "\n")

def build_graph(img_name, name, steps=24, texture=2048, cascade="1024_cascade"):
    return {
        "1": {"class_type": "Pixal3DModelLoader", "inputs": {
            "model_repo": "TencentARC/Pixal3D", "hf_endpoint": "https://huggingface.co",
            "attention_backend": "auto", "vram_mode": "dynamic_vram",
            "download_if_missing": False, "load_moge": True, "load_rembg": True,
            "naf_mode": "fallback_if_missing", "naf_target_size": "upstream",
            "preload_naf": False, "force_reload": False}},
        "2": {"class_type": "LoadImage", "inputs": {"image": img_name}},
        "3": {"class_type": "Pixal3DImageTo3D", "inputs": {
            "model": ["1", 0], "image": ["2", 0], "seed": 42,
            "pipeline_type": cascade, "background_mode": "auto_remove",
            "camera_mode": "moge", "manual_camera_angle_x": 0.857556, "manual_distance": 2.0,
            "mesh_scale": 1.0, "extend_pixel": 0, "camera_resolution": 1024,
            "steps": steps, "guidance": 7.5, "texture_guidance": 1.0,
            "max_num_tokens": 49152, "force_offload": False}},
        "4": {"class_type": "Pixal3DExportGLB", "inputs": {
            "pixal3d_result": ["3", 0], "decimation_target": 1000000,
            "texture_size": texture, "remesh": True, "filename_prefix": "3d/%s" % name}},
    }

def submit(graph):
    body = json.dumps({"prompt": graph, "client_id": str(uuid.uuid4())}).encode()
    req = urllib.request.Request(COMFY + "/prompt", data=body, headers={"Content-Type": "application/json"})
    with OP.open(req, timeout=60) as r:
        res = json.loads(r.read().decode())
    if res.get("node_errors"):
        raise RuntimeError("图校验失败: %s" % json.dumps(res["node_errors"])[:600])
    return res["prompt_id"]

def wait(pid, timeout=3600):
    t0 = time.time()
    while time.time() - t0 < timeout:
        time.sleep(15)
        try:
            with OP.open(COMFY + "/history/%s" % pid, timeout=10) as r:
                h = json.loads(r.read().decode())
        except Exception:
            continue
        if not h:
            log("  Pixal3D 运行中 %.0fs" % (time.time() - t0))
            continue
        st = h[pid]["status"].get("status_str")
        if st == "error":
            raise RuntimeError("执行失败: %s" % json.dumps(h[pid]["status"])[:600])
        files = []
        for out in h[pid].get("outputs", {}).values():
            for k in ("3d", "images", "result", "gltf", "text"):
                for it in out.get(k, []) or []:
                    if isinstance(it, dict) and it.get("filename"):
                        files.append(it)
        return files
    raise TimeoutError("超时")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", default=r"C:\Users\tonto\Desktop\仓库\blender--素材\pipeline_out")
    ap.add_argument("--steps", type=int, default=24)
    ap.add_argument("--texture", type=int, default=2048)
    ap.add_argument("--cascade", default="1024_cascade")
    ap.add_argument("--no-finish", action="store_true")
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    os.makedirs(CIN, exist_ok=True)
    img = "%s_input.png" % a.name
    shutil.copy(a.image, os.path.join(CIN, img))
    log("图已复制: %s" % img)

    pid = submit(build_graph(img, a.name, a.steps, a.texture, a.cascade))
    log("Pixal3D 已提交: %s" % pid)
    files = wait(pid)
    glb = [f for f in files if f["filename"].lower().endswith(".glb")]
    log("产出: %s" % [f["filename"] for f in files])
    if not glb:
        raise RuntimeError("没有 GLB 输出")

    sub = glb[0].get("subfolder") or ""
    glb_path = os.path.join(COUT, sub, glb[0]["filename"])
    if not os.path.exists(glb_path):
        raise FileNotFoundError(glb_path)

    if a.no_finish:
        log("跳过收尾"); return
    log("Blender 收尾...")
    cmd = [BLENDER, "-b", "--python", os.path.join(HERE, "finish_blender.py"), "--",
           "--glb", glb_path, "--name", a.name, "--out", a.out, "--decimate", "0"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    log((r.stdout or "")[-400:])
    if r.returncode != 0:
        raise RuntimeError("Blender 收尾失败: %s" % (r.stderr or "")[-500:])
    log("完成: %s" % a.out)

if __name__ == "__main__":
    main()
