# -*- coding: utf-8 -*-
"""OSL 后端骨架：stdio 或 TCP（--tcp）两种模式，一行一条 JSON。"""
import io
import json
import os
import socket
import sqlite3
import urllib.error
import urllib.request
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
if getattr(sys, 'frozen', False):
    HERE = os.path.dirname(os.path.abspath(sys.executable))

if HERE not in sys.path:
    sys.path.insert(0, HERE)
import osl_core as core  # noqa: E402  路径/配置/日志/端口都从这里来
import osl_ops as ops  # noqa: E402  启停编排：服务端/代理/证书/登录/桩/游戏

PROJ = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
OFPS = os.path.join(PROJ, '03_参考', 'of-ps')
if not getattr(sys, 'frozen', False):
    _repo = os.path.abspath(os.path.join(HERE, '..', '..'))
    if os.path.isdir(os.path.join(_repo, 'server', 'of-ps')):
        PROJ = _repo
        OFPS = os.path.join(_repo, 'server', 'of-ps')


def _data_dir():
    """数据目录优先级：--data-dir > 环境变量 OSL_DATA_DIR > 新布局 存档/ > 内置 data/（打包后）> server/of-ps。"""
    argv = sys.argv[:]
    for i, a in enumerate(argv):
        if a == '--data-dir' and i + 1 < len(argv):
            return argv[i + 1]
    env = os.environ.get('OSL_DATA_DIR')
    if env:
        return env
    if (getattr(core, 'PATHS', {}) or {}).get('layout') == 'flat':
        return core.PATHS['dataDir']
    # 打包态：服务端 exe 会 chdir 到 resources\server，player.db / clock.txt / templates
    # 都在那里；后端必须读同一个文件，否则「在线账号」「踢下线」对着两份库。
    if getattr(sys, 'frozen', False) and os.path.isdir(ops.SRV_PKG):
        return ops.SRV_PKG
    packed = os.path.join(HERE, 'data')
    if os.path.isdir(packed):
        return packed
    return OFPS


# 先把路径算出来，再建 0.6 新目录 / 复制旧数据；迁移只复制，不删除。
PATHS = core.resolve_paths(None)
core.PATHS = PATHS
core.ensure_layout()
DATA = _data_dir()
DB = os.path.join(DATA, 'player.db')
CLOCK = os.path.join(DATA, 'clock.txt')
# 配置/日志跟着包根走；player.db 才受 --data-dir / OSL_DATA_DIR 影响
PATHS['db'] = DB
core.PATHS = PATHS
VERSION = '1.2'
core.archive_changelogs(VERSION)
PORTS = (21000, 21001, 18080)


def port_open(port, host='127.0.0.1', timeout=0.12):
    return core.port_open(port, host, timeout)


def _port_open_old(port, host='127.0.0.1', timeout=0.12):
    s = socket.socket()
    s.settimeout(timeout)
    try:
        s.connect((host, port))
        return True
    except OSError:
        return False
    finally:
        try:
            s.close()
        except OSError:
            pass


def local_ip():
    ips = []
    try:
        for item in socket.gethostbyname_ex(socket.gethostname())[2]:
            ips.append(item)
    except OSError:
        pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('223.5.5.5', 80))
        ips.insert(0, s.getsockname()[0])
        s.close()
    except OSError:
        pass
    def rank(ip):
        if ip.startswith('192.168.'):
            return 0
        if ip.startswith('10.'):
            return 1
        if ip.startswith('172.'):
            return 2
        if ip.startswith('127.'):
            return 9
        return 3

    cands = [ip for ip in ips if ip and not ip.startswith('169.254.')]
    if not cands:
        return '127.0.0.1'
    return sorted(set(cands), key=rank)[0]


def read_clock():
    try:
        with open(CLOCK, 'r', encoding='utf-8') as f:
            return f.read().strip()
    except OSError:
        return ''


def list_accounts(limit=30):
    limit = max(1, min(int(limit or 30), 200))
    if not os.path.exists(DB):
        return []
    uri = 'file:' + DB.replace('\\', '/') + '?mode=ro'
    try:
        con = sqlite3.connect(uri, uri=True)
    except sqlite3.Error:
        return []
    try:
        cur = con.execute(
            'SELECT p.player_id, p.player_name, p.level, p.is_online, p.last_login_time, '
            '       (SELECT u.username FROM users u WHERE u.id = p.player_id), '
            '       (SELECT COUNT(1) FROM characters c WHERE c.player_id = p.player_id) '
            'FROM players p ORDER BY p.last_login_time DESC LIMIT ?', (limit,))
        rows = []
        for pid, name, lv, online, ts, un, ch in cur.fetchall():
            rows.append({
                'uid': int(pid), 'name': name or '', 'username': un or '',
                'level': int(lv or 0), 'chars': int(ch or 0),
                'online': bool(online), 'last': int(ts or 0),
            })
        return rows
    except sqlite3.Error:
        # 全新包第一次启动前库还是空的（没有表），按「没有账号」处理
        return []
    finally:
        con.close()


def cmd_ping(args):
    return {'pong': int(time.time() * 1000)}


def cmd_meta(args):
    return {'version': VERSION, 'ip': local_ip(), 'db': DB,
            'dbExists': os.path.exists(DB), 'clock': read_clock(),
            'root': PATHS['root'], 'logDir': PATHS['logDir'],
            'gameExe': (core.load_cfg() or {}).get('game_exe')}


def cmd_about(args):
    """关于页的真实数据：默认账号、存档表数、道具条目数、客户端快照日期。"""
    import sqlite3
    cfg = core.load_cfg()
    out = {'ok': True, 'version': VERSION}
    # 默认账号：last_uid 优先，其次第一个账号
    try:
        rows = list_accounts()
    except Exception:
        rows = []
    want = cfg.get('last_uid') or cfg.get('local_uid')
    pick = None
    for r in rows:
        if want and str(r.get('uid')) == str(want):
            pick = r
            break
    if pick is None and rows:
        pick = rows[0]
    if pick:
        out['defaultText'] = '%s（uid %s）' % (pick.get('name') or pick.get('uid'), pick.get('uid'))
    else:
        out['defaultText'] = '还没有账号'
    # 存档表数
    tables = 0
    try:
        con = sqlite3.connect('file:%s?mode=ro' % DB.replace('\\', '/'), uri=True)
        try:
            tables = con.execute("select count(*) from sqlite_master where type='table'").fetchone()[0]
        finally:
            con.close()
    except Exception:
        tables = 0
    out['dbTables'] = tables
    out['dbBytes'] = os.path.getsize(DB) if os.path.exists(DB) else 0
    # 道具条目数
    try:
        out['itemCount'] = len(_catalog())
    except Exception:
        out['itemCount'] = 0
    # 客户端快照日期（game_exe 的修改日期，取不到就空）
    exe = (cfg.get('game_exe') or '').strip()
    out['gameExe'] = exe
    if exe and os.path.isfile(exe):
        out['gameDate'] = time.strftime('%Y-%m-%d', time.localtime(os.path.getmtime(exe)))
    else:
        out['gameDate'] = ''
    # 服务端构建：打包态看 resources\server\ofps-server.exe 的时间，源码态只说源码运行，
    # 别在界面上写死某个日期（以前写死 20261205 就是这么来的）。
    out['serverKind'] = 'ofps-server'
    out['serverDate'] = ''
    try:
        if ops.packaged() and os.path.isfile(ops.SRV_EXE):
            out['serverDate'] = time.strftime('%Y-%m-%d', time.localtime(os.path.getmtime(ops.SRV_EXE)))
        else:
            out['serverKind'] = 'ofps-server（源码态运行）'
    except Exception:
        pass
    return out


