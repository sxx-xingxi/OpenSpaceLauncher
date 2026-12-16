# -*- coding: utf-8 -*-

"""无控制台启动 of-ps（不改上游代码，全部运行时打补丁）。



问题：of-ps 的 utils/cmd.py 给 threading.excepthook 装了个兜底，

任何后台线程抛异常（在本机是无控制台导致 prompt_toolkit 报

NoConsoleScreenBufferError）都会 `_stop_event.set()` → 主程序立刻退出。



做法：导入 cmd 之后把 excepthook 换成"只打印不终止"，并把日志消费者换成

普通 StreamHandler，命令行线程直接不启动（改为可选的文件/stdin 轮询）。

"""



import gzip

import io

import json

import logging

import os

import sys

import threading



if getattr(sys, 'frozen', False):

    # 打包成 exe 时：of-ps 的代码和 resources 都在 exe 内部（_MEIPASS），

    # 数据目录（player.db 等）用 exe 所在的目录。

    OFPS = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(sys.executable)))

    _DATA = os.environ.get('OFPS_DATA') or os.path.dirname(os.path.abspath(sys.executable))

else:

    OFPS = os.environ.get('OFPS_DIR') or os.path.abspath(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'of-ps'))

    _DATA = os.environ.get('OFPS_DATA') or OFPS

# 没有显式指定资源目录时，默认使用 OFPS：打包态是 exe 内的 _MEIPASS，
# 源码态是 of-ps 目录，这样单文件 exe 也能直接读取打包进去的 resources。
if not os.environ.get('OFPS_RES'):
    os.environ['OFPS_RES'] = OFPS

sys.path.insert(0, OFPS)

os.chdir(_DATA)



sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace',

                              line_buffering=True)

sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace',

                              line_buffering=True)



import utils.cmd as cmd  # noqa: E402  （它会装自己的 excepthook）

import utils.log as ulog  # noqa: E402





def _log_thread_died(exc_type, exc_value, tb):

    try:

        sys.__stderr__.write('[thread died] %r\n' % (exc_value,))

        sys.__stderr__.flush()

    except Exception:

        pass





threading.excepthook = _log_thread_died

sys.excepthook = _log_thread_died





def _plain_log_start(stop_event=None):

    root = logging.getLogger()

    for h in list(root.handlers):

        root.removeHandler(h)

    fmt = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')

    h = logging.StreamHandler(sys.stdout)

    h.setFormatter(fmt)

    root.addHandler(h)

    # 同时写文件：启动器 exe 捕获的是管道，出问题要能翻日志

    try:

        base = os.path.dirname(os.path.abspath(__file__))

        log_dir = os.environ.get('OFPS_LOG_DIR') or os.path.join(base, '..', '..', '日志')

        os.makedirs(log_dir, exist_ok=True)

        fh = logging.FileHandler(os.path.join(log_dir, 'ofps_run.log'), encoding='utf-8')

        fh.setFormatter(fmt)

        root.addHandler(fh)

    except Exception:

        pass

    root.setLevel(logging.INFO)

    return stop_event or threading.Event()





# 让 main.py 的 cmd.start() 不启动 prompt_toolkit 线程，只给一个永远不置位的 event

_never = threading.Event()

cmd.start = lambda *a, **kw: _never

# 日志：不用队列消费者（它依赖 console），直接 StreamHandler

ulog.start = _plain_log_start



# ---------------------------------------------------------------- GM 小接口

# 无控制台下没法敲命令，这里开一个只监听本机的 HTTP 口，给启动器 exe 用：

#   POST http://127.0.0.1:21001/gm   {"cmd": "give all all"}

# 转发到 of-ps 自己的 utils/cmd_exec.cmd_exec，行为和游戏内 GM 控制台一致。

def push_mail_notice(player_id, mail):

    """给在线的这个玩家推一条"有新邮件"，客户端会立刻刷新邮箱。"""

    from server.scene_data import get_session

    from network.msg_id import MsgId

    from proto.net_pb2 import ReceiveMailNotice, StatusCode

    for s in get_session():

        if s.player_id == player_id:

            n = ReceiveMailNotice()

            n.status = StatusCode.StatusCode_OK

            n.mail.CopyFrom(mail)

            s.send(MsgId.ReceiveMailNotice, n, 0)





def send_mail(player_id, items, title='GM 发放', content='', days=30, model=0, sender='OpenField'):

    """往玩家邮箱塞一封带物品的邮件，返回 mail_id。"""

    import time as _t

    import utils.db as db

    from proto.net_pb2 import MailBriefData, MailContentType, MailState

    from proto.net_pb2 import BaseItem

    with db.lock_db:

        row = db.db.execute("SELECT MAX(mail_id) FROM mail WHERE player_id=?", (player_id,)).fetchone()

        mail_id = (row[0] or 0) + 1

        mail = MailBriefData(

            mail_id=mail_id, model_id=int(model), send_time=int(_t.time()),

            overdue_day=int(days), content_type=MailContentType.MailContentType_TEXT,

            mail_state=MailState.MailState_UNCLAIM, sender=sender,

            title=title, content=content,

        )

        for it in items:

            iid, num = int(it[0]), int(it[1] if len(it) > 1 else 1)

            bi = mail.items.add()

            bi.item_id = iid

            bi.num = num

        db.set_mail(player_id, mail_id, mail.SerializeToString())

    try:

        push_mail_notice(player_id, mail)

    except Exception:

        pass

    return mail_id






# ---------------------------------------------------------------- 分类发放
# 0 表示没有内置模板账号；公开版本统一使用 templates/ 目录下的模板文件。
TEMPLATE_UID = 0

# 单文件旧模板（只作为兼容保留）
TEMPLATE_FILE = os.path.join(_DATA, 'template.json.gz')

# 多模板目录：<服务端目录>\templates\<名字>.json.gz
TEMPLATE_DIR = os.path.join(_DATA, 'templates')

# 启动器自带的那一个模板的名字（出厂只有它，用户可以另存多个）
BUILTIN_TEMPLATE_NAME = '标准存档'


def _default_template_name():
    """没有指定名字时，用「模板-月日-时分」这种中性名字，不带任何个人信息。"""
    import datetime
    return '模板-' + datetime.datetime.now().strftime('%m%d-%H%M')


