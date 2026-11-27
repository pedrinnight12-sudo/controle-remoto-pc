"""Alertas no Discord (webhook) com limite de 1 a cada 10 min, e ping do healthchecks.io."""
import aiohttp

from .vigia import Evento

TEXTOS = {
    "parado": "⏸️ **{label}**: a tela está parada há {min} min. O farm pode ter parado.",
    "voltou": "▶️ **{label}**: voltou a se mexer. O farm voltou.",
    "fechou": "❌ **{label}**: o Roblox fechou.",
    "abriu": "✅ **{label}**: o Roblox abriu.",
}


class Limitador:
    def __init__(self, intervalo: float = 600):
        self.intervalo = intervalo
        self.ultimo_envio: float | None = None
        self.pendente: dict[str, Evento] = {}
        self.enviado: dict[str, str] = {}

    def oferecer(self, agora: float, eventos: list[Evento]):
        for e in eventos:
            self.pendente.pop(e.label, None)
            self.pendente[e.label] = e
        if not self.pendente:
            return None
        if self.ultimo_envio is not None and agora - self.ultimo_envio < self.intervalo:
            return None
        sair = [e for e in self.pendente.values() if self.enviado.get(e.label) != e.tipo]
        self.pendente.clear()
        if not sair:
            return None
        for e in sair:
            self.enviado[e.label] = e.tipo
        self.ultimo_envio = agora
        return sair


def formatar(eventos: list[Evento], minutos: float) -> str:
    m = int(minutos) if float(minutos).is_integer() else minutos
    return "\n".join(TEXTOS[e.tipo].format(label=e.label, min=m) for e in eventos)


_TIMEOUT = aiohttp.ClientTimeout(total=10)


async def enviar_discord(url: str, texto: str) -> bool:
    if not url:
        return False
    try:
        async with aiohttp.ClientSession(timeout=_TIMEOUT) as s:
            async with s.post(url, json={"content": texto[:1900]}) as r:
                return r.status < 300
    except Exception:
        return False


async def ping_healthchecks(url: str) -> bool:
    if not url:
        return False
    try:
        async with aiohttp.ClientSession(timeout=_TIMEOUT) as s:
            async with s.get(url) as r:
                return r.status < 300
    except Exception:
        return False
