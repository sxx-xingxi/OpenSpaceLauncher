"""启动器公共层：原来的模块级 import / 常量 / 工具函数 / Job / ctypes 结构。

由 tools/split_now.py 机械搬移生成，方法体内一个字都没改。
"""

"""开放空间单机化 · 启动器 v2

v2 变化：
  · 启动页改成"分步检查 + 步骤提示"，全部成功才拉起游戏
  · 游戏路径支持自动识别 / 手动选择
  · 单实例锁（防 exe 多开）
  · Windows Job Object：本程序一关，服务端和 mitmproxy 连带全关
  · 开机自检：缺什么文件直接列出来
其余页面（存档/道具/抓包）先沿用 v1，后面逐个升级。
"""
import ctypes
import ctypes.wintypes as wt
import glob
import json
import random
import os
import queue
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk

from .theme import *  # noqa: F401,F403  主题常量（颜色/字体/间距）
import stubmgr
from tkinter import ttk, filedialog, messagebox, simpledialog
APP_NAME = "OSL · 开放空间"
MUTEX_NAME = "OpenFieldSinglePlayLauncher_v2"
PROXY_PORT = 18080  # 固定端口：8080 常被 Steam 之类占着，这里写死 18080，不再自动改
NO_ACCT_HINT = "（还没有账号 —— 去「账号」页新建一个）"
AUTO_NEW_LABEL = "（留空 → 自动新建账号）"
TEMPLATE_UID = 0  # 公开版本不内置模板账号；模板走 templates/ 目录
GM_PORT = 21001
OFPS_PORTS = (21000, 11033)
import urllib.request
_NOPROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def accounts_from_db():
    """直接读 of-ps 的 sqlite 库，服务端没开也能列出账号。

    返回 [{'uid','username','name','level','chars'}]；库不存在返回 None。
    """
    import sqlite3
    fp = os.path.join(CFG["ofps_dir"], "player.db")
    if not os.path.exists(fp):
        return None
    try:
        con = sqlite3.connect("file:%s?mode=ro" % fp.replace("\\", "/").replace("\\", "/"), uri=True, timeout=5)
        try:
            rows = con.execute(
                "SELECT p.player_id, COALESCE(u.username,''), COALESCE(p.player_name,''),"
                " COALESCE(p.level,0),"
                " (SELECT COUNT(*) FROM characters c WHERE c.player_id=p.player_id)"
                " FROM players p LEFT JOIN users u ON u.id = p.player_id"
                " ORDER BY p.player_id").fetchall()
        finally:
            con.close()
        return [{"uid": r[0], "username": r[1], "name": r[2], "level": r[3], "chars": r[4]} for r in rows]
    except Exception:
        return None
def delete_account_local(uid):
    """服务端没在跑时，直接从 player.db 里删掉这个账号及其所有存档。"""
    import sqlite3
    p = os.path.join(CFG["ofps_dir"], "player.db")
    if not os.path.exists(p):
        return False, "找不到 player.db：%s" % p
    c = sqlite3.connect(p, timeout=5)
    try:
        cur = c.cursor()
        try:
            tabs = [r[0] for r in cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        except Exception as e:
            return False, "读表名失败：%s" % e
        for t in tabs:
            if t in ("players", "users", "sqlite_sequence"):
                continue
            try:
                cols = [r[1] for r in cur.execute("PRAGMA table_info(%s)" % t).fetchall()]
            except Exception:
                continue
            if "player_id" in cols:
                try:
                    cur.execute("DELETE FROM %s WHERE player_id=?" % t, (uid,))
                except Exception:
                    pass
        cur.execute("DELETE FROM players WHERE player_id=?", (uid,))
        cur.execute("DELETE FROM users WHERE id=?", (uid,))
        c.commit()
        return True, "已删除账号 %s" % uid
    finally:
        c.close()
def urlopen_local(url, timeout=6):
    return _NOPROXY.open(url, timeout=timeout)
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
k32 = ctypes.windll.kernel32
def acquire_single_instance():
    # OSL_ICON_PREVIEW=1 用来在正式版开着时，让预览 exe 仍能启动
    if os.environ.get("OSL_ICON_PREVIEW") == "1":
        return k32.CreateMutexW(None, False, MUTEX_NAME + "_preview")
    handle = k32.CreateMutexW(None, False, MUTEX_NAME)
    if k32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        return None
    return handle
class _IO_COUNTERS(ctypes.Structure):
    _fields_ = [("ReadOperationCount", ctypes.c_ulonglong),
                ("WriteOperationCount", ctypes.c_ulonglong),
                ("OtherOperationCount", ctypes.c_ulonglong),
                ("ReadTransferCount", ctypes.c_ulonglong),
                ("WriteTransferCount", ctypes.c_ulonglong),
                ("OtherTransferCount", ctypes.c_ulonglong)]
class _BASIC_LIMIT(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong),
                ("PerJobUserTimeLimit", ctypes.c_longlong),
                ("LimitFlags", wt.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wt.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wt.DWORD),
                ("SchedulingClass", wt.DWORD)]