def _tpl_dir():
    os.makedirs(TEMPLATE_DIR, exist_ok=True)
    return TEMPLATE_DIR


def _tpl_path(tid):
    return os.path.join(_tpl_dir(), str(tid) + '.json.gz')


def _tpl_safe_id(name):
    bad = '\\/:*?"<>|\n\r\t'
    out = ''.join('_' if c in bad else c for c in str(name or '')).strip(' .')
    return out or 'template'


def _tpl_migrate():
    """老的单文件模板 -> templates/标准存档.json.gz"""
    try:
        if os.path.exists(TEMPLATE_FILE):
            _tpl_dir()
            dst = _tpl_path(BUILTIN_TEMPLATE_NAME)
            if not os.path.exists(dst):
                os.replace(TEMPLATE_FILE, dst)
                logging.getLogger('gm_api').info('模板已迁移到 %s', dst)
    except Exception:
        import traceback
        traceback.print_exc()


def _tpl_list():
    """返回 [{id, name, note, source_uid, created_at, tables, rows, size, mtime}]"""
    _tpl_migrate()
    import template_tool as tt
    out = []
    for fn in os.listdir(_tpl_dir()):
        if not fn.lower().endswith('.json.gz'):
            continue
        fp = os.path.join(_tpl_dir(), fn)
        tid = fn[:-len('.json.gz')]
        item = {'id': tid, 'name': tid, 'note': '', 'source_uid': 0,
                'created_at': '', 'tables': 0, 'rows': 0,
                'size': os.path.getsize(fp), 'mtime': os.path.getmtime(fp)}
        try:
            head = tt.head(fp)
            item.update({'name': head.get('name') or tid,
                         'note': head.get('note') or '',
                         'source_uid': head.get('source_uid') or 0,
                         'created_at': head.get('created_at') or '',
                         'tables': head.get('tables') or 0,
                         'rows': head.get('rows') or 0})
        except Exception:
            pass
        out.append(item)
    out.sort(key=lambda x: x.get('mtime') or 0, reverse=True)
    return out


def _tpl_newest():
    lst = _tpl_list()
    return lst[0]['id'] if lst else None


def clone_from_template(pid, template_uid=TEMPLATE_UID):
    """把模板存档复制到 pid（users / players 主键保留）。

    优先读 template.json.gz（导出好的存档文件，跟着包走、换机器也能用）；
    文件不存在时退回「库里的模板号」那套老逻辑。
    """
    import utils.db as db

    try:
        import template_tool as _tt
        _path = None
        if template_uid and str(template_uid) not in ("None", "0", str(TEMPLATE_UID)):
            _p = _tpl_path(template_uid)
            if os.path.exists(_p):
                _path = _p
        if not _path:
            _newest = _tpl_newest()
            if _newest:
                _path = _tpl_path(_newest)
        if not _path and os.path.exists(TEMPLATE_FILE):
            _path = TEMPLATE_FILE
        if _path and os.path.exists(_path):
            _tpl = _tt.load(_path)
            _copied = _tt.import_into(db.db, pid, _tpl)
            db.save()
            logging.getLogger('gm_api').info(
                'templated from file %s: %s tables, %s rows',
                _path, len(_copied), sum(_copied.values()))
            return _copied
    except Exception as _e:
        import traceback
        traceback.print_exc()
        logging.getLogger('gm_api').warning('模板文件读取失败，退回库内模板号：%s', _e)
    try:
        _legacy_uid = int(template_uid)
    except Exception:
        _legacy_uid = 0
    if not _legacy_uid:
        raise RuntimeError("没有可用的模板文件（templates 目录为空）")
    tpl = db.get_player_id(_legacy_uid)
    if not tpl:
        raise RuntimeError("模板账号 %s 不存在" % _legacy_uid)
    copied = {}
    with db.lock_db:
        con = db.db
        tables = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        for t in tables:
            if t.startswith("sqlite_"):
                continue
            qt = '"%s"' % t
            cols = [r[1] for r in con.execute("PRAGMA table_info(%s)" % qt).fetchall()]
            if "player_id" not in cols or t == "players":
                continue
            con.execute("DELETE FROM %s WHERE player_id=?" % qt, (pid,))
            sel = ",".join('"%s"' % c for c in cols)
            try:
                rows = con.execute("SELECT %s FROM %s WHERE player_id=?"
                                   % (sel, qt), (tpl,)).fetchall()
            except Exception as e:
                logging.getLogger('gm_api').warning('clone skip %s: %s', t, e)
                continue
            if not rows:
                continue
            ph = ",".join(["?"] * len(cols))
            # db_warp 只实现了 execute，没有 executemany；
            # 而且必须先备份目标行，万一插入中途失败可以原样恢复。
            _bak = con.execute("SELECT %s FROM %s WHERE player_id=?" % (sel, qt), (pid,)).fetchall()
            con.execute("DELETE FROM %s WHERE player_id=?" % qt, (pid,))
            try:
                for r in rows:
                    con.execute(
                        "INSERT OR REPLACE INTO %s(%s) VALUES(%s)" % (qt, sel, ph),
                        (pid,) + tuple(r[1:]))
            except Exception:
                con.execute("DELETE FROM %s WHERE player_id=?" % qt, (pid,))
                for b in _bak:
                    con.execute(
                        "INSERT OR REPLACE INTO %s(%s) VALUES(%s)" % (qt, sel, ph), tuple(b))
                raise
            copied[t] = len(rows)
        pcols = [r[1] for r in con.execute("PRAGMA table_info(players)").fetchall()]
        pset = [c for c in pcols if c not in ("player_id", "player_name")]
        row = con.execute("SELECT %s FROM players WHERE player_id=?" % ",".join(pset),
                          (tpl,)).fetchone()
        if row:
            con.execute("UPDATE players SET %s WHERE player_id=?"
                        % ",".join("%s=?" % c for c in pset), list(row) + [pid])
        con.commit()
    db.save()
    return copied


