#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
service.py —— 流水线开关：按需启动 / 跑完释放 / 彻底关闭

命令:
  python service.py start            启动 ComfyUI（不占显存，只是待命）
  python service.py status           看状态（是否运行、显存占用）
  python service.py gen --image x.png --name char   跑一个角色，跑完自动释放
  python service.py stop             关闭 ComfyUI（释放 RAM + 显存，可以打游戏）
  python service.py free             只卸模型、不关进程（快速释放显存）

设计要点:
  - ComfyUI 只在需要时启动，跑完调用 /free 卸载模型并把进程退出
  - 不常驻：没有任务时内存和显存都是 0
"""
import os, sys, json, time, argparse, subprocess, urllib.request, urllib.error

COMFY_DIR = r"C:\ai\ComfyUI_windows_portable\ComfyUI"
COMFY_URL = "http://127.0.0.1:8189"
PY = r"C:\ai\py312\python.exe"
BAT = r"C:\ai\_dl\run_comfy312.bat"
HERE = os.path.dirname(os.path.abspath(__file__))
OP = urllib.request.build_opener(urllib.request.ProxyHandler({}))

def log(m):
    print("[svc] " + str(m), flush=True)

def http(path, data=None, timeout=8):
    url = COMFY_URL + path
    if data is not None:
        req = urllib.request.Request(url, data=json.dumps(data).encode(),
                                     headers={"Content-Type": "application/json"})
    else:
        req = urllib.request.Request(url)
    with OP.open(req, timeout=timeout) as r:
        body = r.read().decode()
        return json.loads(body) if body.strip() else {}

def is_up():
    try:
        http("/system_stats", timeout=4)
        return True
    except Exception:
        return False

def gpu_mem():
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total,utilization.gpu",
                            "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
        u, t, g = [x.strip() for x in (r.stdout or "").strip().split(",")]
        return int(u), int(t), int(g)
    except Exception:
        return -1, -1, -1

def index_py():
    """找 ComfyUI 的 python 进程 pid"""
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
        "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
        "Where-Object { $_.CommandLine -like '*main.py*' } | ForEach-Object { $_.ProcessId }"],
        capture_output=True, text=True, timeout=25)
    return [p.strip() for p in (r.stdout or "").split() if p.strip().isdigit()]

def start(wait=60):
    if is_up():
        log("已在运行")
        return True
    log("启动 ComfyUI ...")
    subprocess.Popen(["cmd", "/c", BAT], cwd=COMFY_DIR,
                     creationflags=0x00000008 | 0x01000000,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for i in range(wait // 3):
        time.sleep(3)
        if is_up():
            log("就绪（%ds）" % ((i + 1) * 3))
            return True
    log("启动超时")
    return False

def free_models():
    """卸载模型、释放显存（进程还在）"""
    try:
        http("/free", {"unload_models": True, "free_memory": True}, timeout=20)
        log("已卸载模型")
    except Exception as e:
        log("free 失败: %s" % type(e).__name__)
    time.sleep(2)
    u, t, g = gpu_mem()
    log("显存 %d / %d MB" % (u, t))

def stop():
    """彻底关闭 ComfyUI：释放 RAM + 显存"""
    for pid in index_py():
        subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True, timeout=15)
        log("已结束 pid %s" % pid)
    time.sleep(2)
    for pid in index_py():
        subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True, timeout=15)
    u, t, g = gpu_mem()
    log("ComfyUI 已关闭 | 显存 %d / %d MB" % (u, t))
    if not index_py():
        log("进程已清空")

def status():
    up = is_up()
    u, t, g = gpu_mem()
    log("ComfyUI: %s | 显存 %d / %d MB (%d%%)" % ("运行中" if up else "已停止", u, t, g))
    if up:
        try:
            st = http("/system_stats", timeout=5)
            dev = st.get("devices", [{}])[0]
            log("显存空闲 %.1f GB / 共 %.1f GB" % (dev.get("vram_free", 0) / 2**30, dev.get("vram_total", 0) / 2**30))
        except Exception:
            pass

def gen(args):
    if not start():
        return 1
    cmd = [PY, os.path.join(HERE, "make_character.py"),
           "--image", args.image, "--name", args.name, "--steps", str(args.steps), "--out", args.out]
    log("开始生成: %s" % args.name)
    rc = subprocess.call(cmd)
    log("生成结束 rc=%d" % rc)
    if args.keep:
        free_models()
        log("已释放显存，ComfyUI 保留待命（下次启动更快）")
    else:
        stop()
        log("已关闭 ComfyUI，内存和显存全部释放，可以打游戏了")
    return rc

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("start")
    sub.add_parser("stop")
    sub.add_parser("free")
    sub.add_parser("status")
    g = sub.add_parser("gen")
    g.add_argument("--image", required=True)
    g.add_argument("--name", required=True)
    g.add_argument("--steps", type=int, default=24)
    g.add_argument("--out", default=r"C:\Users\tonto\Desktop\仓库\blender--素材\pipeline_out")
    g.add_argument("--keep", action="store_true", help="跑完只卸载模型，不关进程")
    a = ap.parse_args()
    if a.cmd == "start":
        start()
    elif a.cmd == "stop":
        stop()
    elif a.cmd == "free":
        free_models()
    elif a.cmd == "status":
        status()
    elif a.cmd == "gen":
        sys.exit(gen(a))

if __name__ == "__main__":
    main()
