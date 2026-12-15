# -*- coding: utf-8 -*-
"""便携版抓包工具入口：内部调用 parse_pcap / decode_msgs 的函数。"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _ofps_dir():
    """便携包：exe 同级 server\\；开发环境：仓库里的 server/of-ps（可用 OFPS_DIR 覆盖）。"""
    cands = []
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        cands += [os.path.join(exe_dir, "server"), exe_dir]
    cands.append(os.environ.get("OFPS_DIR") or "")
    cands.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "server", "of-ps"))
    for c in cands:
        c = os.path.abspath(c)
        if os.path.isdir(os.path.join(c, "proto")):
            return c
    return ""


OFPS = _ofps_dir()
if OFPS:
    sys.path.insert(0, OFPS)
