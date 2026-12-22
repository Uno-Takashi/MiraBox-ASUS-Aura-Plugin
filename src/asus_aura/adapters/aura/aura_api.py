"""ASUS's Aura SDK through comtypes, with static interface definitions (Windows only).

Only the six interfaces the plugin may use are declared here: IAuraSdk / IAuraSdk2, IAuraSyncDeviceCollection,
IAuraSyncDevice, IAuraRgbLightCollection and IAuraRgbLight, in their vtable order as the SDK's type library gives
it (AuraSdk_x64.dll 3.08.01, read as a data file on 2026-12-22; see docs/protocol.md). Members that the plugin
never calls still take their vtable slot (the `Red` / `Green` / `Blue` puts, `_NewEnum`): the write gate refuses
them and `com.py` never names them. Nothing is generated from the type library at run time.

`installed_layout` reads the installed type library the same way, as data (the TYPELIB resource of the DLL, loaded
with LOAD_LIBRARY_AS_DATAFILE, so no code of the DLL runs, and REGKIND_NONE), and `layout_mismatches` compares it
with these declarations: tests/adapters/aura/test_windows_live.py and `asus-aura doctor` use it to show that the
declarations still match the SDK Armoury Crate installed, without creating any SDK object.

Import this module only from the SDK worker thread: importing comtypes initialises COM for the importing thread
(multithreaded apartment here, see `sys.coinit_flags`).
"""

from __future__ import annotations

import ctypes
import os
import sys
import tempfile
import threading
from ctypes import POINTER, c_int, c_ubyte, c_ulong, wintypes

COINIT_MULTITHREADED = 0x0
sys.coinit_flags = COINIT_MULTITHREADED  # read by comtypes when it initialises COM on import
_COMTYPES_LOADED_BEFORE = "comtypes" in sys.modules

import comtypes  # noqa: E402
from comtypes import BSTR, CLSCTX_INPROC_SERVER, COMMETHOD, GUID, HRESULT, IUnknown, dispid  # noqa: E402
from comtypes.automation import IDispatch  # noqa: E402

CLSID_AURA_SDK = GUID("{05921124-5057-483E-A037-E9497B523590}")  # ProgID aura.sdk.1
# Importing comtypes just above called CoInitializeEx for this thread (unless something had imported it before).
_IMPORT_INITIALISED = None if _COMTYPES_LOADED_BEFORE else threading.get_ident()


class IAuraRgbLight(IDispatch):
    _iid_ = GUID("{9AF6260E-4311-417D-B3EF-B85A34CF3244}")
    _idlflags_ = ["dual", "oleautomation"]


class IAuraRgbLightCollection(IDispatch):
    _iid_ = GUID("{003065BC-B562-454E-ADCB-A9B70042D486}")
    _idlflags_ = ["dual", "oleautomation"]


class IAuraSyncDevice(IDispatch):
    _iid_ = GUID("{6A30D789-F5DA-4F26-BF09-6DFB9DEDF91E}")
    _idlflags_ = ["dual", "oleautomation"]


class IAuraSyncDeviceCollection(IDispatch):
    _iid_ = GUID("{87FC56AB-99CA-4FD3-B561-2EEDD719DA57}")
    _idlflags_ = ["dual", "oleautomation"]


class IAuraSdk(IDispatch):
    _iid_ = GUID("{3CED2297-27BD-492C-9934-D1D153B0FAC1}")
    _idlflags_ = ["dual", "oleautomation"]


class IAuraSdk2(IAuraSdk):
    _iid_ = GUID("{EE69DBAE-33FF-4E45-B378-01797A59852D}")
    _idlflags_ = ["dual", "oleautomation"]


