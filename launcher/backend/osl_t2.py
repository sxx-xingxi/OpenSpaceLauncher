"""OSL 启动器后端：T2 尾巴（邮件 / 指令 / 备份 / 诊断 / 账号 CRUD）。

统一走 21001 GM 接口；所有 HTTP 都绕过系统代理（本机代理开着时 urllib 会走 18080）。
"""
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
import osl_acctpack as acctpack

GM_PORT = 21001
core = None

AUTO_BACKUP_INTERVAL = 30 * 60
AUTO_BACKUP_KEEP = 10
AUTO_BACKUP_PREFIX = 'player_auto_'
_auto_backup_lock = threading.Lock()
_auto_backup_stop = threading.Event()
_auto_backup_thread = None
_auto_backup_interval = AUTO_BACKUP_INTERVAL


def _cfg():
    return core.load_cfg() or {}



def _gm(path, payload, timeout=60):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request('http://127.0.0.1:%d%s' % (GM_PORT, path),
                                 data=body, headers={'Content-Type': 'application/json'})
    try:
        with opener.open(req, timeout=timeout) as r:
            txt = r.read().decode('utf-8', 'ignore')
    except urllib.error.HTTPError as e:
        # 409/500 这类响应里其实带着服务端写好的 error，别把它丢成裸 HTTPError
        try:
            txt = e.read().decode('utf-8', 'ignore')
        except Exception:
            txt = ''
        try:
            data = json.loads(txt)
        except Exception:
            data = None
        if isinstance(data, dict):
            data['ok'] = False
            if not data.get('error'):
                data['error'] = '服务端返回 HTTP %d' % e.code
            return data
        return {'ok': False, 'error': '服务端返回 HTTP %d' % e.code}
    except (urllib.error.URLError, OSError, TimeoutError) as e:
        return _gm_friendly(e, '连接服务端')
    try:
        return json.loads(txt)
    except Exception:
        return {'raw': txt}


def _gm_friendly(exc, action):
    """把连不上 GM / 超时等底层异常换成用户能看懂的提示。"""
    reason = getattr(exc, 'reason', exc)
    msg = str(reason)
    low = msg.lower()
    if isinstance(reason, ConnectionRefusedError) or '10061' in msg or 'connection refused' in low or '积极拒绝' in msg:
        return {'ok': False, 'code': 'server_down',
                'error': '服务端没有运行，先回启动页点「启动游戏」再试'}
    if isinstance(reason, TimeoutError) or 'timed out' in low or 'timeout' in low:
        return {'ok': False, 'code': 'server_timeout',
                'error': '服务端没有响应，稍等一下再试'}
    return {'ok': False, 'error': '%s失败：%s' % (action, msg[:80])}


def _gm_get(path, timeout=20):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open('http://127.0.0.1:%d%s' % (GM_PORT, path), timeout=timeout) as r:
            return json.loads(r.read().decode('utf-8', 'ignore'))
    except (urllib.error.URLError, OSError, TimeoutError) as e:
        return _gm_friendly(e, '连接服务端')


def _t2_mail_send(a):
    to = a.get('to')
    items = a.get('items') or []
    if not to:
        return {'ok': False, 'error': '缺少收件人'}
    if not items:
        return {'ok': False, 'error': '至少一个附件'}
    payload = {'player': to if to != 'all' else 'all',
               'items': [[int(a), int(b)] for a, b in items],
               'title': (a.get('title') or 'GM 邮件')[:60],
               'content': a.get('content') or '',
               'days': int(a.get('days') or 30)}
    res = _gm('/mail', payload)
    if not isinstance(res, dict):
        return {'ok': False, 'error': '服务端返回格式不对', 'raw': res}
    if not res.get('ok'):
        return {'ok': False, 'error': res.get('error') or '邮件没有发出', 'raw': res}
    return {'ok': True, 'sent': res.get('sent'), 'raw': res}


