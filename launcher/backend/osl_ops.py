# -*- coding: utf-8 -*-
"""OSL 启动编排：服务端 / mitm / 系统代理 / 证书 / 登录账号 / 桩 / 游戏。

所有函数都只做「一步」，由上层决定顺序；失败返回 (False, 原因) 或抛异常。
对端进程信息尽量用「端口 + 命令行」判断，不依赖 Popen 句柄（重启后也能停）。
"""
import ctypes
import hashlib
import http.client
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import winreg
import osl_core as core

HERE = os.path.dirname(os.path.abspath(__file__))
if getattr(sys, 'frozen', False):
    # 冻结后 __file__ 在 _MEIPASS 临时解包目录里，不能拿它算路径；用 exe 所在目录
    HERE = os.path.dirname(os.path.abspath(sys.executable))
PROJ = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
OFPS = os.path.join(PROJ, '03_参考', 'of-ps')
HEADLESS = os.path.join(PROJ, '01_工具', 'ofps_headless', 'run_ofps.py')
_REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
if os.path.isdir(os.path.join(_REPO, 'server', 'of-ps')):
    PROJ = _REPO
    OFPS = os.path.join(_REPO, 'server', 'of-ps')
    HEADLESS = os.path.join(_REPO, 'server', 'ofps_headless', 'run_ofps.py')
VENV_PY = os.environ.get('OSL_PY') or os.path.join(OFPS, '.venv', 'Scripts', 'python.exe')
def _pick_dir(cands, probe):
    for c in cands:
        if c and os.path.exists(os.path.join(c, probe)):
            return c
    return cands[0]

# 打包后 exe 在 <包>\\OSL\\resources\\backend\\，资源在 <包>\\OSL\\resources\\；
# 开发时在 项目/01_工具/launcher_el/backend/。
RES = os.path.abspath(os.path.join(HERE, '..'))          # resources 或 launcher_el
STUB_DIST = _pick_dir([
    os.path.join(RES, 'sdk_stub', 'PCSDKUI'),
    os.path.join(PROJ, 'server', 'sdk_stub', 'dist', 'PCSDKUI'),
    os.path.join(PROJ, '01_工具', 'sdk_stub', 'dist', 'PCSDKUI'),
], 'PCSDKUI.exe')
PKG_MITM = _pick_dir([
    os.path.join(RES, 'mitm'),
    os.path.join(HERE, 'mitm'),
    os.path.join(PROJ, 'server', 'mitm'),
    os.path.join(PROJ, '02_产出', '便携版-20261205', 'mitm'),
    os.path.join(PROJ, '01_工具', 'launcher', 'mitm'),
], 'mitmdump.exe')

# 打包后服务端是 resources\server\ofps-server.exe（player.db、templates 都在同一目录，
# 冻结版 run_ofps 会 chdir 到 exe 所在目录再读那里）；开发态仍是 venv + run_ofps.py。
SRV_PKG = os.path.join(RES, 'server')
SRV_EXE = os.path.join(SRV_PKG, 'ofps-server.exe')


def packaged():
    """打包态：resources 下 server\\ofps-server.exe 在。"""
    return os.path.isfile(SRV_EXE)


def logdir():
    """日志目录：先试 <包>\04_日志，写不了（例如装进 Program Files）退到 %TEMP%。"""
    if (getattr(core, 'PATHS', {}) or {}).get('layout') == 'flat':
        cand = core.PATHS['logDir']
    else:
        cand = os.path.join(PROJ, '04_日志')
    try:
        os.makedirs(cand, exist_ok=True)
        return cand
    except Exception:
        pass
    tmp = os.path.join(os.environ.get('TEMP') or os.environ.get('TMP') or '.', 'OSL日志')
    try:
        os.makedirs(tmp, exist_ok=True)
        return tmp
    except Exception:
        return os.environ.get('TEMP') or '.'


CREATE_NO_WINDOW = 0x08000000
_PROC = {}
STOP_STEP = {'n': -1}


# ----------------------------------------------------------------- 基础工具
def short_path(p):
    try:
        buf = ctypes.create_unicode_buffer(512)
        ctypes.windll.kernel32.GetShortPathNameW(p, buf, 512)
        return buf.value or p
    except Exception:
        return p


def port_open(port, host='127.0.0.1', timeout=0.15):
    s = socket.socket()
    s.settimeout(timeout)
    try:
        s.connect((host, int(port)))
        return True
    except OSError:
        return False
    finally:
        try:
            s.close()
        except OSError:
            pass


def wait_port(port, sec, host='127.0.0.1'):
    end = time.time() + sec
    while time.time() < end:
        if port_open(port, host):
            return True
        time.sleep(0.25)
    return False


def wait_port_closed(port, sec):
    end = time.time() + sec
    while time.time() < end:
        if not port_open(port):
            return True
        time.sleep(0.25)
    return False


