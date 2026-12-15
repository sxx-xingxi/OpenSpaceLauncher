"""把单文件 app.py 机械拆成「公共模块 + 若干 Mixin」，方法体逐字节不动。

设计要点：
- 只搬移、不改逻辑：每个方法用 ast.get_source_segment 原样取出，写进 ui/*.py。
- `ui/common.py` 装原来的模块级内容（import、常量、函数、Job、ctypes 结构），
  末尾生成 `__all__`（含以下划线开头的东西），这样 `from .common import *` 能拿到全部。
- `App` 的基类从 `(tk.Tk,)` 变成 `(<Mixin...>, tk.Tk)`；类属性（_KILLABLE / FIREWORKS）
  留在 App 上，因为它们在多个页面里都用。
- 拆完用 tools/split_check.py 逐条比对方法体哈希，必须是「通过」。

用法：
    python tools/split_now.py backup          # 只拆一个模块（试点）
    python tools/split_now.py all             # 按 MANIFEST 全部拆
"""

import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
APP = os.path.join(ROOT, "app.py")
UI = os.path.join(ROOT, "ui")

# 模块名 -> (Mixin 类名, 方法名列表)
MANIFEST = {
    "start": ("StartMixin", [
        "_page_start", "_set_stop_step", "_set_step", "pick_game", "_check_game",
        "start_flow", "_start_worker_safe", "_start_worker", "_start_local_server",
        "restore_client", "_pids_listening", "_mitm_dir", "_kill_own_mitmdumps",
        "_local_proxy_port", "_heal_stale_proxy", "_proc_name", "_kill_by_ports",
        "stop_all", "_gm_alive", "_cert_path", "_cert_installed", "_ensure_cert",
        "_install_cert",
    ]),
    "online": ("OnlineMixin", [
        "_page_online", "_hist", "_load_hist", "_add_hist", "_use_hist", "_del_hist",
        "_open_radmin", "_open_radmin_guide", "_open_link", "_open_easytier_guide",
        "_open_easytier", "_on_online_mode", "_refresh_host_ips", "_save_online",
        "_open_firewall", "_test_join_host", "_join_worker",
    ]),
    "account": ("AccountMixin", [
        "_page_save", "load_account_tree", "_fill_account_tree", "refresh_accounts",
        "_selected_uid", "export_selected", "import_pack_dialog", "_new_account_dialog",
        "_after_create", "_edit_account_dialog", "_change_password", "_tpl_dir_path",
        "_fetch_templates", "_refresh_tpl_box", "_tpl_picked", "_open_tpl_dir",
        "_set_as_template", "_tpl_rename", "_tpl_delete", "_delete_account",
        "_grant_starter", "_write_stub_cfg", "_set_login_uid", "_boot_account",
        "load_boot_accounts", "_set_boot_accts", "_on_boot_acct_pick",
        "_auto_create_account", "_refresh_boot_now",
    ]),
    "items": ("ItemsMixin", [
        "_page_gm", "load_accounts", "_set_accts", "_pick_target", "_give_direct",
        "_send_mail", "_fill_tree", "_fill_group", "_on_open", "_pick_item",
        "_gm_with_toast", "_unlock_actions", "_give_kind", "_post_give", "_firework",
        "_run_cmd", "_send_cmd", "_set_time",
    ]),
    "mail": ("MailMixin", [
        "_page_mail", "_load_mail_to", "_send_mail_ui",
    ]),
    "capture": ("CaptureMixin", [
        "_page_capture", "cap_start", "cap_stop_and_parse", "pick_json_dir",
        "read_player", "backup_db", "do_import", "_upd_admin",
    ]),
    "diag": ("DiagMixin", [
        "_preflight", "run_preflight", "_diag_lines", "export_diag", "run_selfcheck",
    ]),
}


def slice_node(src, node):
    """取节点完整源码（含首行缩进）。

    ast.get_source_segment 会从首行的 col_offset 开始切，等于把首行缩进吃掉，
    搬进 Mixin 后就会出现「class 下面 def 顶格」的语法错误。这里按行切。
    """
    lines = src.splitlines()
    start = node.lineno
    for d in (getattr(node, "decorator_list", None) or []):
        start = min(start, d.lineno)
    return "\n".join(lines[start - 1: node.end_lineno])


def read_app():
    # 源文件是 CRLF；ast 的 col_offset 按 LF 计算，混用会把方法首行的缩进切掉。
    # 统一先规范成 LF 再解析，输出也用 LF。
    src = open(APP, encoding="utf-8", newline="").read().replace("\r\n", "\n")
    tree = ast.parse(src)
    app = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "App")
    return src, tree, app


def module_block(tree):
    """模块级语句（不含 class App 和 __main__ 尾巴）。"""
    out = []
    for n in tree.body:
        if isinstance(n, ast.ClassDef) and n.name == "App":
            continue
        if isinstance(n, ast.If) and "__name__" in ast.dump(n.test):
            continue
        out.append(n)
    return out


