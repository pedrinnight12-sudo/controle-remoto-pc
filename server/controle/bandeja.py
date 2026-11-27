"""Ícone na bandeja do Windows (perto do relógio)."""
import os

import pystray
from PIL import Image, ImageDraw


def icone(ligado: bool) -> Image.Image:
    cor = (34, 197, 94) if ligado else (120, 120, 120)
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((4, 16, 60, 50), radius=14, fill=cor)
    d.rectangle((14, 30, 26, 34), fill="white")
    d.rectangle((18, 26, 22, 38), fill="white")
    d.ellipse((40, 26, 46, 32), fill="white")
    d.ellipse((46, 33, 52, 39), fill="white")
    return img


class Bandeja:
    """acoes: dict com funções ligar(bool), autostart(bool), vigia(bool), testar(),
    abrir_config(), abrir_log(), sair(); estados: funções que retornam bool."""

    def __init__(self, acoes: dict, estados: dict):
        self.a, self.s = acoes, estados
        menu = pystray.Menu(
            pystray.MenuItem("Controle ligado", self._toggle("ligar", "ligado"),
                             checked=lambda _: self.s["ligado"](), default=True),
            pystray.MenuItem("Iniciar com o Windows", self._toggle("autostart", "autostart"),
                             checked=lambda _: self.s["autostart"]()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Vigia do farm", self._toggle("vigia", "vigia"),
                             checked=lambda _: self.s["vigia"]()),
            pystray.MenuItem("Testar alerta", lambda *_: self.a["testar"]()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Abrir configuração", lambda *_: self.a["abrir_config"]()),
            pystray.MenuItem("Abrir log", lambda *_: self.a["abrir_log"]()),
            pystray.MenuItem("Sair", self._sair),
        )
        self.icon = pystray.Icon("ControleRemotoPC", icone(True), "Controle Remoto do PC", menu)

    def _toggle(self, acao, estado):
        def f(*_):
            self.a[acao](not self.s[estado]())
            self.atualizar()
        return f

    def atualizar(self):
        lig = self.s["ligado"]()
        self.icon.icon = icone(lig)
        self.icon.title = "Controle Remoto do PC — " + ("LIGADO" if lig else "DESLIGADO")
        self.icon.update_menu()

    def avisar(self, texto: str):
        try:
            self.icon.notify(texto, "Controle Remoto do PC")
        except Exception:
            pass

    def _sair(self, *_):
        self.a["sair"]()
        self.icon.stop()

    def rodar(self):
        self.icon.run(setup=lambda i: (setattr(i, "visible", True), self.atualizar()))


def abrir_arquivo(caminho):
    os.startfile(str(caminho))
