# -*- coding: utf-8 -*-
import sys, time, json, frida

exe = sys.argv[1]
arg = sys.argv[2]
log = open(sys.argv[3].replace(chr(92),"\\"), "w", encoding="utf-8", buffering=1)

def on_msg(msg, data):
    if msg.get("type") == "send":
        log.write(json.dumps(msg.get("payload"), ensure_ascii=False) + "\n")
    else:
        log.write("[frida] " + json.dumps(msg, ensure_ascii=False) + "\n")

dev = frida.get_local_device()
pid = dev.spawn([exe, arg])
log.write("# spawned pid=%d\n" % pid)
session = dev.attach(pid)
script = session.create_script(open("hook.js", encoding="utf-8").read())
script.on("message", on_msg)
script.load()
dev.resume(pid)
log.write("# resumed\n")
while True:
    time.sleep(1)
