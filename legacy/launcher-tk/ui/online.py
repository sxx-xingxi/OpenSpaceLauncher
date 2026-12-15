"""online 页相关方法（由 tools/split_now.py 机械搬移）。"""

from .common import *


class OnlineMixin:
    def _page_online(self, nb):
        f = ttk.Frame(nb, padding=18)
        nb.add(f, text="  联机  ")

        online = CFG.get("online") or {}
        self.var_online_mode = tk.StringVar(value=online.get("mode") or "solo")
        self.var_host_ip = tk.StringVar(value=online.get("host_ip") or "")
        self.var_join_ip = tk.StringVar(value=online.get("join_ip") or "")
        self.var_join_port = tk.StringVar(value=str(online.get("join_port") or PROXY_PORT))
        self.var_host_gate_port = tk.StringVar(value=str(online.get("host_gate_port") or "11033"))
        self.var_join_uid = tk.StringVar(value=str(online.get("uid") or ""))
        self.var_join_name = tk.StringVar(value=online.get("username") or "")

        mode_box = ttk.LabelFrame(f, text="连接方式", padding=10)
        mode_box.pack(fill="x")
        for val, text, tip in [
            ("solo", "单人", "只在自己这台玩，不开放给别人"),
            ("host", "当主机", "把 gate 地址改成你选的 IP，让朋友的客户端连到这台机器"),
            ("join", "连别人的主机", "改系统代理、装证书、写 uid，不启动本地服务端"),
        ]:
            row = ttk.Frame(mode_box)
            row.pack(anchor="w", pady=2)
            ttk.Radiobutton(row, text=text, value=val, variable=self.var_online_mode,
                            command=self._on_online_mode).pack(side="left")
            ttk.Label(row, text="— " + tip, foreground="#777").pack(side="left", padx=(6, 0))

        # 主机
        self.frame_host = ttk.LabelFrame(f, text="当主机：朋友要连的地址", padding=10)
        self.frame_host.pack(fill="x", pady=(10, 0))
        row = ttk.Frame(self.frame_host)
        row.pack(fill="x")
        self.cb_host_ip = ttk.Combobox(row, textvariable=self.var_host_ip, width=44)
        self.cb_host_ip.pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="刷新本机 IP", command=self._refresh_host_ips).pack(side="left", padx=(6, 0))
        ttk.Button(row, text="放行端口（需管理员）", command=self._open_firewall).pack(side="left", padx=(6, 0))

        ttk.Label(self.frame_host, foreground=C_OK_STRONG, justify="left",
                  text="推荐使用 Radmin LAN 进行异地联机"
                  ).pack(anchor="w", pady=(8, 0))
        ttk.Label(self.frame_host, foreground=C_WARN, justify="left",
                  text="服务端联机上限默认为 100 人，实际上限取决于本机性能（CPU、上行带宽、同场景人数）"
                  ).pack(anchor="w", pady=(4, 0))

        # 加入
        self.frame_join = ttk.LabelFrame(f, text="连别人的主机：填主机给的信息", padding=10)
        self.frame_join.pack(fill="x", pady=(10, 0))
        g = ttk.Frame(self.frame_join)
        g.pack(fill="x")
        ttk.Label(g, text="主机 IP").grid(row=0, column=0, sticky="w")
        ttk.Entry(g, textvariable=self.var_join_ip, width=22).grid(row=0, column=1, sticky="w", padx=(6, 8))
        ttk.Label(g, text="uid").grid(row=0, column=2, sticky="w", padx=(16, 0))
        ttk.Entry(g, textvariable=self.var_join_uid, width=12).grid(row=0, column=3, sticky="w", padx=(6, 16))
        ttk.Label(g, text="用户名").grid(row=0, column=4, sticky="w")
        ttk.Entry(g, textvariable=self.var_join_name, width=14).grid(row=0, column=5, sticky="w", padx=(6, 0))
        row2 = ttk.Frame(self.frame_join)
        row2.pack(fill="x", pady=(8, 0))
        ttk.Button(row2, text="测试主机是否可达", command=self._test_join_host).pack(side="left")
        self.lbl_join_state = ttk.Label(row2, text="", foreground="#777")
        self.lbl_join_state.pack(side="left", padx=(10, 0))
        hist_box = ttk.Frame(self.frame_join)
        hist_box.pack(fill="x", pady=(8, 0))
        ttk.Label(hist_box, text="连过的记录（双击直接填入）").pack(anchor="w")
        self.lb_hist = tk.Listbox(hist_box, height=4, activestyle="none")
        self.lb_hist.pack(side="left", fill="x", expand=True, pady=(2, 0))
        self.lb_hist.bind("<Double-Button-1>", lambda e: self._use_hist())
        hb = ttk.Frame(hist_box)
        hb.pack(side="left", padx=(6, 0), fill="y")
        ttk.Button(hb, text="使用选中", command=self._use_hist).pack(fill="x")
        ttk.Button(hb, text="删除选中", command=self._del_hist).pack(fill="x", pady=(4, 0))

        ttk.Label(self.frame_join, foreground="#777", justify="left",
                  text=("uid 和用户名让主机那边给你建好号再告诉你；主机 IP 是他那边「当主机」页里选中的那个。\n"
                        "连别人的主机时不会启动本地服务端，代理会指向主机的 %d 端口（两端一致，不用填）。\n" % PROXY_PORT +
                        "外地朋友：让主机把 Radmin 的网络名和密码发你，进同一个网络，这边填他启动器里那个 26.x 地址。")
                  ).pack(anchor="w", pady=(6, 0))

        for _v in (self.var_join_ip, self.var_join_uid, self.var_join_name):
            try:
                _v.trace_add("write", lambda *a: self._save_online())
            except Exception:
                pass
        self._load_hist()
        self._refresh_host_ips()
        self._on_online_mode()

    def _hist(self):
        return CFG.setdefault("online", {}).setdefault("history", [])

    def _load_hist(self):
        try:
            self.lb_hist.delete(0, "end")
        except Exception:
            return
        for it in self._hist():
            self.lb_hist.insert("end", "%s  |  uid %s  |  %s" % (
                it.get("ip", ""), it.get("uid", ""), it.get("username", "")))

    def _add_hist(self, ip, uid, uname):
        ip = _first_ip(ip)
        uid = str(uid or "").strip()
        if not ip or not uid:
            return
        hist = [h for h in self._hist()
                if not (h.get("ip") == ip and str(h.get("uid")) == uid)]
        hist.insert(0, {"ip": ip, "uid": uid, "username": uname or "",
                        "at": time.strftime("%Y-%m-%d %H:%M")})
        CFG["online"]["history"] = hist[:10]
        save_cfg(CFG)
        self._load_hist()

    def _use_hist(self):
        try:
            sel = self.lb_hist.curselection()
            if not sel:
                return
            it = self._hist()[sel[0]]
        except Exception:
            return
        self.var_join_ip.set(it.get("ip", ""))
        self.var_join_uid.set(str(it.get("uid", "")))
        self.var_join_name.set(it.get("username", ""))
        self._save_online()
        self.log_line("已填入历史记录：%s / uid %s" % (it.get("ip"), it.get("uid")))

    def _del_hist(self):
        try:
            sel = self.lb_hist.curselection()
            if not sel:
                return
            hist = self._hist()
            hist.pop(sel[0])
            CFG["online"]["history"] = hist
            save_cfg(CFG)
            self._load_hist()
        except Exception:
            pass

    def _open_radmin(self):
        self._open_link("https://www.radmin-lan.cn/", "Radmin 官网")

    def _open_radmin_guide(self):
        self._open_link("https://www.radmin-lan.cn/help/", "Radmin 帮助页")

    def _open_link(self, url, what):
        ok = open_url(url)
        if ok:
            self.log_line("已在浏览器打开%s：%s" % (what, url))
            return
        try:
            self.clipboard_clear()
            self.clipboard_append(url)
            self.log_line("打不开浏览器，%s链接已复制到剪贴板：%s" % (what, url))
        except Exception:
            self.log_line("打不开浏览器，请手动访问：%s" % url)

    def _open_easytier_guide(self):
        url = "https://my.zerotier.com/"
        ok = open_url(url)
        self.log_line(("已打开使用教程：" if ok else "打不开浏览器，手动访问：") + url)
        if not ok:
            try:
                self.clipboard_clear()
                self.clipboard_append(url)
                self.log_line("链接已复制到剪贴板，粘到浏览器里打开即可")
            except Exception:
                pass

    def _open_easytier(self):
        url = "https://www.zerotier.com/download/"
        ok = open_url(url)
        self.log_line(("已打开下载页：" if ok else "打不开浏览器，手动访问：") + url)
        if not ok:
            try:
                self.clipboard_clear()
                self.clipboard_append(url)
                self.log_line("链接已复制到剪贴板，粘到浏览器里打开即可")
            except Exception:
                pass

    def _on_online_mode(self):
        mode = self.var_online_mode.get()
        CFG.setdefault("online", {})["mode"] = mode
        save_cfg(CFG)
        try:
            if mode == "host":
                self.frame_host.configure(state="normal")
                self.frame_join.state(["disabled"])
            elif mode == "join":
                self.frame_host.state(["disabled"])
                self.frame_join.configure(state="normal")
            else:
                self.frame_host.state(["disabled"])
                self.frame_join.state(["disabled"])
        except Exception:
            pass
        self.log_line("联机模式：%s" % {"solo": "单人", "host": "当主机", "join": "连别人的主机"}.get(mode, mode))

    def _refresh_host_ips(self):
        ips = local_ips()
        self._host_ips = ips
        self.cb_host_ip["values"] = [t for _, t in ips]
        cur = _first_ip(self.var_host_ip.get())
        known = [ip for ip, _ in ips]
        if ips and cur not in known:
            self.var_host_ip.set(ips[0][1])
        if not getattr(self, "_ip_traced", False):
            self.var_host_ip.trace_add("write", lambda *a: self._save_online())
            pass  # gate 端口固定 11033，不再暴露
            pass  # 代理端口固定 8080，不再暴露
            self._ip_traced = True
        self._save_online()

    def _save_online(self):
        o = CFG.setdefault("online", {})
        o["mode"] = self.var_online_mode.get()
        ip = _first_ip(self.var_host_ip.get())
        o["host_ip"] = ip
        o["join_ip"] = (self.var_join_ip.get() or "").strip()
        o["uid"] = (self.var_join_uid.get() or "").strip()
        o["username"] = (self.var_join_name.get() or "").strip()
        o["join_port"] = str(PROXY_PORT)
        o["host_gate_port"] = "11033"
        save_cfg(CFG)

    def _open_firewall(self):
        cmds = ["netsh advfirewall firewall delete rule name=\"OpenField %d\" >nul 2>&1" % PROXY_PORT,
                "netsh advfirewall firewall delete rule name=\"OpenField 21000\" >nul 2>&1",
                "netsh advfirewall firewall delete rule name=\"OpenField 11033\" >nul 2>&1",
                "netsh advfirewall firewall add rule name=\"OpenField %d\" dir=in action=allow protocol=TCP localport=%d" % (PROXY_PORT, PROXY_PORT),
                "netsh advfirewall firewall add rule name=\"OpenField 21000\" dir=in action=allow protocol=TCP localport=21000",
                "netsh advfirewall firewall add rule name=\"OpenField 11033\" dir=in action=allow protocol=TCP localport=11033"]
        inner = " & ".join(cmds)
        try:
            subprocess.Popen(["powershell", "-NoProfile", "-Command",
                              "Start-Process cmd -Verb RunAs -ArgumentList '/c %s & pause'" % inner],
                             creationflags=CREATE_NO_WINDOW)
            self.log_line("已请求管理员权限放行 %d / 21000 / 11033（弹窗里点「是」）" % PROXY_PORT)
        except Exception as e:
            self.log_line("放行端口失败：%r" % (e,))

    def _test_join_host(self):
        ip = (self.var_join_ip.get() or "").strip()
        if not ip:
            self.lbl_join_state.configure(text="先填主机 IP", foreground="#c00")
            return

        def work():
            jport = PROXY_PORT
            ok_proxy = port_open(jport, host=ip, timeout=1.5)
            ok_http = port_open(21000, host=ip, timeout=1.0)
            ok = ok_proxy or ok_http
            if ok:
                msg = "主机可达 ✓%s" % ("" if ok_proxy else "（代理端口没开，可能只映射了 HTTP）")
            else:
                msg = "连不上：检查主机是否在跑、地址/端口对不对、防火墙有没有放行"
            color = "#0a0" if ok else "#c00"
            self.ui_call(lambda: self.lbl_join_state.configure(text=msg, foreground=color))
            self.ui_call(lambda: self.log_line("测试 %s → %s" % (ip, msg)))
        threading.Thread(target=work, daemon=True).start()

    def _join_worker(self, game):
        """连别人的主机：只替换登录组件 + 设代理 + 装证书 + 起游戏。"""
        self._save_online()                      # 先把界面上的值落盘
        host = _first_ip(self.var_join_ip.get())
        jport = PROXY_PORT   # 端口固定，客机不用填
        uid = str(self.var_join_uid.get() or "").strip()
        uname = (self.var_join_name.get() or "").strip()
        if not host:
            self._flow_end("先在「联机」页填主机 IP")
            return
        if not uid:
            self._flow_end("先在「联机」页填 uid（让主机那边建号后给你）")
            return

        # ① 登录组件
        self.ui_call(lambda: self._set_step(0, "run", "正在备份原件…"))
        ok, msg = stubmgr.install(game, uid, uname or ("u" + uid))
        self.log_line("登录组件：" + msg)
        if not ok:
            self.ui_call(lambda: self._set_step(0, "fail", msg[:60]))
            self._flow_end("登录组件替换失败，已终止")
            return
        self.ui_call(lambda: self._set_step(0, "ok", "已替换（原件已备份）"))

        # ② 本地服务端：连别人，跳过
        self.ui_call(lambda: self._set_step(1, "ok", "跳过（连别人的主机 %s）" % host))

        # ③ 系统代理 → 主机的 mitmproxy
        self.ui_call(lambda: self._set_step(2, "run", "正在指向 %s:%d…" % (host, jport)))
        try:
            proxy_snapshot()
            proxy_set(True, "%s:%d" % (host, jport))
            okp, srv = proxy_get()
            if not okp:
                raise RuntimeError("写入代理设置失败")
        except Exception as e:
            self.ui_call(lambda: self._set_step(2, "fail", str(e)))
            stubmgr.restore(game, "启动失败自动还原")
            self._flow_end("设置代理失败，已还原客户端")
            return
        self.ui_call(lambda: self._set_step(2, "ok", "代理 → %s:%d" % (host, jport)))

        # ④ 证书（主机上的 mitmproxy CA）
        self.ui_call(lambda: self._set_step(3, "run", "正在安装证书…"))
        cok, cmsg = self._install_cert()
        self.log_line("证书：" + cmsg)
        self.ui_call(lambda: self._set_step(3, "ok" if cok else "fail", cmsg[:48]))
        if not cok:
            self.log_line("证书没装上，登录页可能报证书错误（不影响已缓存登录）")

        # ⑤ 起游戏
        self.ui_call(lambda: self._set_step(4, "run", "正在启动游戏…"))
        if uid:
            self._set_login_uid(uid)
        try:
            gp = subprocess.Popen([game], cwd=os.path.dirname(game), creationflags=CREATE_NO_WINDOW)
            self.procs["game"] = gp
            try:
                self.job.add(gp)
            except Exception:
                pass
            self.ui_call(lambda: self._set_step(4, "ok", "已启动"))
            self.ui_call(lambda: self.lbl_state.config(text="已连到主机 %s，游戏启动中" % host))
            self.log_line("已连到主机 %s（uid %s）" % (host, uid))
            try:
                self._add_hist(host, uid, uname)
            except Exception:
                pass
        except Exception as e:
            self.ui_call(lambda: self._set_step(4, "fail", str(e)[:60]))
            stubmgr.restore(game, "启动失败自动还原")
            self._flow_end("游戏启动失败，已还原客户端")

