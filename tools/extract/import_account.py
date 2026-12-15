#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
import_account.py —— 把抓包得到的账号数据导入 of-ps 数据库（C 段转换层）

用法（脚本会切到 of-ps 目录，让 Config.DB_PATH 落在 of-ps 下）：
    cd server/of-ps
    ./.venv/Scripts/python.exe ../../tools/extract/import_account.py \
        --json-dir <抓包解码得到的账号 JSON 目录> \
        --player-id <玩家 uid>

数据来源（--json-dir 下的抓包解码结果）：
    01006_PlayerMainDataRsp  → players 行 + characters 表
    01400_PackNotice         → items 表（背包，含家具/消耗品等）
    01402_GetWeaponRsp       → items_s 表（武器）
    01404_GetArmorRsp        → items_s 表（护甲）
    01416_GetAllCharacterEquipRsp → items_s 表（角色身上那批，和上面去重）
    01122_GetMailsRsp        → mail 表

设计原则：
    * 只写 of-ps 自己的库，不碰游戏目录
    * 幂等：先清掉该 player 的旧行再写
    * 解析用 proto.net_pb2 的对象，不用手搓字节

注意：--json-dir 与写入后的存档含个人账号数据，不要外传，也不要提交到仓库。
"""

import argparse
import glob
import json
import os
import pickle
import sys

# 让 import 能找到 of-ps 的包（仓库：server/of-ps；可用 OFPS_DIR 覆盖）
HERE = os.path.dirname(os.path.abspath(__file__))
OFPS = os.environ.get("OFPS_DIR") or os.path.abspath(os.path.join(HERE, "..", "..", "server", "of-ps"))
sys.path.insert(0, OFPS)


def jload(json_dir, msg_dir, name="*.json"):
    files = sorted(glob.glob(os.path.join(json_dir, msg_dir, name)))
    if not files:
        return None
    with open(files[0], "r", encoding="utf-8") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-dir", required=True)
    ap.add_argument("--player-id", type=int, required=True)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    os.chdir(OFPS)  # 关键：让 Config.DB_PATH="./player.db" 落在 of-ps 目录

    from proto.net_pb2 import (  # noqa: E402
        PlayerMainDataRsp,
        PackNotice,
        GetWeaponRsp,
        GetArmorRsp,
        GetAllCharacterEquipRsp,
        GetMailsRsp,
        ItemDetail,
    )
    import utils.db as db  # noqa: E402

    pid = args.player_id
    report = {}

    main_data = jload(args.json_dir, "01006_PlayerMainDataRsp")
    if not main_data:
        print("找不到 01006_PlayerMainDataRsp，先跑 decode_msgs.py")
        return 1

    rsp = PlayerMainDataRsp()
    # 抓包解码出来的是 proto3 JSON（字段名用 json_name），proto 的 json_format 能吃
    from google.protobuf import json_format

    json_format.ParseDict(main_data, rsp, ignore_unknown_fields=True)

    print(f"玩家: {rsp.player_name} id={pid} level={rsp.level} 角色={len(rsp.characters)}")

    # ---------- 1. players 行 ----------
    unlock = list(rsp.unlock_functions)
    team = (rsp.team.char1, rsp.team.char2, rsp.team.char3)

    if not args.dry_run:
        db.init()  # 建立连接 + CREATE TABLE IF NOT EXISTS
        # 直接用 SQL 覆盖：先删再插，避免 init_player 的默认值干扰
        db.db.execute("DELETE FROM players WHERE player_id=?", (pid,))
        db.db.execute(
            """INSERT INTO players(
                player_id, player_name, level, exp, sex, world_level, head,
                team_leader_badge, is_online, sign, guild_name, character_id,
                garden_like_num, register_time, create_time, region_name,
                client_log_server_token, server_time_zone, phone_background,
                birthday, is_hide_birthday, hide_value, account_type,
                unlock_functions, team, avatar_frame, pendant, pet_instance_id,
                last_login_time)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                pid, rsp.player_name, rsp.level, rsp.exp, rsp.sex, rsp.world_level,
                rsp.head, 0, 0, rsp.sign, "", rsp.team.char1,
                0, rsp.create_time, rsp.create_time, "cn_prod_main",
                "", 28800, rsp.phone_background,
                rsp.birthday, rsp.is_hide_birthday, 0, rsp.account_type,
                pickle.dumps(unlock), pickle.dumps(team),
                rsp.appearance.avatar_frame, rsp.appearance.pendant,
                rsp.pet_instance_id, 0,
            ),
        )
        report["players"] = 1

    # ---------- 2. characters ----------
    if not args.dry_run:
        db.db.execute("DELETE FROM characters WHERE player_id=?", (pid,))
        for c in rsp.characters:
            db.db.execute(
                "INSERT OR REPLACE INTO characters(player_id, character_id, character_blob) VALUES(?,?,?)",
                (pid, c.character_id, c.SerializeToString()),
            )
    report["characters"] = len(rsp.characters)

    # ---------- 3. 背包 items ----------
    pack = jload(args.json_dir, "01400_PackNotice")
    if pack:
        p = PackNotice()
        json_format.ParseDict(pack, p, ignore_unknown_fields=True)
        if not args.dry_run:
            db.db.execute("DELETE FROM items WHERE player_id=?", (pid,))
            for it in p.items:
                mid = it.main_item.item_id
                if not mid:
                    continue
                db.db.execute(
                    "INSERT OR REPLACE INTO items(player_id, item_id, item_detail_blob) VALUES(?,?,?)",
                    (pid, mid, it.SerializeToString()),
                )
        report["items"] = len(p.items)

    # ---------- 4. 装备（实例化道具） ----------
    equip_blobs = {}

    w = jload(args.json_dir, "01402_GetWeaponRsp")
    if w:
        wr = GetWeaponRsp()
        json_format.ParseDict(w, wr, ignore_unknown_fields=True)
        for wp in wr.weapons:
            d = ItemDetail()
            d.main_item.item_id = wp.weapon_id
            d.main_item.item_tag = 2  # EBagItemTag_Weapon
            d.main_item.weapon.CopyFrom(wp)
            equip_blobs[wp.instance_id] = d.SerializeToString()

    a = jload(args.json_dir, "01404_GetArmorRsp")
    if a:
        ar = GetArmorRsp()
        json_format.ParseDict(a, ar, ignore_unknown_fields=True)
        for am in ar.armors:
            d = ItemDetail()
            d.main_item.item_id = am.armor_id
            d.main_item.item_tag = 3  # EBagItemTag_Armor
            d.main_item.armor.CopyFrom(am)
            equip_blobs[am.instance_id] = d.SerializeToString()

    e = jload(args.json_dir, "01416_GetAllCharacterEquipRsp")
    if e:
        er = GetAllCharacterEquipRsp()
        json_format.ParseDict(e, er, ignore_unknown_fields=True)
        for it in er.items:
            inst = 0
            which = it.main_item.WhichOneof("item")
            if which == "weapon":
                inst = it.main_item.weapon.instance_id
            elif which == "armor":
                inst = it.main_item.armor.instance_id
            if inst:
                equip_blobs[inst] = it.SerializeToString()

    if not args.dry_run and equip_blobs:
        db.db.execute("DELETE FROM items_s WHERE player_id=?", (pid,))
        for inst, blob in equip_blobs.items():
            db.db.execute(
                "INSERT OR REPLACE INTO items_s(player_id, instance_id, item_detail_blob) VALUES(?,?,?)",
                (pid, inst, blob),
            )
    report["items_s"] = len(equip_blobs)

    # ---------- 5. 邮件 ----------
    m = jload(args.json_dir, "01122_GetMailsRsp")
    if m:
        mr = GetMailsRsp()
        json_format.ParseDict(m, mr, ignore_unknown_fields=True)
        if not args.dry_run:
            db.db.execute("DELETE FROM mail WHERE player_id=?", (pid,))
            for mail in mr.mails:
                db.db.execute(
                    "INSERT OR REPLACE INTO mail(player_id, mail_id, mail_blob) VALUES(?,?,?)",
                    (pid, mail.mail_id, mail.SerializeToString()),
                )
        report["mail"] = len(mr.mails)

    if not args.dry_run:
        db.save()  # 内存库落盘到 player.db

    print("导入完成:", report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
