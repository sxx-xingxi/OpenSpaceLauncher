"""capture 页相关方法（由 tools/split_now.py 机械搬移）。"""

from .common import *


class CaptureMixin:
    def _page_capture(self, nb):
        f = ttk.Frame(nb, padding=18)
        nb.add(f, text="  官方账号导出  ")

        ttk.Label(f, text="官方账号导出", font=FONT_SECTION).pack(anchor="w")
        ttk.Label(f, justify="left", wraplength=760, foreground="#444",
                  text=("这个功能用来把你官服账号的现有数据搬到单机里来。\n"
                        "它只读本机网卡上的网络包，不碰游戏文件、不往游戏里写任何东西，也不影响你在官服的账号。\n\n"
                        "操作顺序：① 关掉单机启动器里的所有服务  ② 点「开始抓包」  "
                        "③ 打开官方客户端并完整登录一次（进到大世界）  "
                        "④ 点「停止并解析」  →  抓到的数据会解成 json 放在产物目录里，"
                        "再用「账号」页里那个「把抓包存档导入到某个账号」把数据灌进你自己建的号。")
                  ).pack(anchor="w", pady=(8, 14))

        box = ttk.LabelFrame(f, text="开始之前", padding=10)
        box.pack(fill="x", pady=(0, 12))
        ttk.Label(box, justify="left", wraplength=740,
                  text=("· 抓包需要管理员权限（Windows 的网卡抓包接口的限制）。\n"
                        "· 不要在登录之后才开抓——角色、背包、装备、邮件这些数据只在登录那一刻下发，"
                        "错过就要重新登录一次。\n"
                        "· 抓出来的数据包含你官服账号的完整存档，请不要外传。")
                  ).pack(anchor="w")

        self.lbl_admin = ttk.Label(f, text="")
        self.lbl_admin.pack(anchor="w", pady=(0, 6))
        self._upd_admin()

        row = ttk.Frame(f)
        row.pack(fill="x", pady=8)
        ttk.Button(row, text="1. 开始抓包", style="Big.TButton", command=self.cap_start).pack(side="left")
        ttk.Button(row, text="2. 停止并解析", style="Big.TButton",
                   command=self.cap_stop_and_parse).pack(side="left", padx=8)
        ttk.Button(row, text="打开产物目录", command=lambda: os.startfile(CFG["capture_dir"])).pack(side="left")

        tip = ttk.Label(f, foreground="#666", justify="left", wraplength=760,
                        text=("产物说明：capture.etl 是原始抓包，capture.pcapng 是转换后的包文件，"
                              "账号_raw / 账号_json 是解出来的消息。这些文件都很大，确认导入成功后可以删掉。"))
        tip.pack(anchor="w", pady=(10, 0))

    def cap_start(self):
        if not is_admin():
            messagebox.showerror("需要管理员", "请右键本程序 → 以管理员身份运行。")
            return
        if proxy_get()[0]:
            messagebox.showwarning("先关代理", "抓官方服流量前，先点「一键停止」关掉系统代理。")
            return
        os.makedirs(CFG["capture_dir"], exist_ok=True)
        etl = os.path.join(CFG["capture_dir"], "capture.etl")
        for c in (["PktMon", "filter", "remove"],
                  ["PktMon", "filter", "add", "-p", "11001,11002,11003,11004,11033,21001,21002", "-t", "TCP"],
                  ["PktMon", "start", "--capture", "--pkt-size", "0", "-f", etl]):
            subprocess.run(c, capture_output=True, creationflags=CREATE_NO_WINDOW)
        self.log_line("抓包已开始 → " + etl)
        self.log_line("现在完整登录一次客户端，并把背包/角色/邮件翻一遍。")

    def cap_stop_and_parse(self):
        if not is_admin():
            messagebox.showerror("需要管理员", "请右键本程序 → 以管理员身份运行。")
            return
        subprocess.run(["PktMon", "stop"], capture_output=True, creationflags=CREATE_NO_WINDOW)
        etl = os.path.join(CFG["capture_dir"], "capture.etl")
        pcap = os.path.join(CFG["capture_dir"], "capture.pcapng")
        subprocess.run(["PktMon", "etl2pcap", etl, "-o", pcap],
                       capture_output=True, creationflags=CREATE_NO_WINDOW)
        self.log_line("已转 pcapng → " + pcap)
        self._popen("parse", [py_ofps(), CFG["parse_script"]])
        self.after(1000, lambda: self._popen("decode", [py_ofps(), CFG["decode_script"]]))

    def pick_json_dir(self):
        d = filedialog.askdirectory(initialdir=self.var_json.get() or ROOT)
        if d:
            self.var_json.set(d)

    def read_player(self):
        dbp = os.path.join(CFG["ofps_dir"], "player.db")
        try:
            import sqlite3
            c = sqlite3.connect(dbp)
            rows = c.execute("select player_id, player_name, level from players").fetchall()
            c.close()
        except Exception as ex:
            messagebox.showwarning("读取失败", "读 player.db 出错：\n%r" % (ex,))
            return
        if not rows:
            messagebox.showinfo("没有玩家", "库里还没有玩家，先用客户端登录一次。")
            return
        messagebox.showinfo("现有玩家", "\n".join("%s  %s  Lv.%s" % r for r in rows))

    def backup_db(self):
        dbp = os.path.join(CFG["ofps_dir"], "player.db")
        if not os.path.exists(dbp):
            messagebox.showwarning("没有数据库", "player.db 还不存在。")
            return
        dst = dbp + ".bak-" + time.strftime("%Y%m%d-%H%M%S")
        try:
            import shutil
            shutil.copy2(dbp, dst)
            self.log_line("已备份 → " + dst)
        except Exception as ex:
            self.log_line("备份失败：%r" % (ex,))

    def do_import(self):
        args = [py_ofps(), CFG["import_script"], "--json-dir", self.var_json.get(),
                "--player-id", self.var_pid.get().strip()]
        if self.var_dry.get():
            args.append("--dry-run")
        self._popen("import", args)

    def _upd_admin(self):
        ok = is_admin()
        self.lbl_admin.config(
            text=("管理员权限：✓ 可以抓包" if ok else
                  "管理员权限：✗ 抓包需要右键以管理员身份运行"),
            foreground=(C_OK if ok else C_ERR_DARK))