def md5_of(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def _run(args, **kw):
    # 一律不带控制台窗口：否则每次 taskkill / powershell / certutil 都闪一个黑框，
    # 一键停止要连开五六个，看着像出故障。
    kw.setdefault('creationflags', CREATE_NO_WINDOW)
    return subprocess.run(args, capture_output=True, text=True,
                          errors='ignore', **kw)


def _kill_image(name):
    # 进程不在就别起 taskkill（照样会闪一下再报「找不到进程」）
    if _proc_alive(name) is False:
        return
    _run(['taskkill', '/IM', name, '/T', '/F'])


def _kill_by_cmdline(*markers):
    """杀掉命令行同时包含所有 markers 的 python 进程（默认：of-ps + main.py）。"""
    cond = ' -and '.join(["( $_.CommandLine -like '*%s*' )" % m for m in markers]) or ' $true '
    ps = _run(['powershell', '-NoProfile', '-Command',
               "Get-CimInstance Win32_Process -Filter \"name='python.exe'\" | "
               "Where-Object { %s } | ForEach-Object { $_.ProcessId }" % cond])
    for tok in ps.stdout.split():
        if tok.isdigit():
            _run(['taskkill', '/PID', tok, '/T', '/F'])


# ----------------------------------------------------------------- 路径与配置
def _cfg():
    import osl_core as core
    return core.load_cfg()


def _save_cfg(cfg):
    import osl_core as core
    return core.save_cfg(cfg)


def info(cfg=None):
    cfg = cfg or _cfg()
    game = (cfg.get('game_exe') or '').strip()
    if packaged():
        srv_exe, srv_py = SRV_EXE, SRV_EXE
        srv_cwd = (core.PATHS.get('dataDir') if (getattr(core, 'PATHS', {}) or {}).get('layout') == 'flat' else '') or SRV_PKG
    else:
        srv_exe = VENV_PY
        srv_cwd = OFPS
        srv_py = HEADLESS
    return {
        'ofps': OFPS,
        'packaged': packaged(),
        'venv_py': VENV_PY,
        'server_py': srv_py,
        'server_exe': srv_exe,
        'server_cwd': srv_cwd,
        'server_res': SRV_PKG,
        'mitm_dir': PKG_MITM,
        'mitmdump': os.path.join(PKG_MITM, 'mitmdump.exe'),
        'redirect': os.path.join(PKG_MITM, 'Redirect.py'),
        'conf': os.path.join(PKG_MITM, 'conf'),
        'cert': os.path.join(PKG_MITM, 'mitmproxy-ca-cert.cer'),
        'stub_dir': STUB_DIST,
        'game': game,
        'proxy_port': int(cfg.get('proxy_port') or 18080),
        'game_port': int(cfg.get('game_port') or 21000),
        'gate_port': int(cfg.get('gate_port') or 11033),
    }


# ----------------------------------------------------------------- 系统代理
def _ie_key(write=False):
    return winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                          r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
                          0, winreg.KEY_READ | (winreg.KEY_SET_VALUE if write else 0))


def proxy_state():
    try:
        k = _ie_key()
        try:
            en = winreg.QueryValueEx(k, 'ProxyEnable')[0]
        except FileNotFoundError:
            en = 0
        try:
            srv = winreg.QueryValueEx(k, 'ProxyServer')[0]
        except FileNotFoundError:
            srv = ''
        try:
            ovr = winreg.QueryValueEx(k, 'ProxyOverride')[0]
        except FileNotFoundError:
            ovr = ''
        winreg.CloseKey(k)
        return {'enable': int(en), 'server': srv, 'override': ovr}
    except Exception:
        return {'enable': 0, 'server': '', 'override': ''}


def proxy_on(cfg=None, server=None, port=18080):
    cfg = cfg or _cfg()
    server = server or ('127.0.0.1:%d' % int(port))
    snap = cfg.get('proxy_snap')
    if not isinstance(snap, dict) or 'enable' not in snap:
        snap = proxy_state()
        cfg['proxy_snap'] = snap
        _save_cfg(cfg)
    k = _ie_key(write=True)
    winreg.SetValueEx(k, 'ProxyEnable', 0, winreg.REG_DWORD, 1)
    winreg.SetValueEx(k, 'ProxyServer', 0, winreg.REG_SZ, server)
    winreg.SetValueEx(k, 'ProxyOverride', 0, winreg.REG_SZ, '<local>')
    winreg.CloseKey(k)
    return {'server': server, 'snap': snap}


def proxy_off(cfg=None):
    cfg = cfg or _cfg()
    snap = cfg.get('proxy_snap') or {}
    k = _ie_key(write=True)
    if snap:
        winreg.SetValueEx(k, 'ProxyEnable', 0, winreg.REG_DWORD, int(snap.get('enable') or 0))
        winreg.SetValueEx(k, 'ProxyServer', 0, winreg.REG_SZ, str(snap.get('server') or ''))
        winreg.SetValueEx(k, 'ProxyOverride', 0, winreg.REG_SZ, str(snap.get('override') or ''))
        cfg.pop('proxy_snap', None)
        _save_cfg(cfg)
    else:
        winreg.SetValueEx(k, 'ProxyEnable', 0, winreg.REG_DWORD, 0)
    winreg.CloseKey(k)
    return {'restored': bool(snap), 'now': proxy_state()}


# ----------------------------------------------------------------- 证书
def cert_installed(cfg=None):
    cfg = cfg or _cfg()
    r = _run(['certutil', '-user', '-store', 'Root'])
    txt = (r.stdout or '').lower()
    return 'mitmproxy' in txt


def cert_ensure(cfg=None):
    cfg = cfg or _cfg()
    p = info(cfg)['cert']
    if cert_installed(cfg):
        return {'ok': True, 'installed': True, 'already': True, 'path': p}
    if not os.path.isfile(p):
        return {'ok': False, 'installed': False, 'error': '找不到证书文件: %s' % p}
    r = _run(['certutil', '-user', '-addstore', 'Root', p])
    ok = r.returncode == 0 or cert_installed(cfg)
    return {'ok': bool(ok), 'installed': bool(ok), 'already': False, 'rc': r.returncode,
            'err': (r.stderr or r.stdout or '').strip()[:200]}


# ----------------------------------------------------------------- 登录账号
LOGIN_KEY = 'Software\\Inutan\\' + '\u5f00\u653e\u7a7a\u95f4'
LOGIN_VALUES = ('UILoginSystem_LastLoginAccount_h4193001032',
                'SDKHandler_LastLoginSDKUID_h4095018131')


