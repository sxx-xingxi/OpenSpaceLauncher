"""diag 页相关方法（由 tools/split_now.py 机械搬移）。"""

from .common import *

import glob


class DiagMixin:
    def _preflight(self):
        """启动前的四项体检：客户端、服务端、代理、证书。

        返回 (ok, results)；results 是 [(名称, True/False/None, 说明), ...]，
        None 表示「这项不适用，跳过」。
        """
        res = []
        join_mode = ((CFG.get("online") or {}).get("mode") or "solo") == "join"
        game = (self.var_game.get() or "").strip()

        # ① 客户端
        if not game:
            res.append(("客户端", False, "没选游戏启动文件"))
        elif not os.path.exists(game):
            res.append(("客户端", False, "文件不存在：%s" % game))
        else:
            try:
                td = stubmgr.target_dir(game)
            except Exception:
                td = None
            _cand = [d for d in glob.glob(os.path.join(os.path.dirname(game), "*_Data")) if os.path.isdir(d)]
            data_dir = _cand[0] if _cand else os.path.join(os.path.dirname(game), "_no_Data_dir_")
            if td:
                res.append(("客户端", True, "登录组件目录就位"))
            elif not os.path.isdir(data_dir):
                res.append(("客户端", False, "同级找不到 *_Data 目录，可能选错文件了"))
            else:
                res.append(("客户端", False, "找不到登录组件目录 PCSDK_release"))

        # ② 服务端（连主机模式不需要）
        if join_mode:
            res.append(("服务端", None, "连主机模式不需要"))
        elif PORTABLE:
            exe = CFG["run_ofps"]
            ok = os.path.exists(exe)
            res.append(("服务端", ok, exe if ok else "缺少 %s" % exe))
        else:
            py = os.path.join(CFG["ofps_dir"], ".venv", "Scripts", "python.exe")
            ok = os.path.exists(py)
            res.append(("服务端", ok, py if ok else "缺少 %s" % py))

        # ③ 代理
        mitm = CFG.get("mitmdump") or ""
        redir = redirect_py()
        if not os.path.exists(mitm):
            res.append(("代理", False, "缺少 %s" % mitm))
        elif not redir or not os.path.exists(redir):
            res.append(("代理", False, "缺少 Redirect.py"))
        else:
            res.append(("代理", True, "mitmdump + Redirect.py 就位"))

        # ④ 证书
        try:
            installed = self._cert_installed()
        except Exception:
            installed = False
        if installed:
            res.append(("证书", True, "mitmproxy 根证书已信任"))
        else:
            fp = self._cert_path()
            # 不拦启动：一键启动第 3.5 步会自动装，这里只做提醒
            res.append(("证书", None,
                        "还没装进受信任的根（启动时会自动装）：%s" % (fp or "找不到证书文件")))

        ok = all(r[1] is not False for r in res)
        return ok, res

    def run_preflight(self, quiet=False):
        """跑一次预检并把结果写进「文件自检」框。"""
        ok, res = self._preflight()
        lines = []
        for name, state, tip in res:
            if state is None:
                lines.append("- %-6s %s" % (name, tip))
            else:
                lines.append("%s %-6s %s" % ("✓" if state else "✗", name, tip))
        bad = [r for r in res if r[1] is False]
        if bad:
            lines.append("")
            lines.append("有 %d 项会影响启动，先处理再点「一键启动」。" % len(bad))
        elif not quiet:
            lines.append("")
            lines.append("四项都正常，可以点「一键启动」了。")
        self.check_text.delete("1.0", "end")
        self.check_text.insert("end", "\n".join(lines))
        self.check_text.tag_add("warn" if bad else "ok", "1.0", "end")
        self.check_text.tag_config("warn", foreground=C_ERR_DARK)
        self.check_text.tag_config("ok", foreground=C_OK)
        self.log_line("[预检] " + ("通过" if ok else "%d 项异常" % len(bad)))
        for name, _st, tip in res:
            self.log_line("  %-6s %s" % (name, tip))
        return ok, res

    def _diag_lines(self):
        """收集诊断要用的纯文本信息。"""
        import platform
        L = []
        L.append("=== 环境 ===")
        L.append("时间：%s" % time.strftime("%Y-%m-%d %H:%M:%S"))
        L.append("系统：%s %s (%s)" % (platform.system(), platform.release(), platform.version()))
        L.append("便携模式：%s" % ("是" if PORTABLE else "否"))
        L.append("exe：%s" % os.path.abspath(sys.argv[0]))
        L.append("ROOT：%s" % ROOT)
        L.append("游戏：%s" % (self.var_game.get() or "(未选)"))
        online = CFG.get("online") or {}
        L.append("联机模式：%s  地址：%s" % (online.get("mode", "solo"),
                                         online.get("host_ip") or online.get("join_ip") or ""))
        L.append("Python：%s" % platform.python_version())

        L.append("")
        L.append("=== 端口 ===")
        for port, what in ((11033, "gate"), (21000, "HTTP"), (21001, "GM"), (PROXY_PORT, "代理")):
            L.append("%-5s %-5s %s" % (port, what, "监听中" if port_open(port) else "未监听"))

        L.append("")
        L.append("=== 系统代理 ===")
        try:
            L.append("proxy_get() = %r" % (proxy_get(),))
        except Exception as e:
            L.append("proxy_get 失败：%r" % (e,))

        L.append("")
        L.append("=== 登录组件 ===")
        try:
            L.append(repr(stubmgr.state(self.var_game.get() or CFG.get("game_exe", ""))))
        except Exception as e:
            L.append("读取失败：%r" % (e,))

        L.append("")
        L.append("=== 预检 ===")
        try:
            _ok, res = self._preflight()
            for name, state, tip in res:
                L.append("%s %-6s %s" % ("-" if state is None else ("✓" if state else "✗"), name, tip))
        except Exception as e:
            L.append("预检失败：%r" % (e,))

        L.append("")
        L.append("=== 详情日志（最近 200 行）===")
        try:
            txt = self.log.get("1.0", "end")
            tail = [x for x in txt.splitlines() if x.strip()][-200:]
            L.extend(tail)
        except Exception as e:
            L.append("读取日志失败：%r" % (e,))
        return L

    def export_diag(self):
        """把诊断信息 + 子进程日志打成 zip 放桌面。"""
        try:
            import zipfile
            stamp = time.strftime("%Y%m%d-%H%M%S")
            out_dir = os.path.join(os.path.expanduser("~"), "Desktop")
            if not os.path.isdir(out_dir):
                out_dir = EXE_DIR
            zp = os.path.join(out_dir, "开放空间诊断-%s.zip" % stamp)
            text = "\r\n".join(self._diag_lines())
            logs = []
            try:
                if os.path.isdir(CFG_LOG_DIR):
                    logs = sorted(
                        [os.path.join(CFG_LOG_DIR, n) for n in os.listdir(CFG_LOG_DIR)
                         if n.lower().endswith(".log")],
                        key=os.path.getmtime, reverse=True)[:6]
            except Exception:
                logs = []
            try:
                _ll = launcher_log_path()
                if os.path.exists(_ll) and _ll not in logs:
                    logs = [_ll] + logs
            except Exception:
                pass
            with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("诊断.txt", text.encode("utf-8-sig"))
                for f in logs:
                    try:
                        z.write(f, "logs/" + os.path.basename(f))
                    except Exception:
                        pass
                cfgp = CFG_PATH
                if os.path.exists(cfgp):
                    try:
                        z.write(cfgp, "OSL.config.json")
                    except Exception:
                        pass
            self.log_line("[诊断] 已导出 %s（含 %d 个日志）" % (zp, len(logs)))
            messagebox.showinfo("诊断包已导出",
                                "已保存到：\n%s\n\n直接把这个 zip 发过来就行。" % zp)
            try:
                os.startfile(out_dir)
            except Exception:
                pass
        except Exception as e:
            traceback.print_exc()
            self.log_line("[诊断] 导出失败：%r" % (e,))
            messagebox.showerror("导出失败", repr(e))

    def run_selfcheck(self):
        join_mode = ((CFG.get("online") or {}).get("mode") or "solo") == "join"
        if PORTABLE:
            items = [
                ("服务端程序", CFG["run_ofps"]),
                ("配置表目录", os.path.join(CFG["ofps_dir"], "resources", "data")),
                ("玩家数据库", os.path.join(CFG["ofps_dir"], "player.db")),
                ("代理组件 mitmdump", CFG["mitmdump"]),
                ("代理脚本 Redirect.py", redirect_py()),
            ]
        else:
            items = [
                ("本地服务端目录", CFG["ofps_dir"]),
            ("服务端 Python", os.path.join(CFG["ofps_dir"], ".venv", "Scripts", "python.exe")),
            ("启动脚本", CFG["run_ofps"]),
            ("协议文件 net_pb2.py", os.path.join(CFG["ofps_dir"], "proto", "net_pb2.py")),
            ("代理脚本 Redirect.py", os.path.join(CFG["ofps_dir"], "Redirect.py")),
            ("配置表目录", os.path.join(CFG["ofps_dir"], "resources", "data")),
            ("玩家数据库", os.path.join(CFG["ofps_dir"], "player.db")),
            ("加速代理 mitmdump", CFG["mitmdump"]),
            ("游戏启动文件", self.var_game.get().strip()),
        ]
        lines = []
        bad = 0
        for name, path in items:
            ok = os.path.exists(path)
            if not ok and join_mode and name not in ("游戏启动文件", "加速代理 mitmdump"):
                # 连别人的主机时，本机不需要服务端那套东西
                lines.append("- %-22s 连主机模式不需要" % name)
                continue
            if not ok:
                bad += 1
            lines.append("%s %-22s %s" % ("✓" if ok else "✗", name, path if ok else "缺失"))
        self.check_text.delete("1.0", "end")
        self.check_text.insert("end", "\n".join(lines))
        if bad:
            self.check_text.insert("end", "\n\n共 %d 项缺失，点上面的「浏览…」或检查项目目录。" % bad)
            self.check_text.tag_add("warn", "1.0", "end")
            self.check_text.tag_config("warn", foreground=C_ERR_DARK)