def give_by_kind(uid, kind, mail_batch=500):
    """按类别把物品发给指定玩家。角色/时装/映像直接入包，资源走邮箱。"""
    from utils.res_loader import res
    from utils.pb_create import make_item
    from server.scene_data import get_session
    import utils.db as db
    from proto.net_pb2 import (
        PackNotice, StatusCode, EBagItemTag as T,
    )
    from network.msg_id import MsgId
    target = None
    for s_ in get_session():
        if s_.player_id == uid:
            target = s_
            break

    if kind == "expressions":
        # 表情（resources/data/Expression.json 的 expression 表）：每一行靠
        # 「背包里有没有 need_item_i_d」来解锁。全表只用 10 个道具
        # （2020/2050/2051/2052/2070~2074/2080，tag 8、可堆叠），塞进背包即可。
        import json as _json
        _p = os.path.join(_DATA, 'resources', 'data', 'Expression.json')
        try:
            _d = _json.load(open(_p, encoding='utf-8-sig'))
            _rows = _d['expression']['datas'] if isinstance(_d.get('expression'), dict) else _d['expression']
        except Exception as _e:
            return False, "读不到 Expression.json：%s" % _e, 0
        need = set()
        for _r in _rows:
            for _g in (_r.get('expression_group_info') or []):
                if _g.get('need_item_i_d'):
                    need.add(int(_g['need_item_i_d']))
        if not need:
            return False, "Expression 表里没有需要道具的表情", 0
        sent_items = []
        for _iid in sorted(need):
            _made = make_item(_iid, 1, uid)
            # make_item 有些分支直接返回单个 ItemDetail，有些返回 list，这里都兜住
            _it = _made[0] if isinstance(_made, list) else _made
            if not _it:
                continue
            _old = db.get_item_detail(uid, _iid)
            if _old:
                _it.ParseFromString(_old)
            _it.main_item.base_item.item_id = _iid
            if int(_it.main_item.base_item.num) < 1:
                _it.main_item.base_item.num = 1
            db.set_item_detail(uid, _it.SerializeToString(), _iid)
            sent_items.append(_it)
        if not sent_items:
            return False, "一个表情道具也没造出来", 0
        if target is not None:
            _rsp = PackNotice()
            _rsp.status = StatusCode.StatusCode_OK
            for _it in sent_items:
                _rsp.items.add().CopyFrom(_it)
            target.send(MsgId.PackNotice, _rsp, 0)
        db.save()
        return True, "已解锁表情（%d 张表 / 发 %d 件道具）" % (len(_rows), len(sent_items)), len(sent_items)

    if kind == "moonstone":
        # 菱石（item 108，货币 tag 9，付费货币）：优先走邮件，失败再直接入包
        try:
            mid = send_mail(uid, [(108, 10000)], title="一键菱石",
                            content="一键获取 10000 菱石", days=30)
            db.save()
            return True, "已把 10000 菱石发到邮箱（邮件 #%s）" % mid, 10000
        except Exception as e:
            logging.getLogger('gm_api').warning('moonstone mail failed: %s', e)
        items = make_item(108, 1, uid)
        if not items:
            return False, "找不到菱石物品（108）", 0
        it = items[0]
        old = db.get_item_detail(uid, 108)
        if old:
            it.ParseFromString(old)
        it.main_item.base_item.item_id = 108
        it.main_item.base_item.num = int(it.main_item.base_item.num) + 10000
        db.set_item_detail(uid, it.SerializeToString(), 108)
        if target is not None:
            rsp = PackNotice()
            rsp.status = StatusCode.StatusCode_OK
            rsp.items.add().CopyFrom(it)
            target.send(MsgId.PackNotice, rsp, 0)
        db.save()
        return True, "已加 10000 菱石（当前 %d）" % int(it.main_item.base_item.num), 10000

    if kind == "starstone":
        # 星石（item 102，货币 tag 9）：优先走邮件，失败再直接入包
        try:
            mid = send_mail(uid, [(102, 10000)], title="一键星石",
                            content="一键获取 10000 星石", days=30)
            db.save()
            return True, "已把 10000 星石发到邮箱（邮件 #%s）" % mid, 10000
        except Exception as e:
            logging.getLogger('gm_api').warning('starstone mail failed: %s', e)
        items = make_item(102, 1, uid)
        if not items:
            return False, "找不到星石物品（102）", 0
        it = items[0]
        old = db.get_item_detail(uid, 102)
        if old:
            it.ParseFromString(old)
        it.main_item.base_item.item_id = 102
        it.main_item.base_item.num = int(it.main_item.base_item.num) + 10000
        db.set_item_detail(uid, it.SerializeToString(), 102)
        if target is not None:
            rsp = PackNotice()
            rsp.status = StatusCode.StatusCode_OK
            rsp.items.add().CopyFrom(it)
            target.send(MsgId.PackNotice, rsp, 0)
        db.save()
        return True, "已加 10000 星石（当前 %d）" % int(it.main_item.base_item.num), 10000

    chrs = {i["i_d"] for i in res["Character"]["character"]["datas"]}
    FASHION = {int(T.EBagItemTag_Head), int(T.EBagItemTag_Fashion),
               int(T.EBagItemTag_Umbrella), int(T.EBagItemTag_ShowWeapon),
               int(T.EBagItemTag_ShowArmor), int(T.EBagItemTag_PhoneCase),
               int(T.EBagItemTag_Pendant), int(T.EBagItemTag_AvatarFrame)}
    POSTER = {int(T.EBagItemTag_Poster)}

    TOOL_IDS = {1001001, 1002001, 1004001, 1006001}   # 钓竿 / 捕虫网 / 伐木斧头（9112 是 Head 装扮，不是工具）

    def in_kind(item):
        iid = item.main_item.item_id
        tag = int(item.main_item.item_tag)
        if kind == "chars":
            return iid in chrs
        if kind == "fashion":
            return (iid not in chrs) and tag in FASHION
        if kind == "poster":
            return (iid not in chrs) and tag in POSTER
        if kind == "resources":
            return (iid not in chrs) and tag not in FASHION and tag not in POSTER
        if kind == "tools":
            # 采集工具（钓竿/捕虫网/伐木斧/时钟斧头）是 weapon 类，邮件领不出来，
            # 只能直接入包（下面走 instance 那条分支）。新号缺它们就用不了工具。
            return iid in TOOL_IDS
        if kind == "actions":
            # 动作/互动/表情：每一条在 Item 表里都是一件道具（如 713010 吃瓜），
            # 描述写着「获得后可以解锁…动作」。tag 12 + 70 万段就是这一批。
            return (iid not in chrs) and tag == 12 and 700000 <= iid < 800000
        return False

    picked = [it for it in make_item(0, 0, uid, None, True) if in_kind(it)]
    if not picked:
        return False, "这一类没有可发的物品", 0

    if kind == "resources":
        # 升级材料（能量饮料）多给一些：190=1000exp / 191=5000 / 192=20000。
        # 其余资源每样 1 件，饮料每样 100 个，否则新号连一级都升不了。
        DRINK_STOCK = 100
        items = [(it.main_item.item_id,
                  DRINK_STOCK if it.main_item.item_id in (190, 191, 192) else 1)
                 for it in picked]
        sent = 0
        try:
            for i in range(0, len(items), mail_batch):
                send_mail(uid, items[i:i + mail_batch], title="一键资源",
                          content="一键获取所有资源", days=30)
                sent += 1
            db.save()
            return True, "已发 %d 封邮件，共 %d 件资源" % (sent, len(items)), len(items)
        except Exception as e:
            logging.getLogger('gm_api').warning('resources mail failed, fallback to bag: %s', e)
            if target is None:
                return False, "邮件发放失败且角色不在线，没法直接入包", 0

    if target is None:
        return False, "玩家不在线（先让这个账号进游戏）", 0

    # 其余直接入包
    for tmp in picked:
        tag = int(tmp.main_item.item_tag)
        if tmp.main_item.item_id in chrs:
            db.add_character(uid, tmp.main_item.item_id, tmp.main_item.character)
            continue
        if tmp.main_item.item_id in TOOL_IDS:
            # 工具只保留一份：已经有的就别再塞（否则 items_s 里会堆出 6 个同款实例）
            if db.get_item_detail(uid, tmp.main_item.item_id):
                continue
        if tag in (int(T.EBagItemTag_Weapon), int(T.EBagItemTag_Armor),
                   int(T.EBagItemTag_Poster), int(T.EBagItemTag_Pet)):
            inst = None
            for f in ("weapon", "armor", "poster", "pet"):
                if tmp.main_item.HasField(f):
                    inst = getattr(tmp.main_item, f).instance_id
                    break
            db.set_item_detail(uid, tmp.SerializeToString(), 0, inst)
            # 实测：官服导入号的装备/工具同时存在于 items（按 item_id 存一份）
            # 和 items_s（按 instance_id 存一份）。客户端背包/工具栏读的是 items，
            # 只写 items_s 会导致「发了但看不见、用不了」。
            db.set_item_detail(uid, tmp.SerializeToString(), tmp.main_item.item_id)
        else:
            old = db.get_item_detail(uid, tmp.main_item.item_id)
            if old:
                tmp.ParseFromString(old)
            if tag != int(T.EBagItemTag_Fashion):
                tmp.main_item.base_item.num += 1
            db.set_item_detail(uid, tmp.SerializeToString(), tmp.main_item.item_id)

    by_tag = {}
    for it in picked:
        by_tag.setdefault(int(it.main_item.item_tag), []).append(it)
    for tag, group in by_tag.items():
        rsp = PackNotice()
        rsp.status = StatusCode.StatusCode_OK
        for it in group:
            rsp.items.add().CopyFrom(it)
        target.send(MsgId.PackNotice, rsp, 0)
    db.save()
    return True, "已发放 %d 件（直接入包）" % len(picked), len(picked)

