"""Coisas do Windows: iniciar com o Windows, manter acordado, DPI, elevação."""
import ctypes
import winreg
from ctypes import wintypes

RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
NOME = "ControleRemotoPC"


def set_autostart(on: bool, exe_path: str = "", nome: str = NOME) -> None:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, nome, 0, winreg.REG_SZ, f'"{exe_path}"')
        else:
            try:
                winreg.DeleteValue(k, nome)
            except FileNotFoundError:
                pass


def autostart_valor(nome: str = NOME):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as k:
            return winreg.QueryValueEx(k, nome)[0]
    except FileNotFoundError:
        return None


def autostart_ativo(nome: str = NOME) -> bool:
    return autostart_valor(nome) is not None


ES_CONTINUOUS, ES_SYSTEM_REQUIRED, ES_DISPLAY_REQUIRED = 0x80000000, 0x1, 0x2


def manter_acordado(on: bool) -> None:
    """Impede o PC de suspender e a tela de apagar enquanto o programa roda."""
    flags = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED if on else 0)
    ctypes.windll.kernel32.SetThreadExecutionState(flags)


def dpi_real() -> None:
    """Coordenadas em pixels reais (senão o mouse erra com escala 125%/150%)."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_adv = ctypes.WinDLL("advapi32", use_last_error=True)
_k32.OpenProcess.restype = wintypes.HANDLE
_adv.OpenProcessToken.argtypes = (wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE))
_adv.GetTokenInformation.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                     wintypes.DWORD, ctypes.POINTER(wintypes.DWORD))
_k32.CloseHandle.argtypes = (wintypes.HANDLE,)


def processo_elevado(pid: int) -> bool:
    """True se o processo roda como administrador (aí o SendInput não chega nele)."""
    h = _k32.OpenProcess(0x1000, False, pid)
    if not h:
        return False
    try:
        tok = wintypes.HANDLE()
        if not _adv.OpenProcessToken(h, 0x0008, ctypes.byref(tok)):
            return ctypes.get_last_error() == 5  # acesso negado = provavelmente elevado
        try:
            val = wintypes.DWORD()
            n = wintypes.DWORD()
            if _adv.GetTokenInformation(tok, 20, ctypes.byref(val), 4, ctypes.byref(n)):
                return bool(val.value)
            return False
        finally:
            _k32.CloseHandle(tok)
    finally:
        _k32.CloseHandle(h)


def eu_elevado() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False
