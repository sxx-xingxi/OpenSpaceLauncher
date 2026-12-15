"""动作解锁：把所有动作 id 直接推给客户端（AchieveActionUnLockNotice.action_id_lst）。

动作分五类（见 resources/data/Action.json 的 anim_prefab 二级目录）：
Emoji 表情 94、Motion 动作 107、Multiexpression 多人 30、Musical 演奏 41、其余 13，
合计 285。客户端解锁只认这条通知里的 action_id_lst，跟背包里有没有道具无关。
"""
import json
from utils import errlog
import logging
import os
import threading

from network.msg_id import MsgId
from proto.net_pb2 import AchieveActionUnLockNotice, StatusCode

_ALL = None


def action_json_path():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, "resources", "data", "Action.json")


def all_action_ids():
    """全部动作 id（缓存）。"""
    global _ALL
    if _ALL is None:
        try:
            with open(action_json_path(), encoding="utf-8-sig") as f:
                d = json.load(f)
            node = d.get("action_info", d)
            rows = node.get("datas", node) if isinstance(node, dict) else node
            _ALL = sorted({int(r["i_d"]) for r in rows})
        except Exception:
            _ALL = []
    return _ALL


def send_unlock(session, ids=None):
    """给这个会话推一条解锁通知，返回发出的 id 个数。"""
    ids = list(ids) if ids else all_action_ids()
    if not ids:
        return 0
    notice = AchieveActionUnLockNotice()
    notice.status = StatusCode.StatusCode_OK
    notice.action_id_lst.extend(ids)
    session.send(MsgId.AchieveActionUnLockNotice, notice, 0)
    logging.getLogger(__name__).info("[ACTION] 解锁通知已发 %d 个", len(ids))
    try:  # 表情走另一条通道（ChatUnLockExpressionNotice 1940）
        send_expression_unlock(session)
    except Exception:
        logging.getLogger(__name__).exception("发送表情解锁通知失败")
    return len(ids)


def send_unlock_delayed(session, delay=4.0):
    """延迟再推一次：登录瞬间客户端还没把动作列表建好，太早发的通知会被丢掉。"""

    def _run():
        try:
            send_unlock(session)
        except Exception:
            logging.getLogger(__name__).exception("延迟发送动作解锁通知失败")

    t = threading.Timer(delay, _run)
    t.daemon = True
    t.start()


def all_expression_ids():
    """聊天表情（STAMP）的 id：来自 Chat.json 的 chat_emotion 表（310 条）。

    早先误用了 Expression.json 的 expression 表（266 条，那是角色动作表情），
    客户端对那批 id 无反应。
    """
    try:
        from utils.res_loader import res
        rows = res["Chat"]["chat_emotion"]["datas"]
        ids = [int(r["i_d"]) for r in rows if r.get("i_d")]
        if ids:
            return ids
    except Exception:
        logging.getLogger(__name__).exception("读取 Chat.chat_emotion 失败")
    try:
        from utils.res_loader import res
        return [int(r["i_d"]) for r in res["Expression"]["expression"]["datas"]]
    except Exception:
        logging.getLogger(__name__).exception("读取 Expression.json 失败")
        return []


def send_expression_unlock(session, ids=None):
    """发 ChatUnLockExpressionNotice(1940) 解锁表情。"""
    from proto.net_pb2 import ChatUnLockExpressionNotice, StatusCode

    if ids is None:
        ids = all_expression_ids()
    if not ids:
        return 0
    notice = ChatUnLockExpressionNotice()
    notice.status = StatusCode.StatusCode_OK
    notice.expression_id.extend(ids)
    session.send(MsgId.ChatUnLockExpressionNotice, notice, 0)
    logging.getLogger(__name__).info("[EXPR] 表情解锁已发 %d 个", len(ids))
    return len(ids)
