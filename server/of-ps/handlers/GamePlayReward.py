from network.packet_handler import PacketHandler, packet_handler
from network.msg_id import MsgId

from proto.net_pb2 import GamePlayRewardReq, GamePlayRewardRsp, StatusCode
import logging

import utils.db as db
from utils.res_loader import res

"""
# 玩法领奖 1451 1452(官方抓包 6/6 样本实锤)
回包仅 status + dynamic_treasure_box_info{box_id, index} —— 不发任何
items, 奖励全部装进生成的动态宝箱, 由客户端 TreasureBoxOpenReq
(loc_type=DYNAMIC, treasure_box_index=index) 开箱领取。
box_id = reward_id + 2000(TreasureBox.game_treasure_box: 1001→3001,
1002→3002), 不在表内回 CFG_NOT_FOUND。index 与遭遇战/旗帜战宝箱共用
同一递增序号(kv ns=dyn_box, 官方登录会话 idx 1,2,3... 连续)。
"""


@packet_handler(MsgId.GamePlayRewardReq)
class Handler(PacketHandler):
    def handle(self, session, data: bytes, packet_id: int):
        req = GamePlayRewardReq()
        req.ParseFromString(data)

        rsp = GamePlayRewardRsp()

        box_id = req.reward_id + 2000
        logging.getLogger("game_play_reward").info(
            "[GPR] uid=%s reward_id=%s -> box_id=%s", session.player_id, req.reward_id, box_id
        )
        known = any(
            e.get("i_d") == box_id
            for e in res.get("TreasureBox", {})
            .get("game_treasure_box", {})
            .get("datas", ())
        )
        if not known:
            # 官服这张表只有 3001/3002 两个箱；客户端本地缓存里别处带来的
            # reward_id(如团队玩法 1003/1101) 在我们这里没有对应箱子, 与其回
            # CFG_NOT_FOUND 让客户端弹「配置不存在」, 不如按「这档没有奖励」
            # 回 OK: 不生成箱子、不发任何东西, 客户端清掉待领标记后不再追问。
            logging.getLogger("game_play_reward").info(
                "[GPR] reward_id=%s 无对应宝箱(表内仅 3001/3002)，按无奖励处理", req.reward_id
            )
            rsp.status = StatusCode.StatusCode_OK
            session.send(MsgId.GamePlayRewardRsp, rsp, packet_id)  # 1451,1452
            return

        rsp.status = StatusCode.StatusCode_OK
        idx = db.incr_kv(session.player_id, "dyn_box", "seq")
        db.set_kv(session.player_id, "dyn_box", idx, box_id)
        rsp.dynamic_treasure_box_info.box_id = box_id
        rsp.dynamic_treasure_box_info.index = idx

        session.send(MsgId.GamePlayRewardRsp, rsp, packet_id)  # 1451,1452