def exported_names(nodes):
    names = []
    for n in nodes:
        if isinstance(n, ast.Import):
            for a in n.names:
                names.append(a.asname or a.name.split(".")[0])
        elif isinstance(n, ast.ImportFrom):
            for a in n.names:
                names.append(a.asname or a.name)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.append(n.name)
        elif isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name):
                    names.append(t.id)
    seen, out = set(), []
    for x in names:
        if x not in seen and x != "App":
            seen.add(x)
            out.append(x)
    return out


def write_common(src, tree, nodes, names):
    # 只在第一次生成。后续每跑一次都会用「已经剥光模块级内容」的 app.py 再写一遍，
    # 会把 common.py 冲成只剩几行 import（踩过）。
    path0 = os.path.join(UI, "common.py")
    if os.path.isfile(path0):
        return path0
    body = "\n".join(slice_node(src,n) for n in nodes)
    all_line = "__all__ = [\n" + "".join(f'    "{n}",\n' for n in names) + "]\n"
    path = os.path.join(UI, "common.py")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write('"""启动器公共层：原来的模块级 import / 常量 / 工具函数 / Job / ctypes 结构。\n\n'
                "由 tools/split_now.py 机械搬移生成，方法体内一个字都没改。\n"
                '"""\n\n')
        f.write(body.rstrip() + "\n\n\n" + all_line)
    return path


def write_mixin(mod, cls_name, methods, src, app):
    segs = {}
    for m in app.body:
        if isinstance(m, ast.FunctionDef) and m.name in methods:
            segs[m.name] = slice_node(src,m)
    missing = [m for m in methods if m not in segs]
    if missing:
        raise SystemExit(f"{mod}: 找不到方法 {missing}")
    os.makedirs(UI, exist_ok=True)
    path = os.path.join(UI, f"{mod}.py")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f'"""{mod} 页相关方法（由 tools/split_now.py 机械搬移）。"""\n\n')
        f.write("from .common import *\n\n\n")
        f.write(f"class {cls_name}:\n")
        for name in methods:
            f.write(segs[name] + "\n\n")
    return path


def write_app(tree, app, src, moved_names, mixins):
    header = ["from ui.common import *"]
    for mod, cls_name in mixins:
        header.append(f"from ui.{mod} import {cls_name}")
    bases = ", ".join([cls for _, cls in mixins] + ["tk.Tk"])
    parts = ["\n".join(header), "", f"class App({bases}):"]
    # 类属性 + 未搬走的方法，保持原顺序
    for n in app.body:
        if isinstance(n, ast.Assign):
            parts.append(slice_node(src,n))
        elif isinstance(n, ast.FunctionDef) and n.name not in moved_names:
            parts.append(slice_node(src,n))
    # 只认 `if __name__ == "__main__":`，不能拿第一个 If（模块级还有 `if PORTABLE:`，
    # 拿错会把入口整段丢掉，exe 一跑就静默退出——踩过）。
    tail = None
    for n in tree.body:
        if isinstance(n, ast.If) and "__name__" in ast.dump(n.test):
            tail = n
            break
    body = "\n\n".join(p for p in parts if p.strip())
    text = body + "\n\n\n" + (slice_node(src,tail) if tail else "")
    with open(APP, "w", encoding="utf-8", newline="\n") as f:
        f.write(text.rstrip() + "\n")


def already_split():
    """ui/ 下已经生成过哪些模块（按文件存在判断）。"""
    out = {}
    if os.path.isdir(UI):
        for fn in sorted(os.listdir(UI)):
            if fn.endswith(".py") and fn not in ("__init__.py", "common.py", "theme.py"):
                mod = fn[:-3]
                if mod in MANIFEST:
                    out[mod] = MANIFEST[mod]
    return out


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "backup"
    mods = list(MANIFEST) if which == "all" else [which]
    src, tree, app = read_app()
    nodes = module_block(tree)
    names = exported_names(nodes)
    os.makedirs(UI, exist_ok=True)
    write_common(src, tree, nodes, names)
    done = already_split()
    mixins, moved = [], set()
    # 先登记已拆好的模块（只进头部，不再搬）
    for mod, (cls_name, methods) in done.items():
        if mod not in mods:
            mixins.append((mod, cls_name))
            moved.update(methods)
    for mod in mods:
        cls_name, methods = MANIFEST[mod]
        write_mixin(mod, cls_name, methods, src, app)
        mixins.append((mod, cls_name))
        moved.update(methods)
    write_app(tree, app, src, moved, mixins)
    print(f"拆出 {len(mixins)} 个模块，搬走 {len(moved)} 个方法；app.py 重新生成")


if __name__ == "__main__":
    main()