def stub_config_path(cfg=None):
    cfg = cfg or _cfg()
    g = info(cfg)['game']
    return os.path.join(os.path.dirname(g), 'launcher_Data', 'Plugins', 'Win',
                        'PCSDK_release', 'stub_config.json')


def login_uid(cfg=None, uid=None, uname=''):
    cfg = cfg or _cfg()
    if uid is None:
        return {'ok': False, 'error': '缺少 uid'}
    uid = str(uid)
    try:
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, LOGIN_KEY, 0,
                           winreg.KEY_SET_VALUE | winreg.KEY_READ)
        for n in LOGIN_VALUES:
            winreg.SetValueEx(k, n, 0, winreg.REG_BINARY, uid.encode() + b'\x00')
        winreg.CloseKey(k)
        reg = True
    except Exception as exc:  # noqa: BLE001
        reg = 'ERR: %r' % (exc,)
    p = stub_config_path(cfg)
    js = {'uid': uid, 'username': uname or ''}
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(js, f, ensure_ascii=False)
    except Exception as exc:  # noqa: BLE001
        return {'ok': False, 'registry': reg, 'error': '写 stub_config 失败: %r' % (exc,)}
    return {'ok': True, 'uid': uid, 'registry': reg, 'config': p}


# ----------------------------------------------------------------- 登录组件（桩）
def _release_dir(cfg=None):
    cfg = cfg or _cfg()
    g = info(cfg)['game']
    return os.path.join(os.path.dirname(g), 'launcher_Data', 'Plugins', 'Win', 'PCSDK_release')


def stub_status(cfg=None):
    cfg = cfg or _cfg()
    d = _release_dir(cfg)
    exe = os.path.join(d, 'PCSDKUI.exe')
    orig = exe + '.orig'
    stub_exe = os.path.join(STUB_DIST, 'PCSDKUI.exe')
    out = {'dir': d, 'exe': exe, 'exists': os.path.isfile(exe),
           'backup': os.path.isfile(orig), 'stub_src': os.path.isfile(stub_exe)}
    if out['exists']:
        out['size'] = os.path.getsize(exe)
        out['md5'] = md5_of(exe)
    if out['stub_src']:
        out['stub_md5'] = md5_of(stub_exe)
    out['installed'] = bool(out.get('md5') and out.get('stub_md5') and out['md5'] == out['stub_md5'])
    return out


def stub_install(cfg=None, uid=None, uname=''):
    cfg = cfg or _cfg()
    if not uid:
        return {'ok': False, 'error': '缺少 uid（先选账号）'}
    src = os.path.join(STUB_DIST, 'PCSDKUI.exe')
    src_int = os.path.join(STUB_DIST, '_internal')
    if not os.path.isfile(src):
        return {'ok': False, 'error': '找不到桩程序: %s' % src}
    d = _release_dir(cfg)
    exe = os.path.join(d, 'PCSDKUI.exe')
    orig = exe + '.orig'
    if not os.path.isfile(exe):
        return {'ok': False, 'error': '客户端里没有 PCSDKUI.exe: %s' % d}
    # 先关掉可能占用的进程
    _kill_image('PCSDKUI.exe')
    time.sleep(0.4)
    backup = None
    st = stub_status(cfg)
    if not st['installed']:
        if not os.path.isfile(orig):
            shutil.copy2(exe, orig)
            backup = orig
        shutil.copy2(src, exe)
        if os.path.isdir(src_int):
            dst_int = os.path.join(d, '_internal')
            if os.path.isdir(dst_int):
                shutil.rmtree(dst_int, ignore_errors=True)
            shutil.copytree(src_int, dst_int)
    cfgd = login_uid(cfg, uid, uname)
    st2 = stub_status(cfg)
    backup_missing = bool(st2['installed'] and not os.path.isfile(orig))
    return {'ok': bool(st2['installed']), 'installed': st2['installed'],
            'backup': backup or (orig if os.path.isfile(orig) else None),
            'backup_missing': backup_missing,
            'size': st2.get('size'), 'config_ok': cfgd.get('ok'),
            'error': None if st2['installed'] else '替换后校验不通过'}


def stub_restore(cfg=None):
    cfg = cfg or _cfg()
    d = _release_dir(cfg)
    exe = os.path.join(d, 'PCSDKUI.exe')
    orig = exe + '.orig'
    if not os.path.isfile(orig):
        return {'ok': False, 'error': '没有原件备份'}
    _kill_image('PCSDKUI.exe')
    time.sleep(0.3)
    try:
        shutil.copy2(orig, exe)
        intd = os.path.join(d, '_internal')
        if os.path.isdir(intd):
            shutil.rmtree(intd, ignore_errors=True)
        return {'ok': True, 'restored': True}
    except Exception as exc:  # noqa: BLE001
        return {'ok': False, 'error': repr(exc)}


# ----------------------------------------------------------------- 服务端
def server_running(cfg=None):
    cfg = cfg or _cfg()
    i = info(cfg)
    return port_open(i['game_port'])


def _kill_port_owner(port):
    import subprocess as _sp
    try:
        cp = _sp.run(['netstat', '-ano'], stdout=_sp.PIPE, stderr=_sp.DEVNULL, timeout=20,
                     creationflags=CREATE_NO_WINDOW)
        out = (cp.stdout or b'').decode('utf-8', 'ignore')
    except Exception:
        return False
    pids = set()
    for line in out.splitlines():
        if ':%d ' % port in line and 'LISTENING' in line.upper():
            pids.add(line.split()[-1])
    for pid in pids:
        if pid.isdigit() and pid != '0':
            _sp.run(['taskkill', '/PID', pid, '/T', '/F'], capture_output=True,
                    creationflags=CREATE_NO_WINDOW)
    return bool(pids)


