"""单账号存档的 zip 导出 / 导入。

只处理 player.db：players、users，以及所有带 player_id 列的表。
BLOB 用 base64 存在 JSON 里；导入前必须先停服，调用方负责检查端口。
"""
import base64
import json
import os
import sqlite3
import time
import zipfile


FORMAT = 'openfield-account'
VERSION = 1
MAX_MANIFEST = 1024 * 1024
MAX_DATA = 64 * 1024 * 1024


def _q(name):
    return '"' + str(name).replace('"', '""') + '"'


def _connect_ro(db):
    uri = 'file:' + os.path.abspath(db).replace('\\', '/') + '?mode=ro'
    return sqlite3.connect(uri, uri=True, timeout=10)


def _columns(conn, table):
    return [r[1] for r in conn.execute('PRAGMA table_info(%s)' % _q(table))]


def _table_info(conn, table):
    return list(conn.execute('PRAGMA table_info(%s)' % _q(table)))


def _all_tables(conn):
    return [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]


def _player_tables(conn):
    out = []
    for name in _all_tables(conn):
        cols = _columns(conn, name)
        if name != 'players' and 'player_id' in cols:
            out.append((name, cols))
    return out


def _row_to_dict(cols, row):
    d = {}
    for c, v in zip(cols, row):
        if isinstance(v, (bytes, bytearray, memoryview)):
            d[c] = {'__b64__': base64.b64encode(bytes(v)).decode('ascii')}
        else:
            d[c] = v
    return d


def _dict_to_row(cols, d):
    vals = []
    for c in cols:
        v = d.get(c)
        if isinstance(v, dict) and '__b64__' in v:
            v = base64.b64decode(v['__b64__'])
        vals.append(v)
    return vals


def _safe_name(name):
    s = ''.join(ch for ch in str(name or 'account') if ch not in '\\/:*?"<>|').strip()
    return s[:40] or 'account'


def _uid_used(conn, uid):
    return bool(conn.execute('SELECT 1 FROM players WHERE player_id=?', (uid,)).fetchone()) or \
        bool(conn.execute('SELECT 1 FROM users WHERE id=?', (uid,)).fetchone())


def _free_uid(conn):
    n = 1000000
    while n < 1100000:
        if not _uid_used(conn, n):
            return n
        n += 1
    raise ValueError('找不到可用的 uid')


def export_account(db, uid, out_dir):
    """导出 uid 的全部数据，返回 {ok,file,size,manifest} 或 {ok:False,error}。"""
    try:
        uid = int(uid)
    except (TypeError, ValueError):
        return {'ok': False, 'error': 'uid 不是数字'}
    if uid <= 0:
        return {'ok': False, 'error': 'uid 必须大于 0'}
    if not os.path.isfile(db):
        return {'ok': False, 'error': '找不到数据库：%s' % db}

    try:
        conn = _connect_ro(db)
        try:
            pcols = _columns(conn, 'players')
            prow = conn.execute('SELECT * FROM players WHERE player_id=?', (uid,)).fetchone()
            if not prow:
                return {'ok': False, 'error': '数据库里没有 uid=%s 的玩家' % uid}
            player = _row_to_dict(pcols, prow)

            ucols = _columns(conn, 'users')
            urow = conn.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()
            user = _row_to_dict(ucols, urow) if urow else {}

            tables = {}
            for name, cols in _player_tables(conn):
                rows = conn.execute('SELECT * FROM %s WHERE player_id=?' % _q(name), (uid,)).fetchall()
                if rows:
                    tables[name] = [_row_to_dict(cols, row) for row in rows]
        finally:
            conn.close()
    except Exception as exc:  # noqa: BLE001
        return {'ok': False, 'error': '%s: %s' % (type(exc).__name__, exc)}

    manifest = {
        'format': FORMAT,
        'version': VERSION,
        'uid': uid,
        'username': user.get('username') or '',
        'name': player.get('player_name') or '',
        'level': player.get('level') or 0,
        'exported_at': time.strftime('%Y-%m-%d %H:%M:%S'),
        'rows': {k: len(v) for k, v in tables.items()},
    }
    try:
        os.makedirs(out_dir, exist_ok=True)
        base = '%s-%s-%s' % (_safe_name(manifest['name']), uid, time.strftime('%Y%m%d-%H%M%S'))
        out = os.path.join(out_dir, base + '.zip')
        k = 1
        while os.path.exists(out):
            k += 1
            out = os.path.join(out_dir, '%s-%d.zip' % (base, k))
        with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2))
            z.writestr('data.json', json.dumps(
                {'player': player, 'user': user, 'tables': tables}, ensure_ascii=False))
    except Exception as exc:  # noqa: BLE001
        return {'ok': False, 'error': '写导出文件失败：%s: %s' % (type(exc).__name__, exc)}
    return {'ok': True, 'file': out, 'size': os.path.getsize(out), 'manifest': manifest}


