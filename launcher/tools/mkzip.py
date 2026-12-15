# -*- coding: utf-8 -*-
"""把 build/pkg/OSL-<ver> 打成 zip：压缩包根层直接是启动器、OSL、存档、日志。"""
import os, zipfile

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pkg_root = os.path.join(here, 'build', 'pkg')
sub = [d for d in os.listdir(pkg_root) if os.path.isdir(os.path.join(pkg_root, d))]
assert len(sub) == 1, sub
name = sub[0]
out = os.path.join(here, 'build', name + '.zip')
if os.path.exists(out):
    os.remove(out)

def add_dir(z, full, rel):
    z.write(full, rel.rstrip('/') + '/')

with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    root_dir = os.path.join(pkg_root, name)
    for root, dirs, files in os.walk(root_dir):
        rel_dir = os.path.relpath(root, root_dir).replace('\\', '/')
        if rel_dir != '.':
            add_dir(z, root, rel_dir)
        for f in files:
            full = os.path.join(root, f)
            rel = os.path.relpath(full, root_dir).replace('\\', '/')
            z.write(full, rel)

with zipfile.ZipFile(out) as z:
    names = z.namelist()
    print('entries', len(names))
    print('roots', sorted({n.split('/')[0] for n in names}))
    print('lnk', [n for n in names if n.endswith('.lnk')])
print('size', os.path.getsize(out))
