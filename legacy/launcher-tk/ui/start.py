"""start 页相关方法（由 tools/split_now.py 机械搬移）。"""

from .common import *


class StartMixin:
    def _page_start(self, nb):
        f = ttk.Frame(nb, padding=18)
        nb.add(f, text="  启动  ")

        path_box = ttk.LabelFrame(f, text="游戏位置", padding=10)
        path_box.pack(fill="x")
        self.var_game = tk.StringVar(value=auto_find_game())
        ttk.Entry(path_box, textvariable=self.var_game).pack(side="left", fill="x", expand=True)
        ttk.Button(path_box, text="浏览…", command=self.pick_game).pack(side="left", padx=(6, 0))
        self.game_ok_lbl = ttk.Label(f, text="", foreground="#666")
        self.game_ok_lbl.pack(anchor="w", pady=(4, 0))
        self._check_game()

        acct_box = ttk.LabelFrame(f, text="登录账号", padding=10)
        acct_box.pack(fill="x", pady=(10, 0))
        self.var_boot_acct = tk.StringVar()
        self.cb_boot_acct = ttk.Combobox(acct_box, textvariable=self.var_boot_acct, state="readonly", width=44)
        self.cb_boot_acct.pack(side="left", fill="x", expand=True)
        ttk.Button(acct_box, text="刷新", width=6, command=self.load_boot_accounts).pack(side="left", padx=(6, 0))
        self.lbl_boot_uid = ttk.Label(acct_box, text="", foreground=C_BRAND)
        self.lbl_boot_uid.pack(side="left", padx=(10, 0))
        self.cb_boot_acct.bind("<<ComboboxSelected>>", lambda e: self._on_boot_acct_pick())
        self._boot_map = {}

        btn = ttk.Frame(f)
        btn.pack(fill="x", pady=14)
        self.btn_start = ttk.Button(btn, text="一键启动", style="Big.TButton", command=self.start_flow)
        self.btn_start.pack(side="left")
        self.btn_stop = ttk.Button(btn, text="一键停止", style="Big.TButton", command=self.stop_all)
        self.btn_stop.pack(side="left", padx=8)
        ttk.Button(btn, text="刷新状态", command=self.refresh_status).pack(side="left", padx=(8, 0))
        ttk.Button(btn, text="环境预检", command=self.run_preflight).pack(side="left", padx=(8, 0))
        ttk.Button(btn, text="导出诊断包", command=self.export_diag).pack(side="left", padx=(8, 0))
        self.btn_restore = ttk.Button(btn, text="一键还原", command=self.restore_client)
        self.btn_restore.pack(side="left", padx=8)

        progress_row = ttk.Frame(f)
        progress_row.pack(fill="x")
        steps = ttk.LabelFrame(progress_row, text="启动进度", padding=12)
        steps.pack(side="left", fill="both", expand=True)
        self.step_rows = []
        for text in ("备份并替换登录组件", "本地服务端", "加速代理 (mitmproxy)",
                     "游戏代理开关", "启动游戏"):
            row = ttk.Frame(steps)
            row.pack(fill="x", pady=3)
            icon = ttk.Label(row, text="○", width=3, style="Step.TLabel")
            icon.pack(side="left")
            lab = ttk.Label(row, text=text, style="Step.TLabel")
            lab.pack(side="left")
            tip = ttk.Label(row, text="", foreground="#888", style="Step.TLabel")
            tip.pack(side="left", padx=(10, 0))
            self.step_rows.append((icon, lab, tip))

        stopbox = ttk.LabelFrame(progress_row, text="停止进度", padding=12)
        stopbox.pack(side="left", fill="both", expand=True, padx=(10, 0))
        self.stop_rows = []
        for text in ("关闭游戏", "关闭加速代理", "关闭本地服务端", "还原登录组件"):
            row = ttk.Frame(stopbox)
            row.pack(fill="x", pady=3)
            icon = ttk.Label(row, text="○", width=3, style="Step.TLabel")
            icon.pack(side="left")
            lab = ttk.Label(row, text=text, style="Step.TLabel")
            lab.pack(side="left")
            tip = ttk.Label(row, text="", foreground="#888", style="Step.TLabel")
            tip.pack(side="left", padx=(10, 0))
            self.stop_rows.append((icon, lab, tip))

        self.lbl_state = ttk.Label(f, text="", foreground="#555")
        self.lbl_state.pack(anchor="w", pady=(10, 0))

        chk = ttk.LabelFrame(f, text="文件自检", padding=10)
        chk.pack(fill="both", expand=True, pady=(10, 0))
        self.check_text = tk.Text(chk, height=6, wrap="none", font=FONT_MONO,
                                  bg=C_CARD, relief="flat")
        self.check_text.pack(fill="both", expand=True)

    def _set_stop_step(self, idx, state, tip=""):
        icon, lab, t = self.stop_rows[idx]
        sym = {"wait": "○", "run": "▶", "ok": "✓", "fail": "✗"}[state]
        color = {"wait": "#aaa", "run": C_LINK, "ok": C_OK, "fail": C_ERR_DARK}[state]
        icon.config(text=sym, foreground=color)
        lab.config(foreground=color if state in ("ok", "fail", "run") else "#333")
        t.config(text=tip)

    def _set_step(self, idx, state, tip=""):
        icon, lab, t = self.step_rows[idx]
        sym = {"wait": "○", "run": "▶", "ok": "✓", "fail": "✗"}[state]
        color = {"wait": "#aaa", "run": C_LINK, "ok": C_OK, "fail": C_ERR_DARK}[state]
        icon.config(text=sym, foreground=color)
        lab.config(foreground=color if state in ("ok", "fail", "run") else "#333")
        t.config(text=tip)

    def pick_game(self):
        p = filedialog.askopenfilename(title="选择游戏启动文件 launcher.exe",
                                       filetypes=[("启动程序", "*.exe")],
                                       initialdir=os.path.dirname(self.var_game.get() or ROOT))
        if p:
            self.var_game.set(p)

    def _check_game(self):
        p = self.var_game.get().strip()
        ok = os.path.exists(p)
        self.game_ok_lbl.config(
            text=("已找到游戏：%s" % p) if ok else "没找到游戏文件，点「浏览…」手动选择 launcher.exe",
            foreground=(C_OK if ok else C_ERR_DARK))
        return ok

    def start_flow(self):
        if self.busy:
            return
        game = self.var_game.get().strip()
        if not os.path.exists(game):
            messagebox.showwarning("缺少游戏路径", "先选好游戏启动文件 launcher.exe。")
            return
        CFG["game_exe"] = game
        save_cfg(CFG)

        # 启动前预检：客户端/服务端/代理/证书 四项，有硬伤就别往下走
        _ok, res = self.run_preflight(quiet=True)
        hard = [r for r in res if r[1] is False]
        if hard:
            detail = "\n".join("✗ %s：%s" % (n, t) for n, _st, t in hard)
            messagebox.showerror("环境预检没通过", detail + "\n\n修好后再点「一键启动」。")
            self._flow_end("预检未通过，已中止")
            return

        self.busy = True
        self.btn_start.config(state="disabled")
        for i in range(5):
            self._set_step(i, "wait", "")
        for i in range(4):
            self._set_stop_step(i, "wait", "")
        threading.Thread(target=self._start_worker_safe, args=(game,), daemon=True).start()

    def _start_worker_safe(self, game):
        """包一层：无论成功失败，最后都把状态复位（否则按钮会一直灰着）。"""
        try:
            self._start_worker(game)
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.ui_call(lambda: self.log_line("启动流程异常：%r" % (e,)))
            self.ui_call(lambda: self._set_step(0, "fail", "异常，详见日志"))
            try:
                stubmgr.restore(game, "启动异常自动还原")
            except Exception:
                pass
        finally:
            self.ui_call(lambda: self._flow_end("流程已结束"))

    def _start_worker(self, game):
        self._heal_stale_proxy()
        self._refresh_boot_now()
        mode = (CFG.get("online") or {}).get("mode") or "solo"
        if mode == "join":
            self._join_worker(game)
            return

        def say(t):
            self.ui_call(lambda: self.lbl_state.config(text=t))

        uid, uname = self._boot_account()

        # 选了「留空 → 自动新建账号」：先把服务端起起来（建号要走它的 HTTP 接口），
        # 建好再往下走原来的流程；这样「没账号又建不了账号」的死锁就不存在了。
        if uid == 0:
            self.log_line("下拉选了「留空 → 自动新建账号」，先起服务端再建号")
            self.ui_call(lambda: self._set_step(1, "run", "先起服务端，再自动建号…"))
            ok, msg = self._start_local_server()
            if not ok:
                self.ui_call(lambda m=msg: self._set_step(1, "fail", m[:60]))
                self._flow_end(msg)
                return
            self.ui_call(lambda m=msg: self._set_step(1, "ok", m))
            uid, uname = self._auto_create_account()
            if not uid:
                self.ui_call(lambda: self._set_step(1, "fail", "自动建号失败"))
                self._flow_end("自动建号失败，看下面日志；也可以去「账号」页手动建一个")
                return

        if not uid:
            self.log_line("账号列表是空的，已中止启动")
            self.ui_call(lambda: messagebox.showwarning(
                "还没有账号",
                "账号列表是空的。\n\n先到「账号」页点「新建账号…」建一个，再回来点「一键启动」。"))
            self._flow_end("还没有账号，先去「账号」页新建")
            return

        # 0 备份并替换登录组件（就地模式）
        self.ui_call(lambda: self._set_step(0, "run", "正在备份原件…"))
        ok, msg = stubmgr.install(game, uid, uname)
        self.log_line("登录组件：" + msg)
        if not ok:
            self.ui_call(lambda: self._set_step(0, "fail", msg[:60]))
            self._flow_end("登录组件替换失败，已终止")
            return
        self.ui_call(lambda: self._set_step(0, "ok", "已替换（原件已备份）"))

        # 1 本地服务端
        self.ui_call(lambda: self._set_step(1, "run", "正在启动…"))
        ok, msg = self._start_local_server()
        if not ok:
            self.ui_call(lambda m=msg: self._set_step(1, "fail", m[:60]))
            stubmgr.restore(game, "启动失败自动还原")
            self._flow_end(msg)
            return
        self.ui_call(lambda m=msg: self._set_step(1, "ok", m))

        # 2 mitmproxy
        # 8080 必须由「我们自己拉起的 mitmdump」提供。以前这里只要端口通就当已在运行，
        # 结果上次残留的 mitmdump / 别的软件占着 8080 时会被当成自己的代理，
        # 客户端请求打进那个进程就彻底没了反应（服务端一条 /dispatch 都收不到）。
        self.ui_call(lambda: self._set_step(2, "run", "正在检查 %d…" % PROXY_PORT))
        if not os.path.exists(CFG["mitmdump"]):
            self.ui_call(lambda: self._set_step(2, "fail", "找不到 mitmdump.exe"))
            stubmgr.restore(game, "启动失败自动还原")
            self._flow_end("加速代理组件缺失，已还原客户端")
            return
        _own = self.procs.get("mitmproxy")
        _own_alive = bool(_own and _own.poll() is None)
        if not _own_alive and port_open(PROXY_PORT):
            who = (port_owner(PROXY_PORT) or "未知进程")
            if "mitmdump" in who.lower() or "mitmproxy" in who.lower():
                # 上次自己留下的残留：清掉（老进程退出要时间，最多等 8 秒）
                self.log_line("清理上次残留的加速代理：%s" % who)
                self._kill_by_ports({PROXY_PORT}, "加速代理")
                _dl = time.time() + 8.0
                while time.time() < _dl and port_open(PROXY_PORT):
                    time.sleep(0.4)
            if port_open(PROXY_PORT):
                # 端口是固定的，不自动改；让用户关掉占用的程序
                self.ui_call(lambda: self._set_step(2, "fail", "%d 被占用" % PROXY_PORT))
                stubmgr.restore(game, "启动失败自动还原")
                self._flow_end("代理端口 %d 被「%s」占着，把它关掉再点一键启动"
                               "（Steam 也会占 8080，这版已经改用 18080）" % (PROXY_PORT, who))
                return
        self.ui_call(lambda: self._set_step(2, "run", "正在启动…"))
        p = self._popen("mitmproxy", [CFG["mitmdump"], "-p", str(PROXY_PORT),
                                      "--set", "confdir=" + CFG["mitm_confdir"],
                                      "-s", redirect_py()],
                        CFG["ofps_dir"])
        if not p or not wait_port(PROXY_PORT, 25):
            self.ui_call(lambda: self._set_step(2, "fail", "端口 %d 未就绪" % PROXY_PORT))
            stubmgr.restore(game, "启动失败自动还原")
            self._flow_end("加速代理没起来，已还原客户端")
            return
        # 起来后等一会儿确认它还活着（配置错、端口被抢都会让它秒退）
        time.sleep(1.0)
        if p.poll() is not None or not port_open(PROXY_PORT):
            self.ui_call(lambda: self._set_step(2, "fail", "mitmdump 启动后立即退出"))
            stubmgr.restore(game, "启动失败自动还原")
            self._flow_end("加速代理启动后立即退出，已还原客户端")
            return
        self.ui_call(lambda: self._set_step(2, "ok", "启动成功（%d 由本启动器提供）" % PROXY_PORT))

        # 3 系统代理
        self.ui_call(lambda: self._set_step(3, "run", "正在开启…"))
        try:
            proxy_snapshot()
            proxy_set(True, "127.0.0.1:%d" % PROXY_PORT)
            okp, srv = proxy_get()
            if not okp:
                raise RuntimeError("写入代理设置失败")
        except Exception as e:
            self.ui_call(lambda: self._set_step(3, "fail", str(e)))
            stubmgr.restore(game, "启动失败自动还原")
            self._flow_end("游戏代理开启失败，已还原客户端")
            return
        # 3.5 证书：客户端 HTTPS 要走 mitmproxy，系统不信任它的 CA 就会报「SDK登录校验失败」
        cok, cmsg = self._ensure_cert()
        self.log_line("证书：" + cmsg)
        self.ui_call(lambda: self._set_step(
            3, "ok" if cok else "fail",
            "已开启 127.0.0.1:%d · %s" % (PROXY_PORT, cmsg)))
        if not cok:
            fp = self._cert_path() or "mitm\\mitmproxy-ca-cert.cer"
            self.log_line("证书没装上！客户端会报「SDK登录校验失败 服务器连接失败」。")
            self.log_line("手动安装：双击 %s → 安装证书 → 当前用户 → 受信任的根证书颁发机构" % fp)
            stubmgr.restore(game, "证书未安装，已还原客户端")
            self._flow_end("证书未安装，已还原客户端 —— 按日志里那行手动装一次再启动")
            return

        # 4 启动游戏（倒计时 1.5 秒，好让启动动画收尾和游戏起来对得上）
        for n in (2, 1):
            self.ui_call(lambda n=n: self._set_step(4, "run", "%.1f 秒后启动游戏…" % (n * 0.75)))
            time.sleep(0.75)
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
            self.ui_call(self.start_auto_backup)
            self.after(1500, lambda: self.backup_now("启动", silent=True))
            self.ui_call(lambda: self._set_step(4, "ok", "已启动"))
            self._flow_end("全部就绪，游戏已启动")
        except Exception as e:
            self.ui_call(lambda: self._set_step(4, "fail", str(e)[:40]))
            stubmgr.restore(game, "启动失败自动还原")
            self._flow_end("游戏启动失败，已还原客户端")

    def _start_local_server(self):
        """起本地服务端（已在运行就直接返回）。返回 (ok, 说明)。"""
        if port_open(11033) and port_open(21000) and self._gm_alive():
            return True, "已在运行"
        else:
            _env = None
            _mode = (CFG.get("online") or {}).get("mode") or "solo"
            if _mode == "host":
                _ip = _first_ip((CFG.get("online") or {}).get("host_ip"))
                if _ip:
                    _gp = (CFG.get("online") or {}).get("host_gate_port") or "11033"
                    _env = {"OFPS_GATE_IP": _ip, "OFPS_GATE_PORT": str(_gp)}
                    if CFG.get("pkt_log"):
                        _env["OFPS_PKT_LOG"] = "1"
                    self.log_line("主机模式：gate 地址 = %s:%s" % (_ip, _gp))
            if PORTABLE:
                _cmd = [CFG["run_ofps"]]
            else:
                _cmd = [py_ofps(), CFG["run_ofps"]]
            p = self._popen("of-ps", _cmd, CFG["ofps_dir"], env=_env)
            if not p:
                return False, "服务端启动失败"
            if not (wait_port(21000, 40) and wait_port(11033, 10)):
                return False, "服务端没起来（端口未就绪，看下面日志）"
            return True, "启动成功"

    def restore_client(self):
        """一键还原客户端登录组件（要求所有进程都已停止）。"""
        running = any(p is not None and p.poll() is None for p in self.procs.values())
        if running:
            messagebox.showwarning("还有进程在跑", "请先点「一键停止」，把所有服务停下来再还原。")
            return
        game = self.var_game.get().strip() or CFG.get("game_exe", "")
        info = stubmgr.state(game)
        if not info.get("installed") and not info.get("has_journal"):
            messagebox.showinfo("无需还原", "客户端当前就是原件，没有需要还原的东西。")
            self.refresh_status()
            return
        if not messagebox.askyesno("确认还原", "将把客户端的 %s 换回官方原件，继续吗？" % stubmgr.NAME):
            return
        ok, msg = stubmgr.restore(game, "手动一键还原")
        self.log_line("一键还原：" + msg)
        (messagebox.showinfo if ok else messagebox.showerror)("还原" + ("完成" if ok else "失败"), msg)
        self.refresh_status()

    @staticmethod
    def _pids_listening(ports):
        """按端口找出正在 LISTENING 的 PID（用于兜底关闭非本实例启动的服务）。"""
        pids = set()
        try:
            out = subprocess.run(["netstat", "-ano"], capture_output=True, text=True,
                                 timeout=10, creationflags=CREATE_NO_WINDOW).stdout
        except Exception:
            return pids
        for line in out.splitlines():
            parts = line.split()
            if len(parts) < 5 or parts[0].upper() != "TCP":
                continue
            if "LISTENING" not in line.upper():
                continue
            local = parts[1]
            try:
                port = int(local.rsplit(":", 1)[1])
            except Exception:
                continue
            if port in ports:
                try:
                    pids.add(int(parts[-1]))
                except Exception:
                    pass
        return pids

    def _mitm_dir(self):
        d = os.path.dirname(CFG.get("mitmdump") or "")
        return os.path.normcase(os.path.abspath(d)) if d else ""

    def _kill_own_mitmdumps(self):
        """扫所有 mitmdump.exe，路径在我们 mitm 目录里的全杀掉（别人的 mitmproxy 不动）。"""
        mine = self._mitm_dir()
        if not mine:
            return 0
        ps = ("Get-CimInstance Win32_Process -Filter \"Name='mitmdump.exe'\" | "
              "ForEach-Object { $_.ProcessId.ToString() + '|' + $_.ExecutablePath }")
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                               capture_output=True, text=True, timeout=25,
                               creationflags=CREATE_NO_WINDOW)
        except Exception:
            return 0
        killed = 0
        for line in (r.stdout or "").splitlines():
            line = line.strip()
            if not line or "|" not in line:
                continue
            pid, _, path = line.partition("|")
            pid = pid.strip()
            path = os.path.normcase(os.path.abspath(path.strip())) if path.strip() else ""
            if not pid.isdigit() or not path.startswith(mine):
                continue
            try:
                subprocess.run(["taskkill", "/PID", pid, "/T", "/F"],
                               capture_output=True, creationflags=CREATE_NO_WINDOW)
                self.log_line("已清掉残留的加速代理 PID %s（%s）" % (pid, path))
                killed += 1
            except Exception:
                pass
        return killed

    def _local_proxy_port(self):
        """从系统代理里解析出 127.0.0.1:<port> / localhost:<port>，没有就返回 0。"""
        try:
            _en, srv = proxy_get()
        except Exception:
            return 0
        import re
        m = re.search(r"(127\.0\.0\.1|localhost)\s*:\s*(\d+)", str(srv or ""), re.I)
        return int(m.group(2)) if m else 0

    def _heal_stale_proxy(self):
        """开机先把「我们自己」留下的代理痕迹归零，再按固定端口重来。

        要处理三种残局：
          ① 系统代理指向本机某端口，那端口上还是我们上次留下的 mitmdump；
          ② 代理指向的端口没人监听了（进程已经死掉）；
          ③ 端口改过、名字对不上，端口杀不到 —— 直接按进程名+路径扫。
        """
        p = self._local_proxy_port()
        if p:
            who = (port_owner(p) or "").lower()
            if "mitmdump" in who or "mitmproxy" in who:
                self.log_line("系统代理还指着 %d，那上面是我们残留的加速代理，先清掉" % p)
                self._kill_by_ports({p}, "加速代理")
                _dl = time.time() + 6.0
                while time.time() < _dl and port_open(p):
                    time.sleep(0.3)
            if not port_open(p):
                try:
                    proxy_set(False)
                    self.log_line("已清理残留代理设置（%s 已无进程）" % ("127.0.0.1:%d" % p))
                except Exception:
                    pass
        # 不管代理设置指向哪，凡是我们目录下的 mitmdump 都清掉（端口可能被改过）
        self._kill_own_mitmdumps()

    @staticmethod
    def _proc_name(pid):
        """用 tasklist 取进程名，取不到返回空串。"""
        try:
            r = subprocess.run(["tasklist", "/FI", "PID eq %s" % pid, "/FO", "CSV", "/NH"],
                               capture_output=True, text=True,
                               encoding="mbcs", errors="replace",
                               creationflags=CREATE_NO_WINDOW)
            line = (r.stdout or "").strip().splitlines()
            if not line:
                return ""
            first = line[0]
            if not first.startswith('"'):
                return ""
            return first.split('","')[0].strip('"').lower()
        except Exception:
            return ""

    def _kill_by_ports(self, ports, label):
        """兜底：把占着这些端口的「我们自己的」进程关掉。

        2026-12-03：原来只看端口不看进程名，谁占着就杀谁（真有误杀风险）。
        现在先核对进程名，不在白名单里的只记日志、不动手。
        """
        me = os.getpid()
        pids = self._pids_listening(ports)
        pids.discard(me)
        killed = 0
        for pid in pids:
            name = self._proc_name(pid)
            if name and name not in self._KILLABLE:
                self.log_line("%s：端口被 PID %s（%s）占着，不是我们的进程，跳过"
                              % (label, pid, name))
                continue
            try:
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                               capture_output=True, creationflags=CREATE_NO_WINDOW)
                self.log_line("%s：按端口兜底关闭 PID %s（%s）" % (label, pid, name or "?"))
                killed += 1
            except Exception as ex:
                self.log_line("%s：兜底关闭 PID %s 失败 %r" % (label, pid, ex))
        return killed

    def stop_all(self):
        """按顺序停：游戏 → 代理 → 服务端 → 还原客户端登录组件。

        2026-12-04：四步各自包 try/except。之前任何一步抛异常都会直接跳出函数，
        表现为「停止卡在某一步」——代理没还原、后面三步也没跑。
        """
        self.backup_now("关闭", silent=True, quiet=True)
        for i in range(4):
            self.ui_call(lambda i=i: self._set_stop_step(i, "wait", ""))
        failed = []

        def kill(name):
            p = self.procs.get(name)
            if p is None:
                return True
            try:
                if p.poll() is not None:
                    return True
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"],
                               capture_output=True, creationflags=CREATE_NO_WINDOW)
                return True
            except Exception as ex:
                failed.append("%s:%r" % (name, ex))
                return False

        def run_step(idx, run_text, ok_text, fn):
            self.ui_call(lambda: self._set_stop_step(idx, "run", run_text))
            try:
                note = fn() or ""
            except Exception as ex:
                import traceback
                tb = traceback.format_exc()
                self.log_line("停止第 %d 步（%s）出错：%r" % (idx + 1, run_text, ex))
                for line in tb.strip().splitlines()[-6:]:
                    self.log_line("    " + line)
                failed.append("%s:%r" % (run_text, ex))
                self.ui_call(lambda: self._set_stop_step(idx, "fail", (str(ex) or "失败")[:60]))
                return False
            self.ui_call(lambda: self._set_stop_step(idx, "ok", note or ok_text))
            return True

        # 1 关闭游戏
        run_step(0, "正在关闭…", "已关闭", lambda: (kill("game"), "")[1])

        # 2 关闭代理
        def _stop_proxy():
            kill("mitmproxy")
            self._kill_by_ports({PROXY_PORT}, "加速代理")
            try:
                proxy_restore()
                return "已关闭，系统代理已还原"
            except Exception as ex:
                failed.append("proxy:%r" % (ex,))
                return "已关闭（代理还原失败：%r）" % (ex,)

        run_step(1, "正在关闭…", "已关闭", _stop_proxy)

        # 3 关闭本地服务端
        def _stop_server():
            kill("of-ps")
            self._kill_by_ports({11033, 21000}, "本地服务端")
            return "已关闭"

        run_step(2, "正在关闭…", "已关闭", _stop_server)

        # 4 还原登录组件
        def _restore_stub():
            game = self.var_game.get().strip() or CFG.get("game_exe", "")
            ok, msg = stubmgr.restore(game, "一键停止")
            self.log_line("还原登录组件：" + msg)
            if not ok:
                raise RuntimeError(msg)
            return "已还原原件"

        run_step(3, "正在还原原件…", "已还原原件", _restore_stub)

        # 无论前面成败，代理都要还原（否则系统代理会一直指向已经死掉的端口）
        try:
            proxy_restore()
        except Exception as ex:
            failed.append("proxy-final:%r" % (ex,))

        try:
            self.stop_auto_backup()
        except Exception:
            pass

        msg2 = "已停止本地服务端与加速代理，系统代理已关闭"
        if failed:
            msg2 += "；失败：" + "、".join(failed)
        self.log_line(msg2)
        # 停止后无条件复位：否则「一键启动」会一直灰着
        self.busy = False
        self.ui_call(lambda: self.btn_start.config(state="normal"))
        self.after(800, self.refresh_status)

    def _gm_alive(self):
        try:
            import urllib.request
            with urlopen_local("http://127.0.0.1:%d/accounts" % GM_PORT, timeout=4) as r:
                return r.status == 200
        except Exception:
            return False

    def _cert_path(self):
        cands = [
            os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "mitmproxy-ca-cert.cer"),
            os.path.join(ASSETS_DIR, "mitmproxy-ca-cert.cer"),
            os.path.join(getattr(sys, "_MEIPASS", "") or "", "mitmproxy-ca-cert.cer"),
            os.path.join(CFG.get("mitm_confdir") or "", "mitmproxy-ca-cert.cer"),
            os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "mitm", "mitmproxy-ca-cert.cer"),
        ]
        for c in cands:
            if c and os.path.exists(c):
                return c
        return None

    def _cert_installed(self):
        """查受信任的根里有没有 mitmproxy 的 CA。

        用户存储和本机存储都要查：手动双击 .cer 导入时，向导常把它放进「本机 →
        受信任的根」，只查 -user 会误判成没装（2026-12-01 朋友那台就是这么报的）。
        """
        for args in (["certutil", "-user", "-store", "Root"],
                     ["certutil", "-store", "Root"]):
            try:
                r = subprocess.run(args, capture_output=True, text=True, timeout=25,
                                   creationflags=CREATE_NO_WINDOW)
                if "mitmproxy" in ((r.stdout or "") + (r.stderr or "")).lower():
                    return True
            except Exception:
                continue
        return False

    def _ensure_cert(self):
        """确保系统信任 mitmproxy 的 CA：已装就跳过，没装才装。不需要管理员权限。"""
        if self._cert_installed():
            return True, "证书已就绪"
        ok, msg = self._install_cert()
        if ok:
            return True, "证书已安装"
        return False, str(msg)[:60]

    def _install_cert(self):
        fp = self._cert_path()
        if not fp:
            return False, "找不到 mitmproxy-ca-cert.cer（把它放到启动器 exe 同目录）"
        try:
            r = subprocess.run(["certutil", "-addstore", "-f", "-user", "Root", fp],
                               capture_output=True, text=True, timeout=30,
                               creationflags=CREATE_NO_WINDOW)
            if r.returncode == 0:
                return True, "证书已装到「当前用户 → 受信任的根」"
            return False, (r.stdout or r.stderr or "")[-160:]
        except Exception as e:
            return False, repr(e)

