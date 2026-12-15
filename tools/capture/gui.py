# -*- coding: utf-8 -*-
"""官方账号抓包（独立工具，便携）

PktMon 抓官方客户端登录时的 TCP 流量 → etl2pcap → 直接在本进程里解析成 json。
产物：<程序目录>\抓包\capture.etl / capture.pcapng、<程序目录>\账号_raw、账号_json。
之后到主启动器「账号」页用「读取现有玩家 + 开始导入」灌进自己的号。
"""
import ctypes
import io
import os
import subprocess
import sys
import threading
import tkinter as tk
from contextlib import redirect_stdout
from tkinter import messagebox, ttk

APP = "开放空间 · 官方账号抓包"
CREATE_NO_WINDOW = 0x08000000


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def base_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def ofps_dir():
    """便携包：exe 同级 server\\；仓库里：server/of-ps（可用 OFPS_DIR 覆盖）。"""
    b = base_dir()
    for c in (os.environ.get("OFPS_DIR") or "", os.path.join(b, "server"), b,
              os.path.join(b, "..", "..", "server", "of-ps")):
        c = os.path.abspath(c)
        if os.path.isdir(os.path.join(c, "proto")):
            return c
    return ""


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP)
        self.geometry("760x540")
        self.base = base_dir()
        self.cap_dir = os.path.join(self.base, "抓包")
        self.raw_dir = os.path.join(self.base, "账号_raw")
        self.json_dir = os.path.join(self.base, "账号_json")
        self._build()

    def _build(self):
        pad = {"padx": 14}
        ttk.Label(self, text=APP, font=("Microsoft YaHei UI", 15, "bold")).pack(anchor="w", pady=(14, 4), **pad)
        ttk.Label(self, justify="left", wraplength=720, foreground="#444",
                  text=("用来把官服账号的现有数据搬到单机里。只读本机网卡上的网络包，\n"
                        "不碰游戏文件、不往游戏里写任何东西，也不影响你在官服的账号。")
                  ).pack(anchor="w", **pad)

        box = ttk.LabelFrame(self, text="操作顺序", padding=10)
        box.pack(fill="x", pady=10, **pad)
        ttk.Label(box, justify="left", wraplength=700,
                  text=("① 先关掉启动器里的本地服务端和代理（系统代理必须是关的）\n"
                        "② 点下面的「1. 开始抓包」\n"
                        "③ 打开官方客户端，完整登录一次，进到大世界，把背包/角色/邮件各翻一遍\n"
                        "④ 回来点「2. 停止并解析」，等它跑完\n"
                        "⑤ 打开主启动器 → 账号页 → 「读取现有玩家」→ 选目标号 → 「开始导入」")
                  ).pack(anchor="w")

        warn = ttk.LabelFrame(self, text="注意", padding=10)
        warn.pack(fill="x", pady=(0, 10), **pad)
        ttk.Label(warn, justify="left", wraplength=700, foreground="#c92a2a",
                  text=("· 抓包必须有管理员权限，本程序已带提权清单，启动时会弹 UAC，点「是」。\n"
                        "· 不要在登录之后才开抓 —— 角色/背包/装备/邮件只在登录那一刻下发。\n"
                        "· 抓出来的数据是你官服账号的完整存档，别外传。")
                  ).pack(anchor="w")

        self.lbl_admin = ttk.Label(self, text="")
        self.lbl_admin.pack(anchor="w", **pad)
        self._upd_admin()

        row = ttk.Frame(self)
        row.pack(fill="x", pady=8, **pad)
        self.btn_start = ttk.Button(row, text="1. 开始抓包", command=self.start_cap)
        self.btn_start.pack(side="left")
        self.btn_stop = ttk.Button(row, text="2. 停止并解析", command=self.stop_parse)
        self.btn_stop.pack(side="left", padx=8)
        ttk.Button(row, text="打开产物目录", command=self.open_dir).pack(side="left")

        self.logbox = tk.Text(self, height=12, wrap="word")
        self.logbox.pack(fill="both", expand=True, pady=(6, 12), **pad)
        od = ofps_dir()
        self.log("程序目录：" + self.base)
        self.log("协议目录：" + (od or "【没找到 proto，解析会失败】"))

    def _upd_admin(self):
        ok = is_admin()
        self.lbl_admin.config(text=("管理员权限：✓ 可以抓包" if ok else "管理员权限：✗ 请右键 → 以管理员身份运行"),
                              foreground=("#2b8a3e" if ok else "#c92a2a"))

    def log(self, msg):
        self.logbox.insert("end", msg + "\n")
        self.logbox.see("end")

    def open_dir(self):
        os.makedirs(self.cap_dir, exist_ok=True)
        os.startfile(self.cap_dir)

    def start_cap(self):
        if not is_admin():
            messagebox.showerror(APP, "抓包需要管理员权限，请右键以管理员身份运行。")
            return
        os.makedirs(self.cap_dir, exist_ok=True)
        etl = os.path.join(self.cap_dir, "capture.etl")
        for c in (["PktMon", "filter", "remove"],
                  ["PktMon", "filter", "add", "-p", "11001,11002,11003,11004,11033,21001,21002", "-t", "TCP"],
                  ["PktMon", "start", "--capture", "--pkt-size", "0", "-f", etl]):
            subprocess.run(c, capture_output=True, creationflags=CREATE_NO_WINDOW)
        self.log("抓包已开始 → " + etl)
        self.log("现在去登录官方客户端，进到大世界，把背包/角色/邮件翻一遍，然后回来点第 2 步。")

    def stop_parse(self):
        if not is_admin():
            messagebox.showerror(APP, "抓包需要管理员权限，请右键以管理员身份运行。")
            return
        subprocess.run(["PktMon", "stop"], capture_output=True, creationflags=CREATE_NO_WINDOW)
        etl = os.path.join(self.cap_dir, "capture.etl")
        pcap = os.path.join(self.cap_dir, "capture.pcapng")
        subprocess.run(["PktMon", "etl2pcap", etl, "-o", pcap],
                       capture_output=True, creationflags=CREATE_NO_WINDOW)
        self.log("已转 pcapng → " + pcap)
        self.btn_stop.config(state="disabled")
        threading.Thread(target=self._run_parse, args=(pcap,), daemon=True).start()

    def _run_parse(self, pcap):
        od = ofps_dir()
        if od:
            sys.path.insert(0, od)
        sys.path.insert(0, self.base)
        if pcap and not os.path.exists(pcap):
            self.log("找不到 pcapng，抓到了吗？")
            self.after(0, lambda: self.btn_stop.config(state="normal"))
            return
        buf = io.StringIO()
        try:
            import parse_pcap
            import decode_msgs
        except Exception as e:
            self.log("加载解析脚本失败：%r" % (e,))
            self.after(0, lambda: self.btn_stop.config(state="normal"))
            return
        old_argv = sys.argv
        try:
            sys.argv = ["parse_pcap", pcap, self.raw_dir]
            with redirect_stdout(buf):
                parse_pcap.main()
            self.log(buf.getvalue().strip()[-1200:])
            buf.truncate(0); buf.seek(0)
            sys.argv = ["decode_msgs", self.raw_dir, self.json_dir]
            with redirect_stdout(buf):
                decode_msgs.main()
            self.log(buf.getvalue().strip()[-1200:])
            self.log("全部完成。下一步：主启动器 → 账号页 → 读取现有玩家 → 选目标号 → 开始导入。")
            self.log("产物在：" + self.json_dir)
        except Exception as e:
            import traceback
            self.log("解析出错：%r" % (e,))
            self.log(traceback.format_exc()[-800:])
        finally:
            sys.argv = old_argv
            self.after(0, lambda: self.btn_stop.config(state="normal"))


if __name__ == "__main__":
    App().mainloop()
