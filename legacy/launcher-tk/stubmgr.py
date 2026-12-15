# -*- coding: utf-8 -*-
"""客户端「登录组件」就地替换 / 还原。

设计要点
- 只换 PCSDK_release\\PCSDKUI.exe 这一个文件（外加它自己的 _internal 依赖目录）。
- 原件备份放在项目目录（02_产出\\_客户端备份），不放进游戏目录。
- 每次替换前写「未还原」标记 pending_restore.json；还原成功才删。
- 启动器每次打开先调 auto_heal()：发现标记就自动还原，还原后核对 md5。
- 所有判断都走 md5，不靠文件名/时间戳。
"""

import hashlib
import json
import os
import sys
import shutil
import time

REL = os.path.join("launcher_Data", "Plugins", "Win", "PCSDK_release")

# ---- 路径解析：不假设任何固定盘符 ----------------------------------------
# 打包成单文件 exe 时，_MEIPASS 是解包目录，sys.argv[0] 所在目录是 exe 旁边。
# 开发时（没冻结）才回落到工程目录，方便调试。
_DEV_PROJ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
_BUNDLE = getattr(sys, "_MEIPASS", "") or ""
_FROZEN = bool(getattr(sys, "frozen", False))
_HERE = os.path.dirname(os.path.abspath(sys.argv[0])) if sys.argv and sys.argv[0] else os.getcwd()

def _pick_dir(*cands):
    real = [c for c in cands if c]
    for c in real:
        if os.path.exists(os.path.join(c, "PCSDKUI.exe")):
            return c
    return real[0] if real else os.getcwd()

STUB_DIST = _pick_dir(
    os.path.join(_BUNDLE, "sdk_stub") if _BUNDLE else "",
    os.path.join(_HERE, "sdk_stub"),
    os.path.join(_DEV_PROJ, "server", "sdk_stub", "dist", "PCSDKUI"),
    os.path.join(_HERE, "dist", "PCSDKUI"),
)
STUB_EXE = os.path.join(STUB_DIST, "PCSDKUI.exe")
STUB_INT = os.path.join(STUB_DIST, "_internal")

# 备份目录：默认放 %LOCALAPPDATA%\开放空间单机化\备份，不依赖 D 盘
_bk_override = os.environ.get("OFPS_BACKUP_DIR", "")
if _bk_override:
    BK_DIR = _bk_override
elif _FROZEN:
    BK_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
                          "开放空间单机化", "备份")
else:
    BK_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "开放空间单机化", "备份")
JOURNAL = os.path.join(BK_DIR, "pending_restore.json")

NAME = "PCSDKUI.exe"

# 已知的原版 PCSDKUI.exe 指纹（CN/TapTap 版 + B站版）；只对这些允许替换
KNOWN_ORIG_MD5 = {
    "9a7f6e08212d955b2482744834600202",  # CN TapTap 1.1.12
}

def stub_md5():
    p = os.path.join(STUB_DIST, NAME)
    return md5_of(p) if os.path.exists(p) else None


def md5_of(path, limit=None):
    h = hashlib.md5()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
            if limit:
                limit -= len(b)
                if limit <= 0:
                    break
    return h.hexdigest()


def target_dir(game_exe):
    r"""定位 <游戏目录>\<XXX>_Data\Plugins\Win\PCSDK_release。

    资源目录名跟着 exe 名走（launcher.exe → launcher_Data），
    不同发行包可能是 OverFieldLauncher.exe → OverFieldLauncher_Data，
    所以先按 exe 名推导，再退回到「目录里唯一的 *_Data」。
    """
    base = os.path.dirname(os.path.abspath(game_exe))
    stem = os.path.splitext(os.path.basename(game_exe))[0]
    tail = os.path.join("Plugins", "Win", "PCSDK_release")

    cands = [os.path.join(base, stem + "_Data", tail),
             os.path.join(base, "launcher_Data", tail)]
    for c in cands:
        if os.path.isdir(c):
            return c
    # 兜底：游戏目录下任意一个 *_Data 里带 PCSDK_release 的
    try:
        for name in os.listdir(base):
            if name.lower().endswith("_data"):
                c = os.path.join(base, name, tail)
                if os.path.isdir(c):
                    return c
    except Exception:
        pass
    return cands[0]        # 都没找到，返回按 exe 名推导的那个，交给调用方报错