def _t2_gm_send(a):
    cmd = (a.get('cmd') or '').strip()
    if not cmd:
        return {'ok': False, 'error': '指令为空'}
    res = _gm('/gm', {'cmd': cmd}, timeout=30)
    if not isinstance(res, dict):
        return {'ok': False, 'error': '服务端返回格式不对', 'raw': res}
    if res.get('ok'):
        return {'ok': True, 'raw': res}
    return {'ok': False, 'error': res.get('error') or '指令没有执行', 'raw': res}


def _backup_dir():
    return core.PATHS.get('backupDir') or os.path.join(core.PATHS['root'], '04_数据', '备份')


def _auto_backup_enabled():
    ui = _cfg().get('ui')
    if not isinstance(ui, dict):
        return True
    return bool(ui.get('auto_backup', True))


def _auto_backup_files(bdir):
    rows = []
    try:
        names = os.listdir(bdir)
    except OSError:
        return rows
    for n in names:
        if not (n.startswith(AUTO_BACKUP_PREFIX) and n.lower().endswith('.db')):
            continue
        p = os.path.join(bdir, n)
        try:
            st = os.stat(p)
        except OSError:
            continue
        rows.append({'name': n, 'path': p, 'mtime': st.st_mtime, 'size': st.st_size})
    rows.sort(key=lambda r: (r['mtime'], r['name']), reverse=True)
    return rows


def _file_sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def _copy_db_for_snapshot(src, dst):
    """生成一致的存档快照：优先 SQLite 在线备份，失败时退回文件复制。"""
    try:
        uri = Path(src).absolute().as_uri() + '?mode=ro'
        s = sqlite3.connect(uri, uri=True, timeout=5)
        try:
            d = sqlite3.connect(dst, timeout=5)
            try:
                s.backup(d)
            finally:
                d.close()
        finally:
            s.close()
    except Exception:
        try:
            os.remove(dst)
        except OSError:
            pass
        shutil.copy2(src, dst)


def _prune_auto_backups(bdir, keep=None):
    keep = AUTO_BACKUP_KEEP if keep is None else max(1, int(keep))
    removed = []
    for row in _auto_backup_files(bdir)[keep:]:
        try:
            os.remove(row['path'])
            removed.append(row['name'])
        except OSError:
            pass
    return removed


def auto_backup_snapshot(reason='timer'):
    """有变化时生成一份自动快照，只保留最近 AUTO_BACKUP_KEEP 份。"""
    if not _auto_backup_enabled():
        return {'ok': True, 'skipped': 'disabled'}
    dbp = _db_path()
    if not os.path.isfile(dbp):
        return {'ok': False, 'error': 'player.db 不存在'}
    bdir = _backup_dir()
    with _auto_backup_lock:
        try:
            os.makedirs(bdir, exist_ok=True)
        except OSError as exc:
            return {'ok': False, 'error': '无法创建备份目录：%s' % exc}
        base = AUTO_BACKUP_PREFIX + time.strftime('%Y%m%d-%H%M%S')
        name = base + '.db'
        i = 2
        while os.path.exists(os.path.join(bdir, name)):
            name = base + '-%d.db' % i
            i += 1
        dst = os.path.join(bdir, name)
        tmp = os.path.join(bdir, '.%s.%d.tmp' % (name, os.getpid()))
        try:
            _copy_db_for_snapshot(dbp, tmp)
            digest = _file_sha256(tmp)
            old = _auto_backup_files(bdir)
            if old:
                try:
                    same = _file_sha256(old[0]['path']) == digest
                except OSError:
                    same = False
                if same:
                    return {'ok': True, 'skipped': 'same'}
            os.replace(tmp, dst)
        except Exception as exc:
            return {'ok': False, 'error': '自动备份失败：%s' % exc}
        finally:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass
        removed = _prune_auto_backups(bdir)
        return {'ok': True, 'name': name, 'path': dst,
                'size': os.path.getsize(dst), 'removed': removed, 'reason': reason}