class _EXT_LIMIT(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", _BASIC_LIMIT),
                ("IoInfo", _IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t)]
class Job:
    """把子进程放进 Job，父进程退出时系统自动杀掉它们。"""

    def __init__(self):
        self.handle = k32.CreateJobObjectW(None, None)
        info = _EXT_LIMIT()
        info.BasicLimitInformation.LimitFlags = 0x2000  # KILL_ON_JOB_CLOSE
        k32.SetInformationJobObject(self.handle, 9, ctypes.byref(info), ctypes.sizeof(info))

    def add(self, proc):
        try:
            k32.AssignProcessToJobObject(self.handle, int(proc._handle))
        except Exception:
            pass
def find_root():
    """开发模式：从本文件往上找含 server/of-ps 或 03_参考 的仓库根；找不到就退回 exe/代码所在目录。"""
    here = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
    cur = here
    for _ in range(6):
        if os.path.isdir(os.path.join(cur, "server", "of-ps")) or os.path.isdir(os.path.join(cur, "03_参考")):
            return cur
        cur = os.path.dirname(cur)
    return here
EXE_DIR = (os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, "frozen", False)
           else os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_SRV_DIR = os.path.join(EXE_DIR, "server")
try:
    PORTABLE = os.path.isdir(_SRV_DIR) and bool(
        [n for n in os.listdir(_SRV_DIR) if n.lower().startswith("ofps-server") and n.lower().endswith(".exe")]
    )
except OSError:
    PORTABLE = False
# 便携包：一切路径都相对 exe 所在目录（包里就有 data/ mitm/ server/ 04_日志/ 备份/）
ROOT = EXE_DIR if PORTABLE else find_root()
def pick_server_exe(folder):
    """server 目录里可能有多份 ofps-server-YYYYMMDD.exe，取最新的那份（旧的不删）。"""
    try:
        cands = [os.path.join(folder, n) for n in os.listdir(folder)
                 if n.lower().startswith("ofps-server") and n.lower().endswith(".exe")]
    except OSError:
        return os.path.join(folder, "ofps-server.exe")
    if not cands:
        return os.path.join(folder, "ofps-server.exe")
    return max(cands, key=lambda f: (os.path.getmtime(f), f))
def _pick_assets():
    bundle = getattr(sys, "_MEIPASS", "") or ""
    cands = []
    if bundle:
        cands.append(os.path.join(bundle, "assets"))
        cands.append(bundle)                      # --add-data ...cer;. 的情况
    if getattr(sys, "frozen", False):
        cands.append(os.path.join(EXE_DIR, "assets"))
    cands.append(os.path.join(ROOT, "legacy", "launcher-tk", "assets"))
    cands.append(os.path.join(ROOT, "launcher", "assets"))
    cands.append(EXE_DIR)
    for c in cands:
        if c and os.path.exists(os.path.join(c, "mitmproxy-ca-cert.cer")):
            return c
    return cands[0] if cands else ROOT
