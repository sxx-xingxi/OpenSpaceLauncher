from network.packet_handler import PacketHandler, packet_handler
from network.msg_id import MsgId

from proto.net_pb2 import (
    CharacterGatherWeaponUpdateReq,
    CharacterGatherWeaponUpdateRsp,
    StatusCode,
    Character,
    ServerSceneSyncDataNotice,
    SceneActionType,
    OutfitPresetUpdateNotice,
)

import utils.db as db
from server.scene_data import up_scene_action


@packet_handler(MsgId.CharacterGatherWeaponUpdateReq)
class Handler(PacketHandler):
    def handle(self, session, data: bytes, packet_id: int):
        req = CharacterGatherWeaponUpdateReq()
        req.ParseFromString(data)

        character_id = req.character_id
        weapon_id = req.weapon_id

        character_data = db.get_characters(session.player_id, character_id)
        if not character_data:
            rsp = CharacterGatherWeaponUpdateRsp()
            rsp.status = StatusCode.StatusCode_FAIL
            session.send(MsgId.CharacterGatherWeaponUpdateRsp, rsp, packet_id)
            return

        character = Character()
        character.ParseFromString(character_data[0])
        character.gather_weapon = weapon_id

        db.set_character(session.player_id, character_id, character.SerializeToString())

        # 场景同步
        team = db.get_players_info(session.player_id, "team")[0]
        if character_id in team:
            # 按实际站位找槽位，别写死 char1（装的不是队首角色时原来会改错人）
            for _field in ("char1", "char2", "char3"):
                _slot = getattr(session.scene_player.team, _field)
                if _slot.char_id == character_id:
                    _slot.gather_weapon = weapon_id
                    break

            sy = ServerSceneSyncDataNotice()
            sy.status = StatusCode.StatusCode_OK

            data = sy.data.add()
            data.player_id = session.player_id
            tmp = data.server_data.add()
            tmp.action_type = (
                SceneActionType.SceneActionType_UPDATE_EQUIP
            )  # 使用装备更新枚举
            tmp.player.CopyFrom(session.scene_player)

            up_scene_action(session.scene_id, session.channel_id, sy)

        rsp = CharacterGatherWeaponUpdateRsp()
        rsp.status = StatusCode.StatusCode_OK

        session.send(
            MsgId.CharacterGatherWeaponUpdateRsp, rsp, packet_id
        )  # 1955 1956 采集武器更新

        # 回推改完的角色数据：客户端靠它刷新界面，否则要关掉界面再开才看得到
        notice = OutfitPresetUpdateNotice(status=StatusCode.StatusCode_OK)
        notice.chars.add().CopyFrom(character)
        session.send(MsgId.OutfitPresetUpdateNotice, notice, 0)  # 1650
