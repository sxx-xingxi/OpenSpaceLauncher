# -*- coding: utf-8 -*-
"""抓 PCSDKUI 的管道时序：spawn 游戏 -> 等子进程 PCSDKUI 被 spawn -> attach 挂 hook。"""
import os
import sys
import time
import json
import frida

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.environ.get("OSL_GAME_EXE") or ""
if not GAME:
    raise SystemExit("请先设置 OSL_GAME_EXE 为游戏客户端 launcher.exe 的完整路径")
HOOK = os.path.join(HERE, "hook_timing.js")
LOG_DIR = os.environ.get("OSL_LOG_DIR") or os.path.join(HERE, "..", "..", "日志")
os.makedirs(LOG_DIR, exist_ok=True)
LOG = os.path.join(LOG_DIR, "_timing.log")

dev = frida.get_local_device()
dev.enable_spawn_gating()
print("spawn gating on", flush=True)

f = open(LOG, "w", encoding="utf-8")
f.write("# timing start\n")
f.flush()


def on_spawn_added(spawn):
    name = spawn.argv[0] if spawn.argv else "?"
    print("spawn added:", name, flush=True)
    if "PCSDKUI" not in name:
        return
    try:
        session = dev.attach(spawn.pid)
    except Exception as e:
        print("attach fail", e, flush=True)
        return

    def on_msg(message, data):
        if message.get("type") == "send":
            f.write(str(message["payload"]) + "\n")
            f.flush()
        elif message.get("type") == "error":
            f.write("# ERR " + str(message.get("stack")) + "\n")
            f.flush()

    try:
        script = session.create_script(open(HOOK, encoding="utf-8").read())
        script.on("message", on_msg)
        script.load()
        print("hooked", spawn.pid, flush=True)
    except Exception as e:
        print("load fail", e, flush=True)
    dev.resume(spawn.pid)


dev.on("spawn-added", on_spawn_added)

game_pid = dev.spawn([GAME])
print("game pid", game_pid, flush=True)
dev.resume(game_pid)

deadline = time.time() + float(sys.argv[1] if len(sys.argv) > 1 else 60)
while time.time() < deadline:
    time.sleep(1)
print("done", flush=True)
f.close()
