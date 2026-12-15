"""拆分校验：把「方法体一个字符都没变」变成机器可验的断言。

用法：
    python tools/split_check.py snapshot   # 拆分前，生成 tools/before.json
    python tools/split_check.py check      # 拆分后，逐条比对

比对规则：
  - 方法/函数按「名字 -> 源码哈希」比。哈希前先 dedent、去掉行尾空白，
    这样把方法从 app.py 搬到 ui/xxx.py（缩进层级不变或变化）都不影响判断。
  - 只要有一条「消失」或「内容变了」就返回非零，并列出前 20 条。
  - 新增的方法不算错（拆分时可能补 getter），但会单独列出来提示。
"""

import ast
import hashlib
import json
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)              # 01_工具/launcher
BEFORE = os.path.join(HERE, "before.json")


def slice_node(src, node):
    """取节点完整源码（含首行缩进）。

    ast.get_source_segment 会从首行的 col_offset 开始切，等于把首行缩进吃掉，
    搬进 Mixin 后就会出现「class 下面 def 顶格」的语法错误。这里按行切。
    """
    lines = src.splitlines()
    return "\n".join(lines[node.lineno - 1: node.end_lineno])


def _norm(src: str) -> str:
    return "\n".join(line.rstrip() for line in textwrap.dedent(src).strip().splitlines())


def _hash(src: str) -> str:
    return hashlib.sha1(_norm(src).encode("utf-8")).hexdigest()[:16]


def _scan_file(path):
    """返回 {key: hash}，key 形如 'Class.method' 或 'func' 或 'const:NAME'。"""
    text = open(path, encoding="utf-8").read()
    tree = ast.parse(text)
    out = {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    seg = slice_node(text,sub)
                    if seg:
                        # App 与各 XxxMixin 的方法按裸名比（搬移不改类名前缀的语义）；
                        # 其他类（Job、ctypes 结构）保留类名前缀，避免 __init__ 重名打架。
                        bare = node.name == "App" or node.name.endswith("Mixin")
                        key = sub.name if bare else f"{node.name}.{sub.name}"
                        out[key] = _hash(seg)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            seg = slice_node(text,node)
            if seg:
                out[node.name] = _hash(seg)
        elif isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id.isupper():
                    seg = slice_node(text,node)
                    if seg:
                        out[f"const:{tgt.id}"] = _hash(seg)
    return out


def _targets():
    files = [os.path.join(ROOT, "app.py")]
    ui = os.path.join(ROOT, "ui")
    if os.path.isdir(ui):
        for name in sorted(os.listdir(ui)):
            if name.endswith(".py"):
                files.append(os.path.join(ui, name))
    return [f for f in files if os.path.isfile(f)]


def snapshot(path=None):
    """记基线。拆分后代码分散在 app.py + ui/*.py，必须扫同一批文件，
    否则基线只有 app.py 的二十几项，check 会把整片方法都判成「新增」。"""
    files = [path] if path else _targets()
    data = {}
    for f in files:
        data.update(_scan_file(f))
    with open(BEFORE, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1, sort_keys=True)
    print(f"snapshot: {len(data)} 项 <- {len(files)} 个文件 -> {BEFORE}")
    return 0


def check():
    if not os.path.isfile(BEFORE):
        print("还没有 before.json，先跑 snapshot")
        return 2
    before = json.load(open(BEFORE, encoding="utf-8"))
    now = {}
    dup = []
    for path in _targets():
        part = _scan_file(path)
        for k, v in part.items():
            if k in now:
                dup.append(k)
            now[k] = v
    missing = [k for k in before if k not in now]
    changed = [k for k in before if k in now and now[k] != before[k]]
    added = [k for k in now if k not in before]

    print(f"拆分前 {len(before)} 项 / 现在 {len(now)} 项（扫了 {len(_targets())} 个文件）")
    if missing:
        print(f"[缺] {len(missing)} 项: {missing[:20]}")
    if changed:
        print(f"[变] {len(changed)} 项: {changed[:20]}")
    if dup:
        print(f"[重名] {len(dup)} 项（同名方法出现在多个类里，可能搬错）: {dup[:20]}")
    if added:
        print(f"[新增] {len(added)} 项: {added[:20]}")
    if missing or changed:
        print("结果：失败（拆分改了内容，回退重修）")
        return 1
    print("结果：通过（方法体逐条一致）")
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "snapshot":
        raise SystemExit(snapshot(sys.argv[2] if len(sys.argv) > 2 else None))
    raise SystemExit(check())
