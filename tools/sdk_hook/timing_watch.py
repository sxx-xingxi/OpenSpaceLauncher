# -*- coding: utf-8 -*-
"""轮询等 PCSDKUI.exe 出现 -> attach -> 挂 hook_t2.js -> 记录到日志。"""
import os
import sys
import time
import frida
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HERE, "hook_t2.js")
LOG_DIR = os.environ.get("OSL_LOG_DIR") or os.path.join(HERE, "..", "..", "日志")
os.makedirs(LOG_DIR, exist_ok=True)
LOG = os.path.join(LOG_DIR, "_timing.log")
SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 else 90

dev = frida.get_local_device()
f = open(LOG, "w", encoding="utf-8")
f.write("# timing watch start %s\n" % time.strftime("%H:%M:%S"))
f.flush()

hooked = set()
deadline = time.time() + SECONDS
while time.time() < deadline:
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command",
             "Get-Process PCSDKUI -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id"],
            stderr=subprocess.DEVNULL, timeout=8).decode().split()
    except Exception:
        out = []
    for tok in out:
        try:
            pid = int(tok)
        except Exception:
            continue
        if pid in hooked:
            continue
        try:
            session = dev.attach(pid)
            script = session.create_script(open(HOOK, encoding="utf-8").read())

            def on_msg(message, data, _f=f):
                if message.get("type") == "send":
                    _f.write(str(message["payload"]) + "\n")
                elif message.get("type") == "error":
                    _f.write("# ERR " + str(message.get("stack")) + "\n")
                _f.flush()

            script.on("message", on_msg)
            script.load()
            hooked.add(pid)
            f.write("# attached pid=%d at %s\n" % (pid, time.strftime("%H:%M:%S")))
            f.flush()
            print("attached", pid, flush=True)
        except Exception as e:
            print("attach fail", pid, e, flush=True)
    time.sleep(0.5)

f.write("# watch end\n")
f.close()
print("done", flush=True)
