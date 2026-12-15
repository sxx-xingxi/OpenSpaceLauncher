from network.msg_id import MsgId
import logging
import os
import time

from proto.net_pb2 import (
    FireworksStartNotice,
    StatusCode,
    PackNotice,
    FireworksStartNotice,
    ServerSceneSyncDataNotice,
    SceneActionType,
    PlayerOfflineRsp,
    DungeonEnterRsp,
    ChangeSceneChannelRsp,
    SceneDataNotice,
    PlayerOfflineReason,
    EBagItemTag,
)

from utils.res_loader import res
from server.scene_data import get_session
import server.scene_data as scene_data
import server.notice_sync as notice_sync
import utils.db as db
from utils.pb_create import make_item
from utils.pb_create import make_SceneDataNotice
from utils import fireworks as fireworks_state
from network.remote_link import get_connected_servers

logger = logging.getLogger(__name__)


def cmd_exec(cmd: str):
    cmds = cmd.split(" ")
    cmds[:] = [s for s in cmds if s != ""]
    match cmds[0]:
        case "give":  # give player_id/all item_id [num]
            give(cmds)
        case "clock":
            clock(cmds)  # clock YYYY-MM-DD | clock 0
        case "firework":
            firework(cmds)  # firework id [dur_time] [start_time]
        case "time":
            # 时间设置为0无效
            set_time(cmds)  # time 1-86400
        case "tp":  # 常规地图
            changeScenechannel(cmds)  # tp player_id/all scene_id [channel_id]
        case "tpd":  # 秘境
            DungeonEnter(cmds)  # tpd player_id/all dungeon_id
        case "kick":
            kick(cmds)  # kick player_id/all
        case "link":
            link(cmds)
        case "players":
            players(cmds)
        case "save":
            db.save()
        case _:
            logger.warning("Unknow command.")


def clock(cmds):
    """clock 2026-08-20 / clock 0

    家园舞台（樱花季、圣诞、万圣……）是客户端按 Scene.json 里 scene_theme 的
    opening_time / closing_time 日期窗口挑的，客户端认的"现在"由服务端在登录时
    通过 PlayerTimeOffsetNotice(1352) 下发。这个指令就是改那个日期。
    只影响客户端认知的时间，不动系统时钟；改完要回标题重登才生效。
    """
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "clock.txt")
    if len(cmds) != 2:
        logger.warning("clock YYYY-MM-DD | clock 0")
        return
    value = cmds[1].strip()
    if value in ("0", "now", "off"):
        io_value = "0"
    else:
        try:
            time.strptime(value[:10], "%Y-%m-%d")
        except ValueError:
            logger.warning("日期格式应为 YYYY-MM-DD，例如 clock 2026-08-20")
            return
        io_value = value
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(io_value)
    except OSError as e:
        logger.warning("写 clock.txt 失败：%s", e)
        return
    logger.info("clock -> %s（回标题重登生效；clock 0 恢复真实时间）", io_value)
    try:
        from handlers.PlayerMainData import _send_time_offset
        for session in get_session():
            _send_time_offset(session)
    except Exception as e:
        logger.warning("推送时间偏移失败（重登仍会生效）：%s", e)


def link(cmds):
    logger.info(str(get_connected_servers()))


def players(cmds):
    for player in get_session():
        logger.info(f"{player.player_name}({player.player_id})")


