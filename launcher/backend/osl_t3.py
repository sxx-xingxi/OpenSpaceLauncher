"""OSL 启动器后端：T3（存档模板 / 最近操作）。"""
import json
import os
import time
import urllib.request

GM_PORT = 21001
core = None
DATA = None


def configure(core_mod, data_dir):
    global core, DATA
    core = core_mod
    DATA = data_dir


def _opener():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _gm_get(path, timeout=20):
    with _opener().open('http://127.0.0.1:%d%s' % (GM_PORT, path), timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8', 'ignore'))


def _gm_post(path, payload, timeout=40):
    body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request('http://127.0.0.1:%d%s' % (GM_PORT, path),
                                 data=body, headers={'Content-Type': 'application/json'})
    with _opener().open(req, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8', 'ignore'))


def _ops_path():
    d = DATA or os.path.join(os.path.expanduser('~'), 'OSL')
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    return os.path.join(d, 'ops.jsonl')


def ops_append(text):
    text = (text or '').strip()
    if not text:
        return
    rec = {'ts': int(time.time()), 'text': text[:160]}
    try:
        with open(_ops_path(), 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    except Exception:
        pass


def cmd_ops_recent(a):
    n = int(a.get('n') or 12)
    p = _ops_path()
    if not os.path.isfile(p):
        return {'ok': True, 'list': []}
    out = []
    with open(p, encoding='utf-8', errors='ignore') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except Exception:
                continue
    out = out[-n:][::-1]
    for x in out:
        x['time'] = time.strftime('%m-%d %H:%M', time.localtime(int(x.get('ts') or 0)))
    return {'ok': True, 'list': out}


def _scan_templates():
    """直接扫模板目录：不依赖服务端。顺手读出 name/note/level（players 行里的 level）。"""
    import gzip
    out = []
    for d in _tpl_dirs():
        if not os.path.isdir(d):
            continue
        seen = set(x['id'] for x in out)
        for fn in sorted(os.listdir(d)):
            if not fn.lower().endswith('.json.gz'):
                continue
            tid = fn[:-len('.json.gz')]
            if tid in seen:
                continue
            path = os.path.join(d, fn)
            st = os.stat(path)
            item = {'id': tid, 'name': tid, 'note': '', 'size': st.st_size,
                    'mtime': int(st.st_mtime), 'tables': 0, 'rows': 0}
            try:
                with gzip.open(path, 'rt', encoding='utf-8') as f:
                    d0 = json.loads(f.read(2000000))
                item['name'] = d0.get('name') or tid
                item['note'] = d0.get('note') or ''
                item['tables'] = len(d0.get('tables') or {})
                try:
                    item['rows'] = sum(len((v or {}).get('rows') or [])
                                       for v in (d0.get('tables') or {}).values()
                                       if isinstance(v, dict))
                except Exception:
                    item['rows'] = 0
                if d0.get('source_uid') is not None:
                    item['source_uid'] = d0.get('source_uid')
                if d0.get('created_at'):
                    item['created'] = str(d0.get('created_at'))
                pl = d0.get('players') or {}
                cols = pl.get('cols') or []
                rows = pl.get('rows') or []
                if 'level' in cols and rows:
                    item['level'] = rows[0][cols.index('level')]
            except Exception:
                pass
            out.append(item)
            seen.add(tid)
    for it in out:
        it['time'] = time.strftime('%m-%d %H:%M', time.localtime(it['mtime'])) if it.get('mtime') else '—'
        it['sizeText'] = ('%.0f KB' % (it['size'] / 1024.0)) if it.get('size') else '—'
    return out


def cmd_templates_list(a):
    if not core.port_open(GM_PORT):
        return {'ok': True, 'list': _scan_templates(), 'offline': True}
    try:
        r = _gm_get('/templates', timeout=6)
        lst = (r or {}).get('templates') or []
        scan = {}
        for x in _scan_templates():
            scan[str(x.get('id'))] = x
        for it in lst:
            ts = it.get('mtime') or 0
            it['time'] = time.strftime('%m-%d %H:%M', time.localtime(ts)) if ts else '—'
            sz = it.get('size') or 0
            it['sizeText'] = ('%.0f KB' % (sz / 1024.0)) if sz else '—'
            # 服务端 /templates 不带来源 uid、建号时间、表数行数，回模板文件里补齐
            base = scan.get(str(it.get('id'))) or {}
            for k in ('source_uid', 'created', 'tables', 'rows'):
                if it.get(k) in (None, '', 0) and base.get(k) not in (None, '', 0):
                    it[k] = base[k]
            if not it.get('level'):
                it['level'] = base.get('level')
        return {'ok': True, 'list': lst}
    except Exception:
        return {'ok': True, 'list': _scan_templates(), 'offline': True}


def cmd_templates_delete(a):
    tid = (a.get('id') or '').strip()
    if not tid:
        return {'ok': False, 'error': '缺少模板 id'}
    if '/' in tid or '\\' in tid or '..' in tid:
        return {'ok': False, 'error': '模板 id 不合法'}
    if core.port_open(GM_PORT):
        try:
            _gm_post('/template/delete', {'id': tid}, timeout=8)
            ops_append('删除模板「%s」' % tid)
            return {'ok': True, 'via': 'server'}
        except Exception:
            pass
    for d in _tpl_dirs():
        p = os.path.join(d, tid + '.json.gz')
        if os.path.isfile(p):
            try:
                os.remove(p)
            except Exception as e:
                return {'ok': False, 'error': '删除失败：%s' % e}
            ops_append('删除模板「%s」（离线）' % tid)
            return {'ok': True, 'via': 'local'}
    return {'ok': False, 'error': '找不到模板「%s」' % tid}


def _export_from_db(uid, name, note):
    """服务端没开时的兜底：直接读 player.db 生成同结构的模板（只读，不写库）。"""
    import gzip
    import sqlite3
    dbp = str(core.PATHS.get('db') or '')
    if not dbp or not os.path.isfile(dbp):
        return {'ok': False, 'error': '找不到 player.db'}
    con = sqlite3.connect('file:%s?mode=ro' % dbp.replace('\\', '/'), uri=True)
    try:
        tab_names = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()]
        out_tables = {}
        for t in tab_names:
            if t == 'players':
                continue
            cols = [r[1] for r in con.execute('PRAGMA table_info("%s")' % t).fetchall()]
            if 'player_id' not in cols:
                continue
            rows = con.execute('SELECT * FROM "%s" WHERE player_id=?' % t, (uid,)).fetchall()
            if rows:
                out_tables[t] = {'cols': cols, 'rows': [list(r) for r in rows]}
        pcols = [r[1] for r in con.execute('PRAGMA table_info("players")').fetchall()]
        prows = con.execute('SELECT * FROM players WHERE player_id=?', (uid,)).fetchall()
    finally:
        con.close()
    if not prows:
        return {'ok': False, 'error': '账号 %s 不在存档里' % uid}
    import base64

    def _cell(v):
        if isinstance(v, (bytes, bytearray)):
            return {'__b64__': base64.b64encode(bytes(v)).decode('ascii')}
        return v

    for t in out_tables.values():
        t['rows'] = [[_cell(c) for c in row] for row in t['rows']]
    prows = [[_cell(c) for c in row] for row in prows]
    nm = (name or '').strip() or ('模板-' + time.strftime('%m%d-%H%M'))
    d = {'version': 1, 'source_uid': uid, 'created_at': time.strftime('%Y-%m-%d %H:%M'),
         'tables': out_tables, 'name': nm, 'note': (note or '').strip(),
         'players': {'cols': pcols, 'rows': [list(r) for r in prows]}}
    tid = _safe_tid(nm)
    path = os.path.join(_tpl_dir(), tid + '.json.gz')
    base, n = path[:-len('.json.gz')], 1
    while os.path.exists(path):
        path = '%s-%d.json.gz' % (base, n); n += 1
    with gzip.open(path, 'wb') as f:
        f.write(json.dumps(d, ensure_ascii=False).encode('utf-8'))
    return {'ok': True, 'id': os.path.basename(path)[:-len('.json.gz')], 'path': path,
            'tables': len(out_tables), 'via': 'db'}


def cmd_templates_export(a):
    uid = int(a.get('uid') or 0)
    if not uid:
        return {'ok': False, 'error': '缺少 uid'}
    payload = {'uid': uid, 'name': (a.get('name') or '')[:40], 'note': (a.get('note') or '')[:80]}
    if not core.port_open(GM_PORT):
        fb = _export_from_db(uid, payload['name'], payload['note'])
        if fb.get('ok'):
            fb['warn'] = '服务端未启动，已改为直接读存档生成（数据可能滞后最新几秒）'
            ops_append('导出模板（离线读库）：账号 %s' % uid)
            return fb
        return {'ok': False, 'error': '服务端未启动（GM %d 不通），离线读库也失败：%s' % (GM_PORT, fb.get('error'))}
    try:
        r = _gm_post('/template/export', payload, timeout=60)
    except Exception as e:
        # 服务端没开 → 直接读库兜底，别把 URLError 原样丢给界面
        fb = _export_from_db(uid, payload['name'], payload['note'])
        if fb.get('ok'):
            fb['warn'] = '服务端未启动，已改为直接读存档生成（数据可能滞后最新几秒）'
            ops_append('导出模板（离线读库）：账号 %s' % uid)
            return fb
        return {'ok': False,
                'error': '服务端未启动（GM %d 不通），离线读库也失败：%s' % (GM_PORT, fb.get('error') or repr(e))}
    ops_append('导出模板：账号 %s' % uid)
    return {'ok': True, 'raw': r, 'via': 'server'}


def _tpl_dirs():
    """模板目录候选：打包版 resources/server/templates（服务端读的就是它），
    源码态 of-ps/templates 与冻结版 dist/templates。"""
    root = (core.PATHS.get('root') if (core and getattr(core, 'PATHS', None)) else None) or ''
    flat = (core.PATHS.get('templateDir') if (core and getattr(core, 'PATHS', None)) else '') or ''
    cands = [os.path.join(root, 'server', 'of-ps', 'templates'),
             os.path.join(root, '03_参考', 'of-ps', 'templates'),
             os.path.join(root, '03_参考', '_freeze', 'dist', 'templates')]
    if flat:
        cands.insert(0, flat)
    exe = (core.PATHS.get('exeDir') if (core and getattr(core, 'PATHS', None)) else None) or ''
    if exe and not flat:
        # 打包态 exeDir=resources\backend → resources\server\templates
        cands.insert(0, os.path.join(os.path.dirname(exe), 'server', 'templates'))
    return [d for d in cands if d]


def _tpl_dir():
    for d in _tpl_dirs():
        if os.path.isdir(d) and any(x.lower().endswith('.json.gz') for x in os.listdir(d)):
            return d
    d = _tpl_dirs()[0]
    os.makedirs(d, exist_ok=True)
    return d


def _safe_tid(name):
    keep = []
    for ch in str(name or ''):
        if ch.isalnum() or ch in '-_（）()':
            keep.append(ch)
        elif ch in ' \t':
            keep.append('-')
    tid = ''.join(keep).strip('-') or '模板'
    return tid[:40]


def cmd_templates_import(a):
    """从 .json.gz 导入一张模板。入参：{name?, b64}（b64 是文件原始字节的 base64）。"""
    import base64
    import binascii
    import gzip
    raw_b64 = a.get('b64') or ''
    if not raw_b64:
        return {'ok': False, 'error': '没有文件内容'}
    try:
        blob = base64.b64decode(raw_b64)
    except (binascii.Error, ValueError) as e:
        return {'ok': False, 'error': 'base64 解码失败：%s' % e}
    if len(blob) > 16 * 1024 * 1024:
        return {'ok': False, 'error': '文件超过 16 MB，不像是模板'}
    try:
        text = gzip.decompress(blob).decode('utf-8') if blob[:2] == b'\x1f\x8b' else blob.decode('utf-8')
        doc = json.loads(text)
    except Exception as e:
        return {'ok': False, 'error': '不是合法的模板文件（应为 gzip 的 json）：%s' % e}
    if not isinstance(doc, dict) or not isinstance(doc.get('tables'), dict):
        return {'ok': False, 'error': '模板结构不对：缺少 tables'}
    name = (a.get('name') or doc.get('name') or '导入模板').strip()
    d = _tpl_dir()
    base = _safe_tid(name)
    tid, i = base, 2
    while os.path.exists(os.path.join(d, tid + '.json.gz')):
        tid = '%s-%d' % (base, i)
        i += 1
    doc['name'] = tid
    path = os.path.join(d, tid + '.json.gz')
    data = json.dumps(doc, ensure_ascii=False).encode('utf-8')
    with open(path, 'wb') as f:
        f.write(gzip.compress(data))
    ops_append('导入模板「%s」' % tid)
    return {'ok': True, 'id': tid, 'path': path,
            'tables': len(doc.get('tables') or {})}


def note(cmd, args, data):
    a = args or {}
    d = data or {}
    try:
        if cmd == 'mail_send':
            to = a.get('to')
            tgt = '全部账号' if to == 'all' else str(to)
            n = d.get('sent')
            extra = ('，已送达 %s 封' % n) if n else ''
            ops_append('发邮件给 %s（%s 件%s）' % (tgt, len(a.get('items') or []), extra))
        elif cmd == 'give':
            ops_append('发放道具给 %s（%s 件，%s）' % (a.get('uid') or a.get('player') or '?',
                                                 len(a.get('items') or []),
                                                 '入包' if a.get('mode') == 'bag' else '邮件'))
        elif cmd == 'accounts_create':
            ops_append('新建账号 uid=%s' % ((d.get('raw') or {}).get('uid') or a.get('uid') or '?'))
        elif cmd == 'accounts_update':
            ops_append('改账号资料 uid=%s' % a.get('uid'))
        elif cmd == 'accounts_delete':
            ops_append('删除账号 uid=%s' % a.get('uid'))
        elif cmd == 'backup_now':
            ops_append('备份存档')
        elif cmd == 'backup_restore':
            ops_append('还原存档（%s）' % (a.get('file') or '最近一次'))
        elif cmd == 'templates_import':
            ops_append('导入模板「%s」' % ((d.get('id') or '?')))
        elif cmd == 'templates_export':
            ops_append('另存模板：账号 %s → %s' % (a.get('uid'), (d.get('raw') or {}).get('id') or '?'))
        elif cmd == 'templates_delete':
            ops_append('删除模板「%s」' % (a.get('id') or ''))
    except Exception:
        pass


COMMANDS = {
    'ops_recent': cmd_ops_recent,
    'templates_list': cmd_templates_list,
    'templates_delete': cmd_templates_delete,
    'templates_export': cmd_templates_export,
    'templates_import': cmd_templates_import,
}
