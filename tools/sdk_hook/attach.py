# -*- coding: utf-8 -*-
import sys, time, json
import frida

pid = int(sys.argv[1])
log = open(sys.argv[2], "w", encoding="utf-8", buffering=1)
def on_msg(msg, data):
    if msg.get("type") == "send":
        p = msg.get("payload", {})
        log.write(json.dumps(p, ensure_ascii=False) + "\n")
    else:
        log.write("[frida] " + str(msg) + "\n")

session = frida.attach(pid)
script = session.create_script(open("hook.js", encoding="utf-8").read())
script.on("message", on_msg)
script.load()
print("hooked", pid, flush=True)
while True:
    time.sleep(1)
