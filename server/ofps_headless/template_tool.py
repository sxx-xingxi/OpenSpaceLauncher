# -*- coding: utf-8 -*-
"""把某个账号的存档导出成模板文件 / 从模板文件导入。

模板文件格式（gzip 压缩的 JSON）：
    {"version": 1, "source_uid": 1000001, "name": "示例账号",
     "tables": {"characters": {"cols": [...], "rows": [[...], ...]}, ...}}

BLOB 字段用 base64 存，其余保持原类型，所以整个文件是自解释的：
换一台机器、换一个库，只要表结构没变就能直接灌进去。
"""
import base64
import gzip
import json
import os
import sqlite3

SKIP_TABLES = ("players",)


def _all_tables(con):
    return [r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]


def export(con, uid, path, name=None, note=None, created_at=None):
    """把 uid 的所有行写进 path（覆盖）。返回 (表数, 行数)。"""
    import datetime
    con = getattr(con, "_conn", con)  # 允许直接传 of-ps 的 db_warp
    out = {"version": 1, "source_uid": int(uid),
           "created_at": created_at or datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
           "tables": {}}
    if name:
        out["name"] = str(name)
    if note is not None:
        out["note"] = str(note)
    n_rows = 0
    for t in _all_tables(con):
        if t in SKIP_TABLES:
            continue
        qt = '"' + t.replace('"', '""') + '"'
        cols = [r[1] for r in con.execute("PRAGMA table_info(%s)" % qt)]
        if "player_id" not in cols:
            continue
        sel = ",".join('"' + c.replace('"', '""') + '"' for c in cols)
        rows = con.execute("SELECT %s FROM %s WHERE player_id=?" % (sel, qt), (uid,)).fetchall()
        if not rows:
            continue
        packed = []
        for r in rows:
            line = []
            for v in r:
                if isinstance(v, (bytes, bytearray)):
                    line.append({"__b64__": base64.b64encode(bytes(v)).decode("ascii")})
                else:
                    line.append(v)
            packed.append(line)
        out["tables"][t] = {"cols": cols, "rows": packed}
        n_rows += len(packed)

    # players 行（除 player_id / player_name）也带上，队伍/等级/解锁都在这里
    pcols = [r[1] for r in con.execute("PRAGMA table_info(players)")]
    pset = [c for c in pcols if c not in ("player_id", "player_name")]
    row = con.execute("SELECT %s FROM players WHERE player_id=?" %
                      ",".join('"' + c + '"' for c in pset), (uid,)).fetchone()
    if row:
        line = []
        for v in row:
            if isinstance(v, (bytes, bytearray)):
                line.append({"__b64__": base64.b64encode(bytes(v)).decode("ascii")})
            else:
                line.append(v)
        out["players"] = {"cols": pset, "rows": [line]}
        if not name:  # 没指定模板名时才用玩家名，否则会把手填的名字覆盖掉
            nm = con.execute("SELECT player_name FROM players WHERE player_id=?", (uid,)).fetchone()
            out["name"] = (nm[0] if nm else "") or ""

    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with gzip.open(path, "wb") as f:
        f.write(json.dumps(out, ensure_ascii=False).encode("utf-8"))
    return len(out["tables"]), n_rows


def load(path):
    with gzip.open(path, "rb") as f:
        return json.loads(f.read().decode("utf-8"))


def _val(v):
    if isinstance(v, dict) and "__b64__" in v:
        return base64.b64decode(v["__b64__"])
    return v


def import_into(con, pid, tpl):
    """把模板灌进 pid（先删后插，逐行 execute，失败回滚该表）。返回 {表: 行数}。"""
    con = getattr(con, "_conn", con)  # 允许直接传 of-ps 的 db_warp
    copied = {}
    for t, spec in (tpl.get("tables") or {}).items():
        cols = spec["cols"]
        rows = spec["rows"]
        if not rows:
            continue
        qt = '"' + t.replace('"', '""') + '"'
        sel = ",".join('"' + c.replace('"', '""') + '"' for c in cols)
        ph = ",".join(["?"] * len(cols))
        bak = con.execute("SELECT %s FROM %s WHERE player_id=?" % (sel, qt), (pid,)).fetchall()
        con.execute("DELETE FROM %s WHERE player_id=?" % qt, (pid,))
        try:
            for r in rows:
                con.execute("INSERT OR REPLACE INTO %s(%s) VALUES(%s)" % (qt, sel, ph),
                            (pid,) + tuple(_val(v) for v in r[1:]))
        except Exception:
            con.execute("DELETE FROM %s WHERE player_id=?" % qt, (pid,))
            for b in bak:
                con.execute("INSERT OR REPLACE INTO %s(%s) VALUES(%s)" % (qt, sel, ph), tuple(b))
            raise
        copied[t] = len(rows)

    pl = tpl.get("players")
    if pl and pl.get("rows"):
        cols = pl["cols"]
        vals = [_val(v) for v in pl["rows"][0]]
        con.execute("UPDATE players SET %s WHERE player_id=?" %
                    ",".join('"%s"=?' % c for c in cols), tuple(vals) + (pid,))
    return copied


def head(path):
    """只取模板文件的元信息（表数/行数/名称/备注），用于列表展示。"""
    d = load(path)
    rows = 0
    for v in (d.get("tables") or {}).values():
        rows += len(v.get("rows") or [])
    rows += len((d.get("players") or {}).get("rows") or [])
    return {"name": d.get("name") or "",
            "note": d.get("note") or "",
            "source_uid": d.get("source_uid") or 0,
            "created_at": d.get("created_at") or "",
            "tables": len(d.get("tables") or {}),
            "rows": rows}
