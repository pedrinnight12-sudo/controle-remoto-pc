"""Acha as janelas do Roblox e decide a área de captura."""
import ctypes
from ctypes import wintypes

PROCESSO = "robloxplayerbeta.exe"
MIN_LADO = 200


def rotular(lista: list[dict]) -> list[dict]:
    ordenada = sorted(lista, key=lambda j: (j.get("minimizado", False), j["rect"][0], j["rect"][1], j["id"]))
    return [{**j, "label": f"Roblox {i + 1}"} for i, j in enumerate(ordenada)]


def _recortar(rect, desktop):
    if not desktop:
        return rect
    l, t, w, h = rect
    dl, dt, dw, dh = desktop
    nl, nt = max(l, dl), max(t, dt)
    nr, nb = min(l + w, dl + dw), min(t + h, dt + dh)
    return (nl, nt, max(0, nr - nl), max(0, nb - nt))


def _valida(rect) -> bool:
    l, t, w, h = rect
    return w >= MIN_LADO and h >= MIN_LADO and l > -10000 and t > -10000


def _par(rect):
    l, t, w, h = rect
    return (l, t, w - (w % 2), h - (h % 2))


def area_captura(sel_id, lista: list[dict], principal, desktop=None) -> tuple:
    alvo = None
    if sel_id is not None:
        alvo = next((j for j in lista if j["id"] == sel_id), None)
    elif lista:
        alvo = lista[0]
    if alvo and not alvo.get("minimizado"):
        rect = _recortar(alvo["rect"], desktop)
        if _valida(rect):
            return _par(rect)
    return _par(principal)


# ---------------- Windows ----------------
_u32 = ctypes.WinDLL("user32", use_last_error=True)
_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_u32.EnumWindows.argtypes = (_WNDENUMPROC, wintypes.LPARAM)
_u32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
_u32.IsWindowVisible.argtypes = (wintypes.HWND,)
_u32.GetClientRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
_u32.ClientToScreen.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.POINT))
_u32.SetForegroundWindow.argtypes = (wintypes.HWND,)
_u32.GetForegroundWindow.restype = wintypes.HWND
_u32.IsIconic.argtypes = (wintypes.HWND,)
_u32.ShowWindow.argtypes = (wintypes.HWND, ctypes.c_int)
_k32.OpenProcess.restype = wintypes.HANDLE
_k32.QueryFullProcessImageNameW.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))
_k32.CloseHandle.argtypes = (wintypes.HANDLE,)


def _nome_processo(pid: int) -> str:
    h = _k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        n = wintypes.DWORD(1024)
        if _k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
            return buf.value.rsplit("\\", 1)[-1].lower()
        return ""
    finally:
        _k32.CloseHandle(h)


def _rect_cliente(hwnd):
    r = wintypes.RECT()
    if not _u32.GetClientRect(hwnd, ctypes.byref(r)):
        return None
    p = wintypes.POINT(0, 0)
    _u32.ClientToScreen(hwnd, ctypes.byref(p))
    return (p.x, p.y, r.right - r.left, r.bottom - r.top)


def listar_roblox() -> list[dict]:
    achadas = []
    cache: dict[int, str] = {}

    def cb(hwnd, _):
        if not _u32.IsWindowVisible(hwnd):
            return True
        pid = wintypes.DWORD()
        _u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        nome = cache.get(pid.value)
        if nome is None:
            nome = cache[pid.value] = _nome_processo(pid.value)
        if nome == PROCESSO:
            if _u32.IsIconic(hwnd):
                achadas.append({"id": int(hwnd), "pid": pid.value, "rect": (0, 0, 0, 0), "minimizado": True})
                return True
            rect = _rect_cliente(hwnd)
            if rect and rect[2] > 0 and rect[3] > 0:
                achadas.append({"id": int(hwnd), "pid": pid.value, "rect": rect})
        return True

    _u32.EnumWindows(_WNDENUMPROC(cb), 0)
    return rotular(achadas)


def monitor_principal() -> tuple:
    return (0, 0, _u32.GetSystemMetrics(0), _u32.GetSystemMetrics(1))


def desktop_virtual() -> tuple:
    g = _u32.GetSystemMetrics
    return (g(76), g(77), g(78), g(79))


def trazer_frente(hwnd: int) -> None:
    """Traz a janela pra frente. Usa um toque de Alt (o Windows exige uma tecla para trocar o foco)."""
    if _u32.GetForegroundWindow() == hwnd:
        return
    if _u32.IsIconic(hwnd):
        _u32.ShowWindow(hwnd, 9)  # SW_RESTORE
    # Truque do Alt: o Windows só deixa trocar o foco depois de uma tecla.
    _u32.keybd_event(0x12, 0, 0, 0)
    _u32.SetForegroundWindow(hwnd)
    _u32.keybd_event(0x12, 0, 2, 0)
