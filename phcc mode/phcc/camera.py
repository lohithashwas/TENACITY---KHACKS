"""Camera discovery and opening helpers (prefers the configured external USB camera on Windows)."""
import ctypes
from ctypes import POINTER, Structure, byref, c_long, c_longlong, c_ubyte, c_ulong, c_ushort, c_void_p, c_wchar_p, wintypes
import sys
import uuid

import cv2

from .config import CONFIG, Config


class _GUID(Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", c_ubyte * 8),
    ]

    @classmethod
    def from_str(cls, text: str):
        return cls.from_buffer_copy(uuid.UUID(text).bytes_le)


class _VARIANT(Structure):
    _fields_ = [
        ("vt", c_ushort),
        ("wReserved1", c_ushort),
        ("wReserved2", c_ushort),
        ("wReserved3", c_ushort),
        ("val", c_longlong),
        ("pad", c_longlong),
    ]


def _vcall(obj, idx: int, restype, *argtypes):
    vtbl = ctypes.cast(obj, POINTER(POINTER(c_void_p))).contents
    fn = ctypes.WINFUNCTYPE(restype, c_void_p, *argtypes)(vtbl[idx])
    return lambda *args: fn(obj, *args)


def list_dshow_cameras() -> list[str]:
    """Return DirectShow video-input device names in the same index order cv2.CAP_DSHOW uses."""
    if sys.platform != "win32":
        return []
    ole32 = ctypes.windll.ole32
    oleaut32 = ctypes.windll.oleaut32
    co_hr = ole32.CoInitializeEx(None, 2)  # COINIT_APARTMENTTHREADED
    if co_hr not in (0, 1) and (co_hr & 0xFFFFFFFF) != 0x80010106:
        return []
    dev_enum = c_void_p()
    enum_mon = c_void_p()
    names: list[str] = []
    try:
        clsid_sys = _GUID.from_str("{62BE5D10-60EB-11d0-BD3B-00A0C911CE86}")
        iid_dev_enum = _GUID.from_str("{29840822-5B84-11D0-BD3B-00A0C911CE86}")
        clsid_vid = _GUID.from_str("{860BB310-5D01-11d0-BD3B-00A0C911CE86}")
        iid_bag = _GUID.from_str("{55272A00-42CB-11CE-8135-00AA004BB851}")

        if ole32.CoCreateInstance(byref(clsid_sys), None, 1, byref(iid_dev_enum), byref(dev_enum)) != 0 or not dev_enum:
            return []
        hr = _vcall(dev_enum, 3, c_long, POINTER(_GUID), POINTER(c_void_p), c_ulong)(
            byref(clsid_vid), byref(enum_mon), 0
        )
        if hr != 0 or not enum_mon:
            return []
        mon = c_void_p()
        fetched = c_ulong()
        next_fn = _vcall(enum_mon, 3, c_long, c_ulong, POINTER(c_void_p), POINTER(c_ulong))
        while next_fn(1, byref(mon), byref(fetched)) == 0 and fetched.value:
            bag = c_void_p()
            try:
                if _vcall(mon, 9, c_long, c_void_p, c_void_p, POINTER(_GUID), POINTER(c_void_p))(
                    None, None, byref(iid_bag), byref(bag)
                ) == 0 and bag:
                    var = _VARIANT()
                    try:
                        if _vcall(bag, 3, c_long, c_wchar_p, POINTER(_VARIANT), c_void_p)(
                            "FriendlyName", byref(var), None
                        ) == 0 and var.vt == 8 and var.val:
                            names.append(ctypes.wstring_at(var.val))
                    finally:
                        oleaut32.VariantClear(byref(var))
                        _vcall(bag, 2, c_ulong)()
            finally:
                _vcall(mon, 2, c_ulong)()
                mon = c_void_p()
    except Exception:
        return []
    finally:
        if enum_mon:
            _vcall(enum_mon, 2, c_ulong)()
        if dev_enum:
            _vcall(dev_enum, 2, c_ulong)()
        if co_hr in (0, 1):
            ole32.CoUninitialize()
    return names


def resolve_camera_index(cfg: Config = CONFIG, devices: list[str] | None = None) -> tuple[int, str | None]:
    """Match cfg.camera_name (case-insensitive substring) against DirectShow names, else fall back to cfg.camera_index."""
    names = list_dshow_cameras() if devices is None else list(devices)
    needle = (cfg.camera_name or "").strip().lower()
    if needle:
        for i, name in enumerate(names):
            if needle in name.lower():
                return i, name
    idx = cfg.camera_index
    fallback_name = names[idx] if 0 <= idx < len(names) else None
    return idx, fallback_name


def open_camera(cfg: Config = CONFIG, set_resolution: bool = True):
    """Open the configured camera using DirectShow on Windows, with standard fallback."""
    idx, name = resolve_camera_index(cfg)
    print(f"[CAMERA] opening index {idx} ({name or 'fallback index'})")
    cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)  # DSHOW is faster on Windows
    if not cap.isOpened():
        cap = cv2.VideoCapture(idx)
    if set_resolution and cap.isOpened():
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, cfg.capture_width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cfg.capture_height)
    return cap
