#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ui2api.py v2 —— ComfyUI UI 工作流 -> API 格式（按 object_info schema 精确对齐控件）"""
import json, urllib.request, sys

LINK_TYPES = {"IMAGE", "MASK", "LATENT", "MODEL", "CLIP", "VAE", "CONDITIONING", "MESH",
              "CONTROL_NET", "CLIP_VISION", "FOV", "FILE_3D_GLB", "BACKGROUND_REMOVAL",
              "VIDEO", "AUDIO", "SIGMAS", "GUIDER", "SAMPLER", "NOISE", "VOXEL", "STRUCTURE",
              "BOUNDING_BOX", "IMAGE_LIST"}

def fetch_info(server):
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with op.open(server.rstrip("/") + "/object_info", timeout=60) as r:
        return json.loads(r.read().decode())

def spec_list(info, ntype):
    """返回 [(name, spec), ...]，按 required -> optional 顺序"""
    if ntype not in info:
        return []
    inp = info[ntype].get("input", {})
    out = []
    for sect in ("required", "optional"):
        for name, spec in inp.get(sect, {}).items():
            out.append((name, spec))
    return out

def parse_widgets(info, ntype, vals):
    """把 widgets_values 对齐到输入名，处理 control_after_generate 与动态 combo"""
    result = {}
    i = 0
    specs = spec_list(info, ntype)
    for name, spec in specs:
        t = spec[0] if isinstance(spec, list) and spec else None
        cfg = spec[1] if isinstance(spec, list) and len(spec) > 1 and isinstance(spec[1], dict) else {}

        # 连线类型：跳过（值来自 link）
        if isinstance(t, str) and t in LINK_TYPES:
            continue
        if i >= len(vals):
            break

        # 动态 combo：先吃掉 key，再吃掉选中项的子控件
        if isinstance(t, str) and "DYNAMICCOMBO" in t:
            key = vals[i]; i += 1
            result[name] = key
            for opt in cfg.get("options", []):
                if opt.get("key") == key:
                    sub = opt.get("inputs", {}).get("required", {})
                    for sname, sspec in sub.items():
                        if i >= len(vals):
                            break
                        st = sspec[0]
                        if isinstance(st, list) or (isinstance(st, str) and st in LINK_TYPES):
                            continue
                        result["%s.%s" % (name, sname)] = vals[i]
                        i += 1
                    break
            continue

        # 枚举 combo / 普通控件
        result[name] = vals[i]; i += 1
        # 生成后控制（seed 后 UI 多一个 widget）
        if isinstance(cfg, dict) and cfg.get("control_after_generate"):
            if i < len(vals):
                i += 1
    return result

def convert(wf, info):
    links = {l[0]: (l[1], l[2]) for l in wf.get("links", [])}
    by_id = {n.get("id"): n for n in wf.get("nodes", [])}

    def resolve(lid, depth=0):
        if lid is None or depth > 12:
            return None
        src = links.get(lid)
        if src is None:
            return None
        n = by_id.get(src[0])
        if n is not None and n.get("type") == "Reroute":
            ins = n.get("inputs") or []
            if ins and ins[0].get("link") is not None:
                return resolve(ins[0]["link"], depth + 1)
            return None
        return src

    api = {}
    unresolved = []
    for n in wf.get("nodes", []):
        ntype = n.get("type")
        nid = str(n.get("id"))
        if ntype in ("Note", "MarkdownNote", "Reroute"):
            continue
        inputs = {}
        linked = set()
        for slot in n.get("inputs", []) or []:
            lid = slot.get("link"); name = slot.get("name")
            if lid is None:
                continue
            src = resolve(lid)
            if src is None:
                unresolved.append((nid, name, lid)); continue
            inputs[name] = [str(src[0]), src[1]]
            linked.add(name)
        w = parse_widgets(info, ntype, n.get("widgets_values") or [])
        for k, v in w.items():
            if k not in inputs:
                inputs[k] = v
        api[nid] = {"class_type": ntype, "inputs": inputs}
    return api, unresolved

def main():
    wf_path, out_path = sys.argv[1], sys.argv[2]
    server = sys.argv[3] if len(sys.argv) > 3 else "http://127.0.0.1:8189"
    wf = json.load(open(wf_path, encoding="utf-8"))
    info = fetch_info(server)
    api, unresolved = convert(wf, info)
    json.dump(api, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("[OK] %d 节点 -> %s" % (len(api), out_path))
    if unresolved:
        print("[未解析 %d] %s" % (len(unresolved), unresolved[:5]))

main()
