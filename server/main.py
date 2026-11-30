"""Controle Remoto do PC — servidor (bandeja + web + vídeo + vigia)."""
import asyncio
import ctypes
import logging
import sys
import threading
import time
from pathlib import Path

from aiohttp import web

from controle import alertas, config, janelas, sistema
from controle.bandeja import Bandeja, abrir_arquivo
from controle.inputs import InputState, WinBackend
from controle.servidor import Estado, criar_app
from controle.video import VideoSource
from controle.vigia import Vigia, miniatura

APP = config.app_dir()
log = logging.getLogger("main")


def web_dir() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    return base / "web"


def exe_atual() -> str:
    if getattr(sys, "frozen", False):
        return sys.executable
    return f'{Path(sys.executable).with_name("pythonw.exe")}" "{Path(__file__).resolve()}'


def unica_instancia() -> bool:
    ctypes.windll.kernel32.CreateMutexW(None, False, "Global\\ControleRemotoPC_unico")
    return ctypes.windll.kernel32.GetLastError() != 183  # ERROR_ALREADY_EXISTS


class App:
    def __init__(self):
        self.cfg = config.load()
        self.loop = asyncio.new_event_loop()
        self.estado = Estado(
            cfg=self.cfg, inputs=InputState(WinBackend()),
            listar_janelas=janelas.listar_roblox, principal=janelas.monitor_principal,
            trazer_frente=janelas.trazer_frente,
            video_factory=lambda f, c: VideoSource(f, c), desktop=janelas.desktop_virtual)
        self.estado.ao_mudar_qualidade = self._salvar_qualidade
        self.bandeja: Bandeja | None = None
        self.limitador = alertas.Limitador(600)
        self.vigia = Vigia(self.cfg.get("minutos_parado", 5))
        self.avisou_elevado = False

    # ---------- config ----------
    def _recarregar(self):
        novo = config.load()
        novo["qualidade"] = self.cfg.get("qualidade", novo["qualidade"])
        self.cfg.clear()
        self.cfg.update(novo)
        self.vigia.segundos = float(self.cfg.get("minutos_parado", 5)) * 60

    def _salvar_qualidade(self, q):
        disco = config.load()
        disco["qualidade"] = q
        config.save(disco)

    # ---------- laços ----------
    async def _laco_vigia(self):
        while True:
            try:
                self._recarregar()
                lista = janelas.listar_roblox()
                self._checar_elevado(lista)
                if self.cfg.get("vigia", True):
                    amostras = {j["id"]: (f'{j["label"]} (PID {j["pid"]})',
                                        None if j.get("minimizado") else miniatura(j["rect"]))
                                for j in lista}
                    eventos = self.vigia.amostra(time.monotonic(), amostras)
                    sair = self.limitador.oferecer(time.monotonic(), eventos)
                    if sair:
                        texto = alertas.formatar(sair, self.cfg.get("minutos_parado", 5))
                        log.info("alerta: %s", texto)
                        await self.estado.avisar(texto)
                        ok = await alertas.enviar_discord(self.cfg.get("webhook_url", ""), texto)
                        if not ok and self.bandeja:
                            self.bandeja.avisar(texto)
            except Exception:
                log.exception("vigia")
            await asyncio.sleep(10)

    async def _laco_healthchecks(self):
        while True:
            url = self.cfg.get("healthchecks_url", "")
            if url:
                ok = await alertas.ping_healthchecks(url)
                if not ok:
                    log.warning("healthchecks sem resposta")
            await asyncio.sleep(60)

    def _checar_elevado(self, lista):
        if self.avisou_elevado or sistema.eu_elevado():
            return
        if any(sistema.processo_elevado(j["pid"]) for j in lista):
            self.avisou_elevado = True
            log.warning("Roblox está como administrador")
            if self.bandeja:
                self.bandeja.avisar("O Roblox está rodando como administrador: as teclas não "
                                    "vão chegar. Abra o Roblox normal ou rode este programa como admin.")

    async def _servidor(self):
        app = criar_app(self.estado, web_dir())
        runner = web.AppRunner(app, access_log=logging.getLogger("acesso"))
        await runner.setup()
        porta = int(self.cfg.get("porta", 8765))
        await web.TCPSite(runner, "127.0.0.1", porta).start()
        log.info("servidor em http://127.0.0.1:%s", porta)
        self.tarefas = [asyncio.create_task(self._laco_vigia()),
                        asyncio.create_task(self._laco_healthchecks())]

    def _thread_loop(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_until_complete(self._servidor())
        self.loop.run_forever()

    def _rodar(self, coro):
        return asyncio.run_coroutine_threadsafe(coro, self.loop)

    # ---------- ações da bandeja ----------
    def ligar(self, on):
        if on:
            self.loop.call_soon_threadsafe(self.estado.ligar)
        else:
            self._rodar(self.estado.desligar())

    def autostart(self, on):
        sistema.set_autostart(on, exe_atual())

    def set_vigia(self, on):
        disco = config.load()
        disco["vigia"] = on
        config.save(disco)
        self.cfg["vigia"] = on

    def testar(self):
        async def f():
            self._recarregar()
            texto = "🔔 Teste do Controle Remoto do PC: os alertas estão chegando."
            await self.estado.avisar(texto)
            ok = await alertas.enviar_discord(self.cfg.get("webhook_url", ""), texto)
            if self.bandeja:
                self.bandeja.avisar("Alerta enviado ao Discord." if ok else
                                    "Não consegui enviar: confira o webhook_url na configuração.")
        self._rodar(f())

    def sair(self):
        try:
            self._rodar(self.estado.desligar()).result(timeout=3)
        except Exception:
            log.exception("sair")
        sistema.manter_acordado(False)

    def main(self):
        sistema.manter_acordado(True)
        threading.Thread(target=self._thread_loop, daemon=True).start()
        self.bandeja = Bandeja(
            acoes={"ligar": self.ligar, "autostart": self.autostart, "vigia": self.set_vigia,
                   "testar": self.testar, "abrir_config": lambda: abrir_arquivo(APP / "config.json"),
                   "abrir_log": lambda: abrir_arquivo(APP / "log.txt"), "sair": self.sair},
            estados={"ligado": lambda: self.estado.ligado, "autostart": sistema.autostart_ativo,
                     "vigia": lambda: bool(self.cfg.get("vigia", True))})
        self.bandeja.rodar()


def main():
    sistema.dpi_real()
    logging.basicConfig(filename=APP / "log.txt", level=logging.INFO, encoding="utf-8",
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if not unica_instancia():
        ctypes.windll.user32.MessageBoxW(None, "O Controle Remoto do PC já está aberto (veja o ícone "
                                         "perto do relógio).", "Controle Remoto do PC", 0x40)
        return
    App().main()


if __name__ == "__main__":
    main()
