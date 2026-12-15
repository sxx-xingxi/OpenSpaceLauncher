"""新号初始化清单 —— 唯一来源。

以前「新号该发什么」散在三个地方（utils/db.py 的 init_player、
handlers/Tutorial.py 的首次开空间奖励、handlers/PlayerMainData.py 的首登场景），
结果 fresh 号只拿到 8 件硬编码道具，比标准号少 13 件，星云树/衣柜这类依赖道具
定义的功能就会退回占位。

现在统一走这里：
  - BASELINE          官服新号的初始道具（照 Config.NEW_PLAYER_ITEMS 抄的）
  - UNLOCK            引导解锁道具（Config.INITIAL_UNLOCK_ITEMS，含星云树 100000008）
  - FIRST_SPACE_EXTRA 第一次开空间那一步额外给的东西

fresh 号与标准号**用同一套道具**；两者的区别只在等级/经验/任务/功能解锁。
"""

import logging

import config
import utils.db as db
from utils.pb_create import make_item

logger = logging.getLogger(__name__)

BASELINE = dict(config.Config.NEW_PLAYER_ITEMS)
UNLOCK = tuple(config.Config.INITIAL_UNLOCK_ITEMS)
FIRST_SPACE_EXTRA = ((4050, 1),)

FRESH_NS = "account"
FRESH_KEY = "fresh"
FRESH_SCENE_KEY = "tutorial_scene"


def plan(extra=None):
    """完整清单：{item_id: num}。同 id 取先出现的数量，不覆盖。"""
    out = dict(BASELINE)
    for item_id in UNLOCK:
        out.setdefault(int(item_id), 1)
    for item_id, num in tuple(FIRST_SPACE_EXTRA) + tuple(extra or ()):
        out.setdefault(int(item_id), int(num))
    return out


def missing(player_id, extra=None):
    """还缺哪些：[(item_id, num), ...]，按清单顺序。"""
    return [
        (item_id, num)
        for item_id, num in plan(extra).items()
        if not db.get_item_detail(player_id, item_id)
    ]


def ensure_items(player_id, extra=None):
    """缺哪件补哪件（直接写库，幂等），返回补发件数。"""
    todo = missing(player_id, extra)
    for item_id, num in todo:
        db.set_item_detail(
            player_id, make_item(item_id, num).SerializeToString(), item_id
        )
    if todo:
        logger.info(
            "[NEWBIE] uid=%s 补齐 %d 件: %s",
            player_id,
            len(todo),
            [i for i, _ in todo][:10],
        )
    return len(todo)


def is_fresh(player_id):
    return db.is_fresh_account(player_id)


def apply_fresh_entry(session):
    """全新号首次登录：落点改到教程场景。

    只做一次，用 player_kv(account/tutorial_scene) 记标记；
    返回 True 表示这次确实切了场景。
    """
    player_id = session.player_id
    if not db.is_fresh_account(player_id):
        return False
    if db.get_kv(player_id, FRESH_NS, FRESH_SCENE_KEY):
        return False
    session.scene_id = config.Config.TUTORIAL_SCENE_ID
    session.channel_id = 1
    db.set_kv(player_id, FRESH_NS, FRESH_SCENE_KEY, b"1")
    logger.info(
        "[FRESH] uid=%s 首次登录 -> 教程场景 %s",
        player_id,
        config.Config.TUTORIAL_SCENE_ID,
    )
    return True
