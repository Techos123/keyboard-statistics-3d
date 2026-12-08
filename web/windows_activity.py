"""Count physical input via Windows Raw Input while the desktop UI is recording."""

import ctypes as ct
from contextlib import contextmanager
from ctypes import wintypes as wt
import logging
from pathlib import PureWindowsPath


WM_INPUT = 0x00FF
WM_INPUT_DEVICE_CHANGE = 0x00FE
GIDC_REMOVAL = 2
RID_INPUT = 0x10000003
RIDEV_REMOVE = 0x0001
RIDEV_INPUTSINK = 0x0100
RIDEV_DEVNOTIFY = 0x2000
RIM_TYPEMOUSE = 0
RIM_TYPEKEYBOARD = 1
KEY_BREAK = 0x01
KEY_E0 = 0x02
KEY_E1 = 0x04
MOUSE_BUTTONS = ((0x0001, "left"), (0x0004, "right"), (0x0010, "middle"))

SCAN_KEYS = {
    0x01: "Escape", 0x0C: "Minus", 0x0D: "Equal", 0x0E: "Backspace", 0x0F: "Tab",
    0x1A: "BracketLeft", 0x1B: "BracketRight", 0x1C: "Enter", 0x1D: "ControlLeft",
    0x27: "Semicolon", 0x28: "Quote", 0x29: "Backquote", 0x2A: "ShiftLeft",
    0x2B: "Backslash", 0x33: "Comma", 0x34: "Period", 0x35: "Slash", 0x36: "ShiftRight",
    0x38: "AltLeft", 0x39: "Space", 0x3A: "CapsLock", 0x54: "PrintScreen",
    0x57: "F11", 0x58: "F12",
}
SCAN_KEYS.update({code: "Digit" + digit for code, digit in enumerate("1234567890", 0x02)})
SCAN_KEYS.update({code: "Key" + key for code, key in enumerate("QWERTYUIOP", 0x10)})
SCAN_KEYS.update({code: "Key" + key for code, key in enumerate("ASDFGHJKL", 0x1E)})
SCAN_KEYS.update({code: "Key" + key for code, key in enumerate("ZXCVBNM", 0x2C)})
SCAN_KEYS.update({0x3A + number: f"F{number}" for number in range(1, 11)})

EXTENDED_KEYS = {
    0x1D: "ControlRight", 0x37: "PrintScreen", 0x38: "AltRight",
    0x47: "Home", 0x48: "ArrowUp", 0x49: "PageUp", 0x4B: "ArrowLeft",
    0x4D: "ArrowRight", 0x4F: "End", 0x50: "ArrowDown", 0x51: "PageDown",
    0x52: "Insert", 0x53: "Delete", 0x5B: "WinLeft", 0x5C: "WinRight",
}


class InputDevice(ct.Structure):
    _fields_ = [("page", wt.USHORT), ("usage", wt.USHORT), ("flags", wt.DWORD), ("target", wt.HWND)]


class InputHeader(ct.Structure):
    _fields_ = [("kind", wt.DWORD), ("size", wt.DWORD), ("device", wt.HANDLE), ("param", wt.WPARAM)]


class KeyboardInput(ct.Structure):
    _fields_ = [
        ("scan", wt.USHORT), ("flags", wt.USHORT), ("reserved", wt.USHORT),
        ("virtual_key", wt.USHORT), ("message", wt.UINT), ("extra", wt.ULONG),
    ]


class MouseInput(ct.Structure):
    _fields_ = [
        ("flags", wt.USHORT), ("buttons", wt.ULONG), ("raw_buttons", wt.ULONG),
        ("x", wt.LONG), ("y", wt.LONG), ("extra", wt.ULONG),
    ]


class InputPayload(ct.Union):
    _fields_ = [("keyboard", KeyboardInput), ("mouse", MouseInput)]


class RawInput(ct.Structure):
    _fields_ = [("header", InputHeader), ("data", InputPayload)]


class LastInputInfo(ct.Structure):
    _fields_ = [("size", wt.UINT), ("tick", wt.DWORD)]


SubclassProc = ct.WINFUNCTYPE(ct.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM, ct.c_size_t, ct.c_size_t)
user32 = ct.WinDLL("user32", use_last_error=True)
comctl32 = ct.WinDLL("comctl32", use_last_error=True)
kernel32 = ct.WinDLL("kernel32", use_last_error=True)

user32.RegisterRawInputDevices.argtypes = [ct.POINTER(InputDevice), wt.UINT, wt.UINT]
user32.RegisterRawInputDevices.restype = wt.BOOL
user32.GetRawInputData.argtypes = [wt.HANDLE, wt.UINT, ct.c_void_p, ct.POINTER(wt.UINT), wt.UINT]
user32.GetRawInputData.restype = wt.UINT
comctl32.SetWindowSubclass.argtypes = [wt.HWND, SubclassProc, ct.c_size_t, ct.c_size_t]
comctl32.SetWindowSubclass.restype = wt.BOOL
comctl32.RemoveWindowSubclass.argtypes = [wt.HWND, SubclassProc, ct.c_size_t]
comctl32.RemoveWindowSubclass.restype = wt.BOOL
comctl32.DefSubclassProc.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
comctl32.DefSubclassProc.restype = ct.c_ssize_t

