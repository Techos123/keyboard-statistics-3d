"""Windows controls for the desktop recorder, using only ctypes."""

import ctypes as ct
from ctypes import wintypes as wt
import logging
from pathlib import Path
import sys

from windows_activity import kernel32, user32
from windows_startup import is_startup_enabled, set_startup_enabled


WindowProc = ct.WINFUNCTYPE(ct.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)


class WindowClass(ct.Structure):
    _fields_ = [
        ("style", wt.UINT), ("proc", WindowProc), ("class_extra", ct.c_int), ("window_extra", ct.c_int),
        ("instance", wt.HINSTANCE), ("icon", wt.HICON), ("cursor", wt.HANDLE), ("background", wt.HBRUSH),
        ("menu_name", wt.LPCWSTR), ("class_name", wt.LPCWSTR),
    ]


class NotifyIconData(ct.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD), ("hWnd", wt.HWND), ("uID", wt.UINT),
        ("uFlags", wt.UINT), ("uCallbackMessage", wt.UINT), ("hIcon", wt.HICON),
        ("szTip", wt.WCHAR * 128), ("dwState", wt.DWORD), ("dwStateMask", wt.DWORD),
        ("szInfo", wt.WCHAR * 256), ("uTimeoutOrVersion", wt.UINT),
        ("szInfoTitle", wt.WCHAR * 64), ("dwInfoFlags", wt.DWORD),
        ("guidItem", ct.c_byte * 16), ("hBalloonIcon", wt.HICON),
    ]


gdi32 = ct.WinDLL("gdi32", use_last_error=True)
for library, functions in (
    (kernel32, {"GetModuleHandleW": (wt.HMODULE, wt.LPCWSTR)}),
    (gdi32, {"GetStockObject": (wt.HGDIOBJ, ct.c_int)}),
    (user32, {
        "AdjustWindowRectEx": (wt.BOOL, ct.POINTER(wt.RECT), wt.DWORD, wt.BOOL, wt.DWORD),
        "CreateWindowExW": (wt.HWND, wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
                          ct.c_int, ct.c_int, ct.c_int, ct.c_int, wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID),
        "DefWindowProcW": (ct.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM),
        "DestroyWindow": (wt.BOOL, wt.HWND),
        "DestroyIcon": (wt.BOOL, wt.HICON),
        "CreatePopupMenu": (wt.HMENU,),
        "AppendMenuW": (wt.BOOL, wt.HMENU, wt.UINT, ct.c_size_t, wt.LPCWSTR),
        "TrackPopupMenu": (wt.BOOL, wt.HMENU, wt.UINT, ct.c_int, ct.c_int, ct.c_int, wt.HWND, ct.c_void_p),
        "DestroyMenu": (wt.BOOL, wt.HMENU),
        "GetCursorPos": (wt.BOOL, ct.POINTER(wt.POINT)),
        "SetForegroundWindow": (wt.BOOL, wt.HWND),
        "PostMessageW": (wt.BOOL, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM),
        "LoadImageW": (wt.HANDLE, wt.HINSTANCE, wt.LPCWSTR, wt.UINT, ct.c_int, ct.c_int, wt.UINT),
        "DispatchMessageW": (ct.c_ssize_t, ct.POINTER(wt.MSG)),
        "GetMessageW": (wt.BOOL, ct.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT),
        "IsDialogMessageW": (wt.BOOL, wt.HWND, ct.POINTER(wt.MSG)),
        "IsWindow": (wt.BOOL, wt.HWND),
        "LoadCursorW": (wt.HANDLE, wt.HINSTANCE, ct.c_void_p),
        "MessageBoxW": (ct.c_int, wt.HWND, wt.LPCWSTR, wt.LPCWSTR, wt.UINT),
        "PostQuitMessage": (None, ct.c_int),
        "RegisterClassW": (wt.ATOM, ct.POINTER(WindowClass)),
        "SendMessageW": (ct.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM),
        "SetTimer": (ct.c_size_t, wt.HWND, ct.c_size_t, wt.UINT, ct.c_void_p),
        "SetWindowTextW": (wt.BOOL, wt.HWND, wt.LPCWSTR),
        "ShowWindow": (wt.BOOL, wt.HWND, ct.c_int),
        "TranslateMessage": (wt.BOOL, ct.POINTER(wt.MSG)),
        "UnregisterClassW": (wt.BOOL, wt.LPCWSTR, wt.HINSTANCE),
    }),
):
    for name, (result, *arguments) in functions.items():
        function = getattr(library, name)
        function.argtypes = arguments
        function.restype = result

