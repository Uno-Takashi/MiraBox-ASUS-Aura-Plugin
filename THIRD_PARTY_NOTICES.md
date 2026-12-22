# Third-party notices

The ASUS Aura plugin for MiraBox Stream Dock (unofficial; not affiliated with ASUS or MiraBox) includes or is
derived from the following work.

## MiraboxSpace StreamDock-Plugin-SDK (MIT)

The plugin runtime in `src/asus_aura/adapters/streamdock/runtime/` (WebSocket connection, event dispatch, action
base class, timer, logger) is derived from the Python SDK (`SDPythonSDK`) of
<https://github.com/MiraboxSpace/StreamDock-Plugin-SDK>, commit
`f4195b985c72211476f0268f48db5f2f2a16185b`. It was rewritten and trimmed (see the docstring of
`runtime/plugin.py` for the changes). The property inspector in `com.unotakashi.asusaura.sdPlugin/propertyInspector/`
(the connection to MiraBox Stream Dock and the settings it saves) is derived from the property inspector code of the
same SDK.

```text
MIT License

Copyright (c) 2024 MiraboxSpace

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## ASUS Aura SDK (used, not redistributed)

The plugin and the command line control the lighting through ASUS's Aura SDK: the COM class `aura.sdk.1`, which
Armoury Crate installs on Windows together with its LightingService. The SDK is **not redistributed**: no ASUS file
is in this repository or in the release archives, and the binaries call the SDK that is already installed on the
user's PC. What this project knows about the SDK's documented interface (the class, its interfaces and members, the
device types and the colour format) comes from ASUS's Aura SDK developer guide,
<https://www.asus.com/microsite/aurareadydevportal/index.html>; the code that uses it is this project's own.

ASUS, Aura and Armoury Crate are trademarks of ASUSTeK Computer Inc. They are used here only to say which products
this plugin works with. No ASUS logo is used, and this project is not made, endorsed or supported by ASUS.

## Bundled in the release binaries

The release binaries (`AsusAura.exe`, the plugin; `asus-aura.exe`, the command line) are built for Windows with
PyInstaller and contain, unmodified, the following software under its own licence. Every plugin zip and command
line archive carries this file, [LICENSE](LICENSE) and **THIRD_PARTY_LICENSES.txt**: the full licence and copyright
texts of everything the binaries bundle, with the exact versions, written at build time by `scripts/licenses.py`
from the build environment (the licence files of the installed distributions, Python's LICENSE.txt, PyInstaller's
COPYING.txt) and, for what that environment does not carry (the libraries linked into Python, the terms of the
Visual C++ run-time), from the upstream texts in `packaging/licenses/`. The same THIRD_PARTY_LICENSES.txt is
attached to every GitHub release. Each entry says where the sources of that part are. To use other versions of these
libraries, build the binaries yourself from this repository (see docs/development.md, "Building"). The binaries
leave out the Universal C run-time, which ships with Windows 10 and later.

| Software | Licence | In | Source |
|---|---|---|---|
| Python 3.12 (interpreter and standard library) | Python Software Foundation License 2.0 | both | <https://www.python.org/> |
| PyInstaller bootloader | GPL-2.0 with the bootloader exception (the built programs may use any licence) | both | <https://github.com/pyinstaller/pyinstaller> |
| OpenSSL 3 (`libssl`, `libcrypto`) | Apache-2.0 | both | <https://www.openssl.org/> |
| libffi (for `ctypes`, which comtypes uses) | MIT | both | <https://github.com/libffi/libffi> |
| Libraries built into Python's modules: bzip2 (`_bz2`), XZ Utils (`_lzma`), HACL* (the hash functions), expat, zlib, libmpdec | bzip2-1.0.6, 0BSD, MIT, MIT, Zlib, BSD-2-Clause | both | listed in THIRD_PARTY_LICENSES.txt |
| Microsoft Visual C++ run-time (`VCRUNTIME140.dll`) | Microsoft Visual C++ Redistributable licence | both | <https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist> |
| comtypes | MIT | both | <https://github.com/enthought/comtypes> |
| Pillow | MIT-CMU (HPND) | the plugin | <https://github.com/python-pillow/Pillow> |
| The libraries Pillow's Windows wheel links into its modules: Brotli, FreeType, HarfBuzz, Little CMS, libavif (with dav1d and libyuv), libjpeg-turbo, libpng, libwebp, OpenJPEG, libtiff, XZ Utils, zlib-ng | MIT, FreeType Project License (or GPL-2.0), MIT, MIT, BSD-2-Clause, IJG / BSD-3-Clause / zlib, libpng-2.0, BSD-3-Clause, BSD-2-Clause, libtiff, 0BSD, Zlib | the plugin | listed in Pillow's wheel licence file |
| websocket-client | Apache-2.0 | the plugin | <https://github.com/websocket-client/websocket-client> |

There are no macOS or Linux binaries: ASUS's Aura SDK exists only on Windows.
