# -*- coding: utf-8 -*-
import sys, time, json, frida

log_path = sys.argv[1]
log = open(log_path, "w", encoding="utf-8", buffering=1)

def on_msg(msg, data):
    if msg.get("type") == "send":
        log.write(json.dumps(msg.get("payload"), ensure_ascii=False) + "\n")
    else:
        log.write("[frida] " + str(msg) + "\n")

dev = frida.get_local_device()
deadline = time.time() + float(sys.argv[2] if len(sys.argv) > 2 else 40)
attached = set()
log.write("# watcher start\n")
while time.time() < deadline:
    try:
        procs = [p for p in dev.enumerate_processes() if p.name.lower().startswith("pcsdkui")]
    except Exception as e:
        procs = []
    for p in procs:
        if p.pid in attached:
            continue
        try:
            s = dev.attach(p.pid)
            sc = s.create_script(open("hook.js", encoding="utf-8").read())
            sc.on("message", on_msg)
            sc.load()
            attached.add(p.pid)
            log.write("# attached pid=%d\n" % p.pid)
        except Exception as e:
            pass
    time.sleep(0.15)
log.write("# watcher end\n")
