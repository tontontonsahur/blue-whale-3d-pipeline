#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""contact_sheet.py —— 把多个角色目录的 front.png 拼成对比图"""
import bpy, os, sys

def parse():
    a = sys.argv
    a = a[a.index("--") + 1:] if "--" in a else []
    def g(k, d, c=str):
        return c(a[a.index(k) + 1]) if k in a else d
    return {"out": g("--out", "", str), "inputs": a[a.index("--out") + 2:] if "--out" in a else []}

def main():
    args = parse()
    paths = [p for p in args["inputs"] if os.path.exists(p)]
    if not paths:
        print("没有输入"); return
    import numpy as np
    imgs = []
    for p in paths:
        im = bpy.data.images.load(p)
        imgs.append(np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4))
        bpy.data.images.remove(im)
    H = max(i.shape[0] for i in imgs)
    W = sum(i.shape[1] for i in imgs)
    canvas = np.ones((H, W, 4), np.float32)
    x = 0
    for im in imgs:
        h, w = im.shape[:2]
        canvas[:h, x:x+w] = im
        x += w
    out = bpy.data.images.new("sheet", width=W, height=H, alpha=True)
    out.pixels = canvas.reshape(-1)
    out.filepath_raw = args["out"]; out.file_format = "PNG"; out.save()
    print("[拼图]", args["out"], W, "x", H)

main()
