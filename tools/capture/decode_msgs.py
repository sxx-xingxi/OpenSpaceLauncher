# -*- coding: utf-8 -*-
"""把账号抓包的 raw/<msg_id>/*.bin 解码成 JSON（用 of-ps 的 net_pb2）

用法：of-ps\.venv\Scripts\python.exe decode_msgs.py <raw目录> <json目录> [msg_id...]
不给 msg_id 就全解。
"""
import json
import os
import sys

sys.path.insert(0, os.environ.get("OFPS_DIR") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "server", "of-ps"))
from google.protobuf.json_format import MessageToDict  # noqa: E402
import proto.net_pb2 as pb  # noqa: E402
try:
    from network.packet_factory import id_to_name  # noqa: E402
except Exception:
    # 便携版：没有 of-ps 的 handler 树，就用旁边那份 msg_id -> 类名 的对照表
    import json as _json
    _p = os.path.join(os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__)),
                      "msg_names.json")
    if not os.path.exists(_p):
        _p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "msg_names.json")
    if not os.path.exists(_p):
        _p = os.path.join(getattr(sys, "_MEIPASS", ""), "msg_names.json")
    with open(_p, encoding="utf-8") as _f:
        id_to_name = {int(k): v for k, v in _json.load(_f).items()}


def main():
    raw = sys.argv[1]
    out = sys.argv[2]
    only = {int(x) for x in sys.argv[3:]} if len(sys.argv) > 3 else None
    os.makedirs(out, exist_ok=True)
    ok = fail = 0
    for d in sorted(os.listdir(raw)):
        if not d.isdigit():
            continue
        mid = int(d)
        if only and mid not in only:
            continue
        name = id_to_name.get(mid)
        if not name:
            continue
        cls = getattr(pb, name, None)
        if cls is None:
            continue
        od = os.path.join(out, f"{mid:05d}_{name}")
        os.makedirs(od, exist_ok=True)
        for fn in sorted(os.listdir(os.path.join(raw, d))):
            p = os.path.join(raw, d, fn)
            try:
                msg = cls()
                msg.ParseFromString(open(p, "rb").read())
                js = MessageToDict(msg, preserving_proto_field_name=True,
                                   always_print_fields_with_no_presence=True)
                with open(os.path.join(od, fn.replace(".bin", ".json")), "w",
                          encoding="utf-8") as f:
                    json.dump(js, f, ensure_ascii=False, indent=1)
                ok += 1
            except Exception as e:
                fail += 1
                if fail <= 5:
                    print(f"[skip] {name} {fn}: {e}")
    print(f"解码成功 {ok} 失败 {fail}，输出 {out}")


if __name__ == "__main__":
    main()