def server_start(cfg=None):
    cfg = cfg or _cfg()
    i = info(cfg)
    gp = int(cfg.get('game_port') or 21000)
    if port_open(gp):
        # 打包态服务端是 ofps-server.exe，不用再起 PowerShell 查 python 命令行
        if packaged():
            _kill_image('ofps-server.exe')
        else:
            _kill_by_cmdline('ofps_headless', 'run_ofps.py')
        _kill_port_owner(gp)
        for _ in range(60):
            if not port_open(gp):
                break
            time.sleep(0.2)
    if port_open(i['game_port']):
        return {'ok': True, 'already': True, 'port': i['game_port']}
    if packaged():
        args = [i['server_exe']]
        srv_cwd = short_path(i['server_cwd'])
        want = i['server_exe']
    else:
        args = [i['venv_py'], i['server_py']]
        srv_cwd = short_path(i['ofps'])
        want = i['server_py']
    if not os.path.isfile(want):
        return {'ok': False, 'error': '找不到服务端: %s' % want}
    env = dict(os.environ)
    env['OFPS_HEADLESS'] = '1'
    env.pop('ELECTRON_RUN_AS_NODE', None)
    if (getattr(core, 'PATHS', {}) or {}).get('layout') == 'flat':
        env['OFPS_DATA'] = core.PATHS['dataDir']
        env['OFPS_RES'] = i['server_res'] if packaged() else i['ofps']
        env['OFPS_LOG_DIR'] = logdir()
    if packaged():
        # 服务端是 PyInstaller onefile，每次启动往 %TEMP% 解包一份 _MEI*；被强杀就残留。
        # 给它一个自管目录，启动前先清旧的，免得把用户的 Temp 住满（实测残留过 2.2G）。
        tmp = os.path.join(os.environ.get('LOCALAPPDATA') or os.environ.get('TEMP') or '.', 'OSL', 'tmp')
        try:
            os.makedirs(tmp, exist_ok=True)
            for nm in os.listdir(tmp):
                if nm.startswith('_MEI') and os.path.isdir(os.path.join(tmp, nm)):
                    shutil.rmtree(os.path.join(tmp, nm), ignore_errors=True)
        except Exception:
            pass
        env['TEMP'] = env['TMP'] = tmp
    # 联机：把主机对外地址告诉服务端，dispatch 才能把客机指到主机而不是它自己
    try:
        import socket as _s
        _u = _s.socket(_s.AF_INET, _s.SOCK_DGRAM)
        _u.connect(('223.5.5.5', 53))
        _lan = _u.getsockname()[0]
        _u.close()
        env.setdefault('OSL_GADGET_IP', _lan)
    except Exception:
        pass
    lg = logdir()
    srv_log = os.path.join(lg, 'ofps_console.log')
    try:
        logf = open(srv_log, 'a', encoding='utf-8', errors='ignore')
    except Exception:
        logf = subprocess.DEVNULL
    p = subprocess.Popen(args, cwd=srv_cwd,
                         env=env, creationflags=CREATE_NO_WINDOW,
                         stdin=subprocess.DEVNULL,
                         stdout=logf, stderr=subprocess.STDOUT)
    _PROC['server'] = p
    ok = wait_port(i['game_port'], 60)
    if not ok:
        tail = ''
        try:
            with open(srv_log, 'r', encoding='utf-8', errors='ignore') as f:
                tail = ''.join(f.readlines()[-6:])[-500:]
        except Exception:
            pass
        return {'ok': False, 'pid': p.pid, 'rc': p.poll(),
                'error': '端口未起来（60s/15s 超时）', 'tail': tail}
    ok2 = wait_port(i['gate_port'], 15)
    return {'ok': bool(ok and ok2), 'pid': p.pid,
            'port': i['game_port'], 'gate': i['gate_port'],
            'error': None if ok and ok2 else '端口未起来（60s/15s 超时）'}


def server_stop(cfg=None):
    cfg = cfg or _cfg()
    i = info(cfg)
    if packaged():
        _kill_image('ofps-server.exe')
    else:
        _kill_by_cmdline('ofps_headless', 'run_ofps.py')
    p = _PROC.pop('server', None)
    if p and p.poll() is None:
        try:
            p.terminate()
        except Exception:
            pass
    wait_port_closed(i['game_port'], 8)
    return {'ok': not port_open(i['game_port'])}


# ----------------------------------------------------------------- mitm
def mitm_running(cfg=None):
    cfg = cfg or _cfg()
    return port_open(info(cfg)['proxy_port'])


