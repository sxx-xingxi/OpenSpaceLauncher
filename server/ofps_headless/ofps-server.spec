# -*- mode: python ; coding: utf-8 -*-
# 开放空间单机服务端（of-ps + ofps_headless）。
# 构建：在 server/ofps_headless 下执行
#   pyinstaller --noconfirm ofps-server.spec
# 产物：dist/ofps-server.exe，打启动器包时复制到 OSL/resources/server/ofps-server.exe。
import os

HERE = os.path.dirname(os.path.abspath(SPEC))
OFPS = os.path.normpath(os.path.join(HERE, '..', 'of-ps'))
RES = os.path.join(OFPS, 'resources')
ENTRY = os.path.join(HERE, 'run_ofps.py')

if not os.path.isdir(os.path.join(RES, 'data')):
    raise SystemExit('缺少 server/of-ps/resources/data，请按 server/of-ps/README_zh.md 的说明准备游戏资源')
if not os.path.isdir(os.path.join(OFPS, 'handlers')):
    raise SystemExit('缺少 server/of-ps/handlers')

handlers = []
for name in sorted(os.listdir(os.path.join(OFPS, 'handlers'))):
    if name.endswith('.py') and name != '__init__.py':
        handlers.append('handlers.' + name[:-3])

a = Analysis(
    [ENTRY],
    pathex=[OFPS],
    binaries=[],
    datas=[(RES, 'resources')],
    hiddenimports=handlers,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='ofps-server',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
