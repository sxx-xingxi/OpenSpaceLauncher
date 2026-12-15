from ui.common import *
from ui.start import StartMixin
from ui.online import OnlineMixin
from ui.account import AccountMixin
from ui.items import ItemsMixin
from ui.mail import MailMixin
from ui.capture import CaptureMixin
from ui.diag import DiagMixin

class App(StartMixin, OnlineMixin, AccountMixin, ItemsMixin, MailMixin, CaptureMixin, DiagMixin, tk.Tk):

    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("900x680")
        self.minsize(860, 620)
        self.q = queue.Queue()
        self.ui_q = queue.Queue()   # 后台线程 -> 主线程 的 UI 回调
        self.job = Job()
        self._backup_on = False
        self.procs = {}
        self.busy = False
        self._build()
        self._apply_icon()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(150, self._drain)
        try:
            ok, msg = stubmgr.auto_heal()
            if not ok:
                messagebox.showerror("客户端还原失败", msg)
            elif "无需" not in msg:
                self.log_line("启动检查：" + msg)
        except Exception as e:
            self.log_line("启动检查失败：%r" % (e,))
        self.refresh_status()
        self._heal_stale_proxy()
        self.after(120, self.load_boot_accounts)   # 启动时自动刷一次，别让人手动点「刷新」
        self._tick_auto()
        self.run_selfcheck()
        self.log_line("[启动] 启动器就绪，日志写入 %s" % launcher_log_path())

    def _build(self):
        st = ttk.Style(self)
        try:
            st.theme_use("vista")
        except Exception:
            pass
        st.configure("Big.TButton", padding=(16, 10), font=FONT_BODY)
        st.configure("H1.TLabel", font=FONT_TITLE)
        st.configure("Step.TLabel", font=FONT_BODY)
        st.configure("Mono.TLabel", font=FONT_MONO)

        top = ttk.Frame(self, padding=(14, 10, 14, 0))
        top.pack(fill="x")
        ttk.Label(top, text=APP_NAME, style="H1.TLabel").pack(side="left")
        self.status_lbl = ttk.Label(top, text="", style="Mono.TLabel")
        self.status_lbl.pack(side="right")

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=14, pady=(8, 0))
        self._page_start(nb)
        self._page_save(nb)
        self._page_gm(nb)
        self._page_mail(nb)
        self._page_online(nb)
        self._page_backup(nb)

        bottom = ttk.Frame(self, padding=(14, 6, 14, 10))
        bottom.pack(fill="x")
        bar = ttk.Frame(bottom)
        bar.pack(fill="x")
        ttk.Label(bar, text="详情日志").pack(side="left")
        ttk.Button(bar, text="清空", command=lambda: self.log.delete("1.0", "end")).pack(side="right")
        self.log = tk.Text(bottom, height=7, wrap="none", font=FONT_MONO,
                           bg=C_BG_DARK, fg=C_LINE, insertbackground=C_LINE)
        self.log.pack(fill="x", pady=(4, 0))

    def _flow_end(self, msg):
        self.busy = False
        self.ui_call(lambda: self.btn_start.config(state="normal"))
        self.ui_call(lambda: self.lbl_state.config(text=msg))
        self.ui_call(self.refresh_status)

    _KILLABLE = ("mitmdump.exe", "python.exe", "pythonw.exe",
                 "ofps-server.exe", "ofps_server.exe")

    def _on_close(self):
        """关窗口：有服务在跑就先停；有未还原标记就还原，然后退出。"""
        running = any(p is not None and p.poll() is None for p in self.procs.values())
        if running:
            ans = messagebox.askyesno(
                "还在运行",
                "本地服务端/代理还在运行。\n要「停机并退出」吗？（会关闭游戏与代理，并还原客户端原件）")
            if not ans:
                return
            self.stop_all()
            time.sleep(1.2)
        else:
            game = self.var_game.get().strip() or CFG.get("game_exe", "")
            ok, msg = stubmgr.restore(game, "关闭启动器")
            if not ok:
                messagebox.showerror("还原失败", msg)
                return
        try:
            self.job.close()
        except Exception:
            pass
        self.destroy()

    def _gm_post(self, path, payload, timeout=8):
        import urllib.request
        req = urllib.request.Request(
            "http://127.0.0.1:%d%s" % (GM_PORT, path),
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen_local(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            # 4xx/5xx 也带 JSON body（例如 409 用户名已存在），要交给调用方判断
            body = e.read().decode("utf-8", "replace")
            try:
                data = json.loads(body)
            except Exception:
                data = {"ok": False, "error": "HTTP %s %s" % (e.code, body[:120])}
            data.setdefault("ok", False)
            data["http_code"] = e.code
            return data
        except Exception as e:      # URLError / socket.timeout / 连接被拒 等
            return {"ok": False, "error": "本地服务端未开启，请开启后再创建新账号"}

    def _tick_auto(self):
        """每秒自动刷新：状态栏每次都刷，账号列表只在数据变化时重建。"""
        try:
            def work():
                srv = port_open(11033) and port_open(21000)
                mitm = port_open(PROXY_PORT)
                en, server = proxy_get()
                game = self._game_running()
                on = port_open(GM_PORT)          # 探测放后台，别卡主线程
                self.ui_call(lambda: self._apply_status(srv, mitm, en, server, game))
                self.load_account_tree(force_http=on, silent=True)
                self.load_boot_accounts(force_http=on, silent=True)
            threading.Thread(target=work, daemon=True).start()
        except Exception:
            pass
        finally:
            try:
                if self.winfo_exists():
                    self._tick_job = self.after(1000, self._tick_auto)
            except Exception:
                pass

    def _safe(self, fn):
        """按钮包装：异常一律弹窗，避免窗口程序里静默失败。"""
        def run():
            try:
                fn()
            except Exception as e:
                import traceback
                traceback.print_exc()
                try:
                    self.log_line("操作出错：%r" % (e,))
                except Exception:
                    pass
                messagebox.showerror("出错了", "%s\n\n%s" % (e, traceback.format_exc()[-600:]))
        return run

    def _page_backup(self, nb):
        f = ttk.Frame(nb, padding=16)
        nb.add(f, text="  备份  ")
        ttk.Label(f, text="每 30 分钟自动备份一次，保留最近 %d 份。" % BACKUP_KEEP,
                  foreground="#666").pack(anchor="w")

        row = ttk.Frame(f)
        row.pack(fill="x", pady=10)
        ttk.Button(row, text="立即备份", style="Big.TButton",
                   command=lambda: self.backup_now("手动")).pack(side="left")
        ttk.Button(row, text="刷新列表", command=self.refresh_backups).pack(side="left", padx=8)
        ttk.Button(row, text="恢复选中", command=self.restore_selected).pack(side="left")

        self.lbl_lastbk = ttk.Label(f, text="自动备份：未开始")
        self.lbl_lastbk.pack(anchor="w")

        lf = ttk.Frame(f)
        lf.pack(fill="both", expand=True, pady=8)
        sb = ttk.Scrollbar(lf)
        sb.pack(side="right", fill="y")
        self.lb_bk = tk.Listbox(lf, yscrollcommand=sb.set)
        self.lb_bk.pack(side="left", fill="both", expand=True)
        sb.config(command=self.lb_bk.yview)

        ttk.Label(f, text="恢复会把当前 player.db 覆盖成选中的那份，并顺手把旧的那份存成 .before-restore。",
                  foreground=C_WARN_DARK, wraplength=760, justify="left").pack(anchor="w")
        self.refresh_backups()

    def _bk_files(self):
        try:
            names = [n for n in os.listdir(BACKUP_DIR) if n.startswith("player_") and n.endswith(".db")]
        except Exception:
            return []
        names.sort(reverse=True)
        return names

    def refresh_backups(self):
        if not hasattr(self, "lb_bk"):
            return
        self.lb_bk.delete(0, "end")
        for n in self._bk_files():
            try:
                kb = os.path.getsize(os.path.join(BACKUP_DIR, n)) // 1024
            except Exception:
                kb = 0
            self.lb_bk.insert("end", "  %s   %d KB" % (n, kb))
        if not self.lb_bk.size():
            self.lb_bk.insert("end", "  （还没有备份）")

    def backup_now(self, reason="", silent=False, quiet=False):
        db = CFG.get("db_path") or default_db_path()
        if not os.path.exists(db):
            if not silent:
                messagebox.showwarning("没有存档", "找不到 player.db：%s" % db)
            return
        # 先让服务端把内存数据落盘
        if port_open(GM_PORT):
            try:
                import urllib.request
                req = urllib.request.Request(
                    "http://127.0.0.1:%d/gm" % GM_PORT,
                    data=json.dumps({"cmd": "save"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"})
                with urlopen_local(req, timeout=15) as r:
                    r.read()
                time.sleep(0.8)
            except Exception as ex:
                self.log_line("备份前 save 失败（继续照抄文件）：%r" % (ex,))
        try:
            os.makedirs(BACKUP_DIR, exist_ok=True)
            name = "player_%s.db" % time.strftime("%Y%m%d-%H%M%S")
            shutil.copy2(db, os.path.join(BACKUP_DIR, name))
            self.log_line("已备份（%s）→ %s" % (reason or "手动", name))
        except Exception as ex:
            self.log_line("备份失败：%r" % (ex,))
            return
        for old in self._bk_files()[BACKUP_KEEP:]:
            try:
                os.remove(os.path.join(BACKUP_DIR, old))
            except Exception:
                pass
        self.refresh_backups()
        if not silent:
            self.lbl_lastbk.config(text="上次备份：%s" % time.strftime("%H:%M:%S"))

    def _auto_backup_tick(self):
        if not self._backup_on:
            return
        try:
            self.backup_now(silent=True)
            self.lbl_lastbk.config(text="上次自动备份：%s" % time.strftime("%H:%M:%S"))
        except Exception as ex:
            self.log_line("自动备份出错：%r" % (ex,))
        self.after(BACKUP_EVERY_MS, self._auto_backup_tick)

    def start_auto_backup(self):
        if self._backup_on:
            return
        self._backup_on = True
        self.lbl_lastbk.config(text="自动备份：每 30 分钟一次")
        self.after(3000, self._auto_backup_tick)

    def stop_auto_backup(self):
        self._backup_on = False
        try:
            self.lbl_lastbk.config(text="自动备份：已停止")
        except Exception:
            pass

    def restore_selected(self):
        sel = self.lb_bk.curselection()
        if not sel:
            messagebox.showinfo("选一个", "先在列表里选一份备份。")
            return
        name = self._bk_files()[sel[0]] if sel[0] < len(self._bk_files()) else None
        if not name:
            return
        if not messagebox.askyesno("确认恢复", "用 %s 覆盖当前存档？" % name):
            return
        db = CFG.get("db_path") or default_db_path()
        running = port_open(GM_PORT) or port_open(11033)
        if running:
            messagebox.showinfo("先停服务端", "恢复前请先点「一键停止」。")
            return
        try:
            if os.path.exists(db):
                shutil.copy2(db, db + ".before-restore")
            shutil.copy2(os.path.join(BACKUP_DIR, name), db)
            self.log_line("已恢复 → %s（原文件存为 player.db.before-restore）" % name)
            messagebox.showinfo("好了", "恢复完成，点「一键启动」重新开服。")
        except Exception as ex:
            self.log_line("恢复失败：%r" % (ex,))
            messagebox.showerror("恢复失败", repr(ex))

    def _apply_icon(self):
        """设置窗口/任务栏图标（单一版本，不跟随主题）。"""
        try:
            p = icon_path() or blank_icon_path()
            if p:
                self.iconbitmap(p)
        except Exception as e:
            try:
                self.log_line("[图标] 设置失败：%r" % (e,))
            except Exception:
                pass

    def ui_call(self, fn):
        """线程安全地把 fn 丢回主线程执行（Tk 的 after 不能跨线程用）。"""
        try:
            self.ui_q.put(fn)
        except Exception:
            pass

    def log_line(self, text):
        self.q.put(text)
        try:
            log_append(text)
        except Exception:
            pass

    def _drain(self):
        try:
            while True:
                t = self.q.get_nowait()
                self.log.insert("end", t if str(t).endswith("\n") else str(t) + "\n")
                self.log.see("end")
        except queue.Empty:
            pass
        try:
            while True:
                fn = self.ui_q.get_nowait()
                try:
                    fn()
                except Exception as ex:
                    try:
                        self.log.insert("end", "[UI] 回调失败：%r\n" % (ex,))
                        self.log.see("end")
                    except Exception:
                        pass
        except queue.Empty:
            pass
        self.after(150, self._drain)

    def _popen(self, name, args, cwd=None, env=None):
        self.log_line("> " + " ".join(str(a) for a in args))
        e = dict(os.environ)
        e["PYTHONIOENCODING"] = "utf-8"
        e["OFPS_HEADLESS"] = "1"   # 子进程都没有控制台，别让它起命令行线程
        if env:
            e.update(env)
        try:
            p = subprocess.Popen(args, cwd=cwd or ROOT, env=e,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 text=True, encoding="utf-8", errors="replace",
                                 creationflags=CREATE_NO_WINDOW)
        except Exception as ex:
            self.log_line("启动失败：%r" % (ex,))
            return None
        self.job.add(p)          # 关键：父进程退出时系统连带杀掉
        self.procs[name] = p

        # 同时落一份文件日志：exe 捕获的是管道，出问题要能翻
        try:
            os.makedirs(CFG_LOG_DIR, exist_ok=True)
            logf = open(os.path.join(CFG_LOG_DIR, "%s_%s.log" % (
                name, time.strftime("%Y%m%d-%H%M%S"))), "w", encoding="utf-8")
        except Exception:
            logf = None

        def pump():
            try:
                for line in p.stdout:
                    t = line.rstrip()
                    self.log_line(t)
                    if logf:
                        try:
                            logf.write(t + "\n")
                            logf.flush()
                        except Exception:
                            pass
            except Exception:
                pass
            finally:
                if logf:
                    try:
                        logf.close()
                    except Exception:
                        pass
            p.wait()
            self.log_line("[%s] 已退出" % name)

        threading.Thread(target=pump, daemon=True).start()
        return p

    def refresh_status(self):
        try:
            self.load_boot_accounts()
        except Exception:
            pass
        # 顺带把账号页的列表也刷一遍（原来那颗「刷新列表」按钮已删）
        try:
            self.load_account_tree(force_http=port_open(GM_PORT))
        except Exception:
            pass
        def work():
            srv = port_open(11033) and port_open(21000)
            mitm = port_open(PROXY_PORT)
            en, server = proxy_get()
            game = self._game_running()
            self.ui_call(lambda: self._apply_status(srv, mitm, en, server, game))
        threading.Thread(target=work, daemon=True).start()

    def _game_running(self):
        try:
            out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq launcher.exe"],
                                 capture_output=True, text=True, timeout=10,
                                 creationflags=CREATE_NO_WINDOW)
            return "launcher.exe" in (out.stdout or "").lower()
        except Exception:
            return False

    def _apply_status(self, srv, mitm, en, server, game):
        try:
            info = stubmgr.state(self.var_game.get().strip() or CFG.get("game_exe", ""))
            if info.get("installed"):
                cli = "登录组件 已替换"
            elif info.get("has_journal"):
                cli = "登录组件 待还原"
            else:
                cli = "登录组件 原件"
        except Exception:
            cli = "登录组件 ?"
        self.status_lbl.config(
            text="服务端 %s · 代理 %s · 游戏 %s · %s" %
                 ("✓" if srv else "✗", "✓" if en else "✗", "运行中" if game else "未运行", cli))

    def gm(self, cmd):
        cmd = (cmd or "").strip()
        if not cmd:
            return
        if not port_open(GM_PORT):
            messagebox.showwarning("服务端没运行", "道具接口在 %d，先点「一键启动」。" % GM_PORT)
            return

        def work():
            import urllib.request
            data = json.dumps({"cmd": cmd}).encode("utf-8")
            req = urllib.request.Request("http://127.0.0.1:%d/gm" % GM_PORT, data=data,
                                         headers={"Content-Type": "application/json"})
            try:
                with urlopen_local(req, timeout=20) as r:
                    self.log_line("GM `%s` → %s" % (cmd, r.read().decode("utf-8", "replace")))
            except Exception as ex:
                self.log_line("GM `%s` 失败：%r" % (cmd, ex))
        threading.Thread(target=work, daemon=True).start()

    def _cur_uid(self):
        lab = self.var_acct.get().strip()
        uid = (getattr(self, "_acct_map", {}) or {}).get(lab)
        if not uid:
            messagebox.showwarning("先选账号", "先在「发给账号」里选一个号。")
        return uid

    def _online_players(self):
        """问服务端当前在线的是谁；拿不到就返回空列表。"""
        try:
            with urlopen_local("http://127.0.0.1:%d/session" % GM_PORT, timeout=5) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
            return data.get("online") or []
        except Exception:
            return []

    FIREWORKS = [
        ("烟火大会 01", 10000), ("烟火大会 02", 10001), ("烟火大会 03", 10002),
        ("烟火大会 04", 10003), ("烟火大会 05", 10004), ("烟火大会 06", 10005),
        ("马年", 10006), ("周年庆", 10007),
    ]


if PORTABLE:
    ROOT = EXE_DIR


if __name__ == "__main__":
    mutex = acquire_single_instance()
    if mutex is None:
        # 已经有一份在跑：把它的窗口提到前台，再提示一句
        try:
            hwnd = k32.FindWindowW(None, APP_NAME)
            if hwnd:
                k32.ShowWindow(hwnd, 9)          # SW_RESTORE
                k32.SetForegroundWindow(hwnd)
        except Exception:
            pass
        tmp = tk.Tk()
        tmp.withdraw()
        messagebox.showinfo(APP_NAME, "启动器已经在运行了。")
        tmp.destroy()
        sys.exit(0)
    app = App()
    app.log_line("项目目录：" + ROOT)
    try:
        app.mainloop()
    finally:
        # Job 句柄一关，所有子进程被系统杀掉
        try:
            proxy_restore()
        except Exception:
            pass
