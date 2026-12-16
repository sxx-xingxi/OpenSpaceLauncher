# -*- coding: utf-8 -*-
"""打更新包：根层直接是外层启动器、OSL/ 和当前版本日志，不含 存档/ 与 日志/。"""
import os, zipfile

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pkg_root = os.path.join(here, 'build', 'pkg')
sub = [d for d in os.listdir(pkg_root) if os.path.isdir(os.path.join(pkg_root, d))]
assert len(sub) == 1, sub
name = sub[0]
out = os.path.join(here, 'build', name + '-update.zip')
if os.path.exists(out):
    os.remove(out)

outer = 'OpenSpace Launcher 开放空间.exe'
changelog = '更新日志-%s.txt' % name[4:]

def add_dir(z, full, rel):
    z.write(full, rel.rstrip('/') + '/')

with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    root_dir = os.path.join(pkg_root, name)
    for root, dirs, files in os.walk(root_dir, topdown=True):
        rel = os.path.relpath(root, root_dir)
        top = '' if rel == '.' else rel.split(os.sep)[0]
        if top in ('存档', '日志'):
            dirs[:] = []
            continue
        if rel == '.':
            dirs[:] = [d for d in dirs if d == 'OSL']
            files = [f for f in files if f in (outer, changelog)]
        elif rel == 'OSL':
            # 更新包只带 resources：OSL.exe 和 Electron 运行时跟包版本绑定，
            # 换它们属于大版本更新，仍走完整包。
            dirs[:] = [d for d in dirs if d == 'resources']
            files = []
        rel_dir = os.path.relpath(root, root_dir).replace('\\', '/')
        if rel_dir != '.':
            add_dir(z, root, rel_dir)
        for f in files:
            full = os.path.join(root, f)
            rel_f = os.path.relpath(full, root_dir).replace('\\', '/')
            z.write(full, rel_f)

with zipfile.ZipFile(out) as z:
    names = z.namelist()
    print('entries', len(names))
    print('roots', sorted({n.split('/')[0] for n in names}))
    print('has_save', any(n.startswith('存档/') for n in names))
    print('has_log', any(n.startswith('日志/') for n in names))
print('size', os.path.getsize(out))
