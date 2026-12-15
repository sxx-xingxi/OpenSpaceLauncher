from network.packet_handler import PacketHandler, packet_handler
from network.msg_id import MsgId


from proto.net_pb2 import (
    OutFitDyeSaveReq,
    OutFitDyeSaveRsp,
    ItemDetail,
    PackNotice,
    StatusCode,
)

import utils.db as db
from utils.res_loader import res
from utils import item_mgr


@packet_handler(MsgId.OutFitDyeSaveReq)
class Handler(PacketHandler):
    def handle(self, session, data: bytes, packet_id: int):
        req = OutFitDyeSaveReq()
        req.ParseFromString(data)

        rsp = OutFitDyeSaveRsp()
        pack = None

        # 官服保存染色结果不收费（星晞 2026-11-30 反馈：官服点保存不扣星石）。
        # 只有染剂在 OutfitDye(染色) 那一步扣，见 Fashion_DyeStuff_Num。
        rsp.status = StatusCode.StatusCode_OK

        if req.is_save_dye_result:
            blob = db.get_item_detail(session.player_id, req.outfit_id)
            if not blob:
                # 2026-12-03：原来直接 ParseFromString(None) 会抛 TypeError，
                # 客户端只看到没反应。缺件就回配置错误，让它走提示而不是干等。
                rsp.status = StatusCode.StatusCode_CFG_NOT_FOUND
                session.send(MsgId.OutFitDyeSaveRsp, rsp, packet_id)
                return

            outfit = ItemDetail()
            outfit.ParseFromString(blob)

            color = session.color_data[2]          # 一直是 PosColor，不会 None
            scheme_index = req.scheme_index
            schemes = outfit.main_item.outfit.dye_schemes
            if scheme_index < 0 or scheme_index >= len(schemes):
                if len(schemes) == 0:
                    schemes.add()                  # 衣柜没方案时补一个空方案
                scheme_index = 0

            rsp.scheme_index = scheme_index
            rsp.pos_color.CopyFrom(color)
            rsp.is_save_dye_result = True

            scheme = schemes[scheme_index]
            find = False
            for c in scheme.colors:
                if c.pos == req.pos:
                    c.red = color.red
                    c.green = color.green
                    c.blue = color.blue
                    find = True
                    break
            if not find:
                c = scheme.colors.add()
                c.CopyFrom(color)
                c.pos = req.pos

            db.set_item_detail(session.player_id, outfit.SerializeToString(), req.outfit_id)
            rsp.items.add().CopyFrom(outfit)
            pack = PackNotice()
            pack.items.add().CopyFrom(outfit)

        session.send(MsgId.OutFitDyeSaveRsp, rsp, packet_id)
        if pack is not None:
            session.send(MsgId.PackNotice, pack, 0)