def mitm_start(cfg=None):
    cfg = cfg or _cfg()
    i = info(cfg)
    if port_open(i['proxy_port']):
        return {'ok': True, 'already': True, 'port': i['proxy_port']}
    for p in ('mitmdump.exe',):
        if os.path.isfile(i['mitmdump']) is False:
            return {'ok': False, 'error': '找不到 mitmdump: %s' % i['mitmdump']}
    # block_global 默认是 true，会把「源地址不是内网」的客机直接拒掉（Radmin 的 26.x 属于公网段），
    # 局域网联机正常、Radmin 联机必失败就是它。联机是给同组网的人用的，这里放开。
    args = [i['mitmdump'], '-p', str(i['proxy_port']),
            '--set', 'confdir=' + i['conf'], '--set', 'block_global=false',
            '-s', i['redirect']]
    lg = logdir()
    try:
        logf = open(os.path.join(lg, 'mitm_console.log'), 'a', encoding='utf-8', errors='ignore')
    except Exception:
        logf = subprocess.DEVNULL
    # 打包态 mitm 的 cwd 用 resourcesmitm，别再指到开发项目的 of-ps
    mitm_cwd = short_path(i['mitm_dir'] if packaged() else i['ofps'])
    p = subprocess.Popen(args, cwd=mitm_cwd, creationflags=CREATE_NO_WINDOW,
                         stdin=subprocess.DEVNULL,
                         stdout=logf, stderr=subprocess.STDOUT)
    _PROC['mitm'] = p
    ok = wait_port(i['proxy_port'], 30)
    time.sleep(0.8)
    alive = p.poll() is None
    return {'ok': bool(ok and alive), 'pid': p.pid, 'port': i['proxy_port'],
            'alive': alive, 'error': None if ok and alive else 'mitm 未能在 18080 监听'}


def mitm_stop(cfg=None):
    cfg = cfg or _cfg()
    i = info(cfg)
    p = _PROC.pop('mitm', None)
    if p and p.poll() is None:
        try:
            p.terminate()
        except Exception:
            pass
    _kill_image('mitmdump.exe')
    wait_port_closed(i['proxy_port'], 8)
    return {'ok': not port_open(i['proxy_port'])}


# ----------------------------------------------------------------- 游戏
def _proc_alive(name):
    """按进程名查（Toolhelp 快照，5~10ms；tasklist 要 600ms）。查不了返回 None 让调用方兜底。"""
    try:
        import ctypes
        from ctypes import wintypes

        class _PE32(ctypes.Structure):
            _fields_ = [('dwSize', wintypes.DWORD), ('cntUsage', wintypes.DWORD),
                        ('th32ProcessID', wintypes.DWORD),
                        ('th32DefaultHeapID', ctypes.POINTER(ctypes.c_ulong)),
                        ('th32ModuleID', wintypes.DWORD), ('cntThreads', wintypes.DWORD),
                        ('th32ParentProcessID', wintypes.DWORD),
                        ('pcPriClassBase', ctypes.c_long), ('dwFlags', wintypes.DWORD),
                        ('szExeFile', ctypes.c_char * 260)]

        k = ctypes.windll.kernel32
        snap = k.CreateToolhelp32Snapshot(0x2, 0)   # TH32CS_SNAPPROCESS
        if snap == -1:
            return None
        try:
            e = _PE32(); e.dwSize = ctypes.sizeof(_PE32)
            target = name.lower()
            ok = k.Process32First(snap, ctypes.byref(e))
            while ok:
                if e.szExeFile.decode('mbcs', 'ignore').lower() == target:
                    return True
                ok = k.Process32Next(snap, ctypes.byref(e))
            return False
        finally:
            k.CloseHandle(snap)
    except Exception:
        return None


def game_running():
    r = _proc_alive('launcher.exe')
    if r is not None:
        return r
    r = _run(['tasklist', '/FI', 'IMAGENAME eq launcher.exe', '/NH'])
    return 'launcher.exe' in (r.stdout or '').lower()


# ----------------------------------------------------------------- 客户端路径自动检测
GAME_PRODUCT = '开放空间'
_SCAN_SKIP = {'windows', 'programdata', '$recycle.bin', 'system volume information',
              'perflogs', 'recovery', 'msocache', 'config.msi', 'found.000',
              '$windows.~bt', '$windows.~ws', 'windows.old', 'node_modules', '.git',
              '.svn', '__pycache__', 'application data'}


def _appinfo_product(d):
    """客户端目录的 launcher_Data/app.info 第二行是产品名（第一行是厂商 Inutan）。"""
    try:
        with io.open(os.path.join(d, 'launcher_Data', 'app.info'), 'r',
                     encoding='utf-8', errors='ignore') as f:
            lines = [x.strip() for x in f.read().splitlines() if x.strip()]
        return lines[1] if len(lines) > 1 else ''
    except Exception:
        return ''


def _fixed_drives():
    out = []
    try:
        k = ctypes.windll.kernel32
        mask = k.GetLogicalDrives()
        for i in range(26):
            if not (mask >> i) & 1:
                continue
            root = '%s:\\' % chr(65 + i)
            if k.GetDriveTypeW(ctypes.c_wchar_p(root)) == 3:   # 3 = 本地固定盘
                out.append(root)
    except Exception:
        pass
    return out


def _scan_game_dirs(maxdepth=5, timeout=6.0):
    """扫固定硬盘找客户端目录：有 launcher.exe 且 app.info 产品名对得上。最多 timeout 秒。"""
    hits, t0 = [], time.time()
    for root in _fixed_drives():
        stack = [(root, 0)]
        while stack:
            if time.time() - t0 > timeout:
                return hits
            d, dep = stack.pop()
            try:
                if _appinfo_product(d) == GAME_PRODUCT and os.path.isfile(
                        os.path.join(d, 'launcher.exe')):
                    hits.append(d)
                    continue
            except Exception:
                pass
            if dep >= maxdepth:
                continue
            try:
                with os.scandir(d) as it:
                    for e in it:
                        try:
                            if not e.is_dir(follow_symlinks=False):
                                continue
                        except OSError:
                            continue
                        if e.name.lower() in _SCAN_SKIP:
                            continue
                        stack.append((e.path, dep + 1))
            except OSError:
                continue
    return hits


def _game_rank(d):
    """排序：TapTap\\PC Games 下的正式安装 > 其它副本；目录名 176228 > 其它；launcher.exe 新的 > 旧的。"""
    low = d.lower().replace('/', '\\')
    try:
        mt = os.path.getmtime(os.path.join(d, 'launcher.exe'))
    except OSError:
        mt = 0
    return (0 if '\\pc games\\' in low else 1,
            0 if os.path.basename(d) == '176228' else 1,
            -mt)