IAuraRgbLight._methods_ = [  # slots 7-15
    COMMETHOD([dispid(1), "propget"], HRESULT, "Red", (["out", "retval"], POINTER(c_ubyte), "pVal")),
    COMMETHOD([dispid(1), "propput"], HRESULT, "Red", (["in"], c_ubyte, "pVal")),
    COMMETHOD([dispid(2), "propget"], HRESULT, "Green", (["out", "retval"], POINTER(c_ubyte), "pVal")),
    COMMETHOD([dispid(2), "propput"], HRESULT, "Green", (["in"], c_ubyte, "pVal")),
    COMMETHOD([dispid(3), "propget"], HRESULT, "Blue", (["out", "retval"], POINTER(c_ubyte), "pVal")),
    COMMETHOD([dispid(3), "propput"], HRESULT, "Blue", (["in"], c_ubyte, "pVal")),
    COMMETHOD([dispid(4), "propget"], HRESULT, "Name", (["out", "retval"], POINTER(BSTR), "pVal")),
    COMMETHOD([dispid(5), "propget"], HRESULT, "Color", (["out", "retval"], POINTER(c_ulong), "pVal")),
    COMMETHOD([dispid(5), "propput"], HRESULT, "Color", (["in"], c_ulong, "pVal")),
]
IAuraRgbLightCollection._methods_ = [  # slots 7-9
    COMMETHOD([dispid(-4), "propget"], HRESULT, "_NewEnum", (["out", "retval"], POINTER(POINTER(IUnknown)), "pVal")),
    COMMETHOD([dispid(2), "propget"], HRESULT, "Count", (["out", "retval"], POINTER(c_int), "pVal")),
    COMMETHOD(
        [dispid(0), "propget"],
        HRESULT,
        "Item",
        (["in"], c_int, "index"),
        (["out", "retval"], POINTER(POINTER(IAuraRgbLight)), "pVal"),
    ),
]
IAuraSyncDevice._methods_ = [  # slots 7-12
    COMMETHOD(
        [dispid(7), "propget"], HRESULT, "Lights", (["out", "retval"], POINTER(POINTER(IAuraRgbLightCollection)), "v")
    ),
    COMMETHOD([dispid(8), "propget"], HRESULT, "Type", (["out", "retval"], POINTER(c_ulong), "value")),
    COMMETHOD([dispid(9), "propget"], HRESULT, "Name", (["out", "retval"], POINTER(BSTR), "value")),
    COMMETHOD([dispid(13), "propget"], HRESULT, "Width", (["out", "retval"], POINTER(c_ulong), "value")),
    COMMETHOD([dispid(14), "propget"], HRESULT, "Height", (["out", "retval"], POINTER(c_ulong), "value")),
    COMMETHOD([dispid(1)], HRESULT, "Apply"),
]
IAuraSyncDeviceCollection._methods_ = [  # slots 7-9
    COMMETHOD([dispid(-4), "propget"], HRESULT, "_NewEnum", (["out", "retval"], POINTER(POINTER(IUnknown)), "pVal")),
    COMMETHOD([dispid(2), "propget"], HRESULT, "Count", (["out", "retval"], POINTER(c_int), "pVal")),
    COMMETHOD(
        [dispid(0), "propget"],
        HRESULT,
        "Item",
        (["in"], c_int, "index"),
        (["out", "retval"], POINTER(POINTER(IAuraSyncDevice)), "pVal"),
    ),
]
IAuraSdk._methods_ = [  # slots 7-8
    COMMETHOD(
        [dispid(1)],
        HRESULT,
        "Enumerate",
        (["in"], c_ulong, "devType"),
        (["out", "retval"], POINTER(POINTER(IAuraSyncDeviceCollection)), "value"),
    ),
    COMMETHOD([dispid(2)], HRESULT, "SwitchMode"),
]
IAuraSdk2._methods_ = [  # slot 9
    COMMETHOD([dispid(3)], HRESULT, "ReleaseControl", (["in"], c_ulong, "reserve")),
]

INTERFACES = (IAuraSdk, IAuraSdk2, IAuraSyncDeviceCollection, IAuraSyncDevice, IAuraRgbLightCollection, IAuraRgbLight)


def initialize_thread() -> int:
    """COM for the calling thread (the SDK worker), multithreaded apartment. Returns how many initialisations this
    thread now owes a CoUninitialize for: this one, plus the one importing comtypes made if it ran on this thread
    (every successful CoInitializeEx counts, S_FALSE included)."""
    comtypes.CoInitializeEx(COINIT_MULTITHREADED)
    return 2 if threading.get_ident() == _IMPORT_INITIALISED else 1


def uninitialize_thread(count: int = 1) -> None:
    """End COM for the calling thread (the SDK worker), after every COM object of it was dropped: one CoUninitialize
    per initialisation it owes (`initialize_thread`'s answer)."""
    for _ in range(count):
        comtypes.CoUninitialize()


def create_sdk():
    """Create aura.sdk.1 in process and ask it for IAuraSdk2 (this alone does not take control; SwitchMode does)."""
    return comtypes.CoCreateInstance(CLSID_AURA_SDK, interface=IAuraSdk2, clsctx=CLSCTX_INPROC_SERVER)


# --- the layout check (reads the installed type library as data) ------------------------------------------

Layout = dict[str, list[tuple[str, str]]]  # interface -> [(member, "func" | "propget" | "propput")] by vtable slot
_KIND = {1: "func", 2: "propget", 4: "propput"}


def declared_layout() -> Layout:
    """The members declared above, by interface, in vtable order (inherited ones first)."""
    out: Layout = {}
    for iface in INTERFACES:
        members: list[tuple[str, str]] = []
        for cls in reversed(iface.__mro__):
            for m in cls.__dict__.get("_methods_", []) if cls not in (IDispatch, IUnknown) else []:
                kind = next((k for k in ("propget", "propput") if k in m.idlflags), "func")
                name = m.name.removeprefix({"propget": "_get_", "propput": "_set_"}.get(kind, ""))  # comtypes' prefix
                members.append((name, kind))
        out[iface.__name__] = members
    return out