ASSETS_DIR = _pick_assets()
DEFAULT_CFG = {
    "ofps_dir": (os.path.join(ROOT, "server") if PORTABLE
                 else os.path.join(ROOT, "server", "of-ps") if os.path.isdir(os.path.join(ROOT, "server", "of-ps"))
                 else os.path.join(ROOT, "03_参考", "of-ps")),
    "run_ofps": (pick_server_exe(_SRV_DIR) if PORTABLE
                 else os.path.join(ROOT, "server", "ofps_headless", "run_ofps.py") if os.path.isdir(os.path.join(ROOT, "server", "ofps_headless"))
                 else os.path.join(ROOT, "01_工具", "ofps_headless", "run_ofps.py")),
    "import_script": os.path.join(ROOT, "tools", "extract", "import_account.py"),
    "parse_script": os.path.join(ROOT, "tools", "capture", "parse_pcap.py"),
    "decode_script": os.path.join(ROOT, "tools", "capture", "decode_msgs.py"),
    "json_dir": os.path.join(ROOT, "账号_json"),
    "capture_dir": os.path.join(ROOT, "抓包"),
    "mitmdump": (os.path.join(ROOT, "mitm", "mitmdump.exe") if PORTABLE
                 else os.environ.get("MITMDUMP") or "mitmdump"),
    "mitm_confdir": (os.path.join(ROOT, "mitm", "conf") if PORTABLE else os.path.expanduser("~/.mitmproxy")),
    "online": {"mode": "solo", "host_ip": "", "uid": "", "username": ""},
    "game_exe": os.environ.get("OSL_GAME_EXE") or "",
    "player_id": 1000001,
    # 排查用：把服务端收到的每个包打进日志（包多，平时可以关掉）
    "pkt_log": True,
}
CFG_PATH = os.path.join(ROOT, "OSL.config.json")
# 老版本的配置文件名，只读不写，保证改名后原有设置不丢
CFG_LEGACY_PATH = os.path.join(ROOT, "launcher.config.json")
def default_db_path():
    """玩家库默认位置：便携包在 server/player.db，开发机在 03_参考/of-ps/player.db。"""
    if PORTABLE:
        return os.path.join(_SRV_DIR, "player.db")
    if os.path.isdir(os.path.join(ROOT, "server", "of-ps")):
        return os.path.join(ROOT, "存档", "player.db")
    return os.path.join(ROOT, "03_参考", "of-ps", "player.db")
def load_cfg():
    cfg = dict(DEFAULT_CFG)
    for _p in (CFG_PATH, CFG_LEGACY_PATH):
        try:
            if os.path.exists(_p):
                with open(_p, "r", encoding="utf-8") as f:
                    cfg.update(json.load(f) or {})
                break
        except Exception:
            continue
    return cfg
