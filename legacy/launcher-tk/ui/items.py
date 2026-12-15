"""items 页相关方法（由 tools/split_now.py 机械搬移）。"""

from .common import *


class ItemsMixin:
    def _page_gm(self, nb):
        f = ttk.Frame(nb, padding=12)
        nb.add(f, text="  道具  ")

        top = ttk.Frame(f)
        top.pack(fill="x")
        ttk.Label(top, text="共 %d 件。点条目只填命令，点「执行」才真的发。" % TOTAL_ITEMS,
                  foreground="#666").pack(side="left")
        ttk.Button(top, text="当前在线玩家", command=lambda: self.gm("players")).pack(side="right")
        ttk.Button(top, text="保存数据", command=lambda: self.gm("save")).pack(side="right", padx=6)

        sr = ttk.Frame(f)
        sr.pack(fill="x", pady=8)
        ttk.Label(sr, text="搜索 ").pack(side="left")
        self.var_item_q = tk.StringVar()
        ttk.Entry(sr, textvariable=self.var_item_q).pack(side="left", fill="x", expand=True, padx=4)
        self.var_item_q.trace_add("write", lambda *a: self._fill_tree())
        ttk.Button(sr, text="清空", command=lambda: self.var_item_q.set("")).pack(side="left")

        wrap = ttk.Frame(f)
        wrap.pack(fill="both", expand=True)
        sb = ttk.Scrollbar(wrap)
        sb.pack(side="right", fill="y")
        self.tv = ttk.Treeview(wrap, columns=("id",), yscrollcommand=sb.set, show="tree")
        self.tv.pack(side="left", fill="both", expand=True)
        sb.config(command=self.tv.yview)
        self.tv.column("#0", width=520)
        self.tv.bind("<<TreeviewSelect>>", self._pick_item)
        self.tv.bind("<<TreeviewOpen>>", self._on_open)

        bot = ttk.Frame(f)
        bot.pack(fill="x", pady=(8, 0))

        row1 = ttk.Frame(bot)
        row1.pack(fill="x")
        ttk.Label(row1, text="物品ID").pack(side="left")
        self.var_item_id = tk.StringVar()
        ttk.Entry(row1, textvariable=self.var_item_id, width=12).pack(side="left", padx=4)
        ttk.Label(row1, text="数量").pack(side="left", padx=(10, 0))
        self.var_item_num = tk.StringVar(value="100")
        ttk.Entry(row1, textvariable=self.var_item_num, width=8).pack(side="left", padx=4)

        ttk.Label(row1, text="发给账号").pack(side="left", padx=(18, 0))
        self.var_acct = tk.StringVar()
        self.cb_acct = ttk.Combobox(row1, textvariable=self.var_acct, width=34, state="readonly")
        self.cb_acct.pack(side="left", padx=4)
        ttk.Button(row1, text="刷新", width=6, command=self.load_accounts).pack(side="left")

        # ---- 一键成批（分类） ----
        row3 = ttk.LabelFrame(bot, text="一键发放（发给上面选中的账号）", padding=8)
        row3.pack(fill="x", pady=(10, 0))

        # ── 直接入包 ──
        r3a = ttk.Frame(row3)
        r3a.pack(fill="x")
        ttk.Label(r3a, text="直接入包", width=10, foreground=C_OK_DARK).pack(side="left")
        ttk.Button(r3a, text="所有角色",
                   command=lambda: self._give_kind("chars")).pack(side="left", padx=(0, 6))
        ttk.Button(r3a, text="所有映像",
                   command=lambda: self._give_kind("poster")).pack(side="left", padx=6)
        ttk.Button(r3a, text="所有时装",
                   command=lambda: self._give_kind("fashion")).pack(side="left", padx=6)
        ttk.Label(r3a, text="立刻写进背包；目标账号必须在线",
                  foreground="#666").pack(side="left", padx=8)

        # ── 解锁补发（登录时已自动解锁，这里给在线号立刻补发）──
        r3a2 = ttk.Frame(row3)
        r3a2.pack(fill="x", pady=(6, 0))
        ttk.Label(r3a2, text="解锁补发", width=10, foreground=C_OK_DARK).pack(side="left")
        ttk.Button(r3a2, text="补发动作解锁",
                   command=self._unlock_actions).pack(side="left", padx=(0, 6))
        ttk.Button(r3a2, text="补发表情解锁",
                   command=lambda: self._give_kind("expressions")).pack(side="left", padx=6)
        ttk.Label(r3a2, text="登录时已自动解锁；这两个只给在线号立刻补发",
                  foreground="#666").pack(side="left", padx=8)

        # ── 邮件 ──
        r3b = ttk.Frame(row3)
        r3b.pack(fill="x", pady=(6, 0))
        ttk.Label(r3b, text="邮件发放", width=10, foreground=C_WARN).pack(side="left")
        ttk.Button(r3b, text="10000 星石",
                   command=lambda: self._give_kind("starstone")).pack(side="left", padx=6)
        ttk.Button(r3b, text="10000 菱石",
                   command=lambda: self._give_kind("moonstone")).pack(side="left", padx=6)
        ttk.Label(r3b, text="发到邮箱，游戏里点「领取」才入包；资源是一批邮件",
                  foreground="#666").pack(side="left", padx=8)

        # ── 其他 ──
        r3c = ttk.Frame(row3)
        r3c.pack(fill="x", pady=(6, 0))
        ttk.Label(r3c, text="其他", width=10, foreground="#555").pack(side="left")
        ttk.Button(r3c, text="改游戏时间", command=self._set_time).pack(side="left", padx=(0, 6))
        ttk.Button(r3c, text="放烟花", command=self._firework).pack(side="left", padx=(0, 6))
        ttk.Label(r3c, text="时间填 1-86400（游戏内分钟）；烟花默认 10000 放 60 秒，换种类用下面指令框",
                  foreground="#666").pack(side="left", padx=8)

        # ── 控制台指令 ──
        r3d = ttk.Frame(row3)
        r3d.pack(fill="x", pady=(8, 0))
        ttk.Label(r3d, text="控制台指令", width=10, foreground=C_BRAND_DARK).pack(side="left")
        self.var_cmd = tk.StringVar()
        ent_cmd = ttk.Entry(r3d, textvariable=self.var_cmd)
        ent_cmd.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ent_cmd.bind("<Return>", lambda _e: self._send_cmd())
        ttk.Button(r3d, text="发送", width=6, command=self._send_cmd).pack(side="left")

        r3e = ttk.Frame(row3)
        r3e.pack(fill="x", pady=(4, 0))
        ttk.Label(r3e, text="格式：give <玩家ID|all> <物品ID|all> [数量]、tp <玩家ID|all> <场景ID>、"
                            "tpd <玩家ID|all> <秘境ID>、time <1-86400>",
                  foreground="#666").pack(side="left", padx=8)

        row2 = ttk.Frame(bot)
        row2.pack(fill="x", pady=(8, 0))
        ttk.Button(row2, text="发到邮箱（推荐）",
                   command=self._send_mail).pack(side="left")
        ttk.Button(row2, text="直接入包", command=self._give_direct).pack(side="left", padx=8)
        ttk.Label(row2, text="邮箱发放 = 游戏里点「领取」才入包；直接入包 = 立刻进背包",
                  foreground="#666").pack(side="left", padx=8)

        self._acct_map = {}
        self.load_accounts()

        self._fill_tree()

    def load_accounts(self):
        def work():
            try:
                import urllib.request
                with urlopen_local("http://127.0.0.1:%d/accounts" % GM_PORT, timeout=6) as r:
                    data = json.loads(r.read().decode("utf-8", "replace"))
                rows = data.get("accounts") or []
                self._acct_map = {}
                labels = []
                for a in rows:
                    lab = "%s  |  %s  |  uid %s  |  等级 %s" % (
                        a.get("name") or "(未取名)", a.get("username") or "(未命名)",
                        a.get("uid"), a.get("level"))
                    self._acct_map[lab] = a["uid"]
                    labels.append(lab)
                self.ui_call(lambda: self._set_accts(labels))
            except Exception as e:
                self.ui_call(lambda: self.log_line("账号列表读取失败（服务端没开？）：%s" % e))

        threading.Thread(target=work, daemon=True).start()

    def _set_accts(self, labels):
        self.cb_acct["values"] = labels
        if labels and not self.var_acct.get():
            self.var_acct.set(labels[0])

    def _pick_target(self):
        uid = self._acct_map.get(self.var_acct.get())
        if not uid:
            try:
                return int((self.var_acct.get() or "").strip())
            except Exception:
                return None
        return int(uid)

    def _give_direct(self):
        iid = (self.var_item_id.get() or "").strip()
        num = (self.var_item_num.get() or "100").strip() or "100"
        if not iid.isdigit():
            self.log_line("先填物品ID")
            return
        self._gm_with_toast("give all %s %s" % (iid, num),
                            "已放入背包",
                            "物品 %s ×%s 已经直接放进包里了。" % (iid, num))

    def _send_mail(self):
        pid = self._pick_target()
        iid = (self.var_item_id.get() or "").strip()
        num = (self.var_item_num.get() or "100").strip() or "100"
        if not pid:
            self.log_line("先在「发给账号」里选一个账号")
            return
        if not iid.isdigit():
            self.log_line("先填物品ID")
            return
        if not port_open(GM_PORT):
            messagebox.showwarning("服务端没运行", "先点「一键启动」再发邮件。")
            return
        body = {"player": int(pid), "items": [[int(iid), int(num)]],
                "title": "GM 发放", "content": "来自 GM 的礼物，请查收。", "days": 30}

        def work():
            import urllib.request
            data = json.dumps(body).encode("utf-8")
            req = urllib.request.Request("http://127.0.0.1:%d/mail" % GM_PORT, data=data,
                                         headers={"Content-Type": "application/json"})
            try:
                with urlopen_local(req, timeout=10) as r:
                    txt = r.read().decode("utf-8", "replace")
                self.log_line("邮件已投递：%s" % txt[:200])
                who = self.var_acct.get() or ("uid %s" % pid)
                self.ui_call(lambda: messagebox.showinfo(
                    "已发到邮箱",
                    "已给「%s」投递邮件：物品 %s ×%s。\n\n进游戏后打开邮箱点「领取」才会进背包。"
                    % (who, iid, num)))
            except Exception as e:
                self.log_line("邮件投递失败：%s" % e)
                msg = str(e)
                self.ui_call(lambda: messagebox.showerror("邮件没发出去", msg))

        threading.Thread(target=work, daemon=True).start()

    def _fill_tree(self):
        if not hasattr(self, "tv"):
            return
        q = self.var_item_q.get().strip()
        self.tv.delete(*self.tv.get_children(""))
        self._nodes = {}          # iid -> (group, items, filled)
        self._leaf = {}           # iid -> (id, name)

        def add_group(parent, g, open_it):
            n = len(g["items"])
            if q and not any(q in it["name"] or q in str(it["id"]) for it in g["items"]):
                return
            gid = self.tv.insert(parent, "end", text="%s   (%d)" % (g["name"], n), open=open_it)
            self._nodes[gid] = [g["items"], False]

        root_c = self.tv.insert("", "end", text="常用", open=True)
        for g in COMMON_GROUPS:
            add_group(root_c, g, True)
        root_r = self.tv.insert("", "end", text="不常用（点开看）", open=bool(q))
        for g in RARE_GROUPS:
            add_group(root_r, g, False)

        for gid, (items, filled) in list(self._nodes.items()):
            self._fill_group(gid)

    def _fill_group(self, gid):
        items, filled = self._nodes[gid]
        if filled:
            return
        q = self.var_item_q.get().strip()
        rows = [it for it in items if (not q) or q in it["name"] or q in str(it["id"])]
        if q:
            rows = rows[:300]
        for it in rows:
            iid = self.tv.insert(gid, "end", text="%s   (%d) · %s" % (
                it["name"], it["id"], it.get("tag_name") or "?"))
            self._leaf[iid] = it
        self._nodes[gid][1] = True

    def _on_open(self, e=None):
        gid = self.tv.focus()
        if gid in self._nodes:
            self._fill_group(gid)

    def _pick_item(self, e=None):
        sel = self.tv.selection()
        if not sel:
            return
        it = self._leaf.get(sel[0])
        if not it:
            return
        self.var_item_id.set(str(it["id"]))
        self.var_item_num.set("100")
        self.log_line("已填入：%s (%d) · %s" % (it["name"], it["id"], it.get("tag_name") or "?"))

    def _gm_with_toast(self, cmd, ok_title, ok_text):
        """发一条 GM 指令，成功后弹一个提示（失败时弹错误）。"""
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
                    txt = r.read().decode("utf-8", "replace")
                self.log_line("GM `%s` → %s" % (cmd, txt[:200]))
                self.ui_call(lambda: messagebox.showinfo(ok_title, ok_text, parent=self))
            except Exception as ex:
                self.log_line("GM `%s` 失败：%r" % (cmd, ex))
                msg = str(ex)
                self.ui_call(lambda: messagebox.showerror("没执行成功", msg, parent=self))

        threading.Thread(target=work, daemon=True).start()

    def _unlock_actions(self):
        if not port_open(GM_PORT):
            messagebox.showwarning("服务端没运行", "先点「一键启动」。")
            return
        online = self._online_players()
        if not online:
            messagebox.showwarning(
                "没人在线", "先在游戏里把角色登进去，再点这个按钮。\n"
                "（解锁靠服务端实时推一条通知，必须在线）")
            return
        uid = self._cur_uid()
        online_ids = {int(p.get("uid") or 0) for p in online}
        if not uid or int(uid) not in online_ids:
            if len(online) == 1:
                p0 = online[0]
                if not messagebox.askyesno(
                        "换一个目标",
                        "现在在线的是 %s（uid %s）。\n要给他解锁吗？"
                        % (p0.get("name") or "?", p0.get("uid"))):
                    return
                uid = str(p0.get("uid"))
            else:
                messagebox.showwarning(
                    "先选账号",
                    "现在在线 %d 个账号，先在账号列表里选中要解锁的那个。"
                    % len(online))
                return
        if not messagebox.askyesno("确认", "给 uid %s 解锁全部互动动作？" % uid):
            return
        res = self._gm_post("/unlock_actions", {"uid": int(uid)}, timeout=180)
        if res.get("ok"):
            self.log_line("解锁互动动作 → %s" % (res.get("msg") or "ok"))
            messagebox.showinfo("解锁完成", res.get("msg") or "已解锁")
        else:
            self.log_line("解锁互动动作失败 → %s" % (res.get("msg") or res.get("error")))
            messagebox.showwarning("解锁失败",
                                   res.get("msg") or res.get("error") or "未知错误")

    def _give_kind(self, kind):
        names = {"chars": "所有角色", "fashion": "所有时装",
                 "poster": "所有映像", "resources": "所有资源",
                 "starstone": "10000 星石", "moonstone": "10000 菱石",
                 "all": "角色、时装、映像、资源、采集工具（全部）",
                 "tools": "采集工具（钓竿/捕虫网/伐木斧）",
                "expressions": "表情"}
        if not port_open(GM_PORT):
            messagebox.showwarning("服务端没运行", "先点「一键启动」。")
            return
        uid = self._cur_uid()
        if kind in ("starstone", "moonstone"):
            if not uid:
                messagebox.showwarning("先选账号", "在账号列表里选中要发的账号。")
                return
            if not messagebox.askyesno("确认发放", "给 uid %s 加 %s？" % (uid, names.get(kind))):
                return
            self._post_give(uid, kind, names)
            return
        online = self._online_players()
        if not online:
            messagebox.showwarning(
                "没人在线", "先在游戏里把角色登进去，再点这个按钮。\n"
                "（服务端是往在线角色身上发的）")
            return
        online_ids = {int(p.get("uid") or 0) for p in online}
        if not uid or int(uid) not in online_ids:
            if len(online) == 1:
                p0 = online[0]
                if not messagebox.askyesno(
                        "换一个目标",
                        "现在在线的是 %s（uid %s）。\n"
                        "发的还是选中账号 uid %s，他不在线。\n\n"
                        "改成发给 %s 吗？" % (p0.get("name") or "?", p0.get("uid"),
                                             uid or "?", p0.get("name") or "?")):
                    return
                uid = p0.get("uid")
            else:
                who = "、".join("%s(%s)" % (p.get("name") or "?", p.get("uid")) for p in online)
                messagebox.showwarning("目标不在线",
                                       "现在在线的是：%s\n选中的 uid %s 不在线，先换一下目标。"
                                       % (who, uid or "?"))
                return
        if not messagebox.askyesno("确认发放", "给 uid %s 发放%s？" % (uid, names.get(kind, kind))):
            return

        if kind == "all":
            # 解锁类（角色/时装/映像/工具）直接入包，资源走邮件放最后，避免几十封邮件占满等待
            self._post_give(uid, ["chars", "fashion", "poster", "tools", "resources"], names)
        else:
            self._post_give(uid, kind, names)

    def _post_give(self, uid, kinds, names):
        if isinstance(kinds, str):
            kinds = [kinds]
        label = names.get(kinds[0] if len(kinds) == 1 else "all", ",".join(kinds))

        def work():
            import urllib.request
            done, fail = [], []
            for kind in kinds:
                body = json.dumps({"uid": int(uid), "kind": kind}).encode("utf-8")
                req = urllib.request.Request("http://127.0.0.1:%d/give" % GM_PORT, data=body,
                                             headers={"Content-Type": "application/json"})
                try:
                    # 走 _gm_post：服务端在「玩家不在线」这类业务失败时也回 500，
                    # 但它带 JSON body，必须取 body 里的 msg/error，不能把 HTTPError 直接丢给用户。
                    res = self._gm_post("/give", {"uid": int(uid), "kind": kind}, timeout=180)
                    if res.get("ok", True):
                        done.append("%s：%s" % (names.get(kind, kind), res.get("msg") or "完成"))
                    else:
                        fail.append("%s：%s" % (names.get(kind, kind), res.get("msg") or res.get("error") or res))
                except Exception as ex:
                    fail.append("%s：%r" % (names.get(kind, kind), ex))
                self.log_line("发放 %s → %s" % (kind, done[-1] if done and not fail else (fail[-1] if fail else "?")))
            txt = "\n".join(done + (["", "失败："] + fail if fail else []))
            if fail:
                self.ui_call(lambda: messagebox.showwarning("部分完成", txt))
            else:
                self.ui_call(lambda: messagebox.showinfo("发放完成", txt))
        threading.Thread(target=work, daemon=True).start()

    def _firework(self):
        """弹窗选种类和时长，确定后发 firework 指令。

        客户端靠场景数据里的 fireworks_info 才加载烟火 prefab（只发通知不播），
        服务端 firework 指令会把状态写进场景数据，所以这里只管发指令。
        """
        win = tk.Toplevel(self)
        win.title("放烟花")
        win.transient(self)
        win.resizable(False, False)
        body = ttk.Frame(win, padding=14)
        body.pack(fill="both", expand=True)

        ttk.Label(body, text="种类").grid(row=0, column=0, sticky="w")
        var_kind = tk.StringVar(value=self.FIREWORKS[0][0])
        cb = ttk.Combobox(body, textvariable=var_kind, state="readonly", width=16,
                          values=[k for k, _ in self.FIREWORKS])
        cb.grid(row=0, column=1, sticky="w", padx=(10, 0))

        ttk.Label(body, text="时长（秒）").grid(row=1, column=0, sticky="w", pady=(10, 0))
        var_dur = tk.StringVar(value="60")
        ttk.Spinbox(body, from_=5, to=3600, increment=5, width=8,
                    textvariable=var_dur).grid(row=1, column=1, sticky="w", padx=(10, 0), pady=(10, 0))

        ttk.Label(body, text="改完点「放」。画面没出来就出场景再进一次（prefab 在收场景数据那刻加载）。",
                  foreground="#777", wraplength=320, justify="left").grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(12, 0))

        btns = ttk.Frame(body)
        btns.grid(row=3, column=0, columnspan=2, sticky="e", pady=(14, 0))

        def go(stop=False):
            if stop:
                self.gm("firework 0")
                self.log_line("已关掉烟花（firework 0）")
                win.destroy()
                return
            fid = 0
            for k, i in self.FIREWORKS:
                if k == var_kind.get():
                    fid = i
                    break
            dur = (var_dur.get() or "").strip()
            if not dur.isdigit() or not (1 <= int(dur) <= 36000):
                messagebox.showwarning("时长不对", "时长填 1~36000 之间的秒数。", parent=win)
                return
            cmd = "firework %d %s" % (fid, dur)
            self.gm(cmd)
            self.log_line("放烟花：%s（%s，%s 秒）" % (cmd, var_kind.get(), dur))
            win.destroy()

        ttk.Button(btns, text="放", command=go).pack(side="left", padx=(0, 6))
        ttk.Button(btns, text="关掉", command=lambda: go(True)).pack(side="left", padx=(0, 6))
        ttk.Button(btns, text="取消", command=win.destroy).pack(side="left")

        win.update_idletasks()
        try:
            x = self.winfo_rootx() + (self.winfo_width() - win.winfo_width()) // 2
            y = self.winfo_rooty() + (self.winfo_height() - win.winfo_height()) // 2
            win.geometry("+%d+%d" % (max(0, x), max(0, y)))
        except Exception:
            pass
        win.grab_set()

    def _run_cmd(self, cmd):
        try:
            self.var_cmd.set(cmd)
        except Exception:
            pass
        self._send_cmd()

    def _send_cmd(self):
        cmdtxt = (self.var_cmd.get() or "").strip()
        if not cmdtxt:
            return
        if not port_open(GM_PORT):
            messagebox.showwarning("服务端没运行", "先点「一键启动」。", parent=self)
            return
        self.log_line("→ 发送指令 %s" % cmdtxt)

        def work():
            try:
                res = self._gm_post("/gm", {"cmd": cmdtxt}, timeout=20)
                ok = bool(res.get("ok"))
                err = str(res.get("error") or res.get("msg") or "").strip()
            except Exception as ex:
                ok, err = False, "发请求就失败了：%r" % (ex,)
            self.log_line("指令 [%s] → %s" % (cmdtxt, "成功" if ok else (err or "失败")))

            def done():
                try:
                    if ok:
                        messagebox.showinfo("已执行",
                                            "指令已经送到服务端了：\n\n%s\n\n游戏里没变化就回标题重登一次。" % cmdtxt,
                                            parent=self)
                    else:
                        messagebox.showwarning("指令执行失败", err or "服务端返回失败，看下方日志", parent=self)
                except Exception as ex:
                    self.log_line("弹窗出错（不影响执行）：%r" % (ex,))
            self.ui_call(done)

        threading.Thread(target=work, daemon=True).start()

    def _set_time(self):
        v = simpledialog.askstring("改游戏时间", "填 1-86400（游戏内分钟）：", initialvalue="720", parent=self)
        if v:
            self.gm("time %s" % v.strip())