def detect_game(cfg=None, maxdepth=5, timeout=6.0):
    """找客户端路径：配置里的还在就用（source=config），否则扫盘（source=scan）。"""
    cfg = cfg or _cfg()
    cur = (cfg.get('game_exe') or '').strip()
    if cur and os.path.isfile(cur):
        return {'ok': True, 'exe': cur, 'dir': os.path.dirname(cur),
                'source': 'config', 'list': [{'exe': cur, 'dir': os.path.dirname(cur),
                                              'source': 'config'}]}
    dirs = _scan_game_dirs(maxdepth, timeout)
    dirs.sort(key=_game_rank)
    lst = []
    for d in dirs:
        exe = os.path.join(d, 'launcher.exe')
        try:
            mt = time.strftime('%Y-%m-%d %H:%M', time.localtime(os.path.getmtime(exe)))
        except OSError:
            mt = ''
        lst.append({'exe': exe, 'dir': d, 'source': 'scan', 'mtime': mt,
                    'stub': os.path.isfile(os.path.join(d, 'launcher_Data', 'Plugins',
                                                        'Win', 'PCSDK_release', 'PCSDKUI.exe'))})
    if lst:
        return {'ok': True, 'exe': lst[0]['exe'], 'dir': lst[0]['dir'],
                'source': 'scan', 'list': lst}
    return {'ok': False, 'exe': '', 'dir': '', 'source': 'scan', 'list': [],
            'error': '没找到客户端：点「浏览」手动选到 launcher.exe'}


def game_start(cfg=None, uid=None):
    cfg = cfg or _cfg()
    i = info(cfg)
    g = i['game']
    if not g or not os.path.isfile(g):
        # 直接点「启动游戏」也先自动找一次
        d = detect_game(cfg)
        if d.get('ok') and d.get('exe'):
            cfg['game_exe'] = d['exe']
            _save_cfg(cfg)
            g = d['exe']
        elif not g:
            return {'ok': False, 'error': '还没设置客户端路径：设置 → 客户端，点「自动检测」或「浏览」选到 launcher.exe'}
        else:
            return {'ok': False, 'error': '客户端路径不存在: %s（去设置里重新选一次）' % g}
    if game_running():
        return {'ok': True, 'already': True}
    p = subprocess.Popen([g], cwd=os.path.dirname(g), creationflags=CREATE_NO_WINDOW)
    _PROC['game'] = p
    time.sleep(1.0)
    return {'ok': p.poll() is None, 'pid': p.pid}


def game_stop(cfg=None):
    _kill_image('launcher.exe')
    _kill_image('PCSDKUI.exe')
    end = time.time() + 15
    while time.time() < end and game_running():
        time.sleep(0.4)
    return {'ok': not game_running()}


# ----------------------------------------------------------------- 组合