def give(cmds: list):
    match = False
    target_session = []
    if len(cmds) < 3:
        logger.warning("give player_id/all item_id/all [num]")
        return
    else:
        cmds = list(map(lambda x: int(x) if x.lstrip("+-").isdigit() else x, cmds))
    for session in get_session():
        if cmds[1] == "all":
            target_session.append(session)
            match = True
        else:
            if session.player_id == cmds[1]:
                target_session.append(session)
                match = True
                break
    if not match:
        logger.warning("No matching players found.")
        return
    for session in target_session:
        chrs = []
        for i in res["Character"]["character"]["datas"]:
            chrs.append(i["i_d"])
        if cmds[2] == "all":
            items = make_item(0, 0, session.player_id, None, True)
            for tmp in items:
                if tmp.main_item.item_id in chrs:
                    db.add_character(
                        session.player_id,
                        tmp.main_item.item_id,
                        tmp.main_item.character,
                    )
                else:
                    if tmp.main_item.item_tag not in [
                        EBagItemTag.EBagItemTag_Weapon,
                        EBagItemTag.EBagItemTag_Armor,
                        EBagItemTag.EBagItemTag_Poster,
                        EBagItemTag.EBagItemTag_Pet,
                    ]:
                        item_b = db.get_item_detail(
                            session.player_id, tmp.main_item.item_id
                        )
                        if item_b:
                            tmp.ParseFromString(item_b)
                        if tmp.main_item.item_tag != EBagItemTag.EBagItemTag_Fashion:
                            tmp.main_item.base_item.num += (
                                1 if len(cmds) < 4 else cmds[3]
                            )
                        db.set_item_detail(
                            session.player_id,
                            tmp.SerializeToString(),
                            tmp.main_item.item_id,
                        )
                    else:
                        match tmp.main_item.item_tag:
                            case EBagItemTag.EBagItemTag_Weapon:
                                instance_id = tmp.main_item.weapon.instance_id
                            case EBagItemTag.EBagItemTag_Armor:
                                instance_id = tmp.main_item.armor.instance_id
                            case EBagItemTag.EBagItemTag_Poster:
                                instance_id = tmp.main_item.poster.instance_id
                            case EBagItemTag.EBagItemTag_Pet:
                                instance_id = tmp.main_item.pet.instance_id
                        db.set_item_detail(
                            session.player_id,
                            tmp.SerializeToString(),
                            0,
                            instance_id,
                        )
            items_by_tag = {}
            for item in items:
                item_tag = item.main_item.item_tag
                if item_tag not in items_by_tag:
                    items_by_tag[item_tag] = []
                items_by_tag[item_tag].append(item)
            for item_tag, items_in_tag in items_by_tag.items():
                rsp = PackNotice()
                rsp.status = StatusCode.StatusCode_OK
                for item in items_in_tag:
                    item = rsp.items.add().CopyFrom(item)
                session.send(
                    MsgId.PackNotice, rsp, 0
                )  # 按物品类型分组发送items物品数据
        else:
            for i in res["Item"]["item"]["datas"]:
                if i["i_d"] == cmds[2]:
                    rsp = PackNotice()
                    rsp.status = StatusCode.StatusCode_OK
                    tmp = rsp.items.add()
                    make_item(i["i_d"], 0, session.player_id, tmp)
                    if i["i_d"] in chrs:
                        db.add_character(
                            session.player_id,
                            tmp.main_item.item_id,
                            tmp.main_item.character,
                        )
                    else:
                        if tmp.main_item.item_tag not in [
                            EBagItemTag.EBagItemTag_Weapon,
                            EBagItemTag.EBagItemTag_Armor,
                            EBagItemTag.EBagItemTag_Poster,
                            EBagItemTag.EBagItemTag_Pet,
                        ]:
                            item_b = db.get_item_detail(session.player_id, i["i_d"])
                            if item_b:
                                tmp.ParseFromString(item_b)
                            tmp.main_item.base_item.num += (
                                1 if len(cmds) < 4 else cmds[3]
                            )
                            db.set_item_detail(
                                session.player_id, tmp.SerializeToString(), i["i_d"]
                            )
                        else:
                            match tmp.main_item.item_tag:
                                case EBagItemTag.EBagItemTag_Weapon:
                                    instance_id = tmp.main_item.weapon.instance_id
                                case EBagItemTag.EBagItemTag_Armor:
                                    instance_id = tmp.main_item.armor.instance_id
                                case EBagItemTag.EBagItemTag_Poster:
                                    instance_id = tmp.main_item.poster.instance_id
                                case EBagItemTag.EBagItemTag_Pet:
                                    instance_id = tmp.main_item.pet.instance_id
                            db.set_item_detail(
                                session.player_id,
                                tmp.SerializeToString(),
                                0,
                                instance_id,
                            )
                    session.send(MsgId.PackNotice, rsp, 0)
                    break


def firework(cmds):
    if not 2 <= len(cmds) <= 4:
        logger.warning("firework id [dur_time] [start_time]")
        return
    cmds = list(map(lambda x: int(x) if x.lstrip("+-").isdigit() else x, cmds))
    rsp = FireworksStartNotice()
    rsp.status = StatusCode.StatusCode_OK

    fireworks_info = rsp.fireworks_info
    fireworks_info.fireworks_id = cmds[1]
    fireworks_info.fireworks_duration_time = 900
    fireworks_info.fireworks_start_time = int(time.time())
    if len(cmds) == 3:
        fireworks_info.fireworks_duration_time = cmds[2]
        fireworks_info.fireworks_start_time = int(time.time())
    if len(cmds) == 4:
        fireworks_info.fireworks_duration_time = cmds[2]
        fireworks_info.fireworks_start_time = cmds[3]
    # 只发通知客户端不会播：还要把状态写进场景数据（见 make_SceneDataNotice）。
    scenes = {s.scene_id for s in get_session()}
    if int(cmds[1]) <= 0:
        for sid in scenes:
            fireworks_state.clear(sid)
        logger.info("[FW] 已清空烟花状态 scenes=%s", sorted(scenes))
        return
    for sid in scenes:
        fireworks_state.set_firework(
            sid,
            fireworks_info.fireworks_id,
            fireworks_info.fireworks_duration_time,
            fireworks_info.fireworks_start_time,
        )
    logger.info(
        "[FW] 烟花 id=%s 时长=%ss scenes=%s",
        fireworks_info.fireworks_id,
        fireworks_info.fireworks_duration_time,
        sorted(scenes),
    )
    for session in get_session():
        session.send(MsgId.FireworksStartNotice, rsp, 0)