def _extract_typelib(dll_path: str, out_path: str) -> None:
    """Copy the TYPELIB resource of `dll_path` to `out_path`, mapping the DLL as a data file (no code runs)."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.LoadLibraryExW.restype = wintypes.HMODULE
    kernel32.LoadLibraryExW.argtypes = [wintypes.LPCWSTR, wintypes.HANDLE, wintypes.DWORD]
    kernel32.FindResourceW.restype = wintypes.HRSRC
    kernel32.FindResourceW.argtypes = [wintypes.HMODULE, ctypes.c_void_p, wintypes.LPCWSTR]
    kernel32.LoadResource.restype = wintypes.HGLOBAL
    kernel32.LoadResource.argtypes = [wintypes.HMODULE, wintypes.HRSRC]
    kernel32.LockResource.restype = ctypes.c_void_p
    kernel32.LockResource.argtypes = [wintypes.HGLOBAL]
    kernel32.SizeofResource.restype = wintypes.DWORD
    kernel32.SizeofResource.argtypes = [wintypes.HMODULE, wintypes.HRSRC]
    kernel32.FreeLibrary.argtypes = [wintypes.HMODULE]
    load_as_data = 0x00000002 | 0x00000020  # LOAD_LIBRARY_AS_DATAFILE | LOAD_LIBRARY_AS_IMAGE_RESOURCE
    module = kernel32.LoadLibraryExW(dll_path, None, load_as_data)
    if not module:
        raise OSError(f"cannot map {dll_path} as data: error {ctypes.get_last_error()}")
    try:
        resource = kernel32.FindResourceW(module, 1, "TYPELIB")
        if not resource:
            raise OSError(f"{dll_path} has no type library")
        size = kernel32.SizeofResource(module, resource)
        pointer = kernel32.LockResource(kernel32.LoadResource(module, resource))
        with open(out_path, "wb") as f:
            f.write(ctypes.string_at(pointer, size))
    finally:
        kernel32.FreeLibrary(module)


def installed_layout(dll_path: str) -> Layout:
    """The same layout, read from the type library of the installed SDK DLL (as data; nothing is created)."""
    from comtypes import typeinfo

    wanted = {iface.__name__ for iface in INTERFACES}
    out: Layout = {}
    fd, tlb = tempfile.mkstemp(suffix=".tlb")
    os.close(fd)
    try:
        _extract_typelib(dll_path, tlb)
        lib = typeinfo.LoadTypeLibEx(tlb, typeinfo.REGKIND_NONE)
        for i in range(lib.GetTypeInfoCount()):
            name = lib.GetDocumentation(i)[0]
            if name not in wanted:
                continue
            info = lib.GetTypeInfo(i)
            attr = info.GetTypeAttr()
            if attr.typekind == typeinfo.TKIND_DISPATCH and attr.wTypeFlags & typeinfo.TYPEFLAG_FDUAL:
                info = info.GetRefTypeInfo(info.GetRefTypeOfImplType(-1))  # the vtable view of a dual interface
            members: list[tuple[int, str, str]] = []
            seen: set[int] = set()
            pending = [info]
            while pending:  # the interface and its bases above IDispatch
                current = pending.pop()
                current_attr = current.GetTypeAttr()
                for f in range(current_attr.cFuncs):
                    desc = current.GetFuncDesc(f)
                    if desc.oVft // ctypes.sizeof(ctypes.c_void_p) >= 7 and desc.oVft not in seen:
                        seen.add(desc.oVft)
                        member = current.GetDocumentation(desc.memid)[0]
                        members.append((desc.oVft, member, _KIND.get(desc.invkind, str(desc.invkind))))
                if current_attr.cImplTypes:
                    base = current.GetRefTypeInfo(current.GetRefTypeOfImplType(0))
                    if base.GetDocumentation(-1)[0] not in ("IDispatch", "IUnknown"):
                        pending.append(base)
            out[name] = [(m, k) for _, m, k in sorted(members)]
    finally:
        os.remove(tlb)
    return out


def layout_mismatches(dll_path: str) -> list[str]:
    """What differs between the declarations and the installed type library ([] when they match)."""
    declared, installed = declared_layout(), installed_layout(dll_path)
    problems = []
    for name, members in declared.items():
        if name not in installed:
            problems.append(f"{name} is not in the installed type library")
        elif installed[name] != members:
            problems.append(f"{name}: declared {members}, installed {installed[name]}")
    return problems
