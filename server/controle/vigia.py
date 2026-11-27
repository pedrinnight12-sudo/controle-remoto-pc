"""Vigia do farm: percebe tela parada, Roblox fechado/aberto e volta ao normal."""
from dataclasses import dataclass

LIMIAR = 2.0  # diferença média (0-255) abaixo disso = "tela igual"


@dataclass(frozen=True)
class Evento:
    tipo: str   # parado | voltou | fechou | abriu
    label: str


def diferente(a: bytes, b: bytes, limiar: float = LIMIAR) -> bool:
    if len(a) != len(b) or not a:
        return True
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a) >= limiar


class Vigia:
    def __init__(self, minutos_parado: float = 5, limiar: float = LIMIAR):
        self.segundos = minutos_parado * 60
        self.limiar = limiar
        self.janelas: dict = {}  # id -> {label, thumb, mudou, parado}
        self.primeira = True

    def amostra(self, agora: float, janelas: dict) -> list[Evento]:
        ev: list[Evento] = []
        for jid in list(self.janelas):
            if jid not in janelas:
                ev.append(Evento("fechou", self.janelas.pop(jid)["label"]))
        for jid, (label, thumb) in janelas.items():
            est = self.janelas.get(jid)
            if est is None:
                self.janelas[jid] = {"label": label, "thumb": thumb, "mudou": agora, "parado": False}
                if not self.primeira:
                    ev.append(Evento("abriu", label))
                continue
            est["label"] = label
            if thumb is None:
                continue
            if est["thumb"] is None or diferente(est["thumb"], thumb, self.limiar):
                est["thumb"], est["mudou"] = thumb, agora
                if est["parado"]:
                    est["parado"] = False
                    ev.append(Evento("voltou", label))
            elif not est["parado"] and agora - est["mudou"] >= self.segundos:
                est["parado"] = True
                ev.append(Evento("parado", label))
        self.primeira = False
        return ev


def miniatura(rect) -> bytes | None:
    """Miniatura 32x18 em cinza da área da janela (todas as telas)."""
    try:
        from PIL import ImageGrab
        l, t, w, h = rect
        img = ImageGrab.grab(bbox=(l, t, l + w, t + h), all_screens=True)
        return img.convert("L").resize((32, 18)).tobytes()
    except Exception:
        return None
