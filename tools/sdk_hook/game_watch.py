# -*- coding: utf-8 -*-
import os, time, subprocess, frida
HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HERE, "hook_game.js")
LOG_DIR = os.environ.get("OSL_LOG_DIR") or os.path.join(HERE, "..", "..", "日志")
os.makedirs(LOG_DIR, exist_ok=True)
LOG = os.path.join(LOG_DIR, "_game_pipe.log")
dev = frida.get_local_device()
f = open(LOG, "w", encoding="utf-8")
seen = set()
end = time.time() + 60
while time.time() < end:
    try:
        out = subprocess.check_output(["powershell","-NoProfile","-Command",
            "Get-Process launcher -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id"],
            stderr=subprocess.DEVNULL, timeout=8).decode().split()
    except Exception:
        out = []
    for tok in out:
        try: pid = int(tok)
        except Exception: continue
        if pid in seen: continue
        try:
            s = dev.attach(pid)
            sc = s.create_script(open(HOOK, encoding="utf-8").read())
            sc.on("message", lambda m, d: (f.write(str(m.get("payload"))+"\n"), f.flush()) if m.get("type")=="send" else None)
            sc.load(); seen.add(pid); print("hooked", pid, flush=True)
        except Exception as e:
            print("fail", pid, e, flush=True)
    time.sleep(1)
f.close(); print("done", flush=True)