def save_cfg(cfg):
    try:
        with open(CFG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass
CFG = load_cfg()
CFG_LOG_DIR = os.path.join(ROOT, "日志") if os.path.isdir(os.path.join(ROOT, "server", "of-ps")) else os.path.join(ROOT, "04_日志")

_LAUNCHER_LOG_MAX = 2 * 1024 * 1024   # 单个日志 2 MB，超了换 .1


def launcher_log_path():
    """当天的启动器日志路径：<根>/04_日志/launcher_YYYYMMDD.log"""
    try:
        os.makedirs(CFG_LOG_DIR, exist_ok=True)
    except Exception:
        pass
    return os.path.join(CFG_LOG_DIR, "OSL_%s.log" % time.strftime("%Y%m%d"))


def log_append(text):
    """把一行启动器日志追加到磁盘，失败一律静默（不能因为写日志把界面弄崩）。"""
    try:
        p = launcher_log_path()
        if os.path.exists(p) and os.path.getsize(p) > _LAUNCHER_LOG_MAX:
            old = p + ".1"
            try:
                if os.path.exists(old):
                    os.remove(old)
                os.replace(p, old)
            except Exception:
                pass
        line = str(text).rstrip("\r\n")
        with open(p, "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (time.strftime("%H:%M:%S"), line))
    except Exception:
        pass


ITEMS_INDEX = (os.path.join(ROOT, "data", "items_index.json") if PORTABLE
               else os.path.join(ROOT, "launcher", "data", "items_index.json"))
try:
    _IDX = json.load(open(ITEMS_INDEX, encoding="utf-8"))
except Exception:
    _IDX = {"common": [], "rare": [], "total": 0}
COMMON_GROUPS = _IDX.get("common", [])
RARE_GROUPS = _IDX.get("rare", [])
TOTAL_ITEMS = _IDX.get("total", 0)
BACKUP_DIR = (os.path.join(ROOT, "备份") if PORTABLE
              else os.path.join(ROOT, "存档", "备份") if os.path.isdir(os.path.join(ROOT, "server", "of-ps"))
              else os.path.join(ROOT, "02_产出", "备份"))
BACKUP_KEEP = 20
BACKUP_EVERY_MS = 30 * 60 * 1000
def py_ofps():
    if PORTABLE and str(CFG.get("run_ofps", "")).lower().endswith(".exe"):
        return ""
    p = os.path.join(CFG["ofps_dir"], ".venv", "Scripts", "python.exe")
    return p if os.path.exists(p) else sys.executable
def redirect_py():
    """mitmproxy 的 Redirect.py 位置：便携包里放在 mitm 目录下。"""
    if PORTABLE:
        return os.path.join(ROOT, "mitm", "Redirect.py")
    return os.path.join(CFG["ofps_dir"], "Redirect.py")
def _first_ip(text):
    """把 "192.168.1.4  （局域网）" 这种显示值取回纯 IP；空串也安全。"""
    parts = str(text or "").split()
    return parts[0] if parts else ""
def open_url(url):
    """用系统默认浏览器打开链接（打包成窗口程序后 webbrowser 常静默失败）。"""
    try:
        os.startfile(url)          # Windows 最可靠
        return True
    except Exception:
        pass
    try:
        import webbrowser
        return bool(webbrowser.open(url))
    except Exception:
        return False
def local_ips():
    """本机可给别人连的 IPv4：优先真实网卡，跳过 WSL/Hyper-V/VMware 这类虚拟网卡。"""
    skip_kw = ("vethernet", "wsl", "hyper-v", "virtualbox", "vmware", "loopback",
               "蓝牙", "bluetooth", "npcap", "tap-")
    # 组网软件的虚拟网卡不能跳过（Radmin 有时会被命名成 vEthernet (Radmin VPN)）
    keep_kw = ("zerotier", "tailscale", "easytier")
    # EasyTier 的虚拟网卡名字里通常带 easytier / et_，不能当成杂牌虚拟网卡跳过
    found = []
    try:
        out = subprocess.run(["ipconfig"], capture_output=True, text=True,
                             encoding="gbk", errors="replace", timeout=10,
                             creationflags=CREATE_NO_WINDOW).stdout
    except Exception:
        out = ""
    name = ""
    for raw in out.splitlines():
        line = raw.rstrip()
        _low_hdr = line.lower()
        if line.strip().endswith(":") and ("适配器" in line or "adapter" in _low_hdr):
            name = line.strip()
            continue
        low = line.lower()
        if "ipv4" in low and ":" in line:
            ip = line.split(":", 1)[1].strip()
            ip = ip.replace("(首选)", "").replace("(Preferred)", "").strip()
            if not ip or ip.startswith("127.") or ip.startswith("169.254."):
                continue
            low_name = name.lower()
            if any(k in low_name for k in skip_kw) and not any(k in low_name for k in keep_kw):
                continue
            if ip.startswith("100.") and "tailscale" not in low_name:
                # 100.64/10 且名字里没 tailscale，多半是运营商内网，也留着但标注
                pass
            if "radmin" in low_name:
                continue  # Radmin 组网后直接用局域网地址，不用它自己的 26.x
            tag = "  （局域网）"
            if "zerotier" in low_name:
                tag = "  （ZeroTier / 虚拟网）"
            elif "tailscale" in low_name:
                tag = "  （Tailscale / 虚拟网）"
            elif "easytier" in low_name or low_name.startswith("et"):
                tag = "  （EasyTier / 虚拟网）"
            elif not (ip.startswith("192.168.") or ip.startswith("10.") or ip.startswith("172.")):
                tag = "  （其他）"
            found.append((ip, ip + tag))
    # 去重、排序：192.168 优先，其次 10.x，再 100.x，最后其他
    def rank(item):
        ip = item[0]
        if "ZeroTier" in item[1]:
            return -1
        if "Tailscale" in item[1] or "EasyTier" in item[1]:
            return 0
        if ip.startswith("192.168."):
            return 0
        if ip.startswith("10."):
            return 1
        if ip.startswith("100."):
            return 2
        if ip.startswith("172."):
            return 3
        return 4
    seen, uniq = set(), []
    for item in sorted(found, key=rank):
        if item[0] not in seen:
            seen.add(item[0])
            uniq.append(item)
    # 172.16/12 多是 docker / WSL 的桥接网卡，只在没有别的地址时才留
    real = [x for x in uniq if not x[0].startswith("172.")]
    return real or uniq
def port_open(port, host="127.0.0.1", timeout=0.3):
    with socket.socket() as s:
        s.settimeout(timeout)
        return s.connect_ex((host, port)) == 0
def port_owner(port):
    """返回占用该端口的进程「名字 (PID)」，查不到就返回空串。"""
    try:
        out = subprocess.run(["netstat", "-ano"], capture_output=True, text=True,
                             encoding="gbk", errors="replace", timeout=10,
                             creationflags=CREATE_NO_WINDOW).stdout
    except Exception:
        return ""
    pid = ""
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[0].upper().startswith("TCP") \
                and parts[1].endswith(":%d" % port) and parts[3].upper() == "LISTENING":
            pid = parts[4]
            break
    if not pid:
        return ""
    try:
        t = subprocess.run(["tasklist", "/fi", "PID eq %s" % pid, "/fo", "csv", "/nh"],
                           capture_output=True, text=True, encoding="gbk",
                           errors="replace", timeout=10,
                           creationflags=CREATE_NO_WINDOW).stdout.strip()
        nm = t.split('","')[0].strip('"') if t else ""
    except Exception:
        nm = ""
    return "%s (PID %s)" % (nm or "未知进程", pid)
def wait_port(port, timeout=30.0, stop=None):
    end = time.time() + timeout
    while time.time() < end:
        if stop and stop.is_set():
            return False
        if port_open(port):
            return True
        time.sleep(0.4)
    return False
def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False
def proxy_get():
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                           r"Software\Microsoft\Windows\CurrentVersion\Internet Settings")
        enable = winreg.QueryValueEx(k, "ProxyEnable")[0]
        try:
            server = winreg.QueryValueEx(k, "ProxyServer")[0]
        except Exception:
            server = ""
        return bool(enable), server
    except Exception:
        return False, ""
_ORIG_PROXY = {}
def proxy_snapshot():
    """记下用户启动前原本的代理设置（只记一次），退出时按原样还原。"""
    global _ORIG_PROXY
    if _ORIG_PROXY:
        return _ORIG_PROXY
    d = {}
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                           r"Software\Microsoft\Windows\CurrentVersion\Internet Settings")
        for name in ("ProxyEnable", "ProxyServer", "ProxyOverride"):
            try:
                d[name] = winreg.QueryValueEx(k, name)[0]
            except Exception:
                d[name] = None
        k.Close()
    except Exception:
        d = {}
    _ORIG_PROXY = d or {}
    return _ORIG_PROXY