def unlock_actions(uid):
    """把 tag12 的动作道具对应的动作 id 一次性解锁（走 AchieveActionUnLockNotice.action_id_lst）。"""
    import time as _t
    from utils.pb_create import make_item
    from server.scene_data import get_session
    import utils.db as db
    from network.msg_id import MsgId
    from proto.net_pb2 import AchieveActionUnLockNotice, StatusCode
    # 直接取 Action.json 里的全部动作 id（285 个：表情/动作/多人/演奏都覆盖），
    # 不再从背包里的 tag12 道具反推 —— 那样只能覆盖 84 个。
    import utils.action_unlock as action_unlock
    ids = action_unlock.all_action_ids()
    if not ids:
        return False, "读不到 Action.json", 0
    exp = int((_t.time() + 100 * 365 * 24 * 3600) * 1000)
    raw = db.get_kv(uid, "actions", "ids", b"")
    cur = {}
    for entry in raw.decode().split(","):
        if ":" in entry:
            a, e = entry.split(":")
            try:
                cur[int(a)] = int(e)
            except Exception:
                pass
    for a in ids:
        cur[a] = max(cur.get(a, 0), exp)
    db.set_kv(uid, "actions", "ids",
              ",".join("%d:%d" % (a, e) for a, e in sorted(cur.items())).encode())
    sent = 0
    import utils.action_unlock as _au
    for s_ in get_session():
        if s_.player_id == uid:
            # 这里同时推动作(2010)与表情(1940)
            _au.send_unlock(s_, ids)
            sent += 1
    db.save()
    tail = "，已推送" if sent else "（账号不在线，重登后生效）"
    return True, "已解锁 %d 个动作%s" % (len(ids), tail), len(ids)


