# -*- coding: utf-8 -*-
r"""pcapng -> TCP 重组 -> 拆 PacketHead -> snappy 解压 -> 按 msg_id 落盘

用法（必须用 of-ps 的 venv，里面装了 python-snappy）：
    <准备 of-ps 依赖的 python> parse_pcap.py <pcapng> <输出目录>

framing（见 of-ps network/game_session.py:168）：
    [u16 LE hlen][PacketHead protobuf (hlen 字节)][body (head.body_len 字节)]
    head.flag == 1 时 body 是 Raw Snappy 压缩
"""
import os
import struct
import sys
from collections import defaultdict

sys.path.insert(0, os.environ.get("OFPS_DIR") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "server", "of-ps"))
from proto.net_pb2 import PacketHead  # noqa: E402
try:
    import snappy  # python-snappy
except Exception:
    snappy = None


def _snappy_raw_decompress(src):
    """Raw Snappy（无 stream 头）纯 python 解码，格式见 Snappy 官方 format_description.txt"""
    n = len(src)
    i = 0
    # 未压缩长度 varint
    shift = 0
    ulen = 0
    while i < n:
        b = src[i]; i += 1
        ulen |= (b & 0x7F) << shift
        if not (b & 0x80):
            break
        shift += 7
    out = bytearray()
    while i < n:
        tag = src[i]; i += 1
        t = tag & 3
        if t == 0:  # literal
            ln = tag >> 2
            if ln < 60:
                ln += 1
            else:
                extra = ln - 59
                ln = int.from_bytes(src[i:i + extra], "little") + 1
                i += extra
            out += src[i:i + ln]; i += ln
        else:
            if t == 1:
                ln = 4 + ((tag >> 2) & 7)
                off = ((tag >> 5) << 8) | src[i]; i += 1
            elif t == 2:
                ln = (tag >> 2) + 1
                off = int.from_bytes(src[i:i + 2], "little"); i += 2
            else:
                ln = (tag >> 2) + 1
                off = int.from_bytes(src[i:i + 4], "little"); i += 4
            start = len(out) - off
            for k in range(ln):
                out.append(out[start + k])
    return bytes(out)


def read_pcapng(path):
    """产出 (ts, src, dst, sport, dport, seq, flags, payload) 的生成器。"""
    with open(path, "rb") as f:
        data = f.read()
    off = 0
    linktype = None
    n = len(data)
    while off + 12 <= n:
        btype, blen = struct.unpack_from("<II", data, off)
        if blen < 12 or off + blen > n:
            break
        body = data[off + 8:off + blen - 4]
        if btype == 1:  # IDB
            linktype = struct.unpack_from("<H", body, 0)[0]
        elif btype == 6:  # EPB
            # EPB: iface(4) ts_hi(4) ts_lo(4) caplen(4) origlen(4) packet...
            caplen = struct.unpack_from("<I", body, 12)[0]
            pkt = body[20:20 + caplen]
            yield from _decode_frames(pkt, linktype)
        off += blen


def _decode_frames(pkt, linktype):
    if linktype != 1:  # 只处理以太网
        return
    if len(pkt) < 14:
        return
    eth_type = struct.unpack_from(">H", pkt, 12)[0]
    p = 14
    while eth_type in (0x8100, 0x88A8) and len(pkt) >= p + 4:  # VLAN
        eth_type = struct.unpack_from(">H", pkt, p + 2)[0]
        p += 4
    if eth_type != 0x0800:
        return
    if len(pkt) < p + 20:
        return
    ihl = (pkt[p] & 0x0F) * 4
    if pkt[p] >> 4 != 4 or ihl < 20:
        return
    total_len = struct.unpack_from(">H", pkt, p + 2)[0]
    proto = pkt[p + 9]
    if proto != 6:
        return
    src = ".".join(str(b) for b in pkt[p + 12:p + 16])
    dst = ".".join(str(b) for b in pkt[p + 16:p + 20])
    t = p + ihl
    if len(pkt) < t + 20:
        return
    sport, dport = struct.unpack_from(">HH", pkt, t)
    seq = struct.unpack_from(">I", pkt, t + 4)[0]
    doff = (pkt[t + 12] >> 4) * 4
    flags = pkt[t + 13]
    payload = pkt[t + doff: p + total_len]
    yield (src, dst, sport, dport, seq, flags, payload)


def reassemble(packets):
    """按 (src,sport,dst,dport) 分方向，按 seq 拼流。返回 {(tuple): bytes}"""
    streams = defaultdict(dict)
    for src, dst, sport, dport, seq, flags, payload in packets:
        if not payload:
            continue
        key = (src, sport, dst, dport)
        streams[key][seq] = payload
    out = {}
    for key, chunks in streams.items():
        buf = bytearray()
        expect = None
        for seq in sorted(chunks):
            if expect is None:
                expect = seq
            if seq > expect:  # 缺包，跳过
                expect = seq
            chunk = chunks[seq]
            skip = expect - seq
            if skip < len(chunk):
                buf += chunk[skip:]
                expect = seq + len(chunk)
        out[key] = bytes(buf)
    return out


def split_frames(buf, stats):
    """按 [u16 hlen][head][body] 切。返回 [(msg_id, packet_id, flag, body)]"""
    msgs = []
    pos = 0
    n = len(buf)
    while pos + 2 <= n:
        hlen = struct.unpack_from(">H", buf, pos)[0]  # 大端！
        if hlen == 0 or hlen > 512:
            pos += 1
            continue
        hend = pos + 2 + hlen
        if hend > n:
            break
        head = PacketHead()
        try:
            head.ParseFromString(buf[pos + 2:hend])
        except Exception:
            pos += 1
            continue
        pend = hend + head.body_len
        if pend > n:
            break
        body = buf[hend:pend]
        if head.flag == 1:
            try:
                body = snappy.decompress_raw(body) if snappy else _snappy_raw_decompress(body)
            except Exception:
                stats["snappyfail"] += 1
        msgs.append((head.msg_id, head.packet_id, head.flag, body))
        pos = pend
    return msgs


def main():
    pcap = sys.argv[1]
    outdir = sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    packets = list(read_pcapng(pcap))
    print(f"包数 {len(packets)}")
    streams = reassemble(packets)
    print(f"TCP 流 {len(streams)}")
    stats = defaultdict(int)
    ids = defaultdict(int)
    idx = defaultdict(int)
    for key, buf in streams.items():
        src, sport, dst, dport = key
        msgs = split_frames(buf, stats)
        if not msgs:
            continue
        for msg_id, pid, flag, body in msgs:
            ids[msg_id] += 1
            idx[msg_id] += 1
            d = os.path.join(outdir, f"{msg_id:05d}")
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, f"{idx[msg_id]:04d}_pid{pid}.bin"), "wb") as f:
                f.write(body)
    print(f"消息总数 {sum(ids.values())}，消息类型 {len(ids)}")
    print("snappy 缺失", stats["nosnappy"], "解压失败", stats["snappyfail"])
    top = sorted(ids.items(), key=lambda x: -x[1])[:25]
    print("Top 消息 id:", top)


if __name__ == "__main__":
    main()