def start_auto_backup(interval=None):
    """启动后台自动备份线程；重复调用安全；interval 仅测试时用。"""
    global _auto_backup_thread, _auto_backup_interval
    if interval is not None:
        _auto_backup_interval = float(interval)
    if _auto_backup_thread is not None and _auto_backup_thread.is_alive():
        return _auto_backup_thread
    _auto_backup_stop.clear()

    def _loop():
        while not _auto_backup_stop.wait(_auto_backup_interval):
            try:
                auto_backup_snapshot('timer')
            except Exception:
                pass

    _auto_backup_thread = threading.Thread(target=_loop, name='osl-auto-backup', daemon=True)
    _auto_backup_thread.start()
    return _auto_backup_thread


def stop_auto_backup():
    _auto_backup_stop.set()
    th = _auto_backup_thread
    if th is not None and th.is_alive():
        th.join(timeout=3.0)


def _t2_backup_now(a):
    dbp = _db_path()
    if not os.path.isfile(dbp):
        return {'ok': False, 'error': 'player.db 不存在'}
    bdir = _backup_dir()
    os.makedirs(bdir, exist_ok=True)
    name = 'player_%s.db' % time.strftime('%Y%m%d-%H%M%S')
    dst = os.path.join(bdir, name)
    shutil.copy2(dbp, dst)
    return {'ok': True, 'file': dst, 'size': os.path.getsize(dst)}


def _t2_backup_list(a):
    bdir = _backup_dir()
    rows = []
    if os.path.isdir(bdir):
        for n in os.listdir(bdir):
            if not n.lower().endswith('.db'):
                continue
            p = os.path.join(bdir, n)
            st = os.stat(p)
            rows.append({'name': n, 'size': st.st_size, 'mtime': int(st.st_mtime),
                         'auto': n.startswith(AUTO_BACKUP_PREFIX)})
    rows.sort(key=lambda r: r['mtime'], reverse=True)
    return {'ok': True, 'dir': bdir, 'list': rows[:50]}


def _t2_backup_restore(a):
    name = a.get('name') or ''
    bdir = _backup_dir()
    src = os.path.join(bdir, name)
    if not name or not os.path.isfile(src):
        return {'ok': False, 'error': '备份文件不存在'}
    dbp = _db_path()
    # 还原前先把当前库另存一份，避免手滑
    if os.path.isfile(dbp):
        shutil.copy2(dbp, dbp + '.before-restore-' + time.strftime('%Y%m%d-%H%M%S'))
    shutil.copy2(src, dbp)
    return {'ok': True, 'restored': src, 'to': dbp,
            'hint': '若服务端在运行，需要先点「停止游戏」再启动才生效'}


def _diag_outer():
    r"""诊断包放哪儿：打包版直接放最外层（和「OpenSpace Launcher 开放空间.exe」同级），开发态仍放 04_数据\诊断包。"""
    if core.PATHS.get('layout') == 'flat':
        return core.PATHS['diagDir']
    if getattr(sys, 'frozen', False):
        d = os.path.dirname(os.path.abspath(sys.executable))   # ...\resources\backend
        for _ in range(3):                                     # resources -> OSL -> 最外层
            d = os.path.dirname(d)
        return d
    return os.path.join(core.PATHS['root'], '04_数据', '诊断包')


_KEY_LOGS = ('electron.log', 'ofps_console.log', 'mitm_console.log',
             'server_out.log', 'dispatch.log', 'launcher.log')