_STATUS_PORTS = (('server', 21000), ('gm', 21001), ('proxy', 18080), ('gate', 11033))


def cmd_status(args):
    """状态卡用：端口探测 + 游戏进程。全是廉价查询（2 秒轮询也扛得住），
    证书/系统代理那些重的留给 cmd_preflight，别塞进这里。
    四个端口并行探、超时压到 80ms：串行要 500ms，并行只要 100ms 出头。"""
    st = {}
    try:
        from concurrent.futures import ThreadPoolExecutor
        ex = ThreadPoolExecutor(max_workers=4)
        futs = [(k, ex.submit(port_open, p, '127.0.0.1', 0.08)) for k, p in _STATUS_PORTS]
        for k, f in futs:
            try:
                st[k] = bool(f.result(timeout=1.0))
            except Exception:
                st[k] = False
        ex.shutdown(wait=False)
    except Exception:
        for k, p in _STATUS_PORTS:
            st[k] = port_open(p)
    st['clock'] = read_clock()
    try:
        st['game'] = ops.game_running()
    except Exception:
        st['game'] = False
    try:
        st['stopStep'] = ops.STOP_STEP.get('n')
    except Exception:
        pass
    return st



_IDX = {'m': None}


def _index_path():
    """找 items_index.json：优先 02_产出/配置表_json，其次 02_产出/*/data，
    再回落 launcher/data/items_index.json；取修改时间最新的那份，都没有就返回 None。"""
    import glob
    cands = [os.path.join(PATHS['root'], '02_产出', '配置表_json', 'items_index.json')]
    cands += glob.glob(os.path.join(PATHS['root'], '02_产出', '*', 'data', 'items_index.json'))
    # 兜底：源码态看 launcher_el\data 与 launcher_el\..\data；
    # 打包态 __file__ 在 _MEIPASS 里没用，得看 exe 所在目录（resources\backend）
    import sys as _sys
    if getattr(_sys, 'frozen', False):
        _base = os.path.dirname(os.path.abspath(_sys.executable))
    else:
        _base = os.path.dirname(os.path.abspath(__file__))
    cands.append(os.path.join(_base, 'data', 'items_index.json'))
    cands.append(os.path.join(os.path.dirname(_base), 'data', 'items_index.json'))
    cands = [c for c in cands if os.path.isfile(c)]
    if not cands:
        return None
    return max(cands, key=os.path.getmtime)


def _item_index():
    """items_index.json -> {item_id: (名字, 分类名)}，只建一次。
    这个文件是 Tk 版一直在用的索引（11,476 件），名字比 Item/Text 两层查靠谱。
    失败返回空表，调用方回落成 #id。"""
    if _IDX['m'] is not None:
        return _IDX['m']
    m = {}
    path = _index_path()
    if path:
        try:
            with open(path, encoding='utf-8') as f:
                data = json.load(f)
            for group in ('common', 'rare'):
                for block in (data.get(group) or []):
                    gname = block.get('name') or ''
                    for it in (block.get('items') or []):
                        try:
                            iid = int(it.get('id'))
                        except Exception:
                            continue
                        m[iid] = (it.get('name') or '', it.get('tag_name') or gname)
        except Exception:
            m = {}
    _IDX['m'] = m
    return m


def _catalog():
    """全部道具目录（items_index.json 摊平）：[{id,name,cat}]，只建一次。"""
    global _CATALOG
    try:
        return _CATALOG
    except NameError:
        pass
    out = []
    seen = set()
    try:
        data = json.loads(io.open(_index_path(), encoding="utf-8").read())
        for grp in ("common", "rare"):
            for blk in data.get(grp) or []:
                for it in blk.get("items") or []:
                    try:
                        iid = int(it.get("id"))
                    except Exception:
                        continue
                    if iid in seen:
                        continue
                    seen.add(iid)
                    out.append({"id": iid,
                                "name": it.get("name") or ("#%d" % iid),
                                "cat": it.get("tag_name") or "",
                                "grp": blk.get("name") or ""})
    except Exception as e:
        pass
    out.sort(key=lambda x: x["id"])
    _CATALOG = out
    return out


CORE_FAV = [102, 103, 6039, 119, 122, 10, 1, 190, 191, 192, 710, 711]

EXCLUDE_GROUPS = ("文档", "装饰品", "图鉴", "台词", "映像")


def _fav_ids():
    cfg = core.load_cfg() or {}
    ui = cfg.get("ui") or {}
    out = []
    for x in ui.get("favItems") or []:
        try:
            out.append(int(x))
        except Exception:
            pass
    return out


def cmd_online_kick(a):
    """把在线角色踢下线（服务端 GM: kick <player_id|all>）。"""
    if not core.port_open(GM):
        return {'ok': False, 'error': '服务端没有运行，先回启动页点「启动游戏」再试'}
    uid = a.get('uid')
    if str(uid).lower() == 'all':
        target = 'all'
    else:
        try:
            target = str(int(uid or 0))
        except Exception:
            return {'ok': False, 'error': 'uid 不合法'}
        if target == '0':
            return {'ok': False, 'error': '缺少 uid'}
    try:
        d = _gm_post('/gm', {'cmd': 'kick ' + target})
        return {'ok': True, 'gm': d}
    except Exception as e:
        return {'ok': False, 'error': repr(e)}