user32.GetLastInputInfo.argtypes = [ct.POINTER(LastInputInfo)]
user32.GetLastInputInfo.restype = wt.BOOL
kernel32.GetTickCount64.argtypes = []
kernel32.GetTickCount64.restype = ct.c_uint64
user32.GetForegroundWindow.argtypes = []
user32.GetForegroundWindow.restype = wt.HWND
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ct.POINTER(wt.DWORD)]
user32.GetWindowThreadProcessId.restype = wt.DWORD
kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
kernel32.OpenProcess.restype = wt.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ct.POINTER(wt.DWORD)]
kernel32.QueryFullProcessImageNameW.restype = wt.BOOL
kernel32.CloseHandle.argtypes = [wt.HANDLE]
kernel32.CloseHandle.restype = wt.BOOL
kernel32.CreateMutexW.argtypes = [ct.c_void_p, wt.BOOL, wt.LPCWSTR]
kernel32.CreateMutexW.restype = wt.HANDLE


class InputCounts:
    def __init__(self, increment):
        self.increment = increment
        self.pressed = set()

    def update_keyboard(self, device, scan, flags, virtual_key):
        # Ignore overrun packets and the fake extended Shift prefix on some keys.
        extended = flags & (KEY_E0 | KEY_E1)
        if virtual_key == 0xFF or scan == 0xFF or (extended == KEY_E0 and scan in (0x2A, 0x36)):
            return

        token = (device, scan, extended, virtual_key if not scan else 0)
        if flags & KEY_BREAK:
            self.pressed.discard(token)
            return
        if token in self.pressed:
            return

        # Pause does not always send a break packet.
        if virtual_key != 0x13:
            self.pressed.add(token)
        keys = EXTENDED_KEYS if extended == KEY_E0 else SCAN_KEYS
        name = keys.get(scan, "Other") if extended != KEY_E1 else "Other"
        self.increment("key", name)

    def update_mouse(self, buttons):
        for flag, name in MOUSE_BUTTONS:
            if buttons & flag:
                self.increment("mouse", name)

    def remove_device(self, device):
        self.pressed = {token for token in self.pressed if token[0] != device}


class RawInputCounter:
    def __init__(self, hwnd, increment):
        self.hwnd = hwnd
        self.counts = InputCounts(increment)
        self.running = False
        self._packet = RawInput()
        self._proc = SubclassProc(self._on_message)

    def _register(self, flags, hwnd):
        devices = (InputDevice * 2)(InputDevice(1, 6, flags, hwnd), InputDevice(1, 2, flags, hwnd))
        return user32.RegisterRawInputDevices(devices, len(devices), ct.sizeof(InputDevice))

    def start(self):
        if self.running:
            return
        if not comctl32.SetWindowSubclass(self.hwnd, self._proc, 1, 0):
            raise OSError("无法连接 Windows 输入统计窗口")
        if not self._register(RIDEV_INPUTSINK | RIDEV_DEVNOTIFY, self.hwnd):
            error = ct.WinError(ct.get_last_error())
            comctl32.RemoveWindowSubclass(self.hwnd, self._proc, 1)
            raise error
        self.running = True

    def stop(self):
        if not self.running:
            return
        self.running = False
        self._register(RIDEV_REMOVE, None)
        comctl32.RemoveWindowSubclass(self.hwnd, self._proc, 1)
        self.counts.pressed.clear()

    def _on_message(self, hwnd, message, wparam, lparam, _subclass, _ref_data):
        try:
            if self.running and message == WM_INPUT:
                self._count_packet(lparam)
            elif message == WM_INPUT_DEVICE_CHANGE and wparam == GIDC_REMOVAL:
                self.counts.remove_device(lparam)
        except Exception:
            logging.exception("Unable to count a Windows Raw Input packet")
        return comctl32.DefSubclassProc(hwnd, message, wparam, lparam)

    def _count_packet(self, handle):
        packet = self._packet
        size = wt.UINT(ct.sizeof(packet))
        read = user32.GetRawInputData(handle, RID_INPUT, ct.byref(packet), ct.byref(size), ct.sizeof(InputHeader))
        if read > ct.sizeof(packet):
            return
        payload_size = read - RawInput.data.offset
        if packet.header.kind == RIM_TYPEKEYBOARD and payload_size >= ct.sizeof(KeyboardInput):
            key = packet.data.keyboard
            self.counts.update_keyboard(packet.header.device, key.scan, key.flags, key.virtual_key)
        elif packet.header.kind == RIM_TYPEMOUSE and payload_size >= ct.sizeof(MouseInput):
            self.counts.update_mouse(packet.data.mouse.buttons)


@contextmanager
def recorder_lock(name):
    ct.set_last_error(0)
    handle = kernel32.CreateMutexW(None, False, name)
    if not handle:
        raise ct.WinError(ct.get_last_error())
    try:
        yield ct.get_last_error() != 183  # ERROR_ALREADY_EXISTS
    finally:
        kernel32.CloseHandle(handle)


def foreground_activity(idle_limit_ms=300_000):
    last = LastInputInfo(ct.sizeof(LastInputInfo), 0)
    if not user32.GetLastInputInfo(ct.byref(last)):
        return False, None
    if ((kernel32.GetTickCount64() - last.tick) & 0xFFFFFFFF) >= idle_limit_ms:
        return False, None

    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return False, None
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ct.byref(pid))
    process = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not process:
        return True, None
    try:
        image = ct.create_unicode_buffer(32_768)
        length = wt.DWORD(len(image))
        if kernel32.QueryFullProcessImageNameW(process, 0, image, ct.byref(length)):
            return True, PureWindowsPath(image.value).name.lower()
        return True, None
    finally:
        kernel32.CloseHandle(process)
