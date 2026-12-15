# -*- coding: utf-8 -*-
"""
PCSDKUI 替换桩 —— 协议按 2026-11-27 从原版 SDK 抓到的真实管道对话实现。

原版 SDK 写入 \\.\pipe\quickpc<游戏PID> 的内容（按序）：
  1. {"action":"init","params":{}}
  2. test to connect pipe server        （纯文本，无 \\0、无长度前缀）
  3. {"action":"loginSuccess","params":{"authToken":"..","timeleft":"-1","uid":"..","userToken":"..","username":".."}}
  4. {"action":"closeUserCenter","params":{}}

本桩同时扮演：
  - 服务端：建 \\\\.\\pipe\\quickpcUnityUI_Server 与 \\\\.\\pipe\\quickpc（原版的行为）
  - 客户端：连上 \\\\.\\pipe\\quickpc<游戏PID>，把上面四条按序写过去
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import sys
import threading
import time

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.CreateNamedPipeW.restype = wt.HANDLE
k32.ConnectNamedPipe.argtypes = [wt.HANDLE, ctypes.c_void_p]
k32.WriteFile.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.c_void_p]
k32.ReadFile.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.c_void_p]
k32.CreateFileW.restype = wt.HANDLE

HERE = os.path.dirname(os.path.abspath(sys.argv[0]))
LOG_PATH = os.path.join(HERE, "pipe_stub.log")
CFG_PATH = os.path.join(HERE, "stub_config.json")

PIPE_UNLIMITED = 255
_lock = threading.Lock()


def log(msg):
    line = "%s %s" % (time.strftime("%H:%M:%S"), msg)
    with _lock:
        try:
            with open(LOG_PATH, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass


def load_cfg():
    cfg = {"uid": "1000001", "username": "player", "name": "player"}
    try:
        with open(CFG_PATH, "r", encoding="utf-8") as f:
            cfg.update(json.load(f))
    except Exception:
        pass
    return cfg


class OVERLAPPED(ctypes.Structure):
    _fields_ = [("Internal", ctypes.c_void_p), ("InternalHigh", ctypes.c_void_p),
                ("Offset", wt.DWORD), ("OffsetHigh", wt.DWORD), ("hEvent", wt.HANDLE)]


def write_pipe_overlapped(h, text, wait_ms=4000):
    """管道 ifInBufferSize=0 时同步 WriteFile 会一直等读，改用重叠写立即返回。"""
    data = text.encode("utf-8")
    log("  准备写(overlapped) %d 字节: %s" % (len(data), text[:40]))
    buf = ctypes.create_string_buffer(data, len(data))
    ev = k32.CreateEventW(None, True, False, None)
    ov = OVERLAPPED()
    ov.hEvent = ev
    n = wt.DWORD(0)
    ok = k32.WriteFile(h, buf, len(data), ctypes.byref(n), ctypes.byref(ov))
    err = ctypes.get_last_error()
    if ok:
        log("  >>> 同步完成 %d 字节" % n.value)
        return True
    if err != 997:  # ERROR_IO_PENDING
        log("  !!! 写失败 err=%d" % err)
        return False
    log("  >>> 已排队（IO_PENDING），等游戏来读…")
    r = k32.WaitForSingleObject(ev, wait_ms)
    if r == 0:
        log("  >>> 已写入 %d 字节" % ov.InternalHigh)
        return True
    log("  !!! 等了 %dms 仍未写入（游戏没读）" % wait_ms)
    return False


def write_pipe(h, text, wait_ms=3000):
    """带超时的写：管道若没人读，WriteFile 会永久阻塞，所以放单独线程里等。"""
    data = text.encode("utf-8")
    log("  准备写 %d 字节: %s" % (len(data), text[:40]))
    box = {}

    def _do():
        try:
            n = wt.DWORD(0)
            buf = ctypes.create_string_buffer(data, len(data))
            ok = k32.WriteFile(h, buf, len(data), ctypes.byref(n), None)
            box["r"] = (ok, n.value, ctypes.get_last_error())
        except Exception as e:
            box["r"] = ("exc", repr(e), 0)

    t = threading.Thread(target=_do, daemon=True)
    t.start()
    t.join(wait_ms / 1000.0)
    if t.is_alive():
        log("  !!! WriteFile 阻塞超过 %d ms（管道没人读）" % wait_ms)
        return False
    ok, written, err = box["r"]
    log("  >>> ok=%s written=%d/%d err=%s" % (ok, written, len(data), err))
    return bool(ok) and written == len(data)


def send_login(pid, cfg):
    """连上 quickpc<pid>，按原版顺序把四条发过去。"""
    path = r"\\.\pipe\quickpc%d" % pid
    h = k32.CreateFileW(path, 0x40000000 | 0x80000000, 0, None, 3, 0x40000000, None)  # + FILE_FLAG_OVERLAPPED
    if not h or h == wt.HANDLE(-1).value:
        log("连不上 %s err=%d" % (path, ctypes.get_last_error()))
        return False
    log("已连上 %s" % path)

    # 读线程：持续读游戏发来的内容（阻塞读，放后台）
    def reader(handle):
        b = ctypes.create_string_buffer(4096)
        while True:
            m = wt.DWORD(0)
            if not k32.ReadFile(handle, b, 4096, ctypes.byref(m), None):
                log("  <<< 读结束 err=%d" % ctypes.get_last_error())
                return
            if not m.value:
                return
            log("  <<< 读到 %d 字节: %r" % (m.value, b.raw[:m.value]))

    log("-- 启动读线程")
    threading.Thread(target=reader, args=(h,), daemon=True).start()
    log("-- 读线程已启动")
    time.sleep(0.2)
    buf = ctypes.create_string_buffer(4096)
    n = wt.DWORD(0)

    # 实测：原版 SDK 连上游戏管道后，直接写 loginSuccess（1577B），没有 init/test 前置
    payload = {
        "action": "loginSuccess",
        "params": {
            "authToken": "local-session",
            "timeleft": "-1",
            "uid": str(cfg["uid"]),
            "userToken": "local-session",
            "username": cfg["username"],
        },
    }
    # 用录制的真实 payload 当模板，只替换 uid / username（token 游戏不校验，服务端也不校验）
    _tf = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "payload_template.json")
    if os.path.exists(_tf):
        tpl = json.load(open(_tf, encoding="utf-8"))
        tpl["params"]["uid"] = str(cfg["uid"])
        tpl["params"]["username"] = cfg["username"]
        _raw = json.dumps(tpl, ensure_ascii=False, separators=(",", ":"))
        log("  模板 payload → uid=%s username=%s（%d 字节）" % (cfg["uid"], cfg["username"], len(_raw.encode())))
        write_pipe_overlapped(h, _raw)
    else:
        write_pipe_overlapped(h, json.dumps(payload, ensure_ascii=False, separators=(",", ":")))

    time.sleep(3)
    log("保持连接 12 秒后结束（读线程继续在后台）")
    return True


def find_game_pids():
    """枚举 launcher.exe / 开放空间 等进程，返回可能持有 quickpc 管道的 pid。"""
    import subprocess
    pids = []
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command",
             "Get-Process | Where-Object { $_.ProcessName -match 'launcher|OverField|开放空间|UnityPlayer' } | Select-Object -ExpandProperty Id"],
            stderr=subprocess.DEVNULL, timeout=10)
        for tok in out.split():
            try:
                pids.append(int(tok))
            except Exception:
                pass
    except Exception as e:
        log("枚举进程失败: %s" % e)
    return pids


def serve_pipe(name):
    """原版 SDK 会建这两个服务端管道，我们也建着，防止游戏连我们时无人应答。"""
    path = r"\\.\pipe\%s" % name

    while True:
        h = k32.CreateNamedPipeW(path, 3, 0, PIPE_UNLIMITED, 65536, 65536, 0, None)
        if not h or h == wt.HANDLE(-1).value:
            log("建管道 %s 失败 err=%d" % (path, ctypes.get_last_error()))
            time.sleep(1)
            continue
        log("管道服务端就绪 %s" % path)
        ok = k32.ConnectNamedPipe(h, None)
        err = ctypes.get_last_error()
        if not ok and err != 535:  # 535 = ERROR_PIPE_CONNECTED
            log("ConnectNamedPipe %s err=%d" % (path, err))
            k32.CloseHandle(h)
            continue
        log("有客户端连上 %s" % path)
        buf = ctypes.create_string_buffer(4096)
        n = wt.DWORD(0)
        if k32.ReadFile(h, buf, 4096, ctypes.byref(n), None) and n.value:
            log("服务端读到: %r" % buf.raw[:n.value])
        k32.CloseHandle(h)


def main():
    log("=" * 50)
    log("启动 argv=%r" % (sys.argv,))
    cfg = load_cfg()

    threading.Thread(target=serve_pipe, args=("quickpcUnityUI_Server",), daemon=True).start()
    threading.Thread(target=serve_pipe, args=("quickpc",), daemon=True).start()
    # 实测：原版 SDK 启动后约 3 秒（先走网络登录）才连游戏管道并写入；
    # 连得太早游戏侧还没开始读，WriteFile 会一直阻塞。
    log("等待 4 秒再连（对齐原版时序）")
    time.sleep(4.0)

    # 实验分支：只做服务端，等游戏来连（不主动连游戏）
    if os.environ.get("STUB_PASSIVE") == "1":
        log("被动模式：只等游戏连进来")
        deadline = time.time() + 120
        while time.time() < deadline:
            time.sleep(2)
        log("超时退出")
        return

    sent = False
    deadline = time.time() + 90
    while time.time() < deadline:
        if not sent:
            for pid in find_game_pids():
                if send_login(pid, cfg):
                    sent = True
                    break
        time.sleep(3)
    log("退出")


if __name__ == "__main__":
    main()