def cmd_online(a):
    if not core.port_open(GM):
        return {'ok': False, 'error': '服务端没有运行，先回启动页点「启动游戏」再试'}
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d/online' % GM, timeout=5) as r:
            d = json.loads(r.read().decode('utf-8', 'replace'))
        out = d.get('list') or []
        # 会话里没有昵称，回库把 uid 补成 users.username
        try:
            import sqlite3
            dbp = str(PATHS['db']).replace('\\', '/')
            con = sqlite3.connect('file:%s?mode=ro' % dbp, uri=True)
            try:
                names = dict(con.execute('SELECT id, username FROM users').fetchall())
            finally:
                con.close()
            # 显示名优先取 GM /accounts 的 name，库里只有 username
            disp = {}
            try:
                with urllib.request.urlopen('http://127.0.0.1:%d/accounts' % GM, timeout=4) as r2:
                    acc = json.loads(r2.read().decode('utf-8', 'replace')).get('accounts') or []
                for a in acc:
                    try:
                        disp[int(a.get('uid'))] = a.get('name') or ''
                    except Exception:
                        continue
            except Exception:
                pass
            for it in out:
                uid = int(it.get('uid') or 0)
                un = names.get(uid)
                if un:
                    it['username'] = un
                nm = disp.get(uid) or un
                if nm:
                    it['name'] = nm
        except Exception:
            pass
        _recent_add(out)
        return {'ok': True, 'list': out}
    except Exception as e:
        return {'ok': False, 'error': repr(e)}



def _recent_add(rows):
    """把本次在线列表并入「最近连接」（按 uid 去重、最多 8 条、带时间戳）。"""
    try:
        cfg = core.load_cfg()
        ui = cfg.setdefault('ui', {})
        old = ui.get('recent') if isinstance(ui.get('recent'), list) else []
        now = int(time.time())
        seen = {}
        for it in old:
            try:
                seen[int(it.get('uid'))] = it
            except Exception:
                continue
        for it in rows:
            uid = int(it.get('uid') or 0)
            if not uid:
                continue
            seen[uid] = {'uid': uid, 'name': it.get('name') or str(uid), 'ts': now}
        merged = sorted(seen.values(), key=lambda x: -int(x.get('ts') or 0))[:8]
        ui['recent'] = merged
        core.save_cfg(cfg)
    except Exception:
        pass


def cmd_recent_del(a):
    uid = int(a.get('uid') or 0)
    if not uid:
        return {'ok': False, 'error': 'need uid'}
    cfg = core.load_cfg()
    ui = cfg.setdefault('ui', {})
    rows = ui.get('recent') if isinstance(ui.get('recent'), list) else []
    keep = [r for r in rows if int(r.get('uid') or 0) != uid]
    ui['recent'] = keep
    core.save_cfg(cfg)
    return {'ok': True, 'list': keep}



def _join_rows(cfg):
    ui = cfg.get('ui') if isinstance(cfg.get('ui'), dict) else {}
    rows = ui.get('joinRecent') if isinstance(ui.get('joinRecent'), list) else []
    out = []
    for it in rows:
        if not isinstance(it, dict):
            continue
        host = str(it.get('host') or '').strip()
        if not host:
            continue
        out.append({'host': host, 'name': str(it.get('name') or ''),
                    'uid': str(it.get('uid') or ''), 'ts': int(it.get('ts') or 0)})
    return out


def cmd_join_recent(a):
    """联机页「最近连接」：主机/对方账号/时间，存 cfg.ui.joinRecent（最多 8 条）。"""
    return {'ok': True, 'list': _join_rows(core.load_cfg())}


def cmd_join_recent_add(a):
    host = str(a.get('host') or '').strip()
    if not host:
        return {'ok': False, 'error': 'need host', 'list': []}
    name = str(a.get('name') or '').strip()[:32]
    uid = str(a.get('uid') or '').strip()[:32]
    cfg = core.load_cfg()
    rows = _join_rows(cfg)
    key = (host.lower(), uid)
    rows = [r for r in rows if (r['host'].lower(), r['uid']) != key]
    rows.insert(0, {'host': host, 'name': name, 'uid': uid, 'ts': int(time.time())})
    cfg.setdefault('ui', {})['joinRecent'] = rows[:8]
    ok = core.save_cfg(cfg)
    return {'ok': bool(ok), 'list': _join_rows(cfg),
            'error': '' if ok else '配置写不进去，历史记录只在本次运行有效'}


def cmd_join_recent_del(a):
    """删一条（给 host+uid）；a['all'] 为真时清空。"""
    cfg = core.load_cfg()
    rows = _join_rows(cfg)
    if a.get('all'):
        rows = []
    else:
        host = str(a.get('host') or '').strip().lower()
        uid = str(a.get('uid') or '').strip()
        if not host:
            return {'ok': False, 'error': 'need host', 'list': rows}
        rows = [r for r in rows if not (r['host'].lower() == host and r['uid'] == uid)]
    cfg.setdefault('ui', {})['joinRecent'] = rows
    ok = core.save_cfg(cfg)
    return {'ok': bool(ok), 'list': _join_rows(cfg),
            'error': '' if ok else '配置写不进去，删了也还在'}


def cmd_game_detect(a):
    """自动找客户端：配置里路径还在就直接用，否则扫固定硬盘（最多几秒）。"""
    return ops.detect_game()


def cmd_preflight(a):
    """只读环境预检：返回 [{key,label,ok,detail,hint}]，不改任何东西。"""
    cfg = core.load_cfg()
    out = []

    def add(key, label, ok, detail, hint=''):
        out.append({'key': key, 'label': label, 'ok': bool(ok),
                    'detail': detail, 'hint': hint})

    exe = (cfg.get('game_exe') or '').strip()
    if not exe:
        add('client', '客户端路径', False, '未设置', '先点「自动检测」，找不到再点「浏览」选到 launcher.exe')
    elif os.path.isfile(exe):
        add('client', '客户端路径', True, exe)
    else:
        add('client', '客户端路径', False, '文件不存在：%s' % exe, '重新选一次客户端路径')

    dbp = str(PATHS['db'])
    if os.path.isfile(dbp):
        add('db', '存档 player.db', True, '%s（%.1f MB）' % (dbp, os.path.getsize(dbp) / 1048576.0))
    else:
        add('db', '存档 player.db', False, '不存在：%s' % dbp, '第一次启动服务端会自动生成')

    try:
        probe = os.path.join(os.path.dirname(dbp), '.osl_write_test')
        with open(probe, 'wb') as f:
            f.write(b'ok')
        os.remove(probe)
        add('writable', '数据目录可写', True, os.path.dirname(dbp))
    except Exception as e:
        add('writable', '数据目录可写', False, repr(e), '检查目录权限或换成 D 盘可写路径')

    for key, label, port in (('p18080', '加速代理端口', int(cfg.get('proxy_port') or 18080)),
                             ('p21000', '游戏端口', int(cfg.get('game_port') or 21000)),
                             ('p11033', 'gate 端口', int(cfg.get('gate_port') or 11033))):
        busy = core.port_open(port)
        add(key, label, True, '%d：%s' % (port, '已占用' if busy else '空闲'))

    cer = os.path.join(os.path.expanduser('~'), '.mitmproxy', 'mitmproxy-ca-cert.cer')
    add('cert', 'mitm 证书文件', os.path.isfile(cer),
        cer if os.path.isfile(cer) else '未生成', '启动一次加速代理后会自动生成并安装')
    return {'ok': True, 'list': out}



