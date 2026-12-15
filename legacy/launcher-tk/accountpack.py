# -*- coding: utf-8 -*-
"""账号存档的导出 / 导入（zip 压缩包）。

设计要点
- 直接操作 of-ps 的 player.db，**要求服务端已停止**（服务端 IN_MEMORY，运行中写库会被覆盖）。
- 只搬「带 player_id 列」的表 + players 本身 + users 里的那一行。
- BLOB 字段（unlock_functions / team 之类）用 base64 存，JSON 里不丢字节。
- 导出包结构：
    manifest.json   uid / 用户名 / 角色名 / 等级 / 导出时间 / 表行数
    data.json       {"tables": {表名: [行...]}, "player": {...}, "user": {...}}
"""

import base64
import json
import os
import sqlite3
import time
import zipfile


def _db_path(ofps_dir):
    return os.path.join(ofps_dir, "player.db")


def _tables_with_player_id(conn):
    names = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    out = []
    for n in names:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(%s)" % n)]
        if "player_id" in cols and n != "players":
            out.append((n, cols))
    return out


def _row_to_dict(cols, row):
    d = {}
    for c, v in zip(cols, row):
        if isinstance(v, (bytes, bytearray)):
            d[c] = {"__b64__": base64.b64encode(bytes(v)).decode("ascii")}
        else:
            d[c] = v
    return d


def _dict_to_row(cols, d):
    vals = []
    for c in cols:
        v = d.get(c)
        if isinstance(v, dict) and "__b64__" in v:
            v = base64.b64decode(v["__b64__"])
        vals.append(v)
    return vals


def export_account(ofps_dir, uid, out_dir):
    """导出 uid 的全部数据，返回 (ok, 路径或错误信息)。"""
    path = _db_path(ofps_dir)
    if not os.path.exists(path):
        return False, "找不到数据库：%s" % path
    conn = sqlite3.connect("file:%s?mode=ro" % path.replace("\\", "/"), uri=True)
    try:
        prow = conn.execute("SELECT * FROM players WHERE player_id=?", (uid,)).fetchone()
        if not prow:
            return False, "数据库里没有 uid=%s 的玩家" % uid
        pcols = [r[1] for r in conn.execute("PRAGMA table_info(players)")]
        player = _row_to_dict(pcols, prow)

        urow = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if urow:
            ucols = [r[1] for r in conn.execute("PRAGMA table_info(users)")]
            user = _row_to_dict(ucols, urow)
        else:
            user = {}

        tables = {}
        for name, cols in _tables_with_player_id(conn):
            rows = conn.execute("SELECT * FROM %s WHERE player_id=?" % name, (uid,)).fetchall()
            if rows:
                tables[name] = [_row_to_dict(cols, r) for r in rows]
    finally:
        conn.close()

    manifest = {
        "format": "openfield-account",
        "version": 1,
        "uid": uid,
        "username": user.get("username") or "",
        "name": player.get("player_name") or "",
        "level": player.get("level") or 0,
        "exported_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "rows": {k: len(v) for k, v in tables.items()},
    }
    os.makedirs(out_dir, exist_ok=True)
    safe = "".join(ch for ch in (manifest["name"] or "account") if ch not in '\\/:*?"<>|').strip() or "account"
    out = os.path.join(out_dir, "%s-%s-%s.zip" % (safe, uid, time.strftime("%Y%m%d-%H%M%S")))
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        z.writestr("data.json", json.dumps({"player": player, "user": user, "tables": tables},
                                           ensure_ascii=False))
    return True, out


def read_pack(zip_path):
    """读压缩包，返回 (manifest, payload)。"""
    with zipfile.ZipFile(zip_path) as z:
        m = json.loads(z.read("manifest.json").decode("utf-8"))
        d = json.loads(z.read("data.json").decode("utf-8"))
    return m, d


def import_account(ofps_dir, zip_path, target_uid=None, overwrite=False):
    """把压缩包写进 player.db。

    target_uid 为空 → 新建账号（uid 自动分配，或用包里的 uid 若未被占用）
    overwrite=True 且 target_uid 已存在 → 先清空该 uid 再写入
    返回 (ok, 信息)
    """
    path = _db_path(ofps_dir)
    if not os.path.exists(path):
        return False, "找不到数据库：%s" % path
    manifest, payload = read_pack(zip_path)
    conn = sqlite3.connect(path)
    try:
        cur = conn.cursor()
        # 选一个可用的 uid
        uid = int(target_uid or manifest.get("uid") or 0)
        exists = bool(cur.execute("SELECT 1 FROM players WHERE player_id=?", (uid,)).fetchone()) \
            or bool(cur.execute("SELECT 1 FROM users WHERE id=?", (uid,)).fetchone())
        if exists and not overwrite:
            if target_uid:
                return False, "目标 uid=%s 已存在；要覆盖请勾选「覆盖」" % uid
            # 自动找一个空号
            n = 1000000
            while cur.execute("SELECT 1 FROM players WHERE player_id=?", (n,)).fetchone() or \
                    cur.execute("SELECT 1 FROM users WHERE id=?", (n,)).fetchone():
                n += 1
            uid = n
            overwrite = False
        elif not exists:
            overwrite = False

        if overwrite:
            for name, _cols in _tables_with_player_id(conn):
                cur.execute("DELETE FROM %s WHERE player_id=?" % name, (uid,))
            cur.execute("DELETE FROM players WHERE player_id=?", (uid,))
            cur.execute("DELETE FROM users WHERE id=?", (uid,))

        # users（用户名重复就加后缀）
        user = payload.get("user") or {}
        if user:
            uname = user.get("username") or ("import%d" % uid)
            base = uname
            k = 1
            while cur.execute("SELECT 1 FROM users WHERE username=? AND id<>?",
                              (uname, uid)).fetchone():
                k += 1
                uname = "%s_%d" % (base, k)
            ucols = [r[1] for r in cur.execute("PRAGMA table_info(users)")]
            vals = _dict_to_row(ucols, dict(user, id=uid, username=uname))
            cur.execute("INSERT INTO users (%s) VALUES (%s)" %
                        (",".join(ucols), ",".join("?" * len(ucols))), vals)

        # players
        player = dict(payload.get("player") or {})
        player["player_id"] = uid
        pcols = [r[1] for r in cur.execute("PRAGMA table_info(players)")]
        vals = _dict_to_row(pcols, player)
        cur.execute("INSERT INTO players (%s) VALUES (%s)" %
                    (",".join(pcols), ",".join("?" * len(pcols))), vals)

        # 其它表
        n_rows = 0
        for name, rows in (payload.get("tables") or {}).items():
            cols = [r[1] for r in cur.execute("PRAGMA table_info(%s)" % name)]
            if not cols or "player_id" not in cols:
                continue
            for row in rows:
                row = dict(row, player_id=uid)
                cur.execute("INSERT INTO %s (%s) VALUES (%s)" %
                            (name, ",".join(cols), ",".join("?" * len(cols))),
                            _dict_to_row(cols, row))
                n_rows += 1
        conn.commit()
        return True, "已导入到 uid=%s（%s），共写入 %d 行" % (
            uid, player.get("player_name") or "未命名", n_rows)
    except Exception as e:
        conn.rollback()
        return False, "%s: %s" % (type(e).__name__, e)
    finally:
        conn.close()
