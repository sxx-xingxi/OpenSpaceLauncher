# -*- coding: utf-8 -*-
"""peinfo.py —— 纯标准库 PE 解析：导出表 / 导入表 / 节表。
用法: python peinfo.py <dll或exe> [--imports] [--exports]
"""
import struct, sys, os

def read_pe(path):
    d = open(path, "rb").read()
    if d[:2] != b"MZ":
        raise SystemExit("不是 PE 文件")
    e_lfanew = struct.unpack_from("<I", d, 0x3C)[0]
    assert d[e_lfanew:e_lfanew+4] == b"PE\0\0", "PE 签名不对"
    coff = e_lfanew + 4
    machine, nsec, _, _, _, opt_size, chars = struct.unpack_from("<HHIIIHH", d, coff)
    opt = coff + 20
    magic = struct.unpack_from("<H", d, opt)[0]
    pe32p = magic == 0x20B
    # 数据目录偏移：PE32+ 从 opt+112 开始
    dd_off = opt + (112 if pe32p else 96)
    num_dd = struct.unpack_from("<I", d, dd_off - 4)[0]
    dirs = []
    for i in range(min(num_dd, 16)):
        rva, size = struct.unpack_from("<II", d, dd_off + i * 8)
        dirs.append((rva, size))
    # 节表
    sec_off = opt + opt_size
    secs = []
    for i in range(nsec):
        o = sec_off + i * 40
        name = d[o:o+8].rstrip(b"\0").decode("latin1")
        vsize, vaddr, rsize, raddr = struct.unpack_from("<IIII", d, o + 8)
        secs.append(dict(name=name, vaddr=vaddr, vsize=vsize, raddr=raddr, rsize=rsize))
    return dict(data=d, machine=machine, pe32p=pe32p, dirs=dirs, secs=secs, chars=chars)

def rva2off(pe, rva):
    for s in pe["secs"]:
        if s["vaddr"] <= rva < s["vaddr"] + max(s["vsize"], s["rsize"]):
            return s["raddr"] + (rva - s["vaddr"])
    return None

def cstr(d, off):
    if off is None or off < 0 or off >= len(d):
        return None
    end = d.find(b"\0", off)
    return d[off:end].decode("latin1", "replace")

def exports(pe):
    d = pe["data"]
    rva, size = pe["dirs"][0]
    if not rva:
        return []
    off = rva2off(pe, rva)
    if off is None:
        return []
    (flags, ts, maj, minr, name_rva, base, nfuncs, nnames,
     addr_funcs, addr_names, addr_ords) = struct.unpack_from("<IIHHIIIIIII", d, off)
    out = []
    names = {}
    for i in range(nnames):
        nrva = struct.unpack_from("<I", d, rva2off(pe, addr_names) + i * 4)[0]
        ordv = struct.unpack_from("<H", d, rva2off(pe, addr_ords) + i * 2)[0]
        names[ordv] = cstr(d, rva2off(pe, nrva))
    for i in range(nfuncs):
        frva = struct.unpack_from("<I", d, rva2off(pe, addr_funcs) + i * 4)[0]
        out.append(dict(ordinal=base + i, name=names.get(i), rva=frva,
                        forwarder=cstr(d, rva2off(pe, frva)) if frva and rva2off(pe, frva) else None))
    return out

def imports(pe):
    d = pe["data"]
    rva, size = pe["dirs"][1]
    if not rva:
        return []
    off = rva2off(pe, rva)
    res = []
    idx = 0
    while True:
        o = off + idx * 20
        ilt, ts, fwd, name_rva, iat = struct.unpack_from("<IIIII", d, o)
        if name_rva == 0 and ilt == 0 and iat == 0:
            break
        dll = cstr(d, rva2off(pe, name_rva))
        funcs = []
        t = ilt or iat
        if t:
            toff = rva2off(pe, t)
            k = 0
            while True:
                v = struct.unpack_from("<Q" if pe["pe32p"] else "<I", d, toff + k * (8 if pe["pe32p"] else 4))[0]
                if v == 0:
                    break
                if v & (1 << (63 if pe["pe32p"] else 31)):
                    funcs.append(("ord", v & 0xFFFF))
                else:
                    fo = rva2off(pe, (v & 0x7FFFFFFF) + 2)
                    funcs.append(("name", cstr(d, fo)))
                k += 1
        res.append(dict(dll=dll, funcs=funcs))
        idx += 1
    return res

def main():
    path = sys.argv[1]
    pe = read_pe(path)
    print(f"文件: {os.path.basename(path)}  大小 {len(pe['data']):,} 字节")
    print(f"架构: {'x64' if pe['machine']==0x8664 else hex(pe['machine'])}   PE32+={pe['pe32p']}")
    print("节:", ", ".join(s["name"] for s in pe["secs"]))
    ex = exports(pe)
    named = [e for e in ex if e["name"]]
    print(f"\n导出表: 共 {len(ex)} 项，具名 {len(named)} 项")
    for e in named[:60]:
        print("   ", e["name"], "->", e["forwarder"] or "")
    if len(named) > 60:
        print(f"    …还有 {len(named)-60} 项")
    im = imports(pe)
    print(f"\n导入表: {len(im)} 个 DLL")
    for m in im:
        print(f"   {m['dll']}  ({len(m['funcs'])} 个函数)")
    interesting = [m["dll"] for m in im if m["dll"] and any(k in m["dll"].lower() for k in ("sdk", "tap", "login", "zf"))]
    if interesting:
        print("\n与渠道/登录相关:", interesting)

if __name__ == "__main__":
    main()