def _diag_logs():
    r"""收集日志：ops 的日志目录 + core 的 + %TEMP%\OSL日志。

    只带关键日志 + 最近三天改过的日志（最多 15 个），免得把几百个
    mitmproxy_*.log 全打包进来。
    """
    dirs = []
    try:
        import osl_ops as ops
        dirs.append(ops.logdir())
    except Exception:
        pass
    dirs.append(core.PATHS.get('logDir') or '')
    dirs.append(os.path.join(os.environ.get('TEMP') or os.environ.get('TMP') or '', 'OSL日志'))
    key, cand, seen = [], {}, set()
    horizon = time.time() - 3 * 86400
    for d in dirs:
        if not d or not os.path.isdir(d):
            continue
        try:
            names = sorted(os.listdir(d))
        except OSError:
            continue
        for n in names:
            p = os.path.join(d, n)
            if not os.path.isfile(p) or not n.lower().endswith(('.log', '.txt')) or p in seen:
                continue
            seen.add(p)
            try:
                mt = os.path.getmtime(p)
            except OSError:
                continue
            if n in _KEY_LOGS:
                key.append((p, 'logs/%s' % n))
            elif mt >= horizon:
                cand[n] = (mt, p)
    rest = sorted(cand.items(), key=lambda kv: -kv[1][0])[:15]
    return key + [(p, 'logs/%s' % n) for n, (mt, p) in rest]


def _diag_size(p):
    try:
        if os.path.isfile(p):
            return {'path': p, 'exists': True, 'size': os.path.getsize(p),
                    'mtime': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(os.path.getmtime(p)))}
    except OSError:
        pass
    return {'path': p or '', 'exists': False}


def _diag_info(cfg):
    """把「启动用到的每个路径都在不在」一次性写清楚，省得来回问。"""
    out = {'exe': sys.executable, 'cwd': os.getcwd(),
           'paths': dict((k, str(v)) for k, v in (core.PATHS or {}).items())}
    try:
        import osl_ops as ops
        i = ops.info(cfg)
        srv_cwd = i.get('server_cwd') or ''
        tpl = os.path.join(srv_cwd, 'templates')
        try:
            tpln = len([n for n in os.listdir(tpl) if n.lower().endswith(('.gz', '.json'))])
        except OSError:
            tpln = -1
        here = os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, 'frozen', False) else core.PATHS['root']
        out.update({
            'packaged': i.get('packaged'),
            'server_exe': _diag_size(i.get('server_exe') or ''),
            'server_db': _diag_size(os.path.join(srv_cwd, 'player.db')),
            'templates_dir': tpl, 'templates': tpln,
            'mitmdump': _diag_size(i.get('mitmdump') or ''),
            'stub': _diag_size(os.path.join(i.get('stub_dir') or '', 'PCSDKUI.exe')),
            'items_index': _diag_size(os.path.join(here, 'data', 'items_index.json')),
            'game': _diag_size(i.get('game') or ''),
            'info': dict((k, str(v)) for k, v in i.items() if not isinstance(v, dict)),
        })
    except Exception as exc:  # noqa: BLE001
        out['error'] = repr(exc)[:200]
    return out


def _diag_add(z, p, arc, collected, limit=2 * 1024 * 1024):
    try:
        if not p or not os.path.isfile(p):
            return
        size = os.path.getsize(p)
        if size > limit:
            with open(p, 'rb') as f:
                f.seek(size - limit)
                z.writestr(arc, f.read())
        else:
            z.write(p, arc)
        collected.append(arc)
    except OSError:
        pass


