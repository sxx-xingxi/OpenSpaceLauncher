"""account 页相关方法（由 tools/split_now.py 机械搬移）。"""

from .common import *


class AccountMixin:
    def _page_save(self, nb):
        """账号管理：看现有账号、建新号（可设等级和初始资源）、删号、改密码。"""
        f = ttk.Frame(nb, padding=12)
        nb.add(f, text="  账号  ")

        wrap = ttk.Frame(f)
        wrap.pack(fill="both", expand=True, pady=8)
        sb = ttk.Scrollbar(wrap)
        sb.pack(side="right", fill="y")
        cols = ("uid", "pname", "level", "chars")
        self.tv_acct = ttk.Treeview(wrap, columns=cols, yscrollcommand=sb.set, height=10)
        self.tv_acct.heading("#0", text="用户名")
        self.tv_acct.heading("uid", text="UID")
        self.tv_acct.heading("pname", text="角色名")
        self.tv_acct.heading("level", text="等级")
        self.tv_acct.heading("chars", text="角色数")
        self.tv_acct.column("#0", width=200)
        for c, w in (("uid", 100), ("pname", 160), ("level", 80), ("chars", 80)):
            self.tv_acct.column(c, width=w, anchor="center")
        self.tv_acct.pack(side="left", fill="both", expand=True)
        sb.config(command=self.tv_acct.yview)

        btns = ttk.Frame(f)
        btns.pack(fill="x")
        ttk.Button(btns, text="新建账号…", style="Big.TButton",
                   command=self._new_account_dialog).pack(side="left")
        ttk.Button(btns, text="编辑选中…", command=self._edit_account_dialog).pack(side="left", padx=8)
        ttk.Button(btns, text="删除选中", command=self._delete_account).pack(side="left")
        ttk.Button(btns, text="发初始资源", command=self._grant_starter).pack(side="left", padx=8)
        ttk.Button(btns, text="导出…", command=self._safe(self.export_selected)).pack(side="left", padx=(8, 0))
        ttk.Button(btns, text="导入…", command=self._safe(self.import_pack_dialog)).pack(side="left", padx=8)
        ttk.Button(btns, text="刷新", command=self._safe(self.refresh_accounts)).pack(side="right")

        tpl_box = ttk.LabelFrame(f, text="模板")
        tpl_box.pack(fill="x", pady=(8, 0))
        ttk.Label(tpl_box, foreground=C_MUTED, justify="left",
                  text=("模板 = 一份存档快照。新建账号时可以直接复制它（角色、物品、任务进度全带上）。\n"
                        "选中上面某个账号，点「导出为模板…」就能把它的存档存成模板；名字和备注自己填。")).pack(
            anchor="w", padx=8, pady=(4, 2))
        self.lb_tpl = tk.Listbox(tpl_box, height=4, activestyle="none")
        self.lb_tpl.pack(fill="x", padx=8, pady=(2, 4))
        tb = ttk.Frame(tpl_box)
        tb.pack(fill="x", padx=8, pady=(0, 6))
        ttk.Button(tb, text="导出为模板…", command=self._safe(self._set_as_template)).pack(side="left")
        ttk.Button(tb, text="改名/备注…", command=self._safe(self._tpl_rename)).pack(side="left", padx=8)
        ttk.Button(tb, text="删除模板", command=self._safe(self._tpl_delete)).pack(side="left")
        ttk.Button(tb, text="打开模板目录", command=self._safe(self._open_tpl_dir)).pack(side="left", padx=8)
        self._refresh_tpl_box()

        self.load_account_tree()

    def load_account_tree(self, force_http=False, silent=False):
        def work():
            try:
                rows = None if force_http else accounts_from_db()
                if rows is None:
                    with urlopen_local("http://127.0.0.1:%d/accounts" % GM_PORT, timeout=6) as r:
                        data = json.loads(r.read().decode("utf-8", "replace"))
                    rows = data.get("accounts") or []
            except Exception as e:
                if silent:
                    return
                self.ui_call(lambda: self._fill_account_tree([], hint="本地服务端没在运行 —— 先回「启动」页点一键启动"))
                self.ui_call(lambda: self.log_line("账号列表读取失败（服务端没开？）：%s" % e))
                return
            fp = tuple((a.get("uid"), a.get("name"), a.get("level")) for a in rows)
            if silent and fp == getattr(self, "_acct_fp", None):
                return
            self._acct_fp = fp
            self.ui_call(lambda: self._fill_account_tree(rows))

        threading.Thread(target=work, daemon=True).start()

    def _fill_account_tree(self, rows, hint=None):
        tv = getattr(self, "tv_acct", None)
        if tv is None:
            return
        keep = None
        try:
            sel = tv.selection()
            if sel:
                vals = tv.item(sel[0], "values")
                keep = str(vals[0]) if vals else None
        except Exception:
            keep = None
        for i in tv.get_children():
            tv.delete(i)
        if not rows and hint:
            tv.insert("", "end", text=hint, values=("", "", "", ""))
            return
        for a in rows:
            iid = tv.insert("", "end", text=a.get("username") or "(未命名)",
                            values=(a.get("uid"), a.get("name") or "-", a.get("level"), a.get("chars")))
            if keep is not None and str(a.get("uid")) == keep:
                tv.selection_set(iid)
                tv.see(iid)
        self._acct_rows = rows

    def refresh_accounts(self):
        """重新拉一次账号列表：服务端在跑就读服务端（游戏内改的名字能同步），否则读本地库。"""
        on = port_open(GM_PORT)
        self.load_account_tree(force_http=on)
        self.load_boot_accounts(force_http=on)
        self.log_line("账号列表已刷新（%s）" % ("来自服务端" if on else "来自本地数据库，服务端没开"))
        messagebox.showinfo(
            "已刷新",
            "账号列表已重新读取（%s）。" % ("服务端在运行，游戏内改的名字会同步过来" if on else "服务端没在运行，读的是本地数据库"),
        )

    def _selected_uid(self):
        tv = getattr(self, "tv_acct", None)
        if tv is None:
            return None
        sel = tv.selection()
        if not sel:
            return None
        vals = tv.item(sel[0], "values")
        try:
            return int(vals[0])
        except Exception:
            return None

    def export_selected(self):
        """把选中的账号导出成 zip（要求服务端已停止）。"""
        uid = self._selected_uid()
        if not uid:
            messagebox.showwarning("先选一个账号", "在列表里选中一行再点「导出选中」。")
            return
        if any(p is not None and p.poll() is None for p in self.procs.values()):
            messagebox.showwarning("先停服务端", "服务端还在跑，导出的会是旧数据。\n请先点「一键停止」再导出。")
            return
        import accountpack
        out_dir = os.path.join(ROOT, "存档", "账号导出")
        ok, res = accountpack.export_account(CFG["ofps_dir"], uid, out_dir)
        if ok:
            self.log_line("已导出账号：%s" % res)
            if messagebox.askyesno("导出完成", "已导出到：\n%s\n\n现在打开所在文件夹吗？" % res):
                try:
                    subprocess.Popen(["explorer", "/select,", res])
                except Exception:
                    pass
        else:
            messagebox.showerror("导出失败", str(res))

    def import_pack_dialog(self):
        """选一个 zip 导入，问是新建还是覆盖。"""
        if any(p is not None and p.poll() is None for p in self.procs.values()):
            messagebox.showwarning("先停服务端", "服务端还在跑，导入会被内存里的数据覆盖。\n请先点「一键停止」再导入。")
            return
        start = os.path.join(ROOT, "存档", "账号导出")
        p = filedialog.askopenfilename(title="选择账号压缩包", initialdir=start,
                                       filetypes=[("账号压缩包", "*.zip")])
        if not p:
            return
        import accountpack
        try:
            m, _d = accountpack.read_pack(p)
        except Exception as e:
            messagebox.showerror("压缩包有问题", str(e))
            return
        info = "包内账号：%s（uid %s，等级 %s）\n导出时间：%s\n\n" % (
            m.get("name") or "未命名", m.get("uid"), m.get("level"), m.get("exported_at"))
        ans = messagebox.askyesnocancel(
            "导入方式",
            info + "选「是」→ 导入成新账号（自动分配 uid）\n选「否」→ 覆盖现有账号（再选目标）")
        if ans is None:
            return
        target = None
        overwrite = False
        if ans is False:
            target = self._selected_uid()
            if not target:
                messagebox.showwarning("先选目标账号", "请先在列表里选中要被覆盖的那个账号，再点导入。")
                return
            if not messagebox.askyesno("确认覆盖", "会用压缩包里的数据完全覆盖 uid=%s。\n"
                                                   "建议先把它导出备份一次。继续吗？" % target):
                return
            overwrite = True
        ok, msg = accountpack.import_account(CFG["ofps_dir"], p, target_uid=target, overwrite=overwrite)
        if ok:
            self.log_line("导入存档：" + msg)
            messagebox.showinfo("导入完成", msg)
            self.load_account_tree(force_http=False)
            self.load_accounts()
        else:
            messagebox.showerror("导入失败", msg)

    def _new_account_dialog(self):
        # 建号要走服务端的 /accounts/create，服务端没起来就没法建 —— 点按钮时就先检查
        if not self._gm_alive():
            messagebox.showwarning(
                "本地服务端没启动",
                "新建账号要用本地服务端。\n\n"
                "先回「启动」页点「一键启动」，等状态栏「服务端」变成 ✓，"
                "再回来点「新建账号…」。")
            return
        win = tk.Toplevel(self)
        win.title("新建账号")
        win.transient(self)
        win.grab_set()
        pad = {"padx": 8, "pady": 5}

        ttk.Label(win, text="用户名（登录时用这个）").grid(row=0, column=0, sticky="e", **pad)
        var_user = tk.StringVar(value="")
        ttk.Entry(win, textvariable=var_user, width=28).grid(row=0, column=1, **pad)

        var_pw = tk.StringVar(value="".join(random.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(8)))

        ttk.Label(win, text="角色名（不填就用用户名）").grid(row=1, column=0, sticky="e", **pad)
        var_name = tk.StringVar(value="")
        ttk.Entry(win, textvariable=var_name, width=28).grid(row=1, column=1, **pad)

        ttk.Label(win, text="uid（可不填，自动分配）").grid(row=2, column=0, sticky="e", **pad)
        var_uid = tk.StringVar(value="")
        ttk.Entry(win, textvariable=var_uid, width=16).grid(row=2, column=1, sticky="w", **pad)

        var_fresh = tk.BooleanVar(value=False)
        ttk.Label(win, text="账号档位").grid(row=3, column=0, sticky="e", **pad)
        chk_fresh = ttk.Checkbutton(win, text="全新号（1 级开局，从新手教程开始）",
                                    variable=var_fresh)
        chk_fresh.grid(row=3, column=1, sticky="w", **pad)

        ttk.Label(win, text="存档内容").grid(row=4, column=0, sticky="e", **pad)
        _tpls = self._fetch_templates()
        _opts, self._tpl_map = ["不复制：10 级新号"], {}
        for t in _tpls:
            lab = "%s（%s%s）" % (t.get("name"), t.get("note") or "",
                                 ("，%s 行" % t.get("rows")) if t.get("rows") else "")
            _opts.append(lab)
            self._tpl_map[lab] = t.get("id")
        var_tpl = tk.StringVar(value=(_opts[1] if len(_opts) > 1 else _opts[0]))
        cb_tpl = ttk.Combobox(win, textvariable=var_tpl, width=34, state="readonly", values=_opts)
        cb_tpl.grid(row=4, column=1, sticky="w", **pad)

        ttk.Label(win, text="初始等级（只有「不复制」时生效）").grid(row=5, column=0, sticky="e", **pad)
        var_lv = tk.StringVar(value="10")
        sp_lv = ttk.Spinbox(win, from_=1, to=100, textvariable=var_lv, width=8)
        sp_lv.grid(row=5, column=1, sticky="w", **pad)

        ttk.Label(win, text=chr(10).join([
            "模板 = 把一份现成存档整个复制过来（角色、物品、任务进度都带上），只换 uid 和名字。",
            "不复制 = 建一个 10 级新号（经验 200、解锁 67 个功能）；工具在背包里，要到时装界面装备上才能用。",
            "模板从哪来：在「账号」页右键一个账号 →「把选中账号导出为模板…」，文件放在服务端目录的 templates 里。"]),
                  foreground=C_MUTED, justify="left").grid(
            row=6, column=0, columnspan=2, sticky="w", padx=8, pady=(0, 4))

        ttk.Label(win, text="初始资源（只有「不复制」时生效）").grid(row=7, column=0, sticky="e", **pad)
        var_pack = tk.StringVar(value="新手礼包（邮件发放）")
        cb_pack = ttk.Combobox(win, textvariable=var_pack, width=26, state="readonly",
                               values=["不发放", "新手礼包（邮件发放）", "自定义（下面填）"])
        cb_pack.grid(row=7, column=1, **pad)

        ttk.Label(win, text="自定义资源（物品ID:数量，逗号分隔）").grid(row=8, column=0, sticky="e", **pad)
        var_custom = tk.StringVar(value="")
        en_custom = ttk.Entry(win, textvariable=var_custom, width=28)
        en_custom.grid(row=8, column=1, **pad)

        msg = ttk.Label(win, text="", foreground=C_ERR)
        msg.grid(row=9, column=0, columnspan=2, **pad)

        def _sync_fresh(*_):
            on = bool(var_fresh.get())
            st = "disabled" if on else "readonly"
            cb_tpl.config(state=st)
            sp_lv.config(state="disabled" if on else "normal")
            cb_pack.config(state=st)
            en_custom.config(state="disabled" if on else "normal")
            if on:
                var_tpl.set("不复制：10 级新号")
                var_pack.set("不发放")
                var_custom.set("")
            hint.config(text=("全新号：1 级、0 经验、8 个教学任务，功能按解锁表走，首次登录落在「瓶中小径」。"
                              "\n勾上时模板、初始等级、初始资源都不生效（它们互相打架）。"
                              ) if on else "", foreground=C_OK_MID if on else C_MUTED)

        hint = ttk.Label(win, text="", foreground=C_MUTED, justify="left")
        hint.grid(row=10, column=0, columnspan=2, sticky="w", padx=8, pady=(0, 6))
        chk_fresh.config(command=_sync_fresh)
        _sync_fresh()

        def do_create():
            user = (var_user.get() or "").strip()
            if not user:
                msg.config(text="用户名不能为空")
                return
            items = []
            if var_pack.get() == "新手礼包（邮件发放）":
                items = [[119, 10000], [122, 5000], [6039, 100000], [10, 2000], [1, 5000]]
            elif var_pack.get().startswith("自定义"):
                try:
                    for part in (var_custom.get() or "").split(","):
                        if not part.strip():
                            continue
                        iid, num = part.split(":")
                        items.append([int(iid), int(num)])
                except Exception:
                    msg.config(text="自定义格式应为 物品ID:数量，例如 119:1000,10:200")
                    return
            if var_fresh.get():
                # 全新号: 不带模板、不带等级、不发礼包, 由服务端按 fresh 初始化
                payload_fresh = {"username": user, "password": var_pw.get() or "123456",
                                 "name": (var_name.get() or user)[:24],
                                 "fresh": True, "items": [], "template": False}
                _uid0 = (var_uid.get() or "").strip()
                if _uid0:
                    if not _uid0.isdigit():
                        msg.config(text="uid 只能是数字")
                        return
                    payload_fresh["uid"] = int(_uid0)
                btn_create.config(state="disabled")
                msg.config(text="正在创建…", foreground="#555")
                if not self._gm_alive():
                    msg.config(text="本地服务端未开启，请开启后再创建新账号", foreground=C_ERR)
                    btn_create.config(state="normal")
                    return

                def work_fresh(payload=payload_fresh):
                    try:
                        res = self._gm_post("/accounts/create", payload)
                    except Exception as e:
                        self.ui_call(lambda: (msg.config(text="失败：%s" % e, foreground=C_ERR),
                                               btn_create.config(state="normal")))
                        return

                    def done_f():
                        try:
                            self._after_create(res, user, var_pw.get(), win, msg, btn_create)
                        except Exception as ex:
                            msg.config(text="失败：%r" % (ex,), foreground=C_ERR)
                            btn_create.config(state="normal")
                    self.ui_call(done_f)

                threading.Thread(target=work_fresh, daemon=True).start()
                return

            _pick = var_tpl.get() or ""
            _tid = self._tpl_map.get(_pick)
            use_tpl = bool(_tid)
            payload = {"username": user, "password": var_pw.get() or "123456",
                       "name": (var_name.get() or user)[:24],
                       "level": int(var_lv.get() or 1),
                       "items": [] if use_tpl else items,
                       "template": use_tpl}
            if _tid:
                payload["template_id"] = _tid

            if use_tpl:
                # 模板存档自带全部内容，等级/邮件礼包都不再叠加
                payload.pop("level", None)
            _uid = (var_uid.get() or "").strip()
            if _uid:
                if not _uid.isdigit():
                    msg.config(text="uid 只能是数字")
                    return
                payload["uid"] = int(_uid)
            btn_create.config(state="disabled")
            msg.config(text="正在创建…", foreground="#555")

            if not self._gm_alive():
                msg.config(text="本地服务端未开启，请开启后再创建新账号", foreground=C_ERR)
                return

            def work():
                try:
                    res = self._gm_post("/accounts/create", payload)
                except Exception as e:
                    self.ui_call(lambda: (msg.config(text="失败：%s" % e, foreground=C_ERR),
                                           btn_create.config(state="normal")))
                    return
                def done():
                    try:
                        self._after_create(res, user, var_pw.get(), win, msg, btn_create)
                    except Exception as ex:
                        import traceback
                        traceback.print_exc()
                        self.log_line("建号回调异常：%r" % (ex,))
                        try:
                            msg.config(text="失败：%r" % (ex,), foreground=C_ERR)
                            btn_create.config(state="normal")
                        except Exception:
                            pass
                self.ui_call(done)

            threading.Thread(target=work, daemon=True).start()

        btn_create = ttk.Button(win, text="创建", style="Big.TButton", command=do_create)
        btn_create.grid(row=9, column=1, sticky="e", **pad)
        ttk.Button(win, text="取消", command=win.destroy).grid(row=9, column=0, sticky="w", **pad)

    def _after_create(self, res, user, pw, win, msg, btn):
        if not res.get("ok"):
            msg.config(text="创建失败：%s" % res.get("error"), foreground=C_ERR)
            btn.config(state="normal")
            return
        self.log_line("已创建账号 %s（uid %s，等级 %s）密码 %s" % (user, res.get("uid"), res.get("level"), pw))
        warn = res.get("warning")
        if warn:
            self.log_line("⚠ " + str(warn))
            messagebox.showwarning("账号已创建，但模板没复制成功",
                                   "账号建好了（uid %s），但模板存档没复制进去：\n\n%s\n\n"
                                   "这个号会是没有模板内容的空号。" % (res.get("uid"), warn))
        win.destroy()
        self.load_account_tree()
        self.load_accounts()

    def _edit_account_dialog(self):
        uid = self._selected_uid()
        if not uid:
            self.log_line("先在上面选中一个账号")
            return
        row = next((a for a in getattr(self, "_acct_rows", []) if int(a.get("uid", 0)) == uid), {})
        win = tk.Toplevel(self)
        win.title("编辑账号 %s" % uid)
        win.transient(self)
        win.grab_set()
        pad = {"padx": 8, "pady": 5}

        ttk.Label(win, text="用户名（不可改）").grid(row=0, column=0, sticky="e", **pad)
        ttk.Label(win, text=str(row.get("username") or "")).grid(row=0, column=1, sticky="w", **pad)

        ttk.Label(win, text="角色名").grid(row=1, column=0, sticky="e", **pad)
        var_name = tk.StringVar(value=str(row.get("name") or ""))
        ttk.Entry(win, textvariable=var_name, width=28).grid(row=1, column=1, **pad)

        ttk.Label(win, text="等级").grid(row=2, column=0, sticky="e", **pad)
        var_lv = tk.StringVar(value=str(row.get("level") or 1))
        ttk.Spinbox(win, from_=1, to=100, textvariable=var_lv, width=8).grid(row=2, column=1, sticky="w", **pad)

        msg = ttk.Label(win, text="", foreground=C_ERR)
        msg.grid(row=3, column=0, columnspan=2, **pad)

        def do_save():
            payload = {"uid": uid, "name": (var_name.get() or "").strip(),
                       "level": int(var_lv.get() or 1)}
            btn.config(state="disabled")
            msg.config(text="保存中…", foreground="#555")

            def work():
                try:
                    self._gm_post("/accounts/update", payload)
                except Exception as e:
                    self.ui_call(lambda: (msg.config(text="失败：%s" % e, foreground=C_ERR),
                                           btn.config(state="normal")))
                    return
                self.ui_call(lambda: (self.log_line("已更新账号 %s" % uid),
                                       win.destroy(), self.load_account_tree(), self.load_accounts()))

            threading.Thread(target=work, daemon=True).start()

        btn = ttk.Button(win, text="保存", style="Big.TButton", command=do_save)
        btn.grid(row=4, column=1, sticky="e", **pad)
        ttk.Button(win, text="取消", command=win.destroy).grid(row=4, column=0, sticky="w", **pad)

    def _change_password(self):
        uid = self._selected_uid()
        if not uid:
            self.log_line("先在上面选中一个账号")
            return
        new = simpledialog.askstring("改密码", "输入新的密码（本地不校验，留个自己能记住的即可）：", parent=self)
        if not new:
            return

        def work():
            try:
                self._gm_post("/accounts/password", {"uid": uid, "password": new})
                self.ui_call(lambda: self.log_line("账号 %s 密码已改为 %s" % (uid, new)))
            except Exception as e:
                self.ui_call(lambda: self.log_line("改密码失败：%s" % e))

        threading.Thread(target=work, daemon=True).start()

    def _tpl_dir_path(self):
        return os.path.join(CFG.get("ofps_dir") or "", "templates")

    def _fetch_templates(self):
        """优先问服务端要，服务端没开就自己扫目录。"""
        try:
            if port_open(GM_PORT):
                with urlopen_local("http://127.0.0.1:%d/templates" % GM_PORT, timeout=6) as r:
                    return json.loads(r.read().decode("utf-8", "replace")).get("templates") or []
        except Exception:
            pass
        # 服务端没开：自己读模板文件头（gzip+json），一样能显示表数/行数/备注
        out = []
        try:
            import gzip
            d = self._tpl_dir_path()
            for fn in sorted(os.listdir(d)):
                if not fn.lower().endswith(".json.gz"):
                    continue
                fp = os.path.join(d, fn)
                item = {"id": fn[:-len(".json.gz")], "name": fn[:-len(".json.gz")],
                        "note": "", "rows": 0, "tables": 0,
                        "size": os.path.getsize(fp), "mtime": os.path.getmtime(fp)}
                try:
                    with gzip.open(fp, "rb") as f:
                        raw = json.loads(f.read().decode("utf-8"))
                    tables = raw.get("tables") or {}
                    rows = sum(len(v.get("rows") or []) for v in tables.values())
                    rows += len((raw.get("players") or {}).get("rows") or [])
                    item["tables"] = len(tables)
                    item["rows"] = rows
                    item["name"] = raw.get("name") or item["name"]
                    item["note"] = raw.get("note") or ""
                    item["source_uid"] = raw.get("source_uid") or 0
                    item["created_at"] = raw.get("created_at") or ""
                except Exception:
                    pass
                out.append(item)
        except Exception:
            pass
        out.sort(key=lambda x: x.get("mtime") or 0, reverse=True)
        return out

    def _refresh_tpl_box(self):
        try:
            rows = self._fetch_templates()
        except Exception:
            rows = []
        self._tpl_rows = rows
        lb = getattr(self, "lb_tpl", None)
        if lb is None:
            return
        lb.delete(0, "end")
        for t in rows:
            kb = (t.get("size") or 0) / 1024.0
            lb.insert("end", "%-16s %-24s %s 表 / %s 行  %5.0f KB" % (
                t.get("name") or t.get("id"), (t.get("note") or "")[:22],
                t.get("tables") or 0, t.get("rows") or 0, kb))

    def _tpl_picked(self):
        lb = getattr(self, "lb_tpl", None)
        rows = getattr(self, "_tpl_rows", []) or []
        if lb is None:
            return None
        sel = lb.curselection()
        if not sel or sel[0] >= len(rows):
            return None
        return rows[sel[0]]

    def _open_tpl_dir(self):
        d = self._tpl_dir_path()
        try:
            os.makedirs(d, exist_ok=True)
            if not open_url(d):
                self.log_line("模板目录：" + d)
        except Exception as e:
            self.log_line("打开模板目录失败：%r" % e)

    def _set_as_template(self):
        """把选中账号导出成一个新模板，名字/备注自己填。"""
        uid = self._selected_uid()
        if not uid:
            self.log_line("先在上面账号列表里选中一个账号")
            return
        if not port_open(GM_PORT):
            messagebox.showwarning("服务端没开",
                                   "导出模板要本地服务端在跑。\n\n先回「启动」页点「一键启动」，再来导出。")
            return

        win = tk.Toplevel(self)
        win.title("导出为模板")
        win.transient(self)
        pad = {"padx": 8, "pady": 4}
        ttk.Label(win, text="模板名称").grid(row=0, column=0, sticky="e", **pad)
        var_name = tk.StringVar(value="模板-" + time.strftime("%m%d-%H%M"))
        ttk.Entry(win, textvariable=var_name, width=30).grid(row=0, column=1, **pad)
        ttk.Label(win, text="备注（可空）").grid(row=1, column=0, sticky="e", **pad)
        var_note = tk.StringVar(value="")
        ttk.Entry(win, textvariable=var_note, width=30).grid(row=1, column=1, **pad)
        ttk.Label(win, text="说明：把 uid %s 的存档完整复制一份（角色/物品/任务进度）。" % uid,
                  foreground=C_MUTED).grid(row=2, column=0, columnspan=2, sticky="w", **pad)
        msg = ttk.Label(win, text="", foreground=C_ERR)
        msg.grid(row=3, column=0, columnspan=2, **pad)

        def go():
            name = (var_name.get() or "").strip()
            if not name:
                msg.config(text="模板名称不能为空")
                return
            btn.config(state="disabled")
            msg.config(text="正在导出…")

            def work():
                try:
                    res = self._gm_post("/template/export",
                                        {"uid": int(uid), "name": name,
                                         "note": (var_note.get() or "").strip()}, timeout=300)

                    def done():
                        if res.get("ok"):
                            self.log_line("模板已导出：%s（%s 表 / %s 行）" % (
                                res.get("name"), res.get("tables"), res.get("rows")))
                            self._refresh_tpl_box()
                            win.destroy()
                            messagebox.showinfo("已导出模板",
                                                "模板「%s」已导出。\n\n%s 张表 / %s 行\n%s" % (
                                                    res.get("name"), res.get("tables"),
                                                    res.get("rows"), res.get("path") or ""))
                        else:
                            err = res.get("error") or res.get("msg") or "未知错误"
                            self.log_line("导出模板失败：%s" % err)
                            msg.config(text="失败：%s" % str(err)[:120])
                            btn.config(state="normal")

                    self.ui_call(done)
                except Exception as e:
                    def bad():
                        msg.config(text="失败：%r" % e)
                        btn.config(state="normal")
                    self.ui_call(bad)

            threading.Thread(target=work, daemon=True).start()

        btn = ttk.Button(win, text="导出", command=go)
        btn.grid(row=4, column=1, sticky="e", **pad)

    def _tpl_rename(self):
        t = self._tpl_picked()
        if not t:
            self.log_line("先在下面模板列表里选一个")
            return
        win = tk.Toplevel(self)
        win.title("改名 / 改备注")
        win.transient(self)
        pad = {"padx": 8, "pady": 4}
        ttk.Label(win, text="名称").grid(row=0, column=0, sticky="e", **pad)
        var_name = tk.StringVar(value=t.get("name") or t.get("id"))
        ttk.Entry(win, textvariable=var_name, width=30).grid(row=0, column=1, **pad)
        ttk.Label(win, text="备注").grid(row=1, column=0, sticky="e", **pad)
        var_note = tk.StringVar(value=t.get("note") or "")
        ttk.Entry(win, textvariable=var_note, width=30).grid(row=1, column=1, **pad)
        msg = ttk.Label(win, text="", foreground=C_ERR)
        msg.grid(row=2, column=0, columnspan=2, **pad)

        def go():
            res = self._gm_post("/template/rename",
                                {"id": t.get("id"), "name": (var_name.get() or "").strip(),
                                 "note": (var_note.get() or "").strip()}, timeout=60)
            if res.get("ok"):
                self.log_line("模板已改名：%s" % res.get("id"))
                self._refresh_tpl_box()
                win.destroy()
            else:
                msg.config(text="失败：%s" % str(res.get("error") or res.get("msg"))[:120])

        ttk.Button(win, text="保存", command=go).grid(row=3, column=1, sticky="e", **pad)

    def _tpl_delete(self):
        t = self._tpl_picked()
        if not t:
            self.log_line("先在下面模板列表里选一个")
            return
        if not messagebox.askyesno("删除模板",
                                   "删除模板「%s」？\n\n只删模板文件，不影响任何账号。"
                                   % (t.get("name") or t.get("id"))):
            return
        res = self._gm_post("/template/delete", {"id": t.get("id")}, timeout=30)
        if res.get("ok"):
            self.log_line("已删除模板 %s" % t.get("id"))
            self._refresh_tpl_box()
        else:
            messagebox.showerror("删除失败", str(res.get("error") or res.get("msg")))

    def _delete_account(self):
        uid = self._selected_uid()
        if not uid:
            self.log_line("先在上面选中一个账号")
            return
        if int(uid) == TEMPLATE_UID:
            messagebox.showwarning("这是模板账号",
                                   "uid %s 是「模板存档」的来源账号。\n\n"
                                   "删掉它以后新建账号就没法复制角色/物品了，所以这里不让删。\n"
                                   "如果确实要换模板，先新建一个满意的号，再告诉我改模板指向。" % uid)
            self.log_line("拒绝删除模板账号 %s" % uid)
            return

        if not messagebox.askyesno("确认删除", "删除账号 uid %s 及其全部存档？这个不能撤销（建议先备份）。" % uid):
            return

        if not port_open(GM_PORT):
            ok, msg = delete_account_local(uid)
            self.log_line(msg)
            if ok:
                self.load_account_tree()
                self.load_accounts()
            else:
                messagebox.showerror("删除失败", msg)
            return

        def work():
            try:
                self._gm_post("/accounts/delete", {"uid": uid})
                self.ui_call(lambda: (self.log_line("已删除账号 %s" % uid),
                                       self.load_account_tree(force_http=True), self.load_accounts()))
            except Exception as e:
                self.ui_call(lambda: (self.log_line("删除失败：%s" % e),
                                       messagebox.showerror("删除失败", "%s" % e)))

        threading.Thread(target=work, daemon=True).start()

    def _grant_starter(self):
        uid = self._selected_uid()
        if not uid:
            self.log_line("先在上面选中一个账号")
            return
        items = [[119, 10000], [122, 5000], [6039, 100000], [10, 2000], [1, 5000]]

        def work():
            try:
                res = self._gm_post("/mail", {"player": uid, "items": items,
                                              "title": "新手礼包", "content": "本地服务端发放"})
                self.ui_call(lambda: self.log_line(
                    "已发新手礼包给 uid %s（邮件号 %s，进游戏点领取）" % (uid, res.get("mail_id"))))
            except Exception as e:
                self.ui_call(lambda: self.log_line("发放失败：%s" % e))

        threading.Thread(target=work, daemon=True).start()

    def _write_stub_cfg(self, game, uid, uname):
        d = os.path.join(os.path.dirname(game), "launcher_Data", "Plugins", "Win", "PCSDK_release")
        try:
            os.makedirs(d, exist_ok=True)
            fp = os.path.join(d, "stub_config.json")
            with open(fp, "w", encoding="utf-8") as f:
                json.dump({"uid": str(uid), "username": uname}, f, ensure_ascii=False)
            self.log_line("启动账号：%s (uid %s)" % (uname, uid))
        except Exception as e:
            self.log_line("写登录配置失败：%r" % (e,))

    def _set_login_uid(self, uid):
        """把客户端缓存的登录账号改成指定 uid（下次启动直接以该账号进游戏）。"""
        try:
            import winreg
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\\Inutan\\开放空间", 0,
                               winreg.KEY_SET_VALUE | winreg.KEY_READ)
            for n in ("UILoginSystem_LastLoginAccount_h4193001032",
                      "SDKHandler_LastLoginSDKUID_h4095018131"):
                try:
                    winreg.SetValueEx(k, n, 0, winreg.REG_BINARY, str(uid).encode() + b"\x00")
                except FileNotFoundError:
                    pass
            winreg.CloseKey(k)
            self.log_line("已把客户端登录账号设为 uid %s" % uid)
        except Exception as e:
            self.log_line("写登录账号失败：%r" % (e,))

    def _boot_account(self):
        """当前要登录的账号：优先启动页下拉框，其次账号页选中行，最后第一个。

        选中「留空 → 自动新建账号」时返回 (0, "")，由启动流程去建号。
        """
        _cur = self.var_boot_acct.get() if hasattr(self, "var_boot_acct") else ""
        if _cur == AUTO_NEW_LABEL:
            CFG["boot_auto"] = True
            CFG.pop("boot_uid", None)
            try:
                save_cfg(CFG)
            except Exception:
                pass
            return 0, ""
        uid = self._boot_map.get(_cur)
        if uid:
            CFG["boot_uid"] = uid
            CFG["boot_auto"] = False
            try:
                save_cfg(CFG)
            except Exception:
                pass
            return uid, (_cur or "").split("|")[0].strip() or ("u%s" % uid)
        uid = self._selected_uid()
        if uid:
            for a in getattr(self, "_acct_rows", []) or []:
                if a.get("uid") == uid:
                    return uid, a.get("username") or ("u%s" % uid)
            return uid, "u%s" % uid
        try:
            uid = self._pick_target()
            if uid:
                lab = self.var_acct.get() or ""
                return uid, (lab.split("|")[0].strip() or ("u%s" % uid))
        except Exception:
            pass
        rows = getattr(self, "_acct_rows", []) or []
        if rows:
            return rows[0].get("uid"), rows[0].get("username") or "player"
        return None, None

    def load_boot_accounts(self, force_http=False, silent=False):
        def work():
            try:
                rows = None if force_http else accounts_from_db()
                if rows is None:
                    with urlopen_local("http://127.0.0.1:%d/accounts" % GM_PORT, timeout=6) as r:
                        data = json.loads(r.read().decode("utf-8", "replace"))
                    rows = data.get("accounts") or []
                m, labels = {}, []
                for a in rows:
                    lab = "%s  |  %s  |  uid %s  |  等级 %s" % (
                        a.get("name") or "(未取名)", a.get("username") or "(未命名)",
                        a.get("uid"), a.get("level"))
                    m[lab] = a.get("uid")
                    labels.append(lab)
                # 「留空 → 自动新建」永远排在最后一位
                m[AUTO_NEW_LABEL] = 0
                labels.append(AUTO_NEW_LABEL)
                fp = tuple(labels)
                if silent and fp == getattr(self, "_boot_fp", None):
                    return
                self._boot_fp = fp
                self.ui_call(lambda: self._set_boot_accts(m, labels))
            except Exception as e:
                if silent:
                    return
                self.ui_call(lambda: self.log_line("账号列表读取失败（先启动服务端）：%s" % e))
                self.ui_call(lambda: self._set_boot_accts({NO_ACCT_HINT: None}, [NO_ACCT_HINT]))
        threading.Thread(target=work, daemon=True).start()

    def _set_boot_accts(self, m, labels):
        """填下拉框并决定默认选哪个。

        规则（2026-12-01 星晞定）：
          · 上次选的是正常账号且还在 → 选它；
          · 上次选的是「留空」、或上次那个号已经没了 → 退回第一个真实账号；
          · 一个真实账号都没有 → 只剩「留空」，就选它。
        """
        self._boot_map = m
        self.cb_boot_acct["values"] = labels
        if labels and self.var_boot_acct.get() not in m:
            real = [lab for lab in labels if m.get(lab) != 0]
            last = str((CFG.get("boot_uid") or "")).strip()
            was_auto = bool(CFG.get("boot_auto"))
            pick = None
            if last and last != "0" and not was_auto:
                for lab in labels:
                    if str(m.get(lab)) == last:
                        pick = lab
                        break
            self.var_boot_acct.set(pick or (real[0] if real else AUTO_NEW_LABEL))
        self._on_boot_acct_pick()

    def _on_boot_acct_pick(self):
        uid = self._boot_map.get(self.var_boot_acct.get())
        if uid == 0:
            self.lbl_boot_uid.configure(text="将自动新建一个账号")
        else:
            self.lbl_boot_uid.configure(text=("将登录 uid %s" % uid) if uid else "")

    def _auto_create_account(self):
        """自动建一个默认档账号（10 级 / 200 经验 / 67 解锁），返回 (uid, uname)。"""
        rows = accounts_from_db() or []
        used = set()
        for a in rows:
            used.add(str(a.get("username") or ""))
        name = ""
        for i in range(1, 99):
            cand = "player%02d" % i
            if cand not in used:
                name = cand
                break
        if not name:
            name = "player%d" % int(time.time())
        payload = {"username": name, "password": "123456", "name": name, "level": 10, "items": []}
        try:
            res = self._gm_post("/accounts/create", payload, timeout=25)
        except Exception as e:
            self.log_line("自动建号失败：%r" % (e,))
            return 0, ""
        if not res.get("ok"):
            self.log_line("自动建号失败：%s" % (res.get("error"),))
            return 0, ""
        uid = res.get("uid")
        self.log_line("没有账号，已自动新建「%s」uid %s（默认档：10 级 / 200 经验 / 67 解锁）" % (name, uid))
        CFG["boot_uid"] = uid
        CFG["boot_auto"] = False
        try:
            save_cfg(CFG)
        except Exception:
            pass
        self.ui_call(lambda: self.log_line("账号已就绪，继续启动游戏"))
        self.after(300, self.load_boot_accounts)   # 让下拉框立刻出现这个新号
        return uid, name

    def _refresh_boot_now(self):
        """点「一键启动」时同步刷新一次账号下拉：服务端在跑读服务端，否则读本地库。

        不这么做的话，新导入/新建的号、游戏里改过的名字，都得手动点「刷新」才看得到。
        """
        try:
            on = port_open(GM_PORT)
            rows = None
            if on:
                try:
                    with urlopen_local("http://127.0.0.1:%d/accounts" % GM_PORT, timeout=3) as r:
                        rows = (json.loads(r.read().decode("utf-8", "replace")) or {}).get("accounts") or []
                except Exception:
                    rows = None
            if rows is None:
                rows = accounts_from_db() or []
            m, labels = {}, []
            for a in rows:
                lab = "%s  |  %s  |  uid %s  |  等级 %s" % (
                    a.get("name") or "(未取名)", a.get("username") or "(未命名)",
                    a.get("uid"), a.get("level"))
                m[lab] = a.get("uid")
                labels.append(lab)
            m[AUTO_NEW_LABEL] = 0
            labels.append(AUTO_NEW_LABEL)
            self._boot_fp = tuple(labels)
            self._set_boot_accts(m, labels)
            return True
        except Exception as e:
            self.log_line("启动前刷新账号失败：%r" % (e,))
            return False

