# -*- mode: python ; coding: utf-8 -*-
# PyInstaller build of the command line, on Windows: uv run pyinstaller --noconfirm cli.spec -> dist/asus-aura.exe
# (the Aura SDK exists only on Windows). The SDK adapters and the simulator are imported lazily, hence the hidden
# imports. The command line needs neither Pillow nor the WebSocket client.

import re
import sys

hidden = [
    'asus_aura.adapters.aura.com',
    'asus_aura.adapters.aura.unsupported',
    'asus_aura.adapters.aura.dry_run',
    'asus_aura.adapters.simulator',
]
if sys.platform == 'win32':
    hidden += [
        'comtypes',
        'comtypes.automation',
        'comtypes.typeinfo',
        'asus_aura.adapters.aura.aura_api',
        'asus_aura.adapters.aura.windows_probe',
        'asus_aura.adapters.aura.windows_lock',
    ]

a = Analysis(
    ['cli.py'],
    pathex=['src'],
    binaries=[],
    datas=[],
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'PIL', 'websocket', 'websockets'],
    noarchive=False,
    optimize=0,
)


def is_ucrt(dest):
    """A forwarder of the Universal C run-time, which ships with Windows 10 and later (the manifest's minimum)."""
    return re.match(r'(api-ms-win-.*|ucrtbase)\.dll$', dest.replace('\\', '/').rsplit('/', 1)[-1], re.I) is not None


if sys.platform == 'win32':
    # Leave out the forwarders PyInstaller finds in a PATH folder (a JDK, for example); scripts/licenses.py fails if
    # one is bundled.
    a.binaries = [b for b in a.binaries if not is_ucrt(b[0])]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='asus-aura',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
