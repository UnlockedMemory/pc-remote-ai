"""Windows system control via native Win32 ctypes (mouse, keyboard, media, power, network info)."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import socket
import subprocess
import time
import uuid

user32 = ctypes.WinDLL("user32", use_last_error=True)

# Constants for SendInput
INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_HWHEEL = 0x01000

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

WHEEL_DELTA = 120

# Virtual-Key codes
VK = {
    "backspace": 0x08,
    "tab": 0x09,
    "enter": 0x0D,
    "shift": 0x10,
    "ctrl": 0x11,
    "alt": 0x12,
    "escape": 0x1B,
    "space": 0x20,
    "page_up": 0x21,
    "page_down": 0x22,
    "end": 0x23,
    "home": 0x24,
    "left": 0x25,
    "up": 0x26,
    "right": 0x27,
    "down": 0x28,
    "prtscr": 0x2C,
    "delete": 0x2E,
    "win": 0x5B,
    "f11": 0x7A,
    "vol_mute": 0xAD,
    "vol_down": 0xAE,
    "vol_up": 0xAF,
    "next_track": 0xB0,
    "prev_track": 0xB1,
    "media_stop": 0xB2,
    "play_pause": 0xB3,
    "c": 0x43,
    "d": 0x44,
    "v": 0x56,
    "w": 0x57,
    "z": 0x5A,
}


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(wintypes.ULONG)),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(wintypes.ULONG)),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _anonymous_ = ("_u",)
    _fields_ = [
        ("type", wintypes.DWORD),
        ("_u", _INPUT_UNION),
    ]


def _send_inputs(*inputs: INPUT) -> None:
    arr = (INPUT * len(inputs))(*inputs)
    user32.SendInput(len(inputs), ctypes.byref(arr), ctypes.sizeof(INPUT))


def move_mouse(dx: int, dy: int) -> None:
    inp = INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(dx=int(dx), dy=int(dy), dwFlags=MOUSEEVENTF_MOVE))
    _send_inputs(inp)


def click_mouse(button: str = "left", double: bool = False) -> None:
    if button == "right":
        down, up = MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP
    elif button == "middle":
        down, up = MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP
    else:
        down, up = MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP

    count = 2 if double else 1
    for _ in range(count):
        _send_inputs(
            INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(dwFlags=down)),
            INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(dwFlags=up)),
        )
        if double:
            time.sleep(0.05)


def scroll_mouse(dy: int = 0, dx: int = 0) -> None:
    if dy != 0:
        # Windows positive = scroll up, negative = scroll down
        amount = int(dy * WHEEL_DELTA)
        _send_inputs(
            INPUT(
                type=INPUT_MOUSE,
                mi=MOUSEINPUT(mouseData=ctypes.c_ulong(amount & 0xFFFFFFFF).value, dwFlags=MOUSEEVENTF_WHEEL),
            )
        )
    if dx != 0:
        amount = int(dx * WHEEL_DELTA)
        _send_inputs(
            INPUT(
                type=INPUT_MOUSE,
                mi=MOUSEINPUT(mouseData=ctypes.c_ulong(amount & 0xFFFFFFFF).value, dwFlags=MOUSEEVENTF_HWHEEL),
            )
        )


def press_vk(vk_code: int) -> None:
    _send_inputs(
        INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=vk_code, dwFlags=0)),
        INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=vk_code, dwFlags=KEYEVENTF_KEYUP)),
    )


def press_combo(vk_codes: list[int]) -> None:
    downs = [INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=code, dwFlags=0)) for code in vk_codes]
    ups = [
        INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=code, dwFlags=KEYEVENTF_KEYUP))
        for code in reversed(vk_codes)
    ]
    _send_inputs(*downs, *ups)


def trigger_key(name: str) -> bool:
    name = name.lower().strip()
    combos = {
        "alt_tab": [VK["alt"], VK["tab"]],
        "win_d": [VK["win"], VK["d"]],
        "ctrl_w": [VK["ctrl"], VK["w"]],
        "ctrl_c": [VK["ctrl"], VK["c"]],
        "ctrl_v": [VK["ctrl"], VK["v"]],
        "ctrl_z": [VK["ctrl"], VK["z"]],
    }
    if name in combos:
        press_combo(combos[name])
        return True
    if name in VK:
        press_vk(VK[name])
        return True
    return False


def type_text(text: str) -> None:
    """Types arbitrary Unicode text (including Cyrillic/emoji) using KEYEVENTF_UNICODE."""
    inputs: list[INPUT] = []
    for ch in text:
        if ch == "\n":
            inputs.append(INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=VK["enter"], dwFlags=0)))
            inputs.append(INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=VK["enter"], dwFlags=KEYEVENTF_KEYUP)))
            continue
        code = ord(ch)
        inputs.append(INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=0, wScan=code, dwFlags=KEYEVENTF_UNICODE)))
        inputs.append(
            INPUT(
                type=INPUT_KEYBOARD,
                ki=KEYBDINPUT(wVk=0, wScan=code, dwFlags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP),
            )
        )
    if inputs:
        _send_inputs(*inputs)


def power_action(action: str) -> tuple[bool, str]:
    action = action.lower().strip()
    if action == "lock":
        user32.LockWorkStation()
        return True, "Экран заблокирован"
    if action == "sleep":
        # Suspend without hibernation: SetSuspendState(False, True, False)
        powrprof = ctypes.WinDLL("powrprof", use_last_error=True)
        powrprof.SetSuspendState(False, True, False)
        return True, "ПК переведён в режим сна"
    if action == "shutdown":
        subprocess.Popen(["shutdown", "/s", "/t", "5"], creationflags=subprocess.CREATE_NO_WINDOW)
        return True, "Выключение ПК через 5 секунд"
    if action == "restart":
        subprocess.Popen(["shutdown", "/r", "/t", "5"], creationflags=subprocess.CREATE_NO_WINDOW)
        return True, "Перезагрузка ПК через 5 секунд"
    if action == "cancel_shutdown":
        subprocess.Popen(["shutdown", "/a"], creationflags=subprocess.CREATE_NO_WINDOW)
        return True, "Запланированное выключение отменено"
    return False, f"Неизвестная команда питания: {action}"


def get_local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def get_mac_address() -> str:
    node = uuid.getnode()
    return ":".join(f"{(node >> ele) & 0xFF:02X}" for ele in range(40, -1, -8))
