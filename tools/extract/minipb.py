# -*- coding: utf-8 -*-
"""minipb —— 纯标准库的最小 protobuf 解析/解码器（proto3 子集）

用途：把 cfg.proto 编译成字段表，再把 *.bytes(wire format) 解成 dict/list。
不支持：oneof、map、group、proto2 的 group/default 值、服务定义。
（oneof 字段按普通字段处理，够读配置表用。）
"""

import re
import struct

SCALAR = {
    'double': ('f64', 1), 'float': ('f32', 5),
    'int32': ('varint', 0), 'int64': ('varint', 0),
    'uint32': ('varint', 0), 'uint64': ('varint', 0),
    'sint32': ('varint', 0), 'sint64': ('varint', 0),
    'bool': ('varint', 0),
    'fixed32': ('u32', 5), 'sfixed32': ('i32', 5), 'fixed64': ('u64', 1),
    'sfixed64': ('i64', 1),
    'string': ('len', 2), 'bytes': ('len', 2),
}


def strip_comments(text):
    text = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
    text = re.sub(r'//[^\n]*', '', text)
    return text


class Field(object):
    __slots__ = ('name', 'number', 'type', 'repeated', 'nested')

    def __init__(self, name, number, type_, repeated):
        self.name = name
        self.number = number
        self.type = type_
        self.repeated = repeated
        self.nested = False

    def __repr__(self):
        return '<F %d %s %s%s>' % (self.number, self.name, self.type,
                                   '[]' if self.repeated else '')


def parse_proto(text):
    """返回 messages: {全名: {字段号: Field}}, 也登记短名（无歧义时）。"""
    text = strip_comments(text)
    messages = {}
    stack = []          # [(全名, {num: Field})]
    tokens = re.finditer(r'[{};=]|[^\s{};=]+', text)
    buf = []

    def full(name):
        return '.'.join([s[0] for s in stack] + [name])

    for m in tokens:
        tok = m.group(0)
        if tok == '{':
            head = buf
            buf = []
            if head and head[0] == 'message':
                name = full(head[1])
                flds = {}
                messages[name] = flds
                stack.append((head[1], flds))
            elif head and head[0] == 'enum':
                stack.append((head[1], None))
            else:
                stack.append((head[1] if len(head) > 1 else '?', None))
            continue
        if tok == '}':
            if stack:
                stack.pop()
            buf = []
            continue
        if tok == ';':
            stmt = buf
            buf = []
            if not stack or stack[-1][1] is None or not stmt:
                continue
            if stmt[0] in ('message', 'enum', 'service', 'extend'):
                continue
            repeated = False
            if stmt[0] == 'repeated':
                repeated = True
                stmt = stmt[1:]
            elif stmt[0] in ('optional', 'required'):
                stmt = stmt[1:]
            if len(stmt) >= 4 and stmt[-2] == '=':
                flds = stack[-1][1]
                num = int(stmt[-1])
                flds[num] = Field(stmt[1], num, stmt[0], repeated)
            continue
        if tok == '=':
            buf.append('=')
            continue
        buf.append(tok)

    # 标记哪些字段类型是 message
    names = set(messages)
    short = {}
    for n in names:
        short.setdefault(n.split('.')[-1], []).append(n)
    for flds in messages.values():
        for f in flds.values():
            if f.type in SCALAR:
                continue
            cands = short.get(f.type) or ([f.type] if f.type in names else [])
            if cands:
                f.nested = True
                f.type = cands[0] if len(cands) == 1 else cands[0]
    return messages, short


class Reader(object):
    __slots__ = ('b', 'o')

    def __init__(self, b, o=0):
        self.b = b
        self.o = o

    def eof(self):
        return self.o >= len(self.b)

    def varint(self):
        shift = 0
        res = 0
        b = self.b
        while True:
            if self.o >= len(b):
                raise ValueError('varint eof')
            c = b[self.o]
            self.o += 1
            res |= (c & 0x7F) << shift
            if not c & 0x80:
                return res
            shift += 7
            if shift > 70:
                raise ValueError('varint too long')


def _zigzag(v):
    return (v >> 1) ^ -(v & 1)


def _read_scalar(kind, rd):
    if kind == 'varint':
        return rd.varint()
    if kind == 'u32':
        v = struct.unpack_from('<I', rd.b, rd.o)[0]
        rd.o += 4
        return v
    if kind == 'i32':
        v = struct.unpack_from('<i', rd.b, rd.o)[0]
        rd.o += 4
        return v
    if kind == 'u64':
        v = struct.unpack_from('<Q', rd.b, rd.o)[0]
        rd.o += 8
        return v
    if kind == 'i64':
        v = struct.unpack_from('<q', rd.b, rd.o)[0]
        rd.o += 8
        return v
    if kind == 'f32':
        v = struct.unpack_from('<f', rd.b, rd.o)[0]
        rd.o += 4
        return v
    if kind == 'f64':
        v = struct.unpack_from('<d', rd.b, rd.o)[0]
        rd.o += 8
        return v
    raise ValueError(kind)


def decode(buf, flds, messages, short, depth=0):
    """把 wire format 解成 dict。未知字段放进 '_unknown' 计数。"""
    rd = Reader(buf)
    out = {}
    unknown = 0
    while not rd.eof():
        key = rd.varint()
        num = key >> 3
        wt = key & 7
        f = flds.get(num)
        if f is None:
            # 跳过未知字段
            unknown += 1
            if wt == 0:
                rd.varint()
            elif wt == 1:
                rd.o += 8
            elif wt == 2:
                ln = rd.varint()
                rd.o += ln
            elif wt == 5:
                rd.o += 4
            else:
                raise ValueError('bad wire type %d' % wt)
            continue
        if f.nested and depth < 24:
            ln = rd.varint()
            sub = buf[rd.o:rd.o + ln]
            rd.o += ln
            cands = short.get(f.type.split('.')[-1]) or [f.type]
            sub_flds = messages.get(cands[0], {})
            val = decode(sub, sub_flds, messages, short, depth + 1)
        elif f.type in SCALAR:
            kind, wt_expected = SCALAR[f.type]
            if kind == 'len':
                ln = rd.varint()
                raw = buf[rd.o:rd.o + ln]
                rd.o += ln
                val = raw.decode('utf-8', 'replace') if f.type == 'string' else raw
                if f.repeated:
                    out.setdefault(f.name, []).append(val)
                else:
                    out[f.name] = val
                continue
            if wt == 2 and f.repeated and kind in ('varint', 'u32', 'i32', 'u64', 'i64', 'f32', 'f64'):
                # packed
                ln = rd.varint()
                end = rd.o + ln
                vals = []
                while rd.o < end:
                    vals.append(_read_scalar(kind, rd))
                rd.o = end
                out.setdefault(f.name, []).extend(
                    _convert(f.type, v) for v in vals)
                continue
            val = _read_scalar(kind, rd)
            if kind == 'varint':
                val = _convert(f.type, val)
        elif wt == 2:
            ln = rd.varint()
            raw = buf[rd.o:rd.o + ln]
            rd.o += ln
            val = raw.decode('utf-8', 'replace')
        else:
            raise ValueError('unsupported')
        if f.repeated:
            out.setdefault(f.name, []).append(val)
        else:
            out[f.name] = val
    if unknown:
        out['_unknown'] = unknown
    return out


def _convert(proto_type, v):
    if proto_type == 'sint32' or proto_type == 'sint64':
        return _zigzag(v)
    if proto_type == 'bool':
        return bool(v)
    return v
