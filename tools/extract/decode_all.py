# -*- coding: utf-8 -*-
"""把配置表原始 *.bytes 用 cfg.proto 解成 JSON。

用法：
  python decode_all.py            # 在当前目录的 配置表_raw/ 与 配置表_json/ 之间转换
  python decode_all.py Item Scene # 只解指定表

环境变量：
  OSL_DATA_ROOT  数据根目录，默认当前目录（其下放 配置表_raw/ 与 配置表_json/）
  OSL_CFG_PROTO  cfg.proto 路径，默认 server/of-ps/proto/cfg.proto

表名 → 消息名：依次尝试 All{名}Datas、{名}Datas、{名}Configure、{名}
"""

import io
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'minipb'))

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.environ.get('OSL_DATA_ROOT') or os.getcwd()
RAW = os.path.join(BASE, '配置表_raw')
OUT = os.path.join(BASE, '配置表_json')
PROTO = os.environ.get('OSL_CFG_PROTO') or os.path.abspath(
    os.path.join(HERE, '..', '..', 'server', 'of-ps', 'proto', 'cfg.proto'))

import minipb  # noqa: E402


def pick_message(name, msgs, short):
    base = name.replace('_Simplified', '')
    cands = ['All%sDatas' % base, '%sDatas' % base, '%sConfigure' % base, base,
             'All%sDatas' % name, '%sDatas' % name]
    for c in cands:
        if c in msgs:
            return c
    # 短名兜底
    for c in cands:
        hits = short.get(c)
        if hits:
            return hits[0]
    return None


def main(want=None):
    msgs, short = minipb.parse_proto(open(PROTO, encoding='utf-8').read())
    os.makedirs(OUT, exist_ok=True)
    files = sorted(f for f in os.listdir(RAW) if f.endswith('.bytes'))
    if want:
        files = [f for f in files if f[:-6] in want]
    ok = fail = 0
    total_rows = 0
    report = []
    for f in files:
        name = f[:-6]
        msg = pick_message(name, msgs, short)
        if not msg:
            report.append((name, '找不到消息', 0))
            fail += 1
            continue
        data = open(os.path.join(RAW, f), 'rb').read()
        try:
            d = minipb.decode(data, msgs[msg], msgs, short)
        except Exception as e:  # noqa: BLE001
            report.append((name, 'ERR %r' % (e,), 0))
            fail += 1
            continue
        d.pop('_unknown', None)
        # 行数：优先 datas
        rows = 0
        for k, v in d.items():
            if isinstance(v, list):
                rows += len(v)
            elif isinstance(v, dict):
                for kk, vv in v.items():
                    if isinstance(vv, list):
                        rows += len(vv)
        total_rows += rows
        with io.open(os.path.join(OUT, name + '.json'), 'w',
                     encoding='utf-8', newline='\n') as fp:
            json.dump(d, fp, ensure_ascii=False, separators=(',', ':'))
        report.append((name, msg, rows))
        ok += 1
    print('成功 %d / 失败 %d，总行数 %d' % (ok, fail, total_rows))
    for name, msg, rows in report:
        if isinstance(msg, str) and (msg.startswith('ERR') or msg == '找不到消息'):
            print('  !! %-24s %s' % (name, msg))
    top = sorted([r for r in report if isinstance(r[2], int)], key=lambda x: -x[2])[:10]
    print('行数最多的表：')
    for name, msg, rows in top:
        print('  %-22s %8d 行' % (name, rows))


if __name__ == '__main__':
    main(sys.argv[1:] or None)