def proxy_restore():
    """把系统代理还原成启动前的值（本来没开就一直关着）。"""
    d = _ORIG_PROXY or {}
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                           r"Software\Microsoft\Windows\CurrentVersion\Internet Settings", 0,
                           winreg.KEY_SET_VALUE)
        if "ProxyEnable" in d and d.get("ProxyEnable") is not None:
            winreg.SetValueEx(k, "ProxyEnable", 0, winreg.REG_DWORD, int(d["ProxyEnable"]))
        else:
            winreg.SetValueEx(k, "ProxyEnable", 0, winreg.REG_DWORD, 0)
        for name in ("ProxyServer", "ProxyOverride"):
            if d.get(name) is not None:
                winreg.SetValueEx(k, name, 0, winreg.REG_SZ, d[name])
        k.Close()
        return True
    except Exception:
        return False
def proxy_set(enable, server=None):
    import winreg
    k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                       r"Software\Microsoft\Windows\CurrentVersion\Internet Settings", 0,
                       winreg.KEY_SET_VALUE)
    winreg.SetValueEx(k, "ProxyEnable", 0, winreg.REG_DWORD, 1 if enable else 0)
    if server:
        winreg.SetValueEx(k, "ProxyServer", 0, winreg.REG_SZ, server)
        winreg.SetValueEx(k, "ProxyOverride", 0, winreg.REG_SZ, "<local>")
    k.Close()
def kill_by_cmdline(needle):
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*%s*' } | "
             "Select-Object -ExpandProperty ProcessId" % needle],
            capture_output=True, text=True, timeout=20, creationflags=CREATE_NO_WINDOW)
        pids = [int(x) for x in out.stdout.split() if x.strip().isdigit()]
        for pid in pids:
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                           capture_output=True, creationflags=CREATE_NO_WINDOW)
        return pids
    except Exception:
        return []
COPY_GAME = os.path.join(ROOT, "04_客户端副本", "176228", "launcher.exe")
def auto_find_game():
    """先看配置；默认用客户端副本（原件只读），再扫 TapTap 常见目录。"""
    if os.path.exists(CFG.get("game_exe", "")):
        return CFG["game_exe"]
    if os.path.exists(COPY_GAME):
        return COPY_GAME
    for pat in (r"C:\TapTap\PC Games\*\launcher.exe",
                r"C:\Program Files\TapTap\*\launcher.exe",
                r"D:\Program Files\TapTap\*\launcher.exe"):
        hit = glob.glob(pat)
        if hit:
            return hit[0]
    return ""



# --- 窗口/任务栏图标：跟随系统深浅主题 ---
ICON_LIGHT_NAME = "OSL.ico"


