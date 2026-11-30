"""Teclado e mouse no PC. InputState lembra o que está apertado para soltar tudo."""
import ctypes
import time
from ctypes import wintypes

from .keymap import scan_code

BOTOES = ("left", "right")


class InputState:
    def __init__(self, backend):
        self.b = backend
        self.pressed: set[str] = set()

    def key(self, code: str, down: bool) -> None:
        sc = scan_code(code)
        if sc is None:
            return
        nome = code
        if down == (nome in self.pressed):
            return
        (self.pressed.add if down else self.pressed.discard)(nome)
        self.b.key(sc[0], sc[1], down)

    def mouse_btn(self, button: str, down: bool) -> None:
        if button not in BOTOES:
            return
        nome = "mouse:" + button
        if down == (nome in self.pressed):
            return
        (self.pressed.add if down else self.pressed.discard)(nome)
        self.b.button(button, down)

    def click(self, button: str) -> None:
        self.mouse_btn(button, True)
        self.mouse_btn(button, False)

    def mouse_abs(self, x: float, y: float, rect) -> None:
        l, t, w, h = rect
        x = min(max(float(x), 0.0), 1.0)
        y = min(max(float(y), 0.0), 1.0)
        px = l + min(int(x * w), w - 1)
        py = t + min(int(y * h), h - 1)
        self.b.move_abs(px, py)

    def mouse_rel(self, dx, dy) -> None:
        dx, dy = int(dx), int(dy)
        if dx or dy:
            self.b.move_rel(dx, dy)

    def wheel(self, n) -> None:
        """Roda do mouse: positivo = aproxima (zoom da câmera no Roblox)."""
        n = max(-10, min(10, int(n)))
        if n:
            self.b.wheel(n)

    def text(self, s: str, enter: bool = False) -> None:
        for ch in str(s)[:200]:
            self.b.unicode(ch)
        if enter:
            sc = scan_code("Enter")
            self.b.key(sc[0], sc[1], True)
            self.b.key(sc[0], sc[1], False)

    def release_all(self) -> None:
        for nome in list(self.pressed):
            if nome.startswith("mouse:"):
                self.mouse_btn(nome[6:], False)
            else:
                self.key(nome, False)


class PingWatch:
    """Sem ping por `timeout` segundos -> solta tudo (personagem não anda sozinho)."""

    def __init__(self, state: InputState, timeout: float = 2.5, clock=time.monotonic):
        self.state, self.timeout, self.clock = state, timeout, clock
        self.ultimo = clock()

    def ping(self) -> None:
        self.ultimo = self.clock()

    def check(self) -> bool:
        if self.clock() - self.ultimo > self.timeout and self.state.pressed:
            self.state.release_all()
            return True
        return False


# ---------------- Windows (ctypes SendInput) ----------------
ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class _U(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP, KEYEVENTF_UNICODE, KEYEVENTF_SCANCODE = 0x1, 0x2, 0x4, 0x8
MOUSEEVENTF_MOVE, MOUSEEVENTF_ABSOLUTE, MOUSEEVENTF_VIRTUALDESK = 0x1, 0x8000, 0x4000
_BTN = {("left", True): 0x2, ("left", False): 0x4, ("right", True): 0x8, ("right", False): 0x10}


class WinBackend:
    def __init__(self):
        self.u32 = ctypes.WinDLL("user32", use_last_error=True)
        self.u32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)

    def _send(self, *inps):
        arr = (INPUT * len(inps))(*inps)
        self.u32.SendInput(len(inps), arr, ctypes.sizeof(INPUT))

    def _k(self, vk=0, scan=0, flags=0):
        i = INPUT(type=1)
        i.u.ki = KEYBDINPUT(vk, scan, flags, 0, 0)
        return i

    def _m(self, dx=0, dy=0, flags=0):
        i = INPUT(type=0)
        i.u.mi = MOUSEINPUT(dx, dy, 0, flags, 0, 0)
        return i

    def key(self, scan, ext, down):
        f = KEYEVENTF_SCANCODE | (KEYEVENTF_EXTENDEDKEY if ext else 0) | (0 if down else KEYEVENTF_KEYUP)
        self._send(self._k(scan=scan, flags=f))

    def unicode(self, ch):
        b = ch.encode("utf-16-le")
        for i in range(0, len(b), 2):
            code = int.from_bytes(b[i:i + 2], "little")
            self._send(self._k(scan=code, flags=KEYEVENTF_UNICODE),
                       self._k(scan=code, flags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP))

    def button(self, b, down):
        self._send(self._m(flags=_BTN[(b, down)]))

    def move_abs(self, x, y):
        g = self.u32.GetSystemMetrics
        vx, vy, vw, vh = g(76), g(77), g(78), g(79)
        nx = int((x - vx) * 65535 / max(vw - 1, 1))
        ny = int((y - vy) * 65535 / max(vh - 1, 1))
        self._send(self._m(nx, ny, MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK))

    def move_rel(self, dx, dy):
        self._send(self._m(dx, dy, MOUSEEVENTF_MOVE))

    def wheel(self, n):
        i = INPUT(type=0)
        i.u.mi = MOUSEINPUT(0, 0, ctypes.c_uint32(n * 120).value, 0x0800, 0, 0)  # MOUSEEVENTF_WHEEL
        self._send(i)