def read_pack(zip_path):
    """读取并校验压缩包，返回 {ok,manifest,data,uid} 或 {ok:False,error}。"""
    if not zip_path or not os.path.isfile(zip_path):
        return {'ok': False, 'error': '找不到账号存档文件'}
    try:
        with zipfile.ZipFile(zip_path) as z:
            names = set(z.namelist())
            if 'manifest.json' not in names or 'data.json' not in names:
                return {'ok': False, 'error': '不是账号存档：缺少 manifest.json 或 data.json'}
            for name, limit in (('manifest.json', MAX_MANIFEST), ('data.json', MAX_DATA)):
                if z.getinfo(name).file_size > limit:
                    return {'ok': False, 'error': '账号存档太大，拒绝读取'}
            manifest = json.loads(z.read('manifest.json').decode('utf-8'))
            data = json.loads(z.read('data.json').decode('utf-8'))
    except (OSError, zipfile.BadZipFile, ValueError, UnicodeDecodeError) as exc:
        return {'ok': False, 'error': '读不了这个压缩包：%s' % exc}
    if not isinstance(manifest, dict) or manifest.get('format') != FORMAT:
        return {'ok': False, 'error': '不是 OSL 账号存档（format 不匹配）'}
    try:
        version = int(manifest.get('version') or 0)
    except (TypeError, ValueError):
        version = 0
    if version > VERSION:
        return {'ok': False, 'error': '账号存档版本太新，先升级启动器'}
    if not isinstance(data, dict):
        return {'ok': False, 'error': '账号存档内容不完整'}
    player = data.get('player')
    if not isinstance(player, dict) or not player:
        return {'ok': False, 'error': '账号存档里没有角色数据'}
    if not isinstance(data.get('user', {}), dict) or not isinstance(data.get('tables', {}), dict):
        return {'ok': False, 'error': '账号存档的用户或数据表格式不对'}
    try:
        uid = int(manifest.get('uid') or player.get('player_id') or 0)
    except (TypeError, ValueError):
        uid = 0
    if uid <= 0:
        return {'ok': False, 'error': '账号存档里的 uid 无效'}
    return {'ok': True, 'manifest': manifest, 'data': data, 'uid': uid}


def pack_info(db, zip_path):
    """给导入确认框用：只读包信息和当前库里的 uid/用户名占用情况。"""
    rp = read_pack(zip_path)
    if not rp.get('ok'):
        return rp
    manifest, data, uid = rp['manifest'], rp['data'], rp['uid']
    player = data.get('player') or {}
    user = data.get('user') or {}
    tables = data.get('tables') or {}
    row_count = sum(len(v) for v in tables.values() if isinstance(v, list))
    username = str(user.get('username') or manifest.get('username') or '')
    uid_used = False
    username_used = False
    error = ''
    try:
        conn = _connect_ro(db)
        try:
            uid_used = _uid_used(conn, uid)
            if username:
                username_used = bool(conn.execute(
                    'SELECT 1 FROM users WHERE username=?', (username,)).fetchone())
        finally:
            conn.close()
    except Exception as exc:  # noqa: BLE001
        error = str(exc)
    try:
        level = int(player.get('level') or manifest.get('level') or 0)
    except (TypeError, ValueError):
        level = 0
    return {
        'ok': True, 'file': zip_path, 'uid': uid, 'uidInUse': uid_used,
        'username': username, 'usernameInUse': username_used,
        'name': str(player.get('player_name') or manifest.get('name') or ''),
        'level': level,
        'tables': len(tables), 'rows': row_count, 'dbError': error,
    }


