# -*- mode: python ; coding: utf-8 -*-
# 登录桩：把游戏 SDK 的管道请求接住，写回本地 loginSuccess。
# 构建：在 server/sdk_stub 下执行
#   pyinstaller --noconfirm PCSDKUI.spec
# 产物：dist/PCSDKUI/PCSDKUI.exe，打启动器包时复制到 OSL/resources/sdk_stub/PCSDKUI/。
import os

HERE = os.path.dirname(os.path.abspath(SPEC))

a = Analysis(
    [os.path.join(HERE, 'stub_pipe.py')],
    pathex=[HERE],
    binaries=[],
    datas=[],
    hiddenimports=[],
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
    [],
    exclude_binaries=True,
    name='PCSDKUI',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='PCSDKUI',
)
