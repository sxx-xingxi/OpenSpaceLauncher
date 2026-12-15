# -*- coding: utf-8 -*-
"""OSL 后端底座：路径 / 配置 / 日志 / 端口 / 进程。

从 Tk 版 `01_工具/launcher/ui/common.py` 搬过来的「血换来的」部分，
只保留与界面无关、可被 Electron 后端直接调用的纯逻辑：

    resolve_paths()      根目录判定（便携包 / 开发机）、cfg、db、日志目录
    load_cfg / save_cfg  OSL.config.json（含旧名 launcher.config.json 只读回落）
    default_db_path()    便携包 存档/player.db，源码仓库 server/of-ps/player.db
    log_path / log_append
    port_open / wait_port / port_owner
    kill_by_cmdline      只在明确知道要杀什么时用

约定：这里不 print、不弹窗、不抛给界面；失败一律返回 False / 空值。
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time

APP_NAME = 'OSL'
CFG_NAME = 'OSL.config.json'
CFG_LEGACY_NAME = 'launcher.config.json'
LOG_DIR_NAME = '04_日志'
_LOG_MAX = 2 * 1024 * 1024

DEFAULT_CFG = {
    'game_exe': '',
    'local_uid': None,
    'last_uid': None,
    'server_port': 21000,
    'gm_port': 21001,
    'proxy_port': 18080,
    'gate_port': 11033,
    'join_mode': 'local',
    'join_host': '',
}


# ---------------------------------------------------------------- 路径

def _exe_dir() -> str:
    if getattr(sys, 'frozen', False):
        return os.path.dirname(os.path.abspath(sys.executable))
    # backend/osl_core.py -> backend -> launcher_el
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.dirname(here)


def _find_root(start: str) -> str:
    """开发模式：往上找含 server/of-ps 或 03_参考 的目录；找不到就退回起点。"""
    cur = start
    for _ in range(6):
        if (os.path.isdir(os.path.join(cur, 'server', 'of-ps'))
                or os.path.isdir(os.path.join(cur, '03_参考'))):
            return cur
        nxt = os.path.dirname(cur)
        if nxt == cur:
            break
        cur = nxt
    return start


def _is_portable(exe_dir: str) -> bool:
    srv = os.path.join(exe_dir, 'server')
    try:
        if not os.path.isdir(srv):
            return False
        return any(n.lower().startswith('ofps-server') and n.lower().endswith('.exe')
                   for n in os.listdir(srv))
    except OSError:
        return False


def _flat_pkg_root(exe_dir: str) -> str:
    r"""0.6 起的包：<包>\OSL\resources\backend\osl-backend.exe。

    顶层有「存档」或「日志」就认作新布局。
    """
    root = os.path.abspath(os.path.join(exe_dir, '..', '..', '..'))
    if os.path.isdir(os.path.join(root, '存档')) or os.path.isdir(os.path.join(root, '日志')):
        return root
    return ''


def resolve_paths(data_dir: str | None = None) -> dict:
    """一次性把路径全算出来，别的函数都从这里取，避免各处各自猜。

    0.6 新布局（flat）：包根 / OSL / 存档 / 日志。
    旧包与开发态继续走原来的路径，保证 0.5.1 还能启动。
    """
    exe_dir = _exe_dir()
    override = os.environ.get('OSL_PKG_ROOT') or ''
    flat_root = os.path.abspath(override) if override else _flat_pkg_root(exe_dir)
    if not flat_root and not getattr(sys, 'frozen', False):
        # 源码仓库：只有 launcher/ 与 server/，没有 03_参考；按新布局跑在仓库根下。
        found = _find_root(exe_dir)
        if (os.path.isdir(os.path.join(found, 'server', 'of-ps'))
                and not os.path.isdir(os.path.join(found, '03_参考'))):
            flat_root = found
    if flat_root and os.path.isdir(flat_root):
        data = data_dir or os.path.join(flat_root, '存档')
        log_dir = os.path.join(flat_root, '日志')
        cfg = os.path.join(data, CFG_NAME)
        return {
            'layout': 'flat',
            'exeDir': exe_dir,
            'pkgRoot': flat_root,
            'portable': True,
            'root': flat_root,
            'dataDir': data,
            'cfg': cfg,
            'cfgLegacy': os.path.join(data, CFG_LEGACY_NAME),
            'logDir': log_dir,
            'db': os.path.join(data, 'player.db'),
            'templateDir': os.path.join(data, 'templates'),
            'avatarDir': os.path.join(data, '头像'),
            'backupDir': os.path.join(data, '备份'),
            'exportDir': os.path.join(data, '账号导出'),
            'diagDir': os.path.join(log_dir, '诊断包'),
            'oldLogDir': os.path.join(log_dir, '旧更新日志'),
        }
    portable = _is_portable(exe_dir)
    root = exe_dir if portable else _find_root(exe_dir)
    cfg = os.path.join(root, CFG_NAME)
    cfg_legacy = os.path.join(root, CFG_LEGACY_NAME)
    log_dir = os.path.join(root, LOG_DIR_NAME)
    if data_dir:
        db = os.path.join(data_dir, 'player.db')
        cfg = os.path.join(data_dir, CFG_NAME)
    elif portable:
        db = os.path.join(exe_dir, 'server', 'player.db')
    else:
        ofps_rel = ('server', 'of-ps') if os.path.isdir(os.path.join(root, 'server', 'of-ps')) else ('03_参考', 'of-ps')
        db = os.path.join(root, *ofps_rel, 'player.db')
    return {
        'layout': 'legacy',
        'exeDir': exe_dir,
        'pkgRoot': '',
        'portable': portable,
        'root': root,
        'dataDir': data_dir or '',
        'cfg': cfg,
        'cfgLegacy': cfg_legacy,
        'logDir': log_dir,
        'db': db,
        'templateDir': '',
        'avatarDir': '',
        'backupDir': os.path.join(root, '04_数据', '备份'),
        'exportDir': os.path.join(root, '04_数据', '账号导出'),
        'diagDir': os.path.join(root, '04_数据', '诊断包'),
        'oldLogDir': os.path.join(log_dir, '旧更新日志'),
    }


PATHS = resolve_paths(os.environ.get('OSL_DATA_DIR') or None)


# ---------------------------------------------------------------- 配置

def _cfg_fallback() -> str:
    """装到 Program Files 这类不可写目录时的备选配置位置（APPDATA 下的 OSL 目录）。"""
    base = os.environ.get('APPDATA') or os.path.expanduser('~')
    return os.path.join(base, 'OSL', CFG_NAME)


def load_cfg() -> dict:
    cfg = dict(DEFAULT_CFG)
    for p in (PATHS['cfg'], PATHS['cfgLegacy'], _cfg_fallback()):
        try:
            if p and os.path.exists(p):
                with open(p, 'r', encoding='utf-8') as f:
                    cfg.update(json.load(f) or {})
                break
        except Exception:
            continue
    return cfg


def save_cfg(cfg: dict) -> bool:
    # 先写包旁边（绿色版最直观）；写不了（Program Files 里、只读盘）再退到 %APPDATA%\OSL
    for p in (PATHS['cfg'], _cfg_fallback()):
        try:
            d = os.path.dirname(p)
            if d:
                os.makedirs(d, exist_ok=True)
            with open(p, 'w', encoding='utf-8') as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
            return True
        except Exception:
            continue
    return False


def default_db_path() -> str:
    return PATHS['db']


# ---------------------------------------------------------------- 0.6 布局

def _copy_file(src: str, dst: str, log: list) -> None:
    if not src or not os.path.isfile(src) or os.path.exists(dst):
        return
    try:
        os.makedirs(os.path.dirname(dst) or '.', exist_ok=True)
        shutil.copy2(src, dst)
        log.append('%s -> %s' % (src, dst))
    except Exception as exc:  # noqa: BLE001
        log.append('跳过 %s：%r' % (src, exc))


def _copy_tree(src: str, dst: str, log: list) -> None:
    """只补目标里没有的文件，不覆盖；用户已有的数据优先。"""
    if not src or not os.path.isdir(src):
        return
    for root, _dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        out = dst if rel == '.' else os.path.join(dst, rel)
        try:
            os.makedirs(out, exist_ok=True)
        except Exception as exc:  # noqa: BLE001
            log.append('跳过目录 %s：%r' % (out, exc))
            continue
        for name in files:
            _copy_file(os.path.join(root, name), os.path.join(out, name), log)


def ensure_layout() -> dict:
    """新布局建目录 + 首次从旧包位置复制数据；只复制，不删除。"""
    if PATHS.get('layout') != 'flat':
        return {'ok': True, 'layout': PATHS.get('layout'), 'migrated': 0}
    data = PATHS['dataDir']
    pkg = PATHS['pkgRoot']
    for d in (data, PATHS['logDir'], PATHS['diagDir'], PATHS['oldLogDir'],
              PATHS['templateDir'], PATHS['avatarDir'], PATHS['backupDir'], PATHS['exportDir']):
        try:
            os.makedirs(d, exist_ok=True)
        except Exception:
            pass
    old_server = os.path.join(pkg, 'OSL', 'resources', 'server')
    old_backend = os.path.join(pkg, 'OSL', 'resources', 'backend')
    log = []
    # player.db / clock.txt：只在目标没有时复制。
    for name in ('player.db', 'player.db-wal', 'player.db-shm', 'clock.txt'):
        _copy_file(os.path.join(old_server, name), os.path.join(data, name), log)
    _copy_tree(os.path.join(old_server, 'templates'), PATHS['templateDir'], log)
    _copy_tree(os.path.join(old_server, '头像'), PATHS['avatarDir'], log)
    _copy_file(os.path.join(old_backend, CFG_NAME), PATHS['cfg'], log)
    _copy_tree(os.path.join(old_backend, '04_数据', '备份'), PATHS['backupDir'], log)
    _copy_tree(os.path.join(old_backend, '04_数据', '账号导出'), PATHS['exportDir'], log)
    _copy_tree(os.path.join(old_backend, '04_数据', '头像'), PATHS['avatarDir'], log)
    # 新包不带模板时，从 OSL/resources/defaults/templates 补一份标准存档；
    # 目标里已经有模板（升级迁移过来的）就不动。
    try:
        has_tpl = any(os.path.isfile(os.path.join(PATHS['templateDir'], n))
                      for n in os.listdir(PATHS['templateDir']))
    except OSError:
        has_tpl = False
    if not has_tpl:
        _copy_tree(os.path.join(pkg, 'OSL', 'resources', 'defaults', 'templates'),
                   PATHS['templateDir'], log)
    # 旧日志与诊断包：只搬进新日志目录，不删旧目录。
    for old_log in (os.path.join(pkg, LOG_DIR_NAME),
                    os.path.join(pkg, 'OSL', LOG_DIR_NAME),
                    os.path.join(old_backend, LOG_DIR_NAME)):
        _copy_tree(old_log, PATHS['logDir'], log)
    for old_diag in (os.path.join(pkg, '04_数据', '诊断包'),
                     os.path.join(old_backend, '04_数据', '诊断包')):
        _copy_tree(old_diag, PATHS['diagDir'], log)
    if log:
        try:
            path = os.path.join(PATHS['logDir'], '迁移记录.txt')
            with open(path, 'a', encoding='utf-8') as f:
                f.write('\n[%s]\n' % time.strftime('%Y-%m-%d %H:%M:%S'))
                f.write('\n'.join(log) + '\n')
        except Exception:
            pass
    return {'ok': True, 'layout': 'flat', 'migrated': len(log), 'dataDir': data}


def archive_changelogs(version: str) -> list:
    """把包根旧的 更新日志-*.txt / 更新日志.txt 移到 日志/旧更新日志。"""
    if PATHS.get('layout') != 'flat' or not version:
        return []
    root = PATHS['pkgRoot']
    dest = PATHS['oldLogDir']
    moved = []
    try:
        names = os.listdir(root)
    except OSError:
        return moved
    for name in names:
        if not (name == '更新日志.txt' or (name.startswith('更新日志-') and name.endswith('.txt'))):
            continue
        if name == '更新日志-%s.txt' % version:
            continue
        src = os.path.join(root, name)
        if not os.path.isfile(src):
            continue
        try:
            os.makedirs(dest, exist_ok=True)
            out = os.path.join(dest, name)
            if os.path.exists(out):
                base, ext = os.path.splitext(name)
                out = os.path.join(dest, '%s-%s%s' % (base, time.strftime('%H%M%S'), ext))
            shutil.move(src, out)
            moved.append(out)
        except Exception:
            pass
    return moved


# ---------------------------------------------------------------- 日志

def log_path() -> str:
    try:
        os.makedirs(PATHS['logDir'], exist_ok=True)
    except Exception:
        pass
    return os.path.join(PATHS['logDir'], '%s_%s.log' % (APP_NAME, time.strftime('%Y%m%d')))


def log_append(text: str) -> None:
    try:
        p = log_path()
        if os.path.exists(p) and os.path.getsize(p) > _LOG_MAX:
            old = p + '.1'
            try:
                if os.path.exists(old):
                    os.remove(old)
                os.replace(p, old)
            except Exception:
                pass
        line = time.strftime('%H:%M:%S ') + str(text).rstrip() + '\n'
        with open(p, 'a', encoding='utf-8') as f:
            f.write(line)
    except Exception:
        pass


# ---------------------------------------------------------------- 端口 / 进程

def port_open(port: int, host: str = '127.0.0.1', timeout: float = 0.15) -> bool:
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except Exception:
        return False


def wait_port(port: int, timeout: float = 30.0, interval: float = 0.25) -> bool:
    end = time.time() + max(0.5, timeout)
    while time.time() < end:
        if port_open(port):
            return True
        time.sleep(interval)
    return False


def port_owner(port: int) -> str:
    """返回占用该端口的进程名（尽力而为，失败给空串）。"""
    try:
        out = subprocess.run(['netstat', '-ano'], capture_output=True, timeout=6,
                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        text = (out.stdout or b'').decode('mbcs', 'ignore')
        pids = set()
        for line in text.splitlines():
            parts = line.split()
            if len(parts) >= 5 and parts[0].upper().startswith('TCP'):
                if parts[1].endswith(':%d' % int(port)) and parts[-1].isdigit():
                    pids.add(parts[-1])
        for pid in pids:
            r = subprocess.run(['tasklist', '/FI', 'PID eq %s' % pid, '/FO', 'CSV', '/NH'],
                               capture_output=True, timeout=6,
                               creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            row = (r.stdout or b'').decode('mbcs', 'ignore').strip()
            if row.startswith('"'):
                return row.split('","')[0].strip('"')
    except Exception:
        pass
    return ''


def port_owners(ports) -> dict:
    """一次 netstat + 一次 tasklist，批量返回 {端口: 进程名}；没占用的端口不出现。"""
    want = set(int(p) for p in (ports or []))
    if not want:
        return {}
    out = {}
    try:
        r = subprocess.run(['netstat', '-ano'], capture_output=True, timeout=8,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        text = (r.stdout or b'').decode('mbcs', 'ignore')
        # netstat 里 TIME_WAIT 的 PID 是 0，别拿它当占用者；LISTENING 优先
        pid_of = {}
        for line in text.splitlines():
            parts = line.split()
            if len(parts) >= 5 and parts[0].upper().startswith('TCP') and parts[-1].isdigit():
                pid = parts[-1]
                if pid == '0':
                    continue
                try:
                    lp = int(parts[1].rsplit(':', 1)[-1])
                except ValueError:
                    continue
                if lp in want and (lp not in pid_of or parts[3].upper() == 'LISTENING'):
                    pid_of[lp] = pid
        if not pid_of:
            return {}
        t = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, timeout=8,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        names = {}
        for row in (t.stdout or b'').decode('mbcs', 'ignore').splitlines():
            cols = [c.strip('"') for c in row.split('","')]
            if len(cols) >= 2 and cols[1].isdigit():
                names[cols[1]] = cols[0]
        for port, pid in pid_of.items():
            if pid in names:
                out[port] = names[pid]
    except Exception:
        pass
    return out


def kill_by_cmdline(needle: str) -> int:
    """按命令行子串杀进程，返回杀掉的个数。只用于我们自己的 mitmdump / ofps-server。"""
    if not needle:
        return 0
    killed = 0
    try:
        script = (
            "Get-CimInstance Win32_Process | "
            "Where-Object { $_.CommandLine -like '*%s*' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue; "
            "$_.ProcessId }" % needle.replace("'", "''")
        )
        out = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', script],
                             capture_output=True, timeout=20,
                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        killed = len([x for x in (out.stdout or b'').decode('utf-8', 'ignore').split() if x.strip().isdigit()])
    except Exception:
        return 0
    return killed


# ---------------------------------------------------------------- 自查

def selftest() -> dict:
    cfg = load_cfg()
    return {
        'app': APP_NAME,
        'paths': PATHS,
        'cfgKeys': sorted(cfg.keys()),
        'cfgUsed': {k: cfg.get(k) for k in ('game_exe', 'last_uid', 'proxy_port')},
        'dbExists': os.path.exists(PATHS['db']),
        'logPath': log_path(),
        'ports': {p: port_open(p) for p in (21000, 21001, 18080)},
    }


if __name__ == '__main__':
    import json as _json
    print(_json.dumps(selftest(), ensure_ascii=False, indent=2))