def cmd_recent(a):
    cfg = core.load_cfg()
    ui = cfg.get('ui') if isinstance(cfg.get('ui'), dict) else {}
    rows = ui.get('recent') if isinstance(ui.get('recent'), list) else []
    return {'ok': True, 'list': rows}



def _seed_fav():
    cfg = core.load_cfg()
    ui = cfg.setdefault('ui', {})
    if 'favItems' not in ui:
        ui['favItems'] = list(CORE_FAV)
        core.save_cfg(cfg)


_seed_fav()


def cmd_fav(a):
    """常用道具：on=None 读列表；on=True/False 增删。"""
    fav = _fav_ids()
    iid = a.get("id")
    on = a.get("on")
    if iid is None:
        return {"ok": True, "fav": sorted(set(fav)), "custom": fav}
    iid = int(iid)
    if on:
        if iid not in fav:
            fav.append(iid)
    else:
        fav = [x for x in fav if x != iid]
    cfg = core.load_cfg() or {}
    ui = cfg.get("ui") or {}
    ui["favItems"] = fav
    cfg["ui"] = ui
    core.save_cfg(cfg)
    return {"ok": True, "fav": sorted(set(fav)), "custom": fav}


def cmd_items(a):
    """道具目录（分页）。参数：
    uid / kw / cat / classes('common'|'all') / ownedOnly / offset / limit"""
    uid = int(a.get("uid") or 0)
    kw = (a.get("kw") or "").strip().lower()
    cat = (a.get("cat") or "all").strip()
    classes = (a.get("classes") or "common").strip()
    only_own = bool(a.get("ownedOnly"))
    try:
        offset = max(0, int(a.get("offset") or 0))
        limit = min(200, max(10, int(a.get("limit") or 50)))
    except Exception:
        offset, limit = 0, 50
    # 服务端没开也要能看目录：只把持有数留空，不交白卷。
    # uid=0 时服务端没有对应角色，/items 会直接 400；这不是"服务端没开"，
    # 别把 serverRunning 弄成 False，否则新包第一次打开道具页会误报。
    server_down = not core.port_open(GM)
    data = {}
    err = ""
    if not server_down and uid > 0:
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/items?uid=%d" % (GM, uid), timeout=10) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            # 400/404 是"这个角色没有数据"，不是服务端挂了；5xx 也只记错误不翻状态。
            err = "HTTP %s" % e.code
        except Exception as e:
            server_down = True
            err = repr(e)
    own = {}
    for it in data.get("items") or []:
        try:
            own[int(it.get("id"))] = int(it.get("num") or 0)
        except Exception:
            continue
    fav_set = None
    if classes == "fav":
        fav_set = set(_fav_ids())
    rows = []
    for c in _catalog():
        if classes == "fav":
            if c["id"] not in fav_set:
                continue
        elif classes == "common" and any(c["grp"].startswith(x) for x in EXCLUDE_GROUPS):
            continue
        cid = c["id"]
        num = own.get(cid, 0)
        if only_own and num <= 0:
            continue
        if kw and kw not in c["name"].lower() and kw != str(cid):
            continue
        if cat and cat != "all" and c["cat"] != cat:
            continue
        rows.append({"id": cid, "name": c["name"], "cat": c["cat"], "grp": c["grp"], "own": num})
    if classes == "all" and not kw and (not cat or cat == "all") and not only_own:
        for iid, num in own.items():
            if not any(r["id"] == iid for r in rows):
                rows.append({"id": iid, "name": "未收录 #%d" % iid, "cat": "", "grp": "", "own": num})
    rows.sort(key=lambda r: (-r["own"], r["id"]))
    total = len(rows)
    owned = sum(1 for r in rows if r["own"] > 0)
    pages = max(1, (total + limit - 1) // limit)
    page = min(pages, offset // limit + 1)
    offset = (page - 1) * limit
    out = {"serverRunning": not server_down, "total": total, "owned": owned,
           "rows": rows[offset:offset + limit], "page": page, "pages": pages, "size": limit}
    if err:
        out["error"] = err
    return out


def cmd_item_lookup(a):
    q = (a.get('q') or '').strip()
    cat = _items_catalog()
    out = []
    if q.isdigit():
        for row in cat:
            if str(row.get('id')) == q:
                out.append({'id': row['id'], 'name': row.get('name', '')})
                break
        if not out:
            out = [{'id': int(q), 'name': ''}]
    else:
        for row in cat:
            if q and q in str(row.get('name', '')):
                out.append({'id': row['id'], 'name': row.get('name', '')})
                if len(out) >= 20:
                    break
    return {'ok': True, 'list': out}


_CHAR_NAMES = {'m': None}


def _char_name_map():
    """读取游戏配置里的角色名；服务端不在运行时也能展示。"""
    if _CHAR_NAMES['m'] is not None:
        return _CHAR_NAMES['m']
    m = {}
    try:
        info = ops.info()
        cands = []
        for base in (info.get('server_res') or '', info.get('ofps') or ''):
            if base:
                cands.append(os.path.join(base, 'resources', 'data'))
        cands.append(os.path.join(DATA, 'resources', 'data'))
        base = next((d for d in cands if os.path.isfile(os.path.join(d, 'Character.json'))), '')
        if base:
            sp = os.path.join(base, 'String_Simplified.json')
            if os.path.isfile(sp):
                try:
                    with open(sp, encoding='utf-8') as f:
                        sd = json.load(f)
                    for row in ((sd.get('string_character_name') or {}).get('datas') or []):
                        try:
                            cid = int(row.get('i_d'))
                            tx = row.get('text') or []
                            if tx and str(tx[0]).strip():
                                m[cid] = str(tx[0]).strip()
                        except Exception:
                            continue
                except Exception:
                    pass
            with open(os.path.join(base, 'Character.json'), encoding='utf-8') as f:
                cd = json.load(f)
            text = {}
            tp = os.path.join(base, 'Text.json')
            if os.path.isfile(tp):
                try:
                    with open(tp, encoding='utf-8') as f:
                        td = json.load(f)
                    for row in (td.get('u_i_text') or {}).get('datas') or []:
                        try:
                            tid = int(row.get('i_d'))
                            text[tid] = row.get('chinese_simplified') or ''
                        except Exception:
                            pass
                except Exception:
                    text = {}
            for e in (cd.get('character') or {}).get('datas') or []:
                try:
                    cid = int(e.get('i_d'))
                    nid = int(e.get('name_i_d') or cid)
                    if not m.get(cid):
                        m[cid] = text.get(nid) or ('角色 #%d' % cid)
                except Exception:
                    continue
    except Exception:
        m = {}
    _CHAR_NAMES['m'] = m
    return m


def _pb_fields(data):
    """极简 protobuf wire 解析（只取 varint 与 length-delimited）。"""
    i = 0
    n = len(data)
    while i < n:
        key = 0
        shift = 0
        while True:
            if i >= n:
                return
            b = data[i]
            i += 1
            key |= (b & 0x7f) << shift
            if not (b & 0x80):
                break
            shift += 7
            if shift > 63:
                return
        fn = key >> 3
        wt = key & 7
        if wt == 0:
            v = 0
            shift = 0
            while True:
                if i >= n:
                    return
                b = data[i]
                i += 1
                v |= (b & 0x7f) << shift
                if not (b & 0x80):
                    break
                shift += 7
                if shift > 63:
                    return
            yield fn, wt, v
        elif wt == 2:
            ln = 0
            shift = 0
            while True:
                if i >= n:
                    return
                b = data[i]
                i += 1
                ln |= (b & 0x7f) << shift
                if not (b & 0x80):
                    break
                shift += 7
                if shift > 63:
                    return
            if i + ln > n:
                return
            yield fn, wt, data[i:i + ln]
            i += ln
        elif wt == 1:
            if i + 8 > n:
                return
            yield fn, wt, data[i:i + 8]
            i += 8
        elif wt == 5:
            if i + 4 > n:
                return
            yield fn, wt, data[i:i + 4]
            i += 4
        else:
            return


def _pb_item_num(blob):
    try:
        data = bytes(blob)
    except Exception:
        return None
    for fn, wt, v in _pb_fields(data):
        if fn != 1 or wt != 2:
            continue
        for f2, w2, v2 in _pb_fields(v):
            if f2 == 5 and w2 == 2:
                for f3, w3, v3 in _pb_fields(v2):
                    if f3 == 2 and w3 == 0:
                        return int(v3)
    return None


def _pb_char(blob):
    d = {}
    try:
        data = bytes(blob)
    except Exception:
        return d
    for fn, wt, v in _pb_fields(data):
        if wt == 0 and fn in (1, 2, 3, 4, 5):
            d[fn] = int(v)
    return d


def cmd_account_detail(a):
    """离线账号详情：直接读 player.db，不依赖服务端。"""
    try:
        uid = int(a.get('uid') or 0)
    except Exception:
        return {'ok': False, 'error': 'uid 不是数字'}
    if uid <= 0:
        return {'ok': False, 'error': '缺少 uid'}
    if not os.path.isfile(DB):
        return {'ok': False, 'error': 'player.db 不存在'}
    con = None
    try:
        con = sqlite3.connect(DB)
        urow = con.execute('SELECT id, username FROM users WHERE id=?', (uid,)).fetchone()
        if not urow:
            return {'ok': False, 'error': '账号不存在'}
        prow = con.execute('SELECT player_name, level FROM players WHERE player_id=?', (uid,)).fetchone()
        level = int(prow[1] or 0) if prow else 0
        name = (prow[0] if prow and prow[0] else urow[1]) or urow[1] or ''
        idx = _item_index()
        items = []
        currency = []
        for iid, blob in con.execute('SELECT item_id, item_detail_blob FROM items WHERE player_id=?', (uid,)):
            try:
                iid = int(iid)
            except Exception:
                continue
            num = _pb_item_num(blob)
            if num is None or num <= 0:
                continue
            nm, cat = idx.get(iid, ('未收录 #%d' % iid, ''))
            it = {'id': iid, 'name': nm or ('#%d' % iid), 'count': int(num), 'cat': cat}
            items.append(it)
            if cat == '货币':
                currency.append(it)
        items.sort(key=lambda x: (-x['count'], x['id']))
        currency.sort(key=lambda x: (-x['count'], x['id']))
        equip = 0
        try:
            equip = int(con.execute('SELECT COUNT(*) FROM items_s WHERE player_id=?', (uid,)).fetchone()[0] or 0)
        except Exception:
            equip = 0
        mail = 0
        try:
            mail = int(con.execute('SELECT COUNT(*) FROM mail WHERE player_id=?', (uid,)).fetchone()[0] or 0)
        except Exception:
            mail = 0
        chars = []
        nm_map = _char_name_map()
        try:
            for cid, blob in con.execute('SELECT character_id, character_blob FROM characters WHERE player_id=?', (uid,)):
                d = _pb_char(blob)
                cid2 = int(d.get(1) or cid or 0)
                chars.append({'id': cid2, 'name': nm_map.get(cid2) or ('角色 #%d' % cid2),
                              'level': d.get(2, 0), 'star': d.get(5, 0)})
        except Exception:
            chars = []
        chars.sort(key=lambda x: (-x['level'], -x['star'], x['id']))
        return {'ok': True, 'uid': uid, 'username': urow[1] or '', 'name': name,
                'level': level, 'chars': len(chars), 'characters': chars[:8],
                'currencies': currency[:8], 'itemKinds': len(items),
                'totalItems': sum(x['count'] for x in items), 'topItems': items[:6],
                'equipCount': equip, 'mailCount': mail}
    except Exception as e:
        return {'ok': False, 'error': '读取离线详情失败：%s' % e}
    finally:
        if con is not None:
            try:
                con.close()
            except Exception:
                pass



def cmd_give(a):
    """发放道具。
    mode='bag'  → 逐件 POST /gm {"cmd":"give <uid> <id> <num>"}，直接进背包
    mode='mail' → POST /mail {player, items, title, days}，进邮箱等领取
    入参 items 支持 [[id,num],...] 或 [{"id":x,"num":y},...]"""
    uid = int(a.get('uid') or 0)
    mode = (a.get('mode') or 'bag').lower()
    raw = a.get('items') or []
    items = []
    for it in raw:
        try:
            if isinstance(it, dict):
                items.append([int(it.get('id')), int(it.get('num') or it.get('count') or 1)])
            else:
                items.append([int(it[0]), int(it[1])])
        except Exception:
            continue
    if not uid or not items:
        return {'ok': False, 'error': '参数不全：需要 uid 与 items'}
    if not core.port_open(GM):
        return {'ok': False, 'error': '服务端没有运行，先回启动页点「启动游戏」再试'}
    try:
        if mode == 'mail':
            r = _post('/mail', {'player': uid, 'items': items,
                                'title': a.get('title') or 'OSL 发放',
                                'content': a.get('content') or '',
                                'days': int(a.get('days') or 30)})
            return {'ok': True, 'mode': 'mail', 'count': len(items), 'reply': r}
        outs = []
        for iid, num in items:
            outs.append(_post('/gm', {'cmd': 'give %d %d %d' % (uid, iid, num)}))
        return {'ok': True, 'mode': 'bag', 'count': len(items), 'reply': outs}
    except Exception as e:
        return {'ok': False, 'error': repr(e)}


def cmd_gm(a):
    if not core.port_open(GM):
        return {'ok': False, 'error': '服务端没有运行，先回启动页点「启动游戏」再试'}
    try:
        return {'ok': True, 'reply': _gm_post('/gm', a or {})}
    except Exception as e:
        return {'ok': False, 'error': repr(e)}

def cmd_probe(a):
    """给界面用的只读体检：客户端路径/是否存在/改动日期、库、日志文件名。"""
    cfg = core.load_cfg()
    gp = (cfg.get('game_exe') or '').strip()
    exists = bool(gp) and os.path.isfile(gp)
    logs = []
    try:
        d = PATHS['logDir']
        if os.path.isdir(d):
            logs = sorted([n for n in os.listdir(d) if n.lower().endswith('.log')])[-5:]
    except Exception:
        logs = []
    return {
        'gameExe': gp,
        'gameExeExists': exists,
        'gameMtime': _fmt_mtime(gp) if exists else '',
        'db': DB, 'dbExists': os.path.isfile(DB),
        'logs': logs,
        'logDir': PATHS['logDir'],
    }


def cmd_accounts(args):
    return {'list': list_accounts(args.get('limit', 30))}


GM = int(core.load_cfg().get('gm_port') or 21001)


def _gm_post(path, body):
    import urllib.request as _u
    data = json.dumps(body).encode('utf-8')
    req = _u.Request('http://127.0.0.1:%d%s' % (GM, path), data=data,
                     headers={'Content-Type': 'application/json'})
    with _u.urlopen(req, timeout=8) as r:
        return json.loads(r.read().decode('utf-8', 'replace'))


def _post(path, body, timeout=15):
    data = json.dumps(body).encode('utf-8')
    req = urllib.request.Request('http://127.0.0.1:%d%s' % (GM, path), data=data,
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8', 'replace'))


def _http_json(path, body, timeout=15):
    """POST 并返回 (HTTP 状态码, JSON)。HTTP 4xx/5xx 也读回服务端的错误 JSON，不抛异常。"""
    data = json.dumps(body).encode('utf-8')
    req = urllib.request.Request('http://127.0.0.1:%d%s' % (GM, path), data=data,
                                 headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            code = getattr(r, 'status', 200)
            raw = r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        code = e.code
        raw = e.read().decode('utf-8', 'replace')
    except urllib.error.URLError as e:
        reason = getattr(e, 'reason', e)
        msg = str(reason)
        low = msg.lower()
        if isinstance(reason, ConnectionRefusedError) or '10061' in msg or 'connection refused' in low or '积极拒绝' in msg:
            return 0, {'ok': False, 'error': '服务端没有运行，先回启动页点「启动游戏」再试'}
        if isinstance(reason, TimeoutError) or 'timed out' in low or 'timeout' in low:
            return 0, {'ok': False, 'error': '服务端没有响应，稍等一下再试'}
        return 0, {'ok': False, 'error': '连接服务端失败：%s' % msg[:80]}
    except Exception as e:
        return 0, {'ok': False, 'error': str(e) or repr(e)}
    try:
        obj = json.loads(raw) if raw else {}
    except Exception:
        obj = {'ok': False, 'error': raw[:300]}
    if not isinstance(obj, dict):
        obj = {'ok': False, 'error': '服务端返回格式不对'}
    return code, obj


def cmd_give(a):
    """发放道具。
    kind        → POST /give {uid, kind}（resources 走邮箱，tools/actions 等直接入包）
    mode='bag'  → 逐件 POST /gm {"cmd":"give <uid> <id> <num>"}，直接进背包
    mode='mail' → POST /mail {player, items, title, days}，进邮箱等领取
    入参 items 支持 [[id,num],...] 或 [{"id":x,"num":y},...]"""
    uid = int(a.get('uid') or 0)
    kind = (a.get('kind') or '').strip()
    if not uid:
        return {'ok': False, 'error': '先选一个具体账号'}
    if not core.port_open(GM):
        return {'ok': False, 'error': '服务端没有运行，先回启动页点「启动游戏」再试'}
    if kind:
        code, r = _http_json('/give', {'uid': uid, 'kind': kind})
        if code == 200 and r.get('ok'):
            return {'ok': True, 'mode': 'kind', 'kind': kind, 'count': r.get('count', 0),
                    'message': r.get('msg', ''), 'reply': r}
        return {'ok': False, 'error': r.get('error') or r.get('msg') or '发放失败', 'reply': r}
    mode = (a.get('mode') or 'bag').lower()
    raw = a.get('items') or []
    items = []
    for it in raw:
        try:
            if isinstance(it, dict):
                items.append([int(it.get('id')), int(it.get('num') or it.get('count') or 1)])
            else:
                items.append([int(it[0]), int(it[1])])
        except Exception:
            continue
    if not uid or not items:
        return {'ok': False, 'error': '参数不全：需要 uid 与 items'}
    try:
        if mode == 'mail':
            code, r = _http_json('/mail', {'player': uid, 'items': items,
                                           'title': a.get('title') or 'OSL 发放',
                                           'content': a.get('content') or '',
                                           'days': int(a.get('days') or 30)})
            if code == 200 and r.get('ok'):
                return {'ok': True, 'mode': 'mail', 'count': len(items),
                        'message': r.get('msg', ''), 'reply': r}
            return {'ok': False, 'error': r.get('error') or '邮件发放失败', 'reply': r}
        outs = []
        for iid, num in items:
            code, r = _http_json('/gm', {'cmd': 'give %d %d %d' % (uid, iid, num)})
            if not (code == 200 and r.get('ok')):
                return {'ok': False, 'error': r.get('error') or ('道具 %s 发放失败' % iid), 'reply': r}
            outs.append(r)
        return {'ok': True, 'mode': 'bag', 'count': len(items),
                'message': '已发放 %d 种道具' % len(items), 'reply': outs}
    except Exception as e:
        return {'ok': False, 'error': repr(e)}


def cmd_gm(a):
    if not core.port_open(GM):
        return {'ok': False, 'error': '服务端没有运行，先回启动页点「启动游戏」再试'}
    cmd = str((a or {}).get('cmd') or '').strip()
    if not cmd:
        return {'ok': False, 'error': '指令为空'}
    code, r = _http_json('/gm', {'cmd': cmd})
    if code == 200 and r.get('ok'):
        return {'ok': True, 'reply': r}
    return {'ok': False, 'error': r.get('error') or '指令没有执行', 'reply': r}


def cmd_unlock_actions(a):
    uid = int(a.get('uid') or 0)
    if not uid:
        return {'ok': False, 'error': '先选一个具体账号'}
    if not core.port_open(GM):
        return {'ok': False, 'error': '服务端没有运行，先回启动页点「启动游戏」再试'}
    code, r = _http_json('/unlock_actions', {'uid': uid})
    if code == 200 and r.get('ok'):
        return {'ok': True, 'count': r.get('count', 0),
                'message': r.get('msg', ''), 'reply': r}
    return {'ok': False, 'error': r.get('error') or r.get('msg') or '解锁失败', 'reply': r}

# ---------------------------------------------------------------- 启停编排（osl_ops）
def cmd_server_start(a):
    return ops.server_start()


def _auto_backup_after_stop(r=None):
    """停止服务端/游戏后补一份自动快照，失败不影响停止流程。"""
    try:
        snap = osl_t2.auto_backup_snapshot('stop')
        if isinstance(r, dict) and isinstance(snap, dict):
            r['autoBackup'] = snap
    except Exception:
        pass
    return r


def cmd_server_stop(a):
    r = ops.server_stop()
    return _auto_backup_after_stop(r)


def cmd_mitm_start(a):
    return ops.mitm_start()


def cmd_mitm_stop(a):
    return ops.mitm_stop()


def cmd_proxy_on(a):
    port = int(a.get('port') or (core.load_cfg().get('proxy_port') or 18080))
    return ops.proxy_on(port=port)


def cmd_proxy_off(a):
    return ops.proxy_off()


def cmd_cert_ensure(a):
    return ops.cert_ensure()


def cmd_stub_status(a):
    return ops.stub_status()


def cmd_stub_install(a):
    return ops.stub_install(uid=a.get('uid'),
                            uname=a.get('uname') or a.get('username') or '')


def cmd_stub_restore(a):
    return ops.stub_restore()


def cmd_login_uid(a):
    return ops.login_uid(uid=a.get('uid'),
                         uname=a.get('uname') or a.get('username') or '')


def cmd_game_start(a):
    return ops.game_start(uid=a.get('uid'))


def cmd_game_stop(a):
    return ops.game_stop()


def cmd_start_all(a):
    r = ops.start_all(uid=a.get('uid'),
                      uname=a.get('uname') or a.get('username') or '',
                      emit=_emit)
    ops.note_run('start', r)
    return r


def cmd_stop_all(a):
    r = ops.stop_all(emit=_emit)
    _auto_backup_after_stop(r)
    ops.note_run('stop', r)
    return r


def cmd_ops_status(a):
    return ops.status()


import osl_t2  # noqa: E402
osl_t2.core = core


def cmd_cfg_set(a):
    """白名单式写入 OSL.config.json：只允许 game_exe / boot_uid / boot_auto / join.* / ui.* / ports.*"""
    cfg = core.load_cfg() or {}
    if 'game_exe' in a:
        v = str(a.get('game_exe') or '').strip()
        if v:
            cfg['game_exe'] = v
    if isinstance(a.get('ports'), dict):
        ports = cfg.get('ports') if isinstance(cfg.get('ports'), dict) else {}
        for k in ('proxy', 'gm', 'gate', 'http'):
            if k in a['ports']:
                try:
                    ports[k] = int(a['ports'][k])
                except (TypeError, ValueError):
                    return {'ok': False, 'error': '端口必须是数字：%s' % k}
        cfg['ports'] = ports
    if isinstance(a.get('ui'), dict):
        ui = cfg.get('ui') if isinstance(cfg.get('ui'), dict) else {}
        for k, v in a['ui'].items():
            if isinstance(v, (str, int, float, bool)):
                ui[str(k)] = v
        cfg['ui'] = ui
    # 切换账号：弹层只调 cfg_set，早先这里没放行 boot_uid / boot_auto，切了等于没切
    if 'boot_uid' in a:
        v = str(a.get('boot_uid') if a.get('boot_uid') is not None else '').strip()
        if v == '0' or (v.isdigit() and len(v) <= 20):
            cfg['boot_uid'] = v
        else:
            return {'ok': False, 'error': '账号 id 只能是数字：%s' % v}
    if 'boot_auto' in a:
        cfg['boot_auto'] = bool(a.get('boot_auto'))
    if isinstance(a.get('join'), dict):
        j = cfg.get('join') if isinstance(cfg.get('join'), dict) else {}
        for k in ('host', 'uid', 'name'):
            if k in a['join']:
                j[k] = str(a['join'].get(k) or '').strip()[:64]
        if 'port' in a['join']:
            try:
                j['port'] = int(a['join']['port'])
            except (TypeError, ValueError):
                return {'ok': False, 'error': '端口必须是数字：port'}
        cfg['join'] = j
    saved = core.save_cfg(cfg)
    out = {'ok': bool(saved), 'game_exe': cfg.get('game_exe', ''), 'ports': cfg.get('ports', {}),
           'ui': cfg.get('ui', {}), 'boot_uid': cfg.get('boot_uid', ''), 'boot_auto': bool(cfg.get('boot_auto')),
           'join': cfg.get('join', {})}
    if not saved:
        out['error'] = '配置写不进去（目录只读？）：%s' % core.PATHS['cfg']
    return out


def cmd_ports_test(a):
    """检查 18080/21000/21001/11033 是否空闲，返回占用进程名。"""
    names = {'proxy': 18080, 'http': 21000, 'gm': 21001, 'gate': 11033}
    flat = {'proxy': 'proxy_port', 'http': 'server_port', 'gm': 'gm_port', 'gate': 'gate_port'}
    cfg = core.load_cfg() or {}
    ports = cfg.get('ports') if isinstance(cfg.get('ports'), dict) else {}
    picked = {}
    for k, default in names.items():
        # 兼容两套写法：cfg['ports'][k]（老）和 cfg['xxx_port']（DEFAULT_CFG 里的扁键）
        picked[k] = int(ports.get(k) or cfg.get(flat[k]) or default)
    owners = core.port_owners(picked.values())
    out = []
    for k, port in picked.items():
        free = core.port_open(port) is False
        out.append({'name': k, 'port': port, 'free': free, 'owner': '' if free else owners.get(port, '')})
    return {'ok': True, 'items': out}


def cmd_logs_clear(a):
    """清理 04_日志 下超过 N 天（默认 7）的 .log 文件。"""
    days = int(a.get('days') or 7)
    import time as _t
    d = core.PATHS.get('logs') or core.log_path()
    d = os.path.dirname(d) if d and os.path.splitext(d)[1] else d
    deleted = 0
    kept = 0
    now = _t.time()
    try:
        for fn in os.listdir(d):
            if not fn.lower().endswith('.log'):
                continue
            fp = os.path.join(d, fn)
            try:
                if now - os.path.getmtime(fp) > days * 86400:
                    os.remove(fp); deleted += 1
                else:
                    kept += 1
            except OSError:
                pass
    except OSError as e:
        return {'ok': False, 'error': str(e)}
    return {'ok': True, 'deleted': deleted, 'kept': kept, 'days': days}

def cmd_join_test(a):
    return ops.join_test(a.get('host'), proxy_port=int(a.get('proxy_port') or 18080),
                         http_port=int(a.get('http_port') or 21000))


def cmd_join_start(a):
    return ops.join_start(None, a.get('host'), a.get('uid'), a.get('uname') or '')



def cmd_cfg_get(a):
    return {'ok': True, 'cfg': dict(core.load_cfg() or {})}


def _av_dir():
    d = os.path.join(DATA, '头像')
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    return d


def cmd_avatar_save(a):
    """把 dataURL 存成 04_数据/头像/<uid>.png（按账号）"""
    import base64
    uid = str(a.get('uid') or '').strip()
    data = str(a.get('data') or '')
    if not uid or 'base64,' not in data:
        return {'ok': False, 'error': '参数不全'}
    try:
        raw = base64.b64decode(data.split('base64,', 1)[1])
    except Exception as exc:
        return {'ok': False, 'error': 'base64 解码失败: %s' % exc}
    try:
        f = os.path.join(_av_dir(), uid + '.png')
        with open(f, 'wb') as fp:
            fp.write(raw)
        return {'ok': True, 'path': f, 'size': len(raw)}
    except Exception as exc:
        return {'ok': False, 'error': str(exc)}


def cmd_avatar_get(a):
    """读出某账号头像，返回 dataURL；没有就 404 语义"""
    import base64
    uid = str(a.get('uid') or '').strip()
    if not uid:
        return {'ok': False, 'error': '参数不全'}
    f = os.path.join(_av_dir(), uid + '.png')
    if not os.path.exists(f):
        return {'ok': True, 'data': ''}
    try:
        with open(f, 'rb') as fp:
            return {'ok': True, 'data': 'data:image/png;base64,' + base64.b64encode(fp.read()).decode('ascii')}
    except Exception as exc:
        return {'ok': False, 'error': str(exc)}

COMMANDS = {
    'give': cmd_give,
    'unlock_actions': cmd_unlock_actions,
    'avatar_save': cmd_avatar_save, 'avatar_get': cmd_avatar_get,
    'gm': cmd_gm,'ping': cmd_ping, 'meta': cmd_meta,
            'status': cmd_status, 'accounts': cmd_accounts, 'account_detail': cmd_account_detail, 'probe': cmd_probe, 'items': cmd_items, 'fav': cmd_fav,
            'about': cmd_about,
            'online': cmd_online, 'online_kick': cmd_online_kick, 'recent': cmd_recent,
            'recent_del': cmd_recent_del,
            'join_recent': cmd_join_recent, 'join_recent_add': cmd_join_recent_add,
            'join_recent_del': cmd_join_recent_del,
            'preflight': cmd_preflight, 'game_detect': cmd_game_detect,
            # 启停编排
            'server_start': cmd_server_start, 'server_stop': cmd_server_stop,
            'mitm_start': cmd_mitm_start, 'mitm_stop': cmd_mitm_stop,
            'proxy_on': cmd_proxy_on, 'proxy_off': cmd_proxy_off,
            'cert_ensure': cmd_cert_ensure,
            'stub_status': cmd_stub_status, 'stub_install': cmd_stub_install,
            'stub_restore': cmd_stub_restore, 'login_uid': cmd_login_uid,
            'game_start': cmd_game_start, 'game_stop': cmd_game_stop,
            'start_all': cmd_start_all, 'stop_all': cmd_stop_all,
            'join_test': cmd_join_test, 'join_start': cmd_join_start,
            'ops_status': cmd_ops_status, 'item_lookup': cmd_item_lookup,
            'cfg_set': cmd_cfg_set, 'cfg_get': cmd_cfg_get, 'ports_test': cmd_ports_test, 'logs_clear': cmd_logs_clear}
COMMANDS.update(osl_t2.COMMANDS)

import osl_t3  # noqa: E402
osl_t3.configure(core, PATHS.get('logDir') if PATHS.get('layout') == 'flat' else os.path.join(PATHS['root'], '04_数据'))
COMMANDS.update(osl_t3.COMMANDS)


EVENT = None


def _emit(obj):
    if EVENT is None:
        return
    try:
        EVENT(obj)
    except Exception:
        pass


def handle(req):
    rid = req.get('id')
    cmd = req.get('cmd')
    args = req.get('args') or {}
    fn = COMMANDS.get(cmd)
    if fn is None:
        return {'id': rid, 'ok': False, 'error': 'unknown cmd: %s' % cmd}
    try:
        data = fn(args)
        try:
            osl_t3.note(cmd, args, data)
        except Exception:
            pass
        return {'id': rid, 'ok': True, 'data': data}
    except Exception as exc:  # noqa: BLE001
        return {'id': rid, 'ok': False,
                'error': '%s: %s' % (type(exc).__name__, exc),
                'trace': traceback.format_exc().splitlines()[-3:]}


def serve(inp, out):
    for line in inp:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except ValueError as exc:
            out.write(json.dumps({'id': None, 'ok': False,
                                  'error': 'bad json: %s' % exc}) + '\n')
            out.flush()
            continue
        try:
            out.write(json.dumps(handle(req), ensure_ascii=False) + '\n')
            out.flush()
        except (ConnectionResetError, BrokenPipeError, OSError):
            return


def _watch_parent():
    """父进程（Electron）一旦消失，stdin 会 EOF，这里直接退出，避免残留。"""
    try:
        while True:
            b = sys.stdin.buffer.read(1)
            if not b:
                break
    except Exception:
        pass
    os._exit(0)


def _selftest():
    info = core.selftest()
    info['backend'] = {
        'version': VERSION,
        'data': DATA,
        'db': DB,
        'dbExists': os.path.exists(DB),
        'clock': read_clock(),
        'accounts': len(list_accounts()),
        'ports': {p: port_open(p) for p in PORTS},
    }
    print(json.dumps(info, ensure_ascii=False, indent=2))


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    global EVENT
    try:
        osl_t2.start_auto_backup()
    except Exception:
        pass
    if '--tcp' in sys.argv:
        import threading
        srv = socket.socket()
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(('127.0.0.1', 0))
        srv.listen(4)
        port = srv.getsockname()[1]
        EVENT = lambda o: (sys.stdout.write(json.dumps(o, ensure_ascii=True) + '\n'), sys.stdout.flush())
        sys.stdout.write(json.dumps({'event': 'listening', 'port': port}) + '\n')
        sys.stdout.flush()
        threading.Thread(target=_watch_parent, daemon=True).start()
        while True:
            try:
                conn, _ = srv.accept()
            except OSError:
                time.sleep(0.05)
                continue
            conn.setblocking(True)
            inp = out = None
            try:
                inp = conn.makefile('r', encoding='utf-8', newline='\n')
                out = conn.makefile('w', encoding='utf-8', newline='\n')
                serve(inp, out)
            except (ConnectionResetError, BrokenPipeError, OSError):
                pass
            finally:
                for f in (inp, out, conn):
                    if f is None:
                        continue
                    try:
                        f.close()
                    except OSError:
                        pass
        return
    serve(sys.stdin, sys.stdout)


if __name__ == '__main__':
    if '--selftest' in sys.argv:
        _selftest()
    else:
        main()
