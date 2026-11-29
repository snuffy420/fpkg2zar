"""Per-user Windows Explorer context menu integration for .pkg files."""
from __future__ import annotations

import os
import subprocess
import sys

MENU_ROOT = r"Software\Classes\SystemFileAssociations\.pkg\shell"
ACTIONS = {
    "fPKG2Zar.Inspect": ("Inspect with fPKG2Zar", "--explorer-inspect"),
    "fPKG2Zar.Convert": ("Convert to ZAR", "--explorer-convert"),
    "fPKG2Zar.ConvertLast": ("Convert using last settings", "--explorer-convert-last"),
}


def command_prefix() -> list[str]:
    if getattr(sys, "frozen", False):
        return [os.path.abspath(sys.executable)]
    return [sys.executable, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "run_gui.py"))]


def _quote(parts: list[str]) -> str:
    return subprocess.list2cmdline(parts)


def install() -> None:
    if os.name != "nt":
        raise OSError("Explorer integration is only available on Windows.")
    import winreg
    exe = command_prefix()
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, MENU_ROOT) as root:
        for key, (label, action) in ACTIONS.items():
            with winreg.CreateKey(root, key) as item:
                winreg.SetValueEx(item, "MUIVerb", 0, winreg.REG_SZ, label)
                winreg.SetValueEx(item, "Icon", 0, winreg.REG_SZ, exe[0])
            with winreg.CreateKey(root, key + r"\command") as command:
                value = _quote(exe + [action]) + ' "%1"'
                winreg.SetValueEx(command, None, 0, winreg.REG_SZ, value)
    try:
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
    except Exception:
        pass


def _delete_tree(root, subkey: str) -> None:
    import winreg
    try:
        with winreg.OpenKey(root, subkey, 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
            while True:
                try:
                    child = winreg.EnumKey(key, 0)
                except OSError:
                    break
                _delete_tree(root, subkey + "\\" + child)
        winreg.DeleteKey(root, subkey)
    except FileNotFoundError:
        pass


def uninstall() -> None:
    if os.name != "nt":
        return
    import winreg
    for key in ACTIONS:
        _delete_tree(winreg.HKEY_CURRENT_USER, MENU_ROOT + "\\" + key)
    try:
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
    except Exception:
        pass


def is_installed() -> bool:
    if os.name != "nt":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, MENU_ROOT + "\\fPKG2Zar.Inspect\\command") as key:
            current, _ = winreg.QueryValueEx(key, None)
        return os.path.normcase(os.path.abspath(sys.executable)) in os.path.normcase(current)
    except OSError:
        return False