def _diag_write(out, cfg):
    collected = []
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        _diag_add(z, core.PATHS.get('cfg'), 'OSL.config.json', collected)
        fb = getattr(core, '_cfg_fallback', None)
        if callable(fb):
            _diag_add(z, fb(), 'OSL.config.apdata.json', collected)
        for p, arc in _diag_logs():
            _diag_add(z, p, arc, collected)
        try:
            import osl_ops as ops
            _diag_add(z, os.path.join(ops.logdir(), 'last_run.json'), 'last_run.json', collected)
        except Exception:
            pass

        st = {}
        for port in (int(cfg.get('game_port') or 21000), int(cfg.get('gm_port') or 21001),
                     int(cfg.get('gate_port') or 11033), int(cfg.get('proxy_port') or 18080)):
            st[str(port)] = core.port_open(port)
        payload = {'ports': st, 'game_exe': cfg.get('game_exe'),
                   'ofps_dir': cfg.get('ofps_dir'),
                   'cfg_path': core.PATHS.get('cfg'),
                   'time': time.strftime('%Y-%m-%d %H:%M:%S')}
        try:
            import osl_ops as ops
            payload['ops'] = ops.status(cfg)
        except Exception as exc:  # noqa: BLE001
            payload['ops_error'] = repr(exc)[:200]
        z.writestr('status.json', json.dumps(payload, ensure_ascii=False, indent=1, default=str))
        z.writestr('info.json', json.dumps(_diag_info(cfg), ensure_ascii=False, indent=1, default=str))
    return collected


def _t2_diag_pack(a):
    cfg = _cfg()
    name = 'OSL_诊断_%s.zip' % time.strftime('%Y%m%d-%H%M%S')
    dirs = [_diag_outer(), core.PATHS.get('diagDir') or os.path.join(core.PATHS['root'], '04_数据', '诊断包'),
            os.path.join(os.environ.get('TEMP') or '.', 'OSL诊断包')]
    out, collected, err = '', [], ''
    for d in dirs:
        try:
            os.makedirs(d, exist_ok=True)
            cand = os.path.join(d, name)
            collected = _diag_write(cand, cfg)
            out = cand
            break
        except OSError as exc:
            err = repr(exc)[:160]
            out = ''
    if not out:
        return {'ok': False, 'error': '诊断包写不进去：%s' % err}
    return {'ok': True, 'file': out, 'size': os.path.getsize(out), 'files': collected}


def _t2_accounts_create(a):
    payload = {'username': a.get('username') or '',
               'password': a.get('password') or '123456',
               'name': (a.get('name') or a.get('username') or '')[:24]}
    if a.get('fresh'):
        payload.update({'fresh': True, 'items': [], 'template': False})
    else:
        use_tpl = bool(a.get('template'))
        items = []
        for pair in (a.get('items') or []):
            try:
                items.append([int(pair[0]), int(pair[1])])
            except (TypeError, ValueError, IndexError):
                continue
        payload.update({'items': [] if use_tpl else items, 'template': use_tpl})
        if a.get('template_id'):
            payload['template_id'] = str(a['template_id'])
        if a.get('level') and not use_tpl:
            payload['level'] = int(a['level'])
    if a.get('uid'):
        payload['uid'] = int(a['uid'])
    try:
        res = _gm('/accounts/create', payload, timeout=40)
    except Exception as exc:
        return _gm_friendly(exc, '建号')
    if not isinstance(res, dict) or not res.get('ok'):
        return {'ok': False, 'error': (res or {}).get('error') or '服务端没接受这次创建'}
    return {'ok': True, 'raw': res}


def _t2_accounts_update(a):
    payload = {'uid': int(a['uid'])}
    for k in ('name', 'username'):
        if a.get(k):
            payload[k] = a[k]
    if a.get('level') not in (None, ''):
        payload['level'] = int(a['level'])
    try:
        res = _gm('/accounts/update', payload, timeout=25)
    except Exception as exc:
        return _gm_friendly(exc, '保存账号')
    if not isinstance(res, dict) or not res.get('ok'):
        return {'ok': False, 'error': (res or {}).get('error') or '服务端没接受这次修改'}
    return {'ok': True, 'raw': res}


def _t2_accounts_delete(a):
    try:
        res = _gm('/accounts/delete', {'uid': int(a['uid'])}, timeout=25)
    except Exception as exc:
        return _gm_friendly(exc, '删除账号')
    if not isinstance(res, dict) or not res.get('ok'):
        return {'ok': False, 'error': (res or {}).get('error') or '服务端没接受这次删除'}
    return {'ok': True, 'raw': res}


