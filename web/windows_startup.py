"""Current-user Windows startup registration for the keyboard recorder."""

from pathlib import Path
import sys
import winreg


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "KeyboardStatistics"
STARTUP_ARGUMENT = "--startup"


def startup_command():
    if getattr(sys, "frozen", False):
        executable = Path(sys.executable)
        return f'"{executable}" {STARTUP_ARGUMENT}'
    else:
        executable = Path(sys.executable)
        if executable.name.lower() == "python.exe":
            executable = executable.with_name("pythonw.exe")
        script = Path(__file__).resolve().parent / "recorder.py"
        return f'"{executable}" -B "{script}" {STARTUP_ARGUMENT}'


def is_startup_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_QUERY_VALUE) as key:
            value, _kind = winreg.QueryValueEx(key, RUN_VALUE)
    except FileNotFoundError:
        return False
    return value == startup_command()


def set_startup_enabled(enabled):
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, RUN_VALUE, 0, winreg.REG_SZ, startup_command())
        else:
            try:
                winreg.DeleteValue(key, RUN_VALUE)
            except FileNotFoundError:
                pass