def set_time(cmds):
    if not len(cmds) == 2:
        logger.warning("time 1-86400")
        return
    seconds = int(cmds[1])
    if not 1 <= seconds <= 86400:
        logger.warning("time 1-86400")
        return
    notice_sync.set_time_of_day(seconds)
    logger.info("Game time set to %s seconds", seconds)


def changeScenechannel(cmds):
    match = False
    target_session = []
    if len(cmds) < 3:
        logger.warning("tp player_id/all scene_id [channel_id]")
        return
    else:
        cmds = list(map(lambda x: int(x) if x.lstrip("+-").isdigit() else x, cmds))
    for session in get_session():
        if cmds[1] == "all":
            target_session.append(session)
            match = True
        else:
            if session.player_id == cmds[1]:
                target_session.append(session)
                match = True
                break
    if not match:
        logger.warning("No matching players found.")
        return

    rsp = ChangeSceneChannelRsp()
    rsp.status = StatusCode.StatusCode_OK
    rsp.scene_id = cmds[2]
    if len(cmds) > 3:
        rsp.channel_label = cmds[3]
    else:
        rsp.channel_label = 0

    for session in target_session:
        session.send(MsgId.ChangeSceneChannelRsp, rsp, 0)

        notice = ServerSceneSyncDataNotice()
        notice.status = StatusCode.StatusCode_OK
        d = notice.data.add()
        d.player_id = session.player_id
        sd = d.server_data.add()
        sd.action_type = SceneActionType.SceneActionType_LEAVE
        scene_data.up_scene_action(session.scene_id, session.channel_id, notice)

        rsp = SceneDataNotice()
        rsp.CopyFrom(make_SceneDataNotice(session))
        session.send(MsgId.SceneDataNotice, rsp, 0)

        notice = ServerSceneSyncDataNotice()
        notice.status = StatusCode.StatusCode_OK
        d = notice.data.add()
        d.player_id = session.player_id
        sd = d.server_data.add()
        sd.action_type = SceneActionType.SceneActionType_ENTER
        sd.player.CopyFrom(session.scene_player)
        scene_data.up_scene_action(session.scene_id, session.channel_id, notice)


def DungeonEnter(cmds):
    match = False
    target_session = []
    if len(cmds) < 3:
        logger.warning("tpd player_id/all dungeon_id")
        return
    else:
        cmds = list(map(lambda x: int(x) if x.lstrip("+-").isdigit() else x, cmds))
    for session in get_session():
        if cmds[1] == "all":
            target_session.append(session)
            match = True
        else:
            if session.player_id == cmds[1]:
                target_session.append(session)
                match = True
                break
    if not match:
        logger.warning("No matching players found.")
        return

    for session in target_session:
        rsp = DungeonEnterRsp()
        rsp.status = StatusCode.StatusCode_OK
        rsp.team.CopyFrom(session.scene_player.team)
        rsp.dungeon_data.dungeon_id = cmds[2]
        rsp.dungeon_data.enter_times = 1
        rsp.dungeon_data.char1 = session.scene_player.team.char1.char_id
        rsp.dungeon_data.char2 = session.scene_player.team.char2.char_id
        rsp.dungeon_data.char3 = session.scene_player.team.char3.char_id
        rsp.dungeon_data.last_enter_time = int(time.time())
        session.send(MsgId.DungeonEnterRsp, rsp, 0)


def kick(cmds: list):
    match = False
    target_session = []
    if len(cmds) < 2:
        logger.warning("kick player_id/all")
        return
    else:
        cmds = list(map(lambda x: int(x) if x.lstrip("+-").isdigit() else x, cmds))
    for session in get_session():
        if cmds[1] == "all":
            target_session.append(session)
            match = True
        else:
            if session.player_id == cmds[1]:
                target_session.append(session)
                match = True
                break
    if not match:
        logger.warning("No matching players found.")
        return
    for session in target_session:
        rsp = PlayerOfflineRsp()
        rsp.status = StatusCode.StatusCode_OK
        rsp.reason = PlayerOfflineReason.PlayerOfflineReason_KICK
        session.send(MsgId.PlayerOfflineRsp, rsp, 0)
        # session.close() # 不能主动断开连接,不然客户端会先提示重连