shell32 = ct.WinDLL("shell32", use_last_error=True)
shell32.Shell_NotifyIconW.argtypes = [wt.DWORD, ct.POINTER(NotifyIconData)]
shell32.Shell_NotifyIconW.restype = wt.BOOL


WM_DESTROY = 0x0002
WM_CLOSE = 0x0010
WM_SIZE = 0x0005
WM_SETFONT = 0x0030
WM_COMMAND = 0x0111
WM_TIMER = 0x0113
WM_NULL = 0x0000
WM_APP = 0x8000
WM_TRAY = WM_APP + 1
WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONUP = 0x0205
WS_CHILD = 0x40000000
WS_VISIBLE = 0x10000000
WS_VSCROLL = 0x00200000
WS_TABSTOP = 0x00010000
WINDOW_STYLE = 0x00C00000 | 0x00080000 | 0x00020000  # caption, system menu, minimize
CW_USEDEFAULT = -0x80000000
SW_SHOW = 5
SW_HIDE = 0
SIZE_MINIMIZED = 1
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP = 1, 2, 4
IMAGE_ICON = 1
LR_LOADFROMFILE, LR_DEFAULTSIZE = 0x0010, 0x0040
TPM_RIGHTBUTTON, TPM_RETURNCMD = 0x0002, 0x0100
MF_STRING, MF_SEPARATOR, MF_CHECKED = 0x0000, 0x0800, 0x0008
CB_ADDSTRING = 0x0143
CB_GETCURSEL = 0x0147
CB_SETCURSEL = 0x014E
CBN_SELCHANGE = 1
LB_ADDSTRING = 0x0180
LB_RESETCONTENT = 0x0184
LB_SETTABSTOPS = 0x0192
TOGGLE_ID, BROWSER_ID, DAY_ID = 101, 102, 103
TRAY_WINDOW_ID, TRAY_BROWSER_ID, TRAY_TOGGLE_ID, TRAY_STARTUP_ID, TRAY_EXIT_ID = 201, 202, 203, 204, 205


def alert(title, message, *, hwnd=None, error=False):
    user32.MessageBoxW(hwnd, message, title, 0x10 if error else 0x40)


def send_string(handle, message, text):
    value = ct.c_wchar_p(text)
    user32.SendMessageW(handle, message, 0, ct.cast(value, ct.c_void_p).value)


