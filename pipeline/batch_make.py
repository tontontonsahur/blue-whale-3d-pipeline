#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
batch_make.py —— 批量生成角色

用法:
  python batch_make.py --jobs jobs.json [--steps 24]
  python batch_make.py --images a.png b.png --names a b

jobs.json 格式:
  [{"image": "a.png", "name": "char_a"}, {"image": "b.png", "name": "char_b"}]

注意：Pixal3D 需要约 12 GB 内存，**串行执行**，跑之前请关掉浏览器。
"""
import os, sys, json, time, argparse, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
LOG = os.path.join(HERE, "batch_make.log")

def log(m):
    s = "[%s] %s" % (time.strftime("%H:%M:%S"), m)
    print(s, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(s + "\n")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", default="")
    ap.add_argument("--images", nargs="*", default=[])
    ap.add_argument("--names", nargs="*", default=[])
    ap.add_argument("--steps", type=int, default=24)
    ap.add_argument("--out", default=r"C:\Users\tonto\Desktop\仓库\blender--素材\pipeline_out")
    a = ap.parse_args()

    jobs = []
    if a.jobs and os.path.exists(a.jobs):
        jobs = json.load(open(a.jobs, encoding="utf-8"))
    elif a.images:
        for i, img in enumerate(a.images):
            name = a.names[i] if i < len(a.names) else os.path.splitext(os.path.basename(img))[0]
            jobs.append({"image": img, "name": name})
    if not jobs:
        print("没有任务"); return

    open(LOG, "w", encoding="utf-8").close()
    log("批量开始: %d 个角色" % len(jobs))
    ok, fail = [], []
    for j in jobs:
        t0 = time.time()
        log("=== %s 开始 ===" % j["name"])
        cmd = [PY, os.path.join(HERE, "make_character.py"),
               "--image", j["image"], "--name", j["name"],
               "--steps", str(a.steps), "--out", a.out]
        r = subprocess.run(cmd, capture_output=True, text=True)
        dur = time.time() - t0
        if r.returncode == 0:
            ok.append(j["name"]); log("=== %s 完成 %.0fs ===" % (j["name"], dur))
        else:
            fail.append(j["name"]); log("=== %s 失败 %.0fs ===" % (j["name"], dur))
            log((r.stdout or "")[-500:]); log((r.stderr or "")[-500:])
    log("批量结束: 成功 %d %s | 失败 %d %s" % (len(ok), ok, len(fail), fail))

if __name__ == "__main__":
    main()
