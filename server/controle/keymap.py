"""Código de tecla do navegador (KeyboardEvent.code) -> scan code do Windows."""

_LETRAS = "QWERTYUIOP ASDFGHJKL ZXCVBNM"
_BASE = {"Q": 0x10, "A": 0x1E, "Z": 0x2C}

_MAPA: dict[str, tuple[int, bool]] = {}
for linha in _LETRAS.split():
    inicio = _BASE[linha[0]]
    for i, letra in enumerate(linha):
        _MAPA["Key" + letra] = (inicio + i, False)
for i in range(1, 10):
    _MAPA[f"Digit{i}"] = (0x01 + i, False)
_MAPA["Digit0"] = (0x0B, False)
for i in range(1, 11):
    _MAPA[f"F{i}"] = (0x3A + i, False)
_MAPA["F11"] = (0x57, False)
_MAPA["F12"] = (0x58, False)
_MAPA.update({
    "Escape": (0x01, False), "Minus": (0x0C, False), "Equal": (0x0D, False),
    "Backspace": (0x0E, False), "Tab": (0x0F, False), "Enter": (0x1C, False),
    "ControlLeft": (0x1D, False), "ShiftLeft": (0x2A, False), "AltLeft": (0x38, False),
    "Space": (0x39, False), "Slash": (0x35, False), "Period": (0x34, False), "Comma": (0x33, False),
    "ArrowUp": (0x48, True), "ArrowDown": (0x50, True),
    "ArrowLeft": (0x4B, True), "ArrowRight": (0x4D, True),
})


def scan_code(code: str) -> tuple[int, bool] | None:
    return _MAPA.get(code)