class RecorderWindow:
    def __init__(self):
        self.instance = kernel32.GetModuleHandleW(None)
        self._window_proc = WindowProc(self._dispatch)
        self._class_name = "KeyboardStatsRecorder"
        self._controller = None
        self._rows = None
        self._tray_data = None
        self._tray_installed = False
        self._icon = None
        self.hwnd = None
        window_class = WindowClass(
            0, self._window_proc, 0, 0, self.instance, None,
            user32.LoadCursorW(None, 32512), 16, None, self._class_name,
        )
        if not user32.RegisterClassW(ct.byref(window_class)):
            raise ct.WinError(ct.get_last_error())

        try:
            rect = wt.RECT(0, 0, 550, 348)
            user32.AdjustWindowRectEx(ct.byref(rect), WINDOW_STYLE, False, 0)
            self.hwnd = user32.CreateWindowExW(
                0, self._class_name, "键盘统计 · 本机记录端", WINDOW_STYLE, CW_USEDEFAULT, CW_USEDEFAULT,
                rect.right - rect.left, rect.bottom - rect.top, None, None, self.instance, None,
            )
            if not self.hwnd:
                raise ct.WinError(ct.get_last_error())
            self._create_controls()
            self._install_tray_icon()
        except Exception:
            self.destroy()
            raise

    def _control(self, kind, title, x, y, width, height, style=0, identifier=None, extended=0):
        handle = user32.CreateWindowExW(
            extended, kind, title, WS_CHILD | WS_VISIBLE | style, x, y, width, height,
            self.hwnd, identifier, self.instance, None,
        )
        if not handle:
            raise ct.WinError(ct.get_last_error())
        user32.SendMessageW(handle, WM_SETFONT, gdi32.GetStockObject(17), 1)  # DEFAULT_GUI_FONT
        return handle

    def _create_controls(self):
        self.status = self._control("STATIC", "已暂停", 20, 18, 510, 22)
        self.summary = self._control("STATIC", "", 20, 48, 510, 34)
        self._control("STATIC", "前台应用用时", 20, 90, 200, 20)
        self.day = self._control("COMBOBOX", "", 420, 84, 110, 110, WS_TABSTOP | 3, DAY_ID)
        for label in ("今天", "昨天", "前天"):
            send_string(self.day, CB_ADDSTRING, label)
        user32.SendMessageW(self.day, CB_SETCURSEL, 0, 0)
        self.apps = self._control(
            "LISTBOX", "", 20, 116, 510, 146, WS_TABSTOP | WS_VSCROLL | 0x0180, extended=0x0200,
        )
        tab_stop = ct.c_int(245)
        user32.SendMessageW(self.apps, LB_SETTABSTOPS, 1, ct.addressof(tab_stop))
        self.toggle = self._control("BUTTON", "开始统计", 20, 278, 106, 30, WS_TABSTOP, TOGGLE_ID)
        self._control("BUTTON", "打开 3D 网页", 136, 278, 120, 30, WS_TABSTOP, BROWSER_ID)
        self.warning = self._control("STATIC", "", 20, 320, 510, 20)

    def selected_day(self):
        index = user32.SendMessageW(self.day, CB_GETCURSEL, 0, 0)
        return max(0, index)

    def show_totals(self, summary, rows):
        user32.SetWindowTextW(self.summary, summary)
        if rows != self._rows:
            user32.SendMessageW(self.apps, LB_RESETCONTENT, 0, 0)
            for app, duration in rows:
                send_string(self.apps, LB_ADDSTRING, app + "\t" + duration)
            self._rows = rows

    def show_status(self, running):
        user32.SetWindowTextW(self.toggle, "暂停统计" if running else "开始统计")
        user32.SetWindowTextW(self.status, "正在统计 · 关闭窗口后在托盘继续" if running else "已暂停")
        self._update_tray_tooltip(running)

    def show_warning(self, warning):
        user32.SetWindowTextW(self.warning, warning)

    def alert(self, title, message, *, error=False):
        alert(title, message, hwnd=self.hwnd, error=error)

    def run(self, controller, refresh_ms, *, background=False):
        self._controller = controller
        if not user32.SetTimer(self.hwnd, 1, refresh_ms, None):
            raise ct.WinError(ct.get_last_error())
        if not background:
            self.show_window()
        message = wt.MSG()
        while (status := user32.GetMessageW(ct.byref(message), None, 0, 0)) > 0:
            if not user32.IsDialogMessageW(self.hwnd, ct.byref(message)):
                user32.TranslateMessage(ct.byref(message))
                user32.DispatchMessageW(ct.byref(message))
        if status < 0:
            raise ct.WinError(ct.get_last_error())

    def destroy(self):
        self._remove_tray_icon()
        if self.hwnd and user32.IsWindow(self.hwnd):
            user32.DestroyWindow(self.hwnd)
        if self._icon:
            user32.DestroyIcon(self._icon)
            self._icon = None
        user32.UnregisterClassW(self._class_name, self.instance)

    def show_window(self):
        if self.hwnd and user32.IsWindow(self.hwnd):
            user32.ShowWindow(self.hwnd, SW_SHOW)
            user32.SetForegroundWindow(self.hwnd)

    def exit(self):
        self.destroy()

    def _install_tray_icon(self):
        if getattr(sys, "frozen", False):
            icon_path = Path(sys._MEIPASS) / "app.ico"
        else:
            icon_path = Path(__file__).resolve().with_name("app.ico")
        if icon_path.is_file():
            self._icon = user32.LoadImageW(
                None, str(icon_path), IMAGE_ICON, 0, 0, LR_LOADFROMFILE | LR_DEFAULTSIZE,
            )
        if not self._icon:
            standard_icon = ct.cast(ct.c_void_p(32512), wt.LPCWSTR)
            self._icon = user32.LoadImageW(None, standard_icon, IMAGE_ICON, 0, 0, 0x00008000)
        if not self._icon:
            raise ct.WinError(ct.get_last_error())

        self._tray_data = NotifyIconData()
        self._tray_data.cbSize = ct.sizeof(NotifyIconData)
        self._tray_data.hWnd = self.hwnd
        self._tray_data.uID = 1
        self._tray_data.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        self._tray_data.uCallbackMessage = WM_TRAY
        self._tray_data.hIcon = self._icon
        self._tray_data.szTip = "键盘统计 · 正在启动"
        if not shell32.Shell_NotifyIconW(NIM_ADD, ct.byref(self._tray_data)):
            raise ct.WinError(ct.get_last_error())
        self._tray_installed = True

    def _update_tray_tooltip(self, running):
        if not self._tray_installed:
            return
        self._tray_data.uFlags = NIF_TIP
        self._tray_data.szTip = "键盘统计 · 正在记录" if running else "键盘统计 · 已暂停"
        shell32.Shell_NotifyIconW(NIM_MODIFY, ct.byref(self._tray_data))
        self._tray_data.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP

    def _remove_tray_icon(self):
        if self._tray_installed:
            shell32.Shell_NotifyIconW(NIM_DELETE, ct.byref(self._tray_data))
            self._tray_installed = False

    def _show_tray_menu(self):
        menu = user32.CreatePopupMenu()
        if not menu:
            return
        user32.AppendMenuW(menu, MF_STRING, TRAY_WINDOW_ID, "打开统计窗口")
        user32.AppendMenuW(menu, MF_STRING, TRAY_BROWSER_ID, "打开 3D 键盘网页")
        toggle_label = "暂停统计" if self._controller.counter.running else "开始统计"
        user32.AppendMenuW(menu, MF_STRING, TRAY_TOGGLE_ID, toggle_label)
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        startup_flags = MF_STRING | (MF_CHECKED if is_startup_enabled() else 0)
        user32.AppendMenuW(menu, startup_flags, TRAY_STARTUP_ID, "开机时自动启动")
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(menu, MF_STRING, TRAY_EXIT_ID, "退出")
        point = wt.POINT()
        if user32.GetCursorPos(ct.byref(point)):
            user32.SetForegroundWindow(self.hwnd)
            command = user32.TrackPopupMenu(
                menu, TPM_RIGHTBUTTON | TPM_RETURNCMD, point.x, point.y, 0, self.hwnd, None,
            )
            user32.PostMessageW(self.hwnd, WM_NULL, 0, 0)
            if command:
                user32.SendMessageW(self.hwnd, WM_COMMAND, command, 0)
        user32.DestroyMenu(menu)

    def _dispatch(self, hwnd, message, wparam, lparam):
        if message == WM_DESTROY:
            user32.PostQuitMessage(0)
            return 0
        if message == WM_TRAY:
            event = lparam & 0xFFFF
            if event in (WM_LBUTTONUP, WM_LBUTTONDBLCLK):
                self.show_window()
            elif event == WM_RBUTTONUP:
                self._show_tray_menu()
            return 0
        if message == WM_SIZE and wparam == SIZE_MINIMIZED:
            user32.ShowWindow(hwnd, SW_HIDE)
            return 0
        controller = self._controller
        if controller:
            try:
                if message == WM_CLOSE:
                    user32.ShowWindow(hwnd, SW_HIDE)
                    return 0
                if message == WM_TIMER and wparam == 1:
                    controller.refresh()
                    return 0
                if message == WM_COMMAND:
                    control = wparam & 0xFFFF
                    notification = (wparam >> 16) & 0xFFFF
                    if control == TOGGLE_ID and notification == 0:
                        controller.toggle()
                    elif control == BROWSER_ID and notification == 0:
                        controller.open_web()
                    elif control == DAY_ID and notification == CBN_SELCHANGE:
                        controller.refresh_totals()
                    elif control == TRAY_WINDOW_ID:
                        self.show_window()
                    elif control == TRAY_BROWSER_ID:
                        controller.open_web()
                    elif control == TRAY_TOGGLE_ID:
                        controller.toggle()
                    elif control == TRAY_STARTUP_ID:
                        try:
                            set_startup_enabled(not is_startup_enabled())
                        except OSError as error:
                            self.alert("开机启动设置失败", str(error), error=True)
                    elif control == TRAY_EXIT_ID:
                        controller.exit()
                    else:
                        return user32.DefWindowProcW(hwnd, message, wparam, lparam)
                    return 0
            except Exception:
                logging.exception("Recorder window message failed")
                return 0
        return user32.DefWindowProcW(hwnd, message, wparam, lparam)