def _gm_validate(cmd):
    """返回 (ok, 错误文案)。先校验，避免 /gm 对无效指令也回 ok:true。"""
    parts = (cmd or "").split()
    if not parts:
        return False, "指令为空"
    op = parts[0].lower()
    if op == "give":
        if len(parts) < 3:
            return False, "用法：give <玩家uid|all> <道具id|all> [数量]"
        if parts[2] != "all":
            try:
                iid = int(parts[2])
            except Exception:
                return False, "道具 id 必须是数字或 all"
            try:
                from utils.res_loader import res
                ids = {int(x.get("i_d")) for x in (res["Item"]["item"]["datas"] or [])}
            except Exception:
                ids = set()
            if ids and iid not in ids:
                return False, "没有这个道具 id：%s" % iid
        if len(parts) >= 4:
            try:
                num = int(parts[3])
                if num < 1:
                    raise ValueError()
            except Exception:
                return False, "数量必须是正整数"
        from server.scene_data import get_session
        sids = {str(getattr(s, "player_id", "")) for s in get_session()}
        tgt = parts[1]
        if tgt == "all":
            if not sids:
                return False, "没有在线角色，先把账号进游戏再发"
        elif tgt not in sids:
            return False, "账号 %s 不在线，先把账号进游戏再发" % tgt
        return True, ""
    if op == "clock":
        if len(parts) != 2:
            return False, "用法：clock YYYY-MM-DD 或 clock 0"
        v = parts[1]
        if v not in ("0", "now", "off"):
            try:
                import time
                time.strptime(v[:10], "%Y-%m-%d")
            except Exception:
                return False, "日期格式应为 YYYY-MM-DD，例如 clock 2026-08-20"
        return True, ""
    if op == "time":
        if len(parts) != 2:
            return False, "用法：time <秒数>（1–86400）"
        try:
            sec = int(parts[1])
            ok = 1 <= sec <= 86400
        except Exception:
            ok = False
        if not ok:
            return False, "秒数必须是 1–86400 的整数"
        return True, ""
    if op == "firework":
        if not (2 <= len(parts) <= 4):
            return False, "用法：firework <id> [持续秒数] [开始时间]"
        try:
            vals = [int(x) for x in parts[1:]]
        except Exception:
            return False, "烟花 id、时长、开始时间都必须是整数"
        if vals[0] <= 0:
            return False, "烟花 id 必须是正整数"
        if len(vals) >= 2 and vals[1] <= 0:
            return False, "持续秒数必须是正整数"
        if len(vals) >= 3 and vals[2] < 0:
            return False, "开始时间必须是非负整数（Unix 秒）"
        return True, ""
    if op in ("tp", "tpd", "kick", "link", "players", "save"):
        return True, ""
    return False, "未知指令：%s" % parts[0]