def read_journal():
    try:
        with open(JOURNAL, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _write_journal(data):
    os.makedirs(BK_DIR, exist_ok=True)
    with open(JOURNAL, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def state(game_exe):
    """返回 {installed, has_journal, md5_now, md5_orig, backup}"""
    d = target_dir(game_exe)
    cur = os.path.join(d, NAME)
    info = {"installed": False, "has_journal": False, "md5_now": None,
            "md5_orig": None, "backup": None, "md5_stub": None}
    if os.path.exists(cur):
        info["md5_now"] = md5_of(cur)
    if os.path.exists(STUB_EXE):
        info["md5_stub"] = md5_of(STUB_EXE)
        info["installed"] = info["md5_now"] == md5_of(STUB_EXE)
    j = read_journal()
    if j:
        info["has_journal"] = True
        info["md5_orig"] = j.get("md5_orig")
        info["backup"] = j.get("backup")
        if info["md5_orig"] and info["md5_now"] == info["md5_orig"]:
            info["installed"] = False
    return info


def install(game_exe, uid=None, username=None):
    """备份原件 → 换成桩程序。返回 (ok, msg)。"""
    d = target_dir(game_exe)
    cur = os.path.join(d, NAME)
    if not os.path.isdir(d):
        return False, "找不到目录：%s" % d
    if not os.path.exists(STUB_EXE):
        return False, "找不到桩程序：%s" % STUB_EXE
    if not os.path.exists(cur):
        return False, "客户端里没有 %s，目录可能不对" % NAME

    j = read_journal()
    md5_now = md5_of(cur)
    md5_stub = md5_of(STUB_EXE)

    if j and md5_now == j.get("md5_orig"):
        # 上次留下的标记但文件已是原件 → 标记过期
        try:
            os.remove(JOURNAL)
        except Exception:
            pass
        j = None

    if md5_now == md5_stub:
        # 已经是桩程序，不重复备份
        if not j:
            return False, "已是替换状态但没有备份记录，请先还原或手动检查"
        return True, "登录组件已是替换状态（跳过备份）"

    # 只允许对「已知原版」做替换，避免把别人机器上已被改过的文件当原件备份
    if md5_now not in KNOWN_ORIG_MD5:
        return False, ("当前 %s 的 md5 不在已知原版清单里（%s），疑似已被其他工具修改，"
                       "为安全起见不替换。请先还原成官方原件再试。" % (NAME, md5_now))

    if j and j.get("md5_orig") and j.get("md5_orig") != md5_now:
        return False, ("客户端 %s 的 md5 与备份记录不一致（可能被更新过），"
                       "为避免覆盖用户文件，已停止。当前 %s，记录 %s"
                       % (NAME, md5_now, j.get("md5_orig")))

    os.makedirs(BK_DIR, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup = os.path.join(BK_DIR, "%s.%s.orig" % (NAME, stamp))
    try:
        shutil.copy2(cur, backup)
        if md5_of(backup) != md5_now:
            return False, "备份校验失败，已停止（未改动客户端）"
    except Exception as e:
        return False, "备份失败：%r（未改动客户端）" % (e,)

    _write_journal({
        "game_dir": os.path.dirname(game_exe),
        "file": cur,
        "backup": backup,
        "md5_orig": md5_now,
        "md5_stub": md5_stub,
        "created": stamp,
    })

    try:
        shutil.copy2(STUB_EXE, cur)
        if os.path.isdir(STUB_INT):
            dst_int = os.path.join(d, "_internal")
            if os.path.isdir(dst_int):
                shutil.rmtree(dst_int, ignore_errors=True)
            shutil.copytree(STUB_INT, dst_int)
        if uid is not None:
            with open(os.path.join(d, "stub_config.json"), "w", encoding="utf-8") as f:
                json.dump({"uid": str(uid), "username": username or ""}, f, ensure_ascii=False)
    except Exception as e:
        # 装失败 → 立刻回滚
        try:
            shutil.copy2(backup, cur)
        except Exception:
            pass
        return False, "替换失败：%r（已尝试回滚）" % (e,)

    if md5_of(cur) != md5_stub:
        try:
            shutil.copy2(backup, cur)
        except Exception:
            pass
        return False, "替换后校验失败（已尝试回滚）"

    return True, "已备份原件并替换（备份：%s）" % os.path.basename(backup)


def restore(game_exe=None, reason=""):
    """把原件换回去，并核对 md5。返回 (ok, msg)。"""
    j = read_journal()
    if not j:
        return True, "没有待还原的备份"
    cur = j.get("file")
    backup = j.get("backup")
    md5_orig = j.get("md5_orig")
    if not cur or not backup:
        return False, "标记文件内容不完整，请手动检查：%s" % JOURNAL
    if not os.path.exists(backup):
        return False, "备份文件不见了：%s" % backup
    if md5_of(backup) != md5_orig:
        return False, "备份文件 md5 与记录不符，拒绝还原（避免写坏）"

    try:
        shutil.copy2(backup, cur)
    except Exception as e:
        return False, "还原失败：%r" % (e,)

    if md5_of(cur) != md5_orig:
        return False, "还原后 md5 不符，请手动检查"

    d = os.path.dirname(cur)
    try:
        shutil.rmtree(os.path.join(d, "_internal"), ignore_errors=True)
        for extra in ("stub_config.json", "payload_template.json", "pipe_stub.log"):
            p = os.path.join(d, extra)
            if os.path.exists(p):
                os.remove(p)
    except Exception:
        pass

    try:
        os.remove(JOURNAL)
    except Exception:
        pass
    return True, "已还原原件%s" % ("（%s）" % reason if reason else "")


def auto_heal():
    """启动器打开时调用：有标记就自动还原。"""
    j = read_journal()
    if not j:
        return True, "无需还原"
    return restore(None, reason="启动时自动还原")
