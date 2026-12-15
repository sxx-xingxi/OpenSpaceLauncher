# -*- coding: utf-8 -*-
"""Minimal UnityFS reader: LZ4/LZ4HC + LZMA + raw. Stdlib only."""
import struct, lzma, sys

def lz4_block(src, out_size):
    dst = bytearray()
    i = 0
    n = len(src)
    while i < n:
        token = src[i]; i += 1
        lit = token >> 4
        if lit == 15:
            while True:
                b = src[i]; i += 1
                lit += b
                if b != 255: break
        dst += src[i:i+lit]; i += lit
        if i >= n: break
        off = src[i] | (src[i+1] << 8); i += 2
        ml = token & 0x0F
        if ml == 15:
            while True:
                b = src[i]; i += 1
                ml += b
                if b != 255: break
        ml += 4
        start = len(dst) - off
        for k in range(ml):
            dst.append(dst[start + k])
    return bytes(dst[:out_size]) if out_size else bytes(dst)

def _str(buf, p):
    q = buf.index(b'\x00', p)
    return buf[p:q].decode('utf8', 'replace'), q + 1

class Bundle:
    def __init__(self, path):
        self.path = path
        with open(path, 'rb') as f:
            self.raw = f.read()
        b = self.raw
        assert b[:8] == b'UnityFS\x00', b[:8]
        p = 8
        self.version = struct.unpack('>I', b[p:p+4])[0]; p += 4
        self.unity_ver, p = _str(b, p)
        self.unity_rev, p = _str(b, p)
        self.size = struct.unpack('>q', b[p:p+8])[0]; p += 8
        self.cinfo_size = struct.unpack('>I', b[p:p+4])[0]; p += 4
        self.uinfo_size = struct.unpack('>I', b[p:p+4])[0]; p += 4
        self.flags = struct.unpack('>I', b[p:p+4])[0]; p += 4
        comp = self.flags & 0x3F
        self.comp = comp
        at_end = bool(self.flags & 0x80)
        # 0x200: blocksInfo 前与数据块前都按 16 字节对齐
        if self.flags & 0x200:
            p = (p + 15) & ~15
        start = (len(b) - self.cinfo_size) if at_end else p
        info = b[start:start+self.cinfo_size]
        if comp == 1:
            props = info[:5]
            data = info[5:]
            filt = [{'id': lzma.FILTER_LZMA1, 'dict_size': struct.unpack('<I', props[1:5])[0]}]
            info = lzma.decompress(data, format=lzma.FORMAT_RAW, filters=filt)
        elif comp in (2, 3):
            info = lz4_block(info, self.uinfo_size)
        # 解压后的 blocksInfo 前 16 字节是 hash，跳过
        if len(info) >= 16 and info[:16] == b'\x00' * 16:
            info = info[16:]
        self.blocks = []
        self.nodes = []
        q = 0
        bcount = struct.unpack('>i', info[q:q+4])[0]; q += 4
        for _ in range(bcount):
            u, c, fl = struct.unpack('>IIH', info[q:q+10]); q += 10
            self.blocks.append((u, c, fl))
        ncount = struct.unpack('>i', info[q:q+4])[0]; q += 4
        for _ in range(ncount):
            off, sz, fl = struct.unpack('>qqI', info[q:q+20]); q += 20
            name, q = _str(info, q)
            self.nodes.append((off, sz, fl, name))
        ds = start + self.cinfo_size  # start 已对齐；cinfo 长度按原值
        if self.flags & 0x200:          # BlockInfoNeedPaddingAtStart: 数据块按 16 字节对齐
            ds = (ds + 15) & ~15
        self.data_start = ds

    def full_data(self):
        """把所有 block 解压拼接成完整数据区（缓存）。"""
        if getattr(self, '_full', None) is None:
            out = bytearray()
            pos = self.data_start
            for u, c, fl in self.blocks:
                chunk = self.raw[pos:pos + c]; pos += c
                t = fl & 0x3F
                if t == 1:
                    props = chunk[:5]
                    filt = [{'id': lzma.FILTER_LZMA1,
                             'dict_size': struct.unpack('<I', props[1:5])[0]}]
                    dec = lzma.decompress(chunk[5:], format=lzma.FORMAT_RAW, filters=filt)
                elif t in (2, 3):
                    dec = lz4_block(chunk, u)
                else:
                    dec = chunk
                out += dec
            self._full = bytes(out)
        return self._full

    def read_node(self, idx):
        off, sz, fl, name = self.nodes[idx]
        return self.full_data()[off:off + sz]

if __name__ == '__main__':
    p = sys.argv[1]
    bd = Bundle(p)
    print('ver', bd.unity_ver, 'flags', hex(bd.flags), 'comp', bd.comp, 'blocks', len(bd.blocks), 'nodes', len(bd.nodes))
    for off, sz, fl, name in bd.nodes[:20]:
        print(f'  {sz:>10}  {name}')