def _start_gm_api(port=21001):

    import json

    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer



    class H(BaseHTTPRequestHandler):

        def _send(self, code, obj):

            body = json.dumps(obj, ensure_ascii=False).encode('utf-8')

            self.send_response(code)

            self.send_header('Content-Type', 'application/json; charset=utf-8')

            self.send_header('Content-Length', str(len(body)))

            self.end_headers()

            self.wfile.write(body)



        def do_POST(self):

            if self.path == '/mail':

                return self._mail()

            if self.path == '/accounts/create':

                return self._account_create()

            if self.path == '/template/export':

                return self._template_export()

            if self.path == '/template/delete':

                return self._template_delete()

            if self.path == '/template/rename':

                return self._template_rename()

            if self.path == '/accounts/delete':

                return self._account_delete()

            if self.path == '/accounts/password':

                return self._account_password()

            if self.path == '/accounts/update':

                return self._account_update()

            if self.path == '/give':

                return self._give()

            if self.path == '/unlock_actions':

                return self._unlock_actions()

            if self.path != '/gm':

                return self._send(404, {'ok': False, 'error': 'not found'})

            try:

                n = int(self.headers.get('Content-Length') or 0)

                cmd = (json.loads(self.rfile.read(n) or b'{}').get('cmd') or '').strip()

                if not cmd:

                    return self._send(400, {'ok': False, 'error': 'empty cmd'})

                vok, verr = _gm_validate(cmd)

                if not vok:

                    return self._send(400, {'ok': False, 'error': verr, 'cmd': cmd})

                import utils.cmd_exec as ce

                ce.cmd_exec(cmd)

                return self._send(200, {'ok': True, 'cmd': cmd})

            except Exception as e:

                return self._send(500, {'ok': False, 'error': '%s: %s' % (type(e).__name__, e)})



        def do_GET(self):

            if self.path.startswith('/online'):
                try:
                    import utils.cmd_exec as ce
                    out = []
                    for ses in ce.get_session():
                        out.append({'uid': int(ses.player_id), 'name': str(getattr(ses, 'name', '') or ses.player_id)})
                    return self._send(200, {'ok': True, 'list': out})
                except Exception as e:
                    return self._send(500, {'ok': False, 'error': '%s: %s' % (type(e).__name__, e)})

            if self.path.startswith('/items'):
                try:
                    from urllib.parse import urlparse, parse_qs
                    q = parse_qs(urlparse(self.path).query)
                    uid = int((q.get('uid') or ['0'])[0])
                    if not uid:
                        return self._send(400, {'ok': False, 'error': 'need uid'})
                    import utils.db as db
                    if getattr(db, 'db', None) is None:
                        return self._send(503, {'ok': False, 'error': 'db not ready'})
                    from proto.net_pb2 import ItemDetail
                    with db.lock_db:
                        rows = db.db.execute(
                            "SELECT item_id, item_detail_blob FROM items WHERE player_id=?",
                            (uid,)).fetchall()
                    out = []
                    for iid, blob in rows:
                        num = 0
                        try:
                            d = ItemDetail()
                            d.ParseFromString(blob or b'')
                            mi = d.main_item
                            if mi.HasField('base_item'):
                                num = int(mi.base_item.num)
                            else:
                                num = 1
                        except Exception:
                            num = 0
                        out.append({'id': int(iid), 'num': num})
                    return self._send(200, {'ok': True, 'uid': uid,
                                            'count': len(out), 'items': out})
                except Exception as e:
                    return self._send(500, {'ok': False,
                                            'error': '%s: %s' % (type(e).__name__, e)})
            if self.path == '/session':

                try:

                    from server.scene_data import get_session

                    import utils.db as db

                    out = []

                    for s_ in get_session():

                        pid = s_.player_id

                        name = ''

                        try:

                            with db.lock_db:

                                row = db.db.execute("SELECT player_name FROM players WHERE player_id=?", (pid,)).fetchone()

                            name = (row[0] if row else '') or ''

                        except Exception:

                            pass

                        out.append({'uid': pid, 'name': name})

                    return self._send(200, {'ok': True, 'online': out})

                except Exception as e:

                    return self._send(500, {'ok': False, 'error': '%s: %s' % (type(e).__name__, e)})

            if self.path == '/templates':

                try:

                    return self._send(200, {'ok': True, 'templates': _tpl_list()})

                except Exception as e:

                    return self._send(500, {'ok': False, 'error': '%s: %s' % (type(e).__name__, e)})

            if self.path != '/accounts':

                return self._send(404, {'ok': False, 'error': 'not found'})

            try:

                import utils.db as db

                with db.lock_db:

                    rows = db.db.execute(

                        "SELECT p.player_id, COALESCE(u.username,''), COALESCE(p.player_name,''),"

                        " COALESCE(p.level,0),"

                        " (SELECT COUNT(*) FROM characters c WHERE c.player_id=p.player_id)"

                        " FROM players p LEFT JOIN users u ON u.id = p.player_id"

                        " ORDER BY p.player_id"

                    ).fetchall()

                data = [{'uid': int(r[0]), 'username': r[1] or '', 'name': r[2] or '',

                         'level': int(r[3] or 0), 'chars': int(r[4] or 0)} for r in rows]

                return self._send(200, {'ok': True, 'accounts': data})

            except Exception as e:

                return self._send(500, {'ok': False, 'error': '%s: %s' % (type(e).__name__, e)})



        def _mail(self):

            """POST /mail {"player":id,"items":[[item_id,num],...],"title":"","content":"","days":30}"""

            try:

                n = int(self.headers.get('Content-Length') or 0)

                req = json.loads(self.rfile.read(n) or b'{}')

                raw_player = req.get('player')

                all_flag = str(raw_player).lower() in ('all', '0', 'none', '')

                try:

                    player_id = int(raw_player or 0)

                except Exception:

                    player_id = 0

                items = req.get('items') or []

                if (not player_id and not all_flag) or not items:

                    return self._send(400, {'ok': False, 'error': 'need player and items'})

                import time as _t

                import utils.db as db

                from proto.net_pb2 import (

                    MailBriefData, MailContentType, MailState, BaseItem,

                )

                with db.lock_db:

                    if all_flag:

                        rows = db.db.execute("SELECT player_id FROM players").fetchall()

                        targets = [int(r[0]) for r in rows]

                    else:

                        targets = [player_id]

                sent_list = []

                for tid in targets:

                    with db.lock_db:

                        row = db.db.execute(

                            "SELECT MAX(mail_id) FROM mail WHERE player_id=?", (tid,)

                        ).fetchone()

                        mail_id = (row[0] or 0) + 1

                        mail = MailBriefData(

                            mail_id=mail_id,

                            model_id=int(req.get('model') or 0),

                            send_time=int(_t.time()),

                            overdue_day=int(req.get('days') or 30),

                            content_type=MailContentType.MailContentType_TEXT,

                            mail_state=MailState.MailState_UNCLAIM,

                            sender=req.get('sender') or 'OpenField',

                            title=req.get('title') or 'GM 发放',

                            content=req.get('content') or '',

                        )

                        for it in items:

                            iid, num = int(it[0]), int(it[1] if len(it) > 1 else 1)

                            bi = mail.items.add()

                            bi.item_id = iid

                            bi.num = num

                        db.set_mail(tid, mail_id, mail.SerializeToString())

                    sent_list.append(tid)

                    try:

                        push_mail_notice(tid, mail)

                    except Exception as e:

                        logging.getLogger('gm_api').warning('push mail notice failed: %s', e)

                with db.lock_db:

                    db.save()

                return self._send(200, {'ok': True, 'sent': len(sent_list),

                                        'players': sent_list, 'count': len(items)})

            except Exception as e:

                return self._send(500, {'ok': False, 'error': '%s: %s' % (type(e).__name__, e)})



        def _unlock_actions(self):

            """POST /unlock_actions {"uid":123}"""

            try:

                n = int(self.headers.get('Content-Length') or 0)

                req = json.loads(self.rfile.read(n) or b'{}')

                uid = int(req.get('uid') or 0)

                if not uid:

                    return self._send(400, {'ok': False, 'error': 'need uid'})

                ok, msg, cnt = unlock_actions(uid)

                return self._send(200 if ok else 500, {'ok': ok, 'msg': msg, 'count': cnt})

            except Exception as e:

                return self._send(500, {'ok': False, 'error': repr(e)})

        def _give(self):

            """POST /give {"uid":123,"kind":"chars|fashion|poster|resources"}"""

            try:

                n = int(self.headers.get('Content-Length') or 0)

                req = json.loads(self.rfile.read(n) or b'{}')

                uid = int(req.get('uid') or 0)

                kind = (req.get('kind') or '').strip()

                if not uid or not kind:

                    return self._send(400, {'ok': False, 'error': 'need uid and kind'})

                ok, msg, cnt = give_by_kind(uid, kind)

                return self._send(200 if ok else 500, {'ok': ok, 'msg': msg, 'count': cnt})

            except Exception as e:

                return self._send(500, {'ok': False, 'error': '%s: %s' % (type(e).__name__, e)})



        def _account_create(self):

            """POST /accounts/create {username,password,name,level,items:[[id,num],...],title}"""

            try:

                n = int(self.headers.get('Content-Length') or 0)

                req = json.loads(self.rfile.read(n) or b'{}')

                username = (req.get('username') or '').strip()

                password = str(req.get('password') or '')

                if not username:

                    return self._send(400, {'ok': False, 'error': 'need username'})

                import utils.db as db

                with db.lock_db:

                    if db.db.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():

                        return self._send(409, {'ok': False, 'error': '用户名已存在'})

                want_uid = int(req.get('uid') or 0)

                if want_uid:

                    with db.lock_db:

                        if db.db.execute("SELECT 1 FROM users WHERE id=?", (want_uid,)).fetchone():

                            return self._send(409, {'ok': False, 'error': 'uid 已存在'})

                        db.db.execute("INSERT INTO users (id, username, password, user_token)"

                                      " VALUES (?,?,?,?)",

                                      (want_uid, username, password or '123456', ''))

                        # db_warp 负责标记脏数据，统一由函数末尾的 db.save() 提交并落盘

                    user = {'id': want_uid}

                else:

                    user = db.get_sdk_user_info(username, password or '123456')

                if not user:

                    return self._send(500, {'ok': False, 'error': '创建失败'})

                uid = int(user['id'])

                pid = db.get_player_id(uid, fresh=bool(req.get('fresh')))

                with db.lock_db:

                    has = db.db.execute("SELECT COUNT(*) FROM characters WHERE player_id=?", (pid,)).fetchone()[0]

                if not has:

                    db.init_player(pid)

                tpl_warn = None

                if req.get('template'):

                    try:

                        _tid = str(req.get('template_id') or '').strip() or None

                        _tpl = clone_from_template(pid, _tid if _tid else _tpl_newest())

                        logging.getLogger('gm_api').info('cloned from template %s: %s',
                                                         _tid or '(最新)', _tpl)

                    except Exception as _e:

                        import traceback

                        traceback.print_exc()

                        tpl_warn = '模板复制失败：%s: %s' % (type(_e).__name__, _e)

                        logging.getLogger('gm_api').warning(tpl_warn)

                db.set_players_info(pid, 'player_name', (req.get('name') or username)[:24])

                # 模板会带来源账号的旧时间；新号按创建时刻记录，避免在列表里沉底
                import time as _t

                db.set_players_info(pid, 'last_login_time', int(_t.time() * 1000))

                lv = int(req.get('level') or 0)

                if lv > 0 and not req.get('template'):

                    db.set_players_info(pid, 'level', lv)

                    db.set_players_info(pid, 'world_level', max(0, lv // 10))

                mail_id = None

                items = req.get('items') or []

                if items:

                    mail_id = send_mail(pid, items, req.get('title') or '新号启动资源',

                                        req.get('content') or '', int(req.get('days') or 30))

                db.save()

                out = {'ok': True, 'uid': uid, 'level': lv or None, 'mail_id': mail_id}

                if tpl_warn:

                    out['warning'] = tpl_warn

                return self._send(200, out)

            except Exception as e:

                return self._send(500, {'ok': False, 'error': '%s: %s' % (type(e).__name__, e)})



        def _template_export(self):
            """POST /template/export {uid, name, note} -> 导出成 templates/<name>.json.gz"""
            try:
                n = int(self.headers.get('Content-Length') or 0)
                req = json.loads(self.rfile.read(n) or b'{}')
                uid = int(req.get('uid') or 0)
                if not uid:
                    return self._send(400, {'ok': False, 'error': 'need uid'})
                name = str(req.get('name') or '').strip() or _default_template_name()
                note = str(req.get('note') or '').strip()
                tid = _tpl_safe_id(name)
                # 撞名就加序号，不覆盖已有模板
                base, i = tid, 2
                while os.path.exists(_tpl_path(tid)):
                    tid = '%s-%d' % (base, i)
                    i += 1
                import utils.db as db
                import template_tool as tt
                pid = db.get_player_id(uid)
                path = _tpl_path(tid)
                with db.lock_db:
                    tables, rows = tt.export(db.db, pid, path, name=tid, note=note)
                logging.getLogger('gm_api').info('template exported: %s (%s tables, %s rows)',
                                                 path, tables, rows)
                return self._send(200, {'ok': True, 'id': tid, 'name': tid, 'note': note,
                                        'path': path, 'tables': tables, 'rows': rows})
            except Exception as e:
                return self._send(500, {'ok': False,
                                        'error': '%s: %s' % (type(e).__name__, e)})

        def _template_delete(self):
            """POST /template/delete {id}"""
            try:
                n = int(self.headers.get('Content-Length') or 0)
                req = json.loads(self.rfile.read(n) or b'{}')
                tid = str(req.get('id') or '').strip()
                if not tid:
                    return self._send(400, {'ok': False, 'error': 'need id'})
                path = _tpl_path(_tpl_safe_id(tid))
                if not os.path.exists(path):
                    return self._send(404, {'ok': False, 'error': '模板不存在'})
                os.remove(path)
                return self._send(200, {'ok': True, 'id': tid})
            except Exception as e:
                return self._send(500, {'ok': False,
                                        'error': '%s: %s' % (type(e).__name__, e)})

        def _template_rename(self):
            """POST /template/rename {id, name, note}"""
            try:
                n = int(self.headers.get('Content-Length') or 0)
                req = json.loads(self.rfile.read(n) or b'{}')
                tid = str(req.get('id') or '').strip()
                newname = str(req.get('name') or '').strip()
                note = req.get('note')
                if not tid:
                    return self._send(400, {'ok': False, 'error': 'need id'})
                src = _tpl_path(_tpl_safe_id(tid))
                if not os.path.exists(src):
                    return self._send(404, {'ok': False, 'error': '模板不存在'})
                import template_tool as tt
                d = tt.load(src)
                if newname:
                    d['name'] = newname
                if note is not None:
                    d['note'] = str(note)
                dst_tid = _tpl_safe_id(d.get('name') or tid)
                if dst_tid != tid and os.path.exists(_tpl_path(dst_tid)):
                    return self._send(409, {'ok': False, 'error': '同名模板已存在'})
                dst = _tpl_path(dst_tid)
                with gzip.open(dst, 'wb') as f:
                    f.write(json.dumps(d, ensure_ascii=False).encode('utf-8'))
                if dst != src:
                    os.remove(src)
                return self._send(200, {'ok': True, 'id': dst_tid})
            except Exception as e:
                return self._send(500, {'ok': False,
                                        'error': '%s: %s' % (type(e).__name__, e)})






        def _account_delete(self):

            """POST /accounts/delete {uid}"""

            try:

                n = int(self.headers.get('Content-Length') or 0)

                req = json.loads(self.rfile.read(n) or b'{}')

                uid = int(req.get('uid') or 0)

                if not uid:

                    return self._send(400, {'ok': False, 'error': 'need uid'})

                if uid == TEMPLATE_UID:

                    return self._send(403, {'ok': False,
                                            'error': '这是模板账号，删了新建账号就没法复制存档了'})

                import utils.db as db

                pid = db.get_player_id(uid)

                # 2026-12-03：按真实 schema 删，不再写死表名。
                # 原来 27 张表是硬编码，漏了 players 之外新增的 redeem_code_uses，
                # friend 只按 player_id 删（对方那侧的镜像行会变成幽灵好友），
                # 而且每张表都用 except: pass 吞错，删一半也报成功。
                with db.lock_db:
                    if db.conn is None:
                        return self._send(500, {'ok': False, 'error': 'db closed'})

                    cur = db.conn.cursor()
                    # 注意：不能边迭代同一个 cursor 边跑 PRAGMA，外层循环会被打断，
                    # 之前就只读到第一张表，导致 targets 为空、friend/redeem 没删掉。
                    table_names = [r[0] for r in cur.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
                    schema = {}
                    for name in table_names:
                        try:
                            schema[name] = [r[1] for r in cur.execute(
                                'PRAGMA table_info("%s")' % name).fetchall()]
                        except Exception:
                            schema[name] = []

                    targets = []
                    for name, cols in schema.items():
                        if name in ('players', 'users'):
                            continue
                        if 'player_id' in cols:
                            targets.append((name, 'player_id'))
                        if 'friend_id' in cols:      # friend 表双向都要删
                            targets.append((name, 'friend_id'))

                    failed = []
                    deleted = {}
                    try:
                        for name, col in targets:
                            try:
                                cur.execute('DELETE FROM "%s" WHERE %s=?' % (name, col), (pid,))
                                if cur.rowcount:
                                    deleted['%s.%s' % (name, col)] = cur.rowcount
                            except Exception as e:
                                failed.append('%s.%s: %s' % (name, col, e))
                        sys.stderr.write('[DELACC] uid=%s pid=%s deleted=%s failed=%s\n'
                                         % (uid, pid, deleted, failed))
                        for sql, args in (("DELETE FROM players WHERE player_id=?", (pid,)),
                                          ("DELETE FROM users WHERE id=?", (uid,))):
                            try:
                                cur.execute(sql, args)
                            except Exception as e:
                                failed.append('%s: %s' % (sql[:40], e))
                        if failed:
                            db.conn.rollback()   # 要么全删干净，要么一条不动
                        else:
                            db.conn.commit()
                    finally:
                        cur.close()

                    if failed:
                        return self._send(500, {'ok': False,
                                                'error': '部分表删除失败，已回滚，账号未动',
                                                'detail': failed})

                db.save(force=True)

                return self._send(200, {'ok': True, 'uid': uid})

            except Exception as e:

                return self._send(500, {'ok': False, 'error': '%s: %s' % (type(e).__name__, e)})



        def _account_update(self):

            """POST /accounts/update {uid,name,level}"""

            try:

                n = int(self.headers.get('Content-Length') or 0)

                req = json.loads(self.rfile.read(n) or b'{}')

                uid = int(req.get('uid') or 0)

                if not uid:

                    return self._send(400, {'ok': False, 'error': 'need uid'})

                import utils.db as db

                pid = db.get_player_id(uid)

                with db.lock_db:

                    if req.get('name'):

                        db.db.execute("UPDATE players SET player_name=? WHERE player_id=?",

                                      (str(req['name'])[:48], pid))

                    if req.get('level'):

                        lv = max(1, min(100, int(req['level'])))

                        db.db.execute("UPDATE players SET level=?, world_level=? WHERE player_id=?",

                                      (lv, lv // 10, pid))

                db.save()

                info = db.db.execute(

                    "SELECT player_name, level FROM players WHERE player_id=?", (pid,)

                ).fetchone()

                return self._send(200, {'ok': True, 'name': info[0], 'level': info[1]})

            except Exception as e:

                return self._send(500, {'ok': False, 'error': '%s: %s' % (type(e).__name__, e)})



        def _account_password(self):

            """POST /accounts/password {uid,password}"""

            try:

                n = int(self.headers.get('Content-Length') or 0)

                req = json.loads(self.rfile.read(n) or b'{}')

                uid = int(req.get('uid') or 0)

                pw = str(req.get('password') or '')

                if not uid or not pw:

                    return self._send(400, {'ok': False, 'error': 'need uid and password'})

                import utils.db as db

                with db.lock_db:

                    db.db.execute("UPDATE users SET password=? WHERE id=?", (pw, uid))

                db.save()

                return self._send(200, {'ok': True})

            except Exception as e:

                return self._send(500, {'ok': False, 'error': '%s: %s' % (type(e).__name__, e)})



        def log_message(self, *a):

            pass



    srv = ThreadingHTTPServer(('127.0.0.1', port), H)

    threading.Thread(target=srv.serve_forever, daemon=True).start()

    logging.getLogger('gm_api').info('GM API on http://127.0.0.1:%d/gm' % port)

    return srv





_start_gm_api(int(os.environ.get('OFPS_GM_PORT') or 21001))





# 打包态：of-ps 里 clock.txt 的路径是「utils/cmd_exec.py 往上两级」，冻结后落在 _MEIPASS
# （临时解包目录，重启就没了），启动器后端读的却是服务商目录里那份，于是「游戏日期」永远是空。
# 把这两个模块的 __file__ 指到 <服务端目录>\...，clock 读写就落在 exe 旁边的 clock.txt，
# 和后端（以及包里的资源）同一份，重启也在。开发态不动。
if getattr(sys, 'frozen', False):
    try:
        import utils.cmd_exec as _ce
        import handlers.PlayerMainData as _pmd
        _ce.__file__ = os.path.join(_DATA, 'utils', 'cmd_exec.py')
        _pmd.__file__ = os.path.join(_DATA, 'handlers', 'PlayerMainData.py')
    except Exception:
        pass


import main as ofps_main  # noqa: E402



# 联机：主机模式由启动器注入 OFPS_GATE_IP，用它覆盖下发给客户端的 gate 地址

if os.environ.get('OFPS_PKT_LOG') == '1':
    os.environ['OFPS_PKT_LOG'] = '1'   # 排查用：打印每个入站包
_gate = (os.environ.get('OFPS_GATE_IP') or '').strip()

_gateport = (os.environ.get('OFPS_GATE_PORT') or '').strip()

if _gate or _gateport:

    import config as _ofcfg  # noqa: E402

    if _gate:

        _ofcfg.Config.GAME_SERVER_GADGET_IP = _gate

    if _gateport.isdigit():

        _ofcfg.Config.GAME_SERVER_GADGET_PORT = int(_gateport)

    print('[NET] gate ip -> %s:%d' % (_gate, _ofcfg.Config.GAME_SERVER_GADGET_PORT), flush=True)



if __name__ == '__main__':

    ofps_main.logger = logging.getLogger('main')

    ofps_main.main()