def _t2_accounts_password(a):
    res = _gm('/accounts/password', {'uid': int(a['uid']),
                                     'password': a.get('password') or ''}, timeout=25)
    return {'ok': True, 'raw': res}


def _t2_accounts_list(a):
    res = _gm_get('/accounts')
    if isinstance(res, dict) and not res.get('ok', True):
        return {'ok': False, 'error': res.get('error') or '账号列表读取失败'}
    return {'ok': True, 'list': res if isinstance(res, list) else []}


def _db_path():
    p = (getattr(core, 'PATHS', {}) or {}).get('db')
    if p:
        return p
    return os.path.join(_cfg().get('ofps_dir') or '', 'player.db')


def _running_ports():
    cfg = _cfg()
    out = []
    for key in ('game_port', 'gm_port', 'gate_port'):
        try:
            port = int(cfg.get(key) or 0)
        except (TypeError, ValueError):
            port = 0
        if port and core.port_open(port):
            out.append(port)
    return out


def _need_server_stopped(action):
    ports = _running_ports()
    if not ports:
        return None
    return {'ok': False, 'code': 'server_running',
            'error': '服务端还在运行（端口 %s），先回启动页点「停止游戏」再%s' %
                     ('、'.join(str(p) for p in ports), action)}


def _t2_account_export(a):
    stopped = _need_server_stopped('导出')
    if stopped:
        return stopped
    try:
        uid = int(a.get('uid') or 0)
    except (TypeError, ValueError):
        return {'ok': False, 'error': 'uid 不是数字'}
    out_dir = core.PATHS.get('exportDir') or os.path.join(core.PATHS['root'], '04_数据', '账号导出')
    res = acctpack.export_account(_db_path(), uid, out_dir)
    if res.get('ok'):
        res['outDir'] = out_dir
    return res


def _t2_account_pack_info(a):
    return acctpack.pack_info(_db_path(), a.get('path') or '')


def _t2_account_import(a):
    stopped = _need_server_stopped('导入')
    if stopped:
        return stopped
    overwrite = bool(a.get('overwrite'))
    target_uid = a.get('uid') if overwrite else None
    backup_dir = core.PATHS.get('backupDir') or os.path.join(core.PATHS['root'], '04_数据', '备份')
    return acctpack.import_account(_db_path(), a.get('path') or '',
                                   target_uid=target_uid, overwrite=overwrite,
                                   backup_dir=backup_dir)


def _t2_open_path(a):
    p = a.get('path') or ''
    if not p:
        return {'ok': False, 'error': '空路径'}
    if not os.path.exists(p):
        return {'ok': False, 'error': '路径不存在: %s' % p}
    os.startfile(p)  # Windows
    return {'ok': True, 'path': p}


def _t2_log_tail(a):
    n = int(a.get('lines') or 200)
    p = a.get('path') or os.path.join(core.PATHS.get('logDir') or os.path.join(core.PATHS['root'], '04_日志'), 'electron.log')
    if not os.path.isfile(p):
        return {'ok': False, 'error': '日志不存在'}
    with open(p, 'r', encoding='utf-8', errors='ignore') as f:
        rows = f.readlines()
    return {'ok': True, 'text': ''.join(rows[-n:])}


COMMANDS = {
    'mail_send': _t2_mail_send,
    'gm_send': _t2_gm_send,
    'backup_now': _t2_backup_now,
    'backup_list': _t2_backup_list,
    'backup_restore': _t2_backup_restore,
    'diag_pack': _t2_diag_pack,
    'accounts_create': _t2_accounts_create,
    'accounts_update': _t2_accounts_update,
    'accounts_delete': _t2_accounts_delete,
    'accounts_password': _t2_accounts_password,
    'accounts_list': _t2_accounts_list,
    'account_export': _t2_account_export,
    'account_pack_info': _t2_account_pack_info,
    'account_import': _t2_account_import,
    'open_path': _t2_open_path,
    'log_tail': _t2_log_tail,
}