def _gm_json(path, payload, cfg=None, timeout=40):
    """POST 到 GM 21001，绕过系统代理。"""
    cfg = cfg or _cfg()
    port = int(cfg.get('gm_port') or 21001)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    if payload is None:
        req = urllib.request.Request('http://127.0.0.1:%d%s' % (port, path))
    else:
        body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        req = urllib.request.Request('http://127.0.0.1:%d%s' % (port, path), data=body,
                                     headers={'Content-Type': 'application/json'})
    with opener.open(req, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8', 'replace'))


def _create_fresh_account(cfg=None):
    """建一个「全新号」（1 级、教程开场、不带道具），返回 {ok,uid,username}。"""
    cfg = cfg or _cfg()
    try:
        d = _gm_json('/accounts', None, cfg, 10) or {}
        rows = d.get('accounts') or d.get('list') or []
    except Exception:
        rows = []
    used = {str(a.get('username') or '') for a in rows}
    n = len(rows) + 1
    while ('player%02d' % n) in used:
        n += 1
    uname = 'player%02d' % n
    try:
        r = _gm_json('/accounts/create', {'username': uname, 'password': '123456',
                                          'name': uname, 'fresh': True,
                                          'template': False, 'items': []}, cfg, 60)
    except Exception as exc:
        return {'ok': False, 'error': '自动建号失败：%r' % (exc,)[:160]}
    uid = int((r or {}).get('uid') or ((r or {}).get('data') or {}).get('uid') or 0)
    if not uid:
        return {'ok': False, 'error': '自动建号失败：%s' % json.dumps(r, ensure_ascii=False)[:160]}
    return {'ok': True, 'uid': uid, 'username': uname}

def note_run(kind, res):
    """把最近一次启动/停止的结果落到日志目录，导出诊断包时一起带走。"""
    try:
        p = os.path.join(logdir(), 'last_run.json')
        with open(p, 'w', encoding='utf-8') as f:
            json.dump({'kind': kind, 'ts': time.strftime('%Y-%m-%d %H:%M:%S'), 'result': res},
                      f, ensure_ascii=False, indent=1, default=str)
    except Exception:
        pass


def start_all(cfg=None, uid=None, uname='', emit=None):
    """按 Tk 的顺序：桩 → 服务端 → mitm → 代理 → 证书 → 登录账号 → 游戏。"""
    cfg = cfg or _cfg()
    steps = []
    if not info(cfg)['game']:
        # 路径没设（换新解压的包后配置会被清空）：先自动扫盘找一次，找到就写回配置
        d = detect_game(cfg)
        if d.get('ok') and d.get('exe'):
            cfg['game_exe'] = d['exe']
            _save_cfg(cfg)
            steps.append({'name': '自动检测客户端路径', 'ok': True,
                          'detail': {'exe': d['exe'], 'source': d['source']}})
        else:
            return {'ok': False, 'steps': steps,
                    'error': d.get('error') or '还没设置客户端路径：先在 设置 → 客户端 点「自动检测」或「浏览」选到 launcher.exe'}
    pre_served = False
    if not uid:
        r = server_start(cfg)
        steps.append({'name': '启动本地服务端（建号用）', 'ok': bool(r.get('ok', True)), 'detail': r})
        if not r.get('ok', True):
            return {'ok': False, 'steps': steps, 'error': '服务端启动失败，无法自动建号'}
        a = _create_fresh_account(cfg)
        steps.append({'name': '自动新建账号（全新号）', 'ok': bool(a.get('ok')), 'detail': a})
        if not a.get('ok'):
            return {'ok': False, 'steps': steps, 'error': a.get('error') or '自动建号失败'}
        uid, uname = a['uid'], a['username']
        pre_served = True
    jobs = [
        ('备份并替换登录组件', lambda: stub_install(cfg, uid, uname)),
        ('启动本地服务端', (lambda: {'ok': True, 'already': True}) if pre_served else (lambda: server_start(cfg))),
        ('启动加速代理', lambda: mitm_start(cfg)),
        ('写入系统代理', lambda: proxy_on(cfg)),
        ('安装代理证书', lambda: cert_ensure(cfg)),
        ('写入登录账号', lambda: login_uid(cfg, uid, uname)),
        ('拉起游戏进程', lambda: game_start(cfg, uid)),
    ]
    total = len(jobs)
    for i, (label, fn) in enumerate(jobs):
        if emit:
            emit({'event': 'step', 'index': i, 'total': total, 'name': label, 'state': 'run'})
        try:
            r = fn()
        except Exception as exc:  # noqa: BLE001
            r = {'ok': False, 'error': repr(exc)[:160]}
        ok = bool(r.get('ok', r.get('installed', True)))
        steps.append({'name': label, 'ok': ok, 'detail': r})
        if emit:
            emit({'event': 'step', 'index': i, 'total': total, 'name': label,
                  'ok': ok, 'state': 'done'})
        if not ok:
            det = str(r.get('error') or '') if isinstance(r, dict) else ''
            return {'ok': False, 'steps': steps,
                    'error': label + '失败' + ('：' + det if det else '')}
    return {'ok': True, 'steps': steps, 'error': None}


def _gm_save(cfg=None):
    cfg = cfg or _cfg()
    if not port_open(int(cfg.get('game_port') or 21000)):
        return {'ok': True, 'skipped': True, 'reason': '服务端没起，跳过存档'}
    port = int(cfg.get('gm_port') or 21001)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # 绕过系统代理
    try:
        req = urllib.request.Request('http://127.0.0.1:%d/gm' % port,
                                     data=json.dumps({'cmd': 'save'}).encode(),
                                     headers={'Content-Type': 'application/json'})
        opener.open(req, timeout=8).read()
        return {'ok': True, 'port': port}
    except Exception as exc:  # noqa: BLE001
        return {'ok': False, 'port': port, 'error': repr(exc)[:160]}


def stop_all(cfg=None, emit=None):
    """五步：存档 → 关游戏 → 关代理/还原 → 关服务端 → 还原组件。"""
    cfg = cfg or _cfg()
    out = []
    STOP_STEP['n'] = 0
    saved = _gm_save(cfg)
    out.append({'step': 0, 'name': '存档落盘', 'ok': bool(saved.get('ok')), 'detail': saved})
    STOP_STEP['n'] = 1
    out.append({'step': 1, 'name': '关闭游戏', 'ok': game_stop(cfg).get('ok')})
    STOP_STEP['n'] = 2
    a = mitm_stop(cfg); b = proxy_off(cfg)
    out.append({'step': 2, 'name': '关闭加速代理', 'ok': bool(a.get('ok')), 'detail': b})
    STOP_STEP['n'] = 3
    out.append({'step': 3, 'name': '关闭本地服务端', 'ok': server_stop(cfg).get('ok')})
    STOP_STEP['n'] = 4
    out.append({'step': 4, 'name': '还原登录组件', 'ok': stub_restore(cfg).get('ok')})
    STOP_STEP['n'] = 5
    return {'ok': all(x['ok'] for x in out), 'steps': out}


def status(cfg=None):
    cfg = cfg or _cfg()
    i = info(cfg)
    return {
        'server': port_open(i['game_port']),
        'gate': port_open(i['gate_port']),
        'proxy': port_open(i['proxy_port']),
        'game': game_running(),
        'stub': stub_status(cfg),
        'sysproxy': proxy_state(),
        'cert': cert_installed(cfg),
        'stopStep': STOP_STEP['n'],
        'ports': {'proxy': i['proxy_port'], 'game': i['game_port'], 'gate': i['gate_port']},
    }

# ----------------------------------------------------------------- 联机（连别人主机）
def _join_proxy_probe(host, proxy_port, timeout=4.0):
    """通过对方加速代理发一次请求，确认代理和它指向的本地服务端都活着。"""
    t0 = time.time()
    conn = None
    try:
        conn = http.client.HTTPConnection(host, int(proxy_port), timeout=timeout)
        conn.request('GET', 'http://probe.inutan.com/', headers={
            'Host': 'probe.inutan.com',
            'Connection': 'close',
        })
        resp = conn.getresponse()
        body = resp.read(1024)
        ms = int((time.time() - t0) * 1000)
        if resp.status == 200 and b'hello, World' in body:
            return True, ms, ''
        return False, ms, 'HTTP %d' % resp.status
    except Exception as e:
        return False, int((time.time() - t0) * 1000), str(e)[:80]
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def join_test(host, proxy_port=18080, http_port=21000):
    """客机连通性：确认对方代理端口在听，并且真发一次请求能拿到服务端响应。"""
    host = (host or '').strip()
    if not host:
        return {'ok': False, 'error': '先填主机 IP'}
    t0 = time.time()
    p_ok = port_open(int(proxy_port), host=host, timeout=1.5)
    p_ms = int((time.time() - t0) * 1000)
    proxy_ok, proxy_ms, proxy_err = (False, 0, '')
    if p_ok:
        proxy_ok, proxy_ms, proxy_err = _join_proxy_probe(host, proxy_port)
    h_ok = False
    h_ms = 0
    if proxy_ok:
        # 代理的响应本身就是被重定向回来的本地服务端返回的
        h_ok = True
    else:
        t1 = time.time()
        h_ok = port_open(int(http_port), host=host, timeout=1.2)
        h_ms = int((time.time() - t1) * 1000)
    if proxy_ok:
        ms = proxy_ms
        msg = '主机可达 · 代理已响应 · 延迟 %d ms' % ms
    elif p_ok:
        ms = proxy_ms or p_ms
        why = ('（%s）' % proxy_err) if proxy_err else ''
        msg = '主机代理 %d 端口通，但代理没有正常响应%s' % (int(proxy_port), why)
    elif h_ok:
        ms = h_ms
        msg = '只通 %d（%d ms），代理端口 %d 没开' % (int(http_port), h_ms, int(proxy_port))
    else:
        ms = h_ms
        msg = '连不上 %s：确认对方已启动游戏、地址填对、防火墙放行' % host
    return {'ok': bool(proxy_ok), 'host': host, 'proxy': bool(proxy_ok), 'proxyPortOpen': bool(p_ok),
            'http': h_ok, 'ms': ms, 'proxyMs': proxy_ms or p_ms, 'httpMs': h_ms,
            'proxyError': proxy_err, 'msg': msg}


def join_start(cfg=None, host=None, uid=None, uname='', proxy_port=18080):
    """连别人的主机：装桩(带 uid/名字) → 装证书 → 系统代理指向 host:18080 → 起游戏。"""
    cfg = cfg or _cfg()
    host = (host or '').strip()
    if not host:
        return {'ok': False, 'error': '先填主机 IP', 'steps': []}
    if not uid:
        return {'ok': False, 'error': '先填对方给你的 uid', 'steps': []}
    # 防呆：本机也在跑服务端时，客机拿到的 gate 会指回自己，必然“登录失败”
    if port_open(11033) and not host in ('127.0.0.1', 'localhost'):
        return {'ok': False,
                'error': '本机开着服务端时会连不上别人的服务端——先点「停止游戏」，再回来联机',
                'steps': []}
    steps = []

    def step(name, fn):
        try:
            r = fn()
            ok = bool(r.get('ok', True)) if isinstance(r, dict) else True
            msg = (r or {}).get('msg') or (r or {}).get('error') or '完成'
            steps.append({'name': name, 'ok': ok, 'msg': msg})
            return ok
        except Exception as e:
            steps.append({'name': name, 'ok': False, 'msg': repr(e)[:160]})
            return False

    if not step('替换登录组件', lambda: _stub_install_r(cfg, uid, uname)):
        return {'ok': False, 'error': '登录组件替换失败', 'steps': steps}

    if not step('写入登录账号', lambda: _login_r(cfg, uid, uname)):
        _restore_stub(cfg, '写登录账号失败自动还原')
        return {'ok': False, 'error': '写入登录账号失败', 'steps': steps}

    if not step('安装证书', lambda: _cert_r(cfg)):
        proxy_off(cfg)
        return {'ok': False, 'error': '证书安装失败', 'steps': steps}

    if not step('代理指向主机', lambda: (proxy_on(cfg, server='%s:%d' % (host, int(proxy_port))), {'ok': True, 'msg': '%s:%d' % (host, int(proxy_port))})[1]):
        _restore_stub(cfg, '代理设置失败自动还原')
        return {'ok': False, 'error': '设置代理失败', 'steps': steps}

    if not step('启动游戏', lambda: _game_r(cfg, uid)):
        proxy_off(cfg)
        _restore_stub(cfg, '启动失败自动还原')
        return {'ok': False, 'error': '游戏启动失败', 'steps': steps}

    try:
        cfg['join'] = {'host': host, 'uid': str(uid), 'name': uname or '', 'port': int(proxy_port)}
        _save_cfg(cfg)
    except Exception:
        pass
    return {'ok': True, 'host': host, 'uid': str(uid), 'steps': steps}


def _stub_install_r(cfg, uid, uname):
    r = stub_install(cfg, uid, uname)
    return {'ok': bool(r.get('ok')), 'msg': r.get('msg') or r.get('error') or ''}


def _restore_stub(cfg, why):
    try:
        stub_restore(cfg, why)
    except Exception:
        pass


def _login_r(cfg, uid, uname):
    r = login_uid(cfg, uid, uname)
    return {'ok': bool(r.get('ok')), 'msg': r.get('error') or ('uid %s' % uid)}


def _cert_r(cfg):
    r = cert_ensure(cfg)
    return {'ok': bool(r.get('ok')), 'msg': r.get('msg') or r.get('error') or ''}


def _game_r(cfg, uid):
    r = game_start(cfg, uid)
    return {'ok': bool(r.get('ok')), 'msg': r.get('msg') or r.get('error') or ''}
