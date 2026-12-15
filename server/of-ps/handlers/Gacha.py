from network.packet_handler import PacketHandler, packet_handler
from network.msg_id import MsgId
import random

from proto.net_pb2 import (
    Character,
    EBagItemTag,
    GachaReq,
    GachaRsp,
    StatusCode,
    PackNotice,
    ItemDetail,
)
from config import Config
from utils.res_loader import res
import utils.db as db
from utils import item_mgr
from utils.pb_create import make_item
from utils import achieve_track


@packet_handler(MsgId.GachaReq)
class Handler(PacketHandler):
    def handle(self, session, data: bytes, packet_id: int):
        req = GachaReq()
        req.ParseFromString(data)

        with achieve_track.batch(session):
            self._draw(session, req, packet_id)

    @staticmethod
    def _resolve_pools(gacha_id, info_row):
        """抽奖用的子池 id 列表。同名 pool 缺失时按 info 里的别名兜底：
        限定/复刻池复用 big_guarantee_pool_i_d 指向的老池；
        角色自选池(9000/9001)按 card_pool_range 合并去重。"""
        by_id = {}
        for p in res["Gacha"]["pool"]["datas"]:
            if isinstance(p, dict) and "i_d" in p:
                by_id[p["i_d"]] = p
        p = by_id.get(gacha_id)
        if p:
            return [x["free_gacha_pool_i_d"] for x in p["items"]]
        if not info_row:
            return []
        alt = by_id.get(info_row.get("big_guarantee_pool_i_d", 0))
        if alt:
            return [x["free_gacha_pool_i_d"] for x in alt["items"]]
        out = []
        for bid in info_row.get("card_pool_range") or []:
            base = by_id.get(bid)
            if not base:
                continue
            for x in base["items"]:
                sid = x["free_gacha_pool_i_d"]
                if sid not in out:
                    out.append(sid)
        return out

    @staticmethod
    def _owned_card(session, char_id, item):
        """重复角色：照样下发角色卡（只标已拥有，不标首获），
        转换得到的小礼物放进 transformed_item 供客户端标注。"""
        gift = ItemDetail()
        gift.CopyFrom(item)
        if gift.main_item.WhichOneof("item") == "base_item":
            gift.main_item.base_item.num = 1
        gift.main_item.is_new = False
        item.Clear()
        item.main_item.item_id = char_id
        item.main_item.item_tag = EBagItemTag.EBagItemTag_Card
        item.main_item.is_new = False
        for blob in db.get_characters(session.player_id):
            c = Character()
            c.ParseFromString(blob)
            if c.character_id == char_id:
                item.main_item.character.CopyFrom(c)
                break
        item.transformed_item.add().CopyFrom(gift.main_item)
        for i2 in res["Item"]["item"]["datas"]:
            if i2["i_d"] == char_id:
                item.extra_quality = i2.get("quality", 0)
                break
        return gift

    def _draw(self, session, req, packet_id):

        rsp = GachaRsp()
        rsp.status = StatusCode.StatusCode_OK
        rsp.info.gacha_id = req.gacha_id
        rsp.info.gacha_times = 1 if req.is_single else 10
        rsp1 = PackNotice()
        rsp1.status = StatusCode.StatusCode_OK
        gt = db.get_gacha_guarantee(session.player_id, req.gacha_id)
        info_row = next(
            (
                e
                for e in res["Gacha"]["info"]["datas"]
                if isinstance(e, dict) and e.get("i_d") == req.gacha_id
            ),
            None,
        )
        _gt_cap = int((info_row or {}).get("max_times") or 70)
        pools = self._resolve_pools(req.gacha_id, info_row)
        if not pools:
            rsp.status = StatusCode.StatusCode_CFG_NOT_FOUND
            session.send(MsgId.GachaRsp, rsp, packet_id)
            return

        # 单抽走 consume_item1(招募券), 十连走 consume_item2(星石)
        cost_id = 0
        cost_num = 0
        if info_row:
            if req.is_single:
                cost_id = info_row.get("consume_item1_i_d", 0)
                cost_num = int(info_row.get("method1_count", 0) or 0) * int(
                    info_row.get("consume_item1_num", 1) or 1
                )
            else:
                cost_id = info_row.get("consume_item2_i_d", 0)
                cost_num = int(info_row.get("consume_item2_num", 0) or 0)
        if cost_id and cost_num > 0:
            consume_b = db.get_item_detail(session.player_id, cost_id)
            if not consume_b:
                rsp.status = StatusCode.StatusCode_ITEM_NOT_ENOUGH
                session.send(MsgId.GachaRsp, rsp, packet_id)
                return
            item = rsp1.items.add()
            item.ParseFromString(consume_b)
            item.main_item.base_item.num -= cost_num
            if item.main_item.base_item.num < 0:
                rsp.status = StatusCode.StatusCode_ITEM_NOT_ENOUGH
                session.send(MsgId.GachaRsp, rsp, packet_id)
                return
            db.set_item_detail(
                session.player_id,
                item.SerializeToString(),
                item.main_item.item_id,
            )

        gt_pool = (info_row or {}).get("big_guarantee_pool_i_d", 0)
        rewards = []
        rewards_gt = []
        for i2 in res["Gacha"]["reward_pool"]["datas"]:
            if i2["i_d"] in pools:
                for i3 in i2["items"]:
                    rewards.append(i3["item_i_d"])
            if i2["i_d"] == gt_pool:
                for i3 in i2["items"]:
                    rewards_gt.append(i3["item_i_d"])
        if not rewards:
            rsp.status = StatusCode.StatusCode_CFG_NOT_FOUND
            session.send(MsgId.GachaRsp, rsp, packet_id)
            return
        for _ in range(10):
            if rewards_gt and gt + 1 >= _gt_cap:
                r = random.choice(rewards_gt)
                gt = 0
            else:
                r = random.choice(rewards)
                gt += 1
            if (
                not Config.SKIP_QUESTS
                and req.gacha_id == 2000
                and req.is_single
                and db.get_total_gacha_num(session.player_id, 2000) == 0
            ):
                r = 102001
            c = False
            for i in res["Character"]["character"]["datas"]:
                if i["i_d"] == r:
                    item = rsp.items.add()
                    dup = item_mgr.grant_character(
                        session.player_id, r, item, pack_notice=rsp1
                    )
                    if not dup:
                        extra = ItemDetail()
                        make_item(107, 500, session.player_id, extra)
                        item.extras.add().CopyFrom(extra.main_item)
                        item_mgr.grant_items(
                            session.player_id,
                            [(107, 500)],
                            pack_notice=rsp1,
                            session=session,
                        )
                        for i2 in res["Item"]["item"]["datas"]:
                            if i2["i_d"] == item.main_item.item_id:
                                item.extra_quality = i2.get("quality", 0)
                                break
                        rsp1.items.add().CopyFrom(item)
                    else:
                        # 已拥有：照出角色卡，转化所得放 transformed_item
                        gift = self._owned_card(session, r, item)
                        rsp1.items.add().CopyFrom(gift)
                    c = True
                    break
            if not c:
                item_mgr.grant_single_item(
                    session.player_id,
                    r,
                    num=1,
                    rsp_items=rsp.items,
                    pack_notice=rsp1,
                )
            db.add_gacha_record(session.player_id, req.gacha_id, r)
            if req.is_single:
                break
        db.set_gacha_guarantee(session.player_id, req.gacha_id, gt)

        if gt_pool:
            rsp.info.guarantee = max(0, _gt_cap - gt)
        session.send(MsgId.GachaRsp, rsp, packet_id)
        session.send(MsgId.PackNotice, rsp1, 0)
        achieve_track.report(session, "gacha", amount=1 if req.is_single else 10)
