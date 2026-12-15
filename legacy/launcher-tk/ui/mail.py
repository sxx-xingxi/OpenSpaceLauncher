"""mail 页相关方法（由 tools/split_now.py 机械搬移）。"""

from .common import *


class MailMixin:
    def _page_mail(self, nb):
        f = ttk.Frame(nb, padding=12)
        nb.add(f, text="  邮件  ")

        ttk.Label(f, text="手动发一封邮件。附件一行一个「物品ID 数量」，默认 1500 星石。",
                  foreground="#666").pack(anchor="w")

        top = ttk.Frame(f)
        top.pack(fill="x", pady=(10, 4))
        ttk.Label(top, text="收件人").pack(side="left")
        self.var_mail_to = tk.StringVar(value="所有账号")
        self.cb_mail_to = ttk.Combobox(top, textvariable=self.var_mail_to, state="readonly", width=38)
        self.cb_mail_to.pack(side="left", padx=6)
        ttk.Button(top, text="刷新", command=self._load_mail_to).pack(side="left")
        ttk.Label(top, text="有效期(天)").pack(side="left", padx=(16, 4))
        self.var_mail_days = tk.StringVar(value="30")
        ttk.Entry(top, textvariable=self.var_mail_days, width=6).pack(side="left")

        r2 = ttk.Frame(f)
        r2.pack(fill="x", pady=4)
        ttk.Label(r2, text="标题").pack(side="left")
        self.var_mail_title = tk.StringVar(value="GM 邮件")
        ttk.Entry(r2, textvariable=self.var_mail_title).pack(side="left", fill="x", expand=True, padx=6)

        r3 = ttk.Frame(f)
        r3.pack(fill="both", expand=False, pady=4)
        ttk.Label(r3, text="正文").pack(anchor="w")
        self.txt_mail_body = tk.Text(r3, height=5, wrap="word")
        self.txt_mail_body.pack(fill="x", pady=(2, 8))
        self.txt_mail_body.insert("1.0", "来自单机服务端的邮件")

        r4 = ttk.Frame(f)
        r4.pack(fill="both", expand=False)
        ttk.Label(r4, text="附件（物品ID 数量，一行一个）").pack(anchor="w")
        self.txt_mail_items = tk.Text(r4, height=5, wrap="word")
        self.txt_mail_items.pack(fill="x", pady=(2, 8))
        self.txt_mail_items.insert("1.0", "102 1500")

        rb = ttk.Frame(f)
        rb.pack(fill="x", pady=6)
        ttk.Button(rb, text="发送", command=self._send_mail_ui).pack(side="left")
        ttk.Button(rb, text="清空正文", command=lambda: self.txt_mail_body.delete("1.0", "end")).pack(side="left", padx=8)
        self.lbl_mail_tip = ttk.Label(rb, text="", foreground="#0a7")
        self.lbl_mail_tip.pack(side="left", padx=10)

        self._load_mail_to()

    def _load_mail_to(self):
        labels = ["所有账号"]
        self._mail_to_map = {"所有账号": None}
        rows = None
        try:
            rows = accounts_from_db()
        except Exception:
            rows = None
        if rows:
            for a in rows:
                lab = "%s | %s | uid %s" % (a.get("name") or "(未取名)",
                                            a.get("username") or "(未命名)", a.get("uid"))
                labels.append(lab)
                self._mail_to_map[lab] = int(a.get("uid") or 0)
        else:
            for lab, uid in (self._acct_map or {}).items():
                labels.append(lab)
                self._mail_to_map[lab] = int(uid or 0)
        self.cb_mail_to["values"] = labels
        if self.var_mail_to.get() not in labels:
            self.var_mail_to.set(labels[0])

    def _send_mail_ui(self):
        try:
            raw = self.txt_mail_items.get("1.0", "end").strip()
            items = []
            for line in raw.replace(",", "\n").splitlines():
                line = line.strip()
                if not line:
                    continue
                parts = line.replace("\t", " ").split()
                iid = int(parts[0])
                num = int(parts[1]) if len(parts) > 1 else 1
                items.append([iid, num])
            if not items:
                messagebox.showwarning("没有附件", "至少填一行「物品ID 数量」。")
                return
            if not port_open(GM_PORT):
                messagebox.showwarning("服务端没运行", "先点「一键启动」。")
                return
            who = self.var_mail_to.get()
            target = self._mail_to_map.get(who)
            payload = {"player": ("all" if target is None else target),
                       "items": items,
                       "title": self.var_mail_title.get().strip() or "GM 邮件",
                       "content": self.txt_mail_body.get("1.0", "end").rstrip(),
                       "days": int(self.var_mail_days.get() or 30)}
            if not messagebox.askyesno("确认发送",
                                       "发给：%s\n附件 %d 种：%s\n有效期 %s 天"
                                       % (who, len(items),
                                          "，".join("%s×%s" % (a, b) for a, b in items),
                                          payload["days"])):
                return

            def work():
                try:
                    res = self._gm_post("/mail", payload, timeout=60)
                    n = res.get("sent") or 1
                    msg = "已发送给 %d 个账号" % n
                    self.ui_call(lambda: self.lbl_mail_tip.config(text=msg))
                    self.ui_call(lambda: self.log_line("邮件：" + msg))
                except Exception as e:
                    self.ui_call(lambda: self.log_line("邮件发送失败：%r" % (e,)))
                    self.ui_call(lambda: self.lbl_mail_tip.config(text="发送失败"))
            threading.Thread(target=work, daemon=True).start()
        except Exception as e:
            messagebox.showerror("出错了", "%s" % e)