def _backup_db(db, backup_dir):
    os.makedirs(backup_dir, exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    out = os.path.join(backup_dir, 'player_before_account_import_%s.db' % stamp)
    k = 1
    while os.path.exists(out):
        k += 1
        out = os.path.join(backup_dir, 'player_before_account_import_%s-%d.db' % (stamp, k))
    src = _connect_ro(db)
    dst = sqlite3.connect(out)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    return out


def _insert(conn, table, cols, data):
    names = [c for c in cols if c in data]
    if not names:
        return
    sql = 'INSERT INTO %s (%s) VALUES (%s)' % (
        _q(table), ','.join(_q(c) for c in names), ','.join('?' * len(names)))
    vals = []
    for c in names:
        v = data[c]
        if isinstance(v, dict) and '__b64__' in v:
            v = base64.b64decode(v['__b64__'])
        vals.append(v)
    conn.execute(sql, vals)


def import_account(db, zip_path, target_uid=None, overwrite=False, backup_dir=None):
    """把包写进 player.db；返回 {ok,uid,rows,backup,...} 或 {ok:False,error}。

    target_uid 为空时优先用包里的 uid，被占用则自动分配；提供 target_uid 时
    必须配套 overwrite=True，否则 uid 占用会拒绝。失败一定回滚。
    """
    rp = read_pack(zip_path)
    if not rp.get('ok'):
        return rp
    manifest, data, pack_uid = rp['manifest'], rp['data'], rp['uid']
    if not isinstance(data.get('user'), dict) or not data.get('user'):
        return {'ok': False, 'error': '账号存档里没有登录信息，导入后不能登录'}
    if not isinstance(data.get('player'), dict) or not data.get('player'):
        return {'ok': False, 'error': '账号存档里没有角色数据'}
    if not os.path.isfile(db):
        return {'ok': False, 'error': '找不到数据库：%s' % db}

    target = 0
    if target_uid not in (None, '', 0, '0'):
        try:
            target = int(target_uid)
        except (TypeError, ValueError):
            return {'ok': False, 'error': '目标 uid 不是数字'}
        if target <= 0:
            return {'ok': False, 'error': '目标 uid 必须大于 0'}
        if not overwrite:
            return {'ok': False, 'error': '指定了 uid 但没有开启覆盖'}
    if overwrite and not target:
        return {'ok': False, 'error': '覆盖模式需要指定当前账号 uid'}

    backup_dir = backup_dir or os.path.join(os.path.dirname(os.path.abspath(db)), 'account_backup')
    try:
        backup = _backup_db(db, backup_dir)
    except Exception as exc:  # noqa: BLE001
        return {'ok': False, 'error': '导入前备份失败，已取消：%s: %s' % (type(exc).__name__, exc)}

    conn = sqlite3.connect(db, timeout=15)
    conn.isolation_level = None
    try:
        conn.execute('BEGIN IMMEDIATE')
        uid = target if target else pack_uid
        exists = _uid_used(conn, uid)
        if target:
            if exists and not overwrite:
                raise ValueError('uid=%s 已存在；要覆盖请先确认' % uid)
        elif exists:
            uid = _free_uid(conn)
            exists = False

        if exists and overwrite:
            keep_user = bool(conn.execute(
                'SELECT 1 FROM users WHERE id=?', (uid,)).fetchone())
            for name, _cols in _player_tables(conn):
                conn.execute('DELETE FROM %s WHERE player_id=?' % _q(name), (uid,))
            conn.execute('DELETE FROM players WHERE player_id=?', (uid,))
            if not keep_user:
                conn.execute('DELETE FROM users WHERE id=?', (uid,))
        else:
            keep_user = False

        if not keep_user:
            user = dict(data.get('user') or {})
            base = str(user.get('username') or 'import%d' % uid).strip() or ('import%d' % uid)
            uname = base
            k = 1
            while conn.execute('SELECT 1 FROM users WHERE username=? AND id<>?', (uname, uid)).fetchone():
                k += 1
                uname = '%s_%d' % (base, k)
            ucols = _columns(conn, 'users')
            user_row = {c: user.get(c) for c in ucols}
            user_row['id'] = uid
            user_row['username'] = uname
            _insert(conn, 'users', ucols, user_row)
            out_username = uname
        else:
            urow = conn.execute('SELECT username FROM users WHERE id=?', (uid,)).fetchone()
            out_username = str(urow[0]) if urow else ''

        player = dict(data.get('player') or {})
        player['player_id'] = uid
        pcols = _columns(conn, 'players')
        _insert(conn, 'players', pcols, {c: player.get(c) for c in pcols})

        table_map = {name: _table_info(conn, name) for name, _cols in _player_tables(conn)}
        rows = 0
        touched = {}
        for name, raw_rows in (data.get('tables') or {}).items():
            info = table_map.get(name)
            if not info or not isinstance(raw_rows, list):
                continue
            cols = [r[1] for r in info]
            pk = [r for r in info if r[5]]
            drop_auto_id = (len(pk) == 1 and pk[0][1] == 'id' and
                            str(pk[0][2] or '').upper().startswith('INTEGER'))
            use_cols = [c for c in cols if not (drop_auto_id and c == 'id')]
            n = 0
            for raw in raw_rows:
                if not isinstance(raw, dict):
                    continue
                row = {c: raw.get(c) for c in use_cols if c in raw}
                row['player_id'] = uid
                _insert(conn, name, use_cols, row)
                n += 1
            if n:
                touched[name] = n
                rows += n

        conn.execute('COMMIT')
        return {'ok': True, 'uid': uid, 'rows': rows, 'tables': touched, 'backup': backup,
                'name': str(player.get('player_name') or ''), 'overwrite': bool(exists and overwrite),
                'keptUser': bool(keep_user), 'username': out_username, 'file': zip_path}
    except Exception as exc:  # noqa: BLE001
        try:
            conn.execute('ROLLBACK')
        except Exception:
            pass
        return {'ok': False, 'error': '%s: %s' % (type(exc).__name__, exc), 'backup': backup}
    finally:
        conn.close()