def _icon_dirs():
    dirs = []
    try:
        dirs.append(os.path.join(EXE_DIR, "icons"))
    except Exception:
        pass
    try:
        meipass = getattr(sys, "_MEIPASS", "")
        if meipass:
            dirs.append(os.path.join(meipass, "icons"))
    except Exception:
        pass
    try:
        dirs.append(os.path.join(ROOT, "legacy", "launcher-tk", "assets"))
        dirs.append(os.path.join(ROOT, "launcher", "assets"))
    except Exception:
        pass
    return dirs


# 1x1 全透明 ico（70 字节）。运行时若找不到外部图标就用它，
# 避免 Tk 退回自带的羽毛图标。
_BLANK_ICO = (
    b"\x00\x00\x01\x00\x01\x00"
    b"\x01\x01\x00\x00\x01\x00\x20\x00\x30\x00\x00\x00\x16\x00\x00\x00"
    b"\x28\x00\x00\x00\x01\x00\x00\x00\x02\x00\x00\x00"
    b"\x01\x00\x20\x00\x00\x00\x00\x00\x04\x00\x00\x00"
    b"\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"
    b"\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"
)


def blank_icon_path():
    """写一张全透明 1x1 ico 到临时目录并返回路径；失败返回 None。"""
    try:
        p = os.path.join(tempfile.gettempdir(), "osl_blank.ico")
        if not os.path.exists(p) or os.path.getsize(p) != len(_BLANK_ICO):
            with open(p, "wb") as fh:
                fh.write(_BLANK_ICO)
        return p
    except Exception:
        return None


def icon_path():
    """找一个可用的启动器图标（只保留浅色那一版）。"""
    for d in _icon_dirs():
        p = os.path.join(d, ICON_LIGHT_NAME)
        if os.path.exists(p):
            return p
    return None

__all__ = [
    "launcher_log_path",
    "log_append",
    "ctypes",
    "wt",
    "glob",
    "json",
    "random",
    "os",
    "queue",
    "shutil",
    "socket",
    "subprocess",
    "sys",
    "threading",
    "time",
    "tk",
    "stubmgr",
    "ttk",
    "filedialog",
    "messagebox",
    "simpledialog",
    "APP_NAME",
    "CFG_LEGACY_PATH",
    "MUTEX_NAME",
    "PROXY_PORT",
    "NO_ACCT_HINT",
    "AUTO_NEW_LABEL",
    "TEMPLATE_UID",
    "GM_PORT",
    "OFPS_PORTS",
    "urllib",
    "_NOPROXY",
    "accounts_from_db",
    "delete_account_local",
    "urlopen_local",
    "CREATE_NO_WINDOW",
    "k32",
    "acquire_single_instance",
    "_IO_COUNTERS",
    "_BASIC_LIMIT",
    "_EXT_LIMIT",
    "Job",
    "find_root",
    "ROOT",
    "EXE_DIR",
    "pick_server_exe",
    "_SRV_DIR",
    "PORTABLE",
    "_pick_assets",
    "ASSETS_DIR",
    "DEFAULT_CFG",
    "CFG_PATH",
    "default_db_path",
    "PORTABLE",
    "EXE_DIR",
    "load_cfg",
    "save_cfg",
    "CFG",
    "CFG_LOG_DIR",
    "ITEMS_INDEX",
    "COMMON_GROUPS",
    "RARE_GROUPS",
    "TOTAL_ITEMS",
    "BACKUP_DIR",
    "BACKUP_KEEP",
    "BACKUP_EVERY_MS",
    "py_ofps",
    "redirect_py",
    "_first_ip",
    "open_url",
    "local_ips",
    "port_open",
    "port_owner",
    "wait_port",
    "is_admin",
    "proxy_get",
    "_ORIG_PROXY",
    "proxy_snapshot",
    "proxy_restore",
    "proxy_set",
    "kill_by_cmdline",
    "COPY_GAME",
    "icon_path",
    "blank_icon_path",
    "auto_find_game",
    "C_ERR", "C_ERR_DARK", "C_OK", "C_OK_DARK", "C_OK_MID", "C_OK_STRONG", "C_WARN", "C_WARN_DARK", "C_MUTED", "C_LINE", "C_LINK", "C_CARD", "C_BRAND", "C_BRAND_DARK", "C_BG_DARK", "FONT_FAMILY", "FONT_BODY", "FONT_SECTION", "FONT_TITLE", "FONT_MONO", "PAD_PAGE", "PAD_BOX", "PAD_ROW",
]
