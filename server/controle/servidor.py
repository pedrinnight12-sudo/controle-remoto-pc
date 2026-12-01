"""Servidor web: entrega o app do celular e fala com ele por WebSocket."""
import asyncio
import json
import logging
from pathlib import Path
from urllib.parse import urlsplit

from aiohttp import WSMsgType, web

from .h264 import FrameQueue
from .inputs import PingWatch
from .janelas import area_captura
from .video import PRESETS

log = logging.getLogger(__name__)
ORIGENS_APP = {"capacitor://localhost", "ionic://localhost"}
HOSTS_LOCAIS = {"127.0.0.1", "localhost"}
JANELA_ENVIO = 3  # mínimo de quadros enviados sem confirmação do celular


def janela_envio(qualidade: str) -> int:
    """~200 ms de vídeo "em voo": o celular pode dar uma pausa curta sem a fila estourar."""
    fps = PRESETS.get(qualidade, PRESETS["economia"])["fps"]
    return max(JANELA_ENVIO, fps // 5)


class Estado:
    def __init__(self, cfg, inputs, listar_janelas, principal, trazer_frente, video_factory,
                 desktop=lambda: None):
        self.cfg = cfg
        self.inputs = inputs
        self.listar_janelas = listar_janelas
        self.principal = principal
        self.trazer_frente = trazer_frente
        self.video_factory = video_factory
        self.desktop = desktop
        self.ligado = True
        self.sessao = None
        self.alertas: list[str] = []
        self.ao_mudar_qualidade = None
        self._fechando: set = set()

    async def desligar(self):
        self.ligado = False
        self.inputs.release_all()
        if self.sessao:
            await self.sessao.encerrar(4003, "desligado no PC")

    def ligar(self):
        self.ligado = True

    async def avisar(self, texto: str):
        self.alertas = (self.alertas + [texto])[-5:]
        if self.sessao:
            await self.sessao.enviar({"t": "alerta", "texto": texto})


def _host_ok(host: str) -> bool:
    nome = host.lower().rsplit(":", 1)[0] if host.count(":") == 1 else host.lower()
    return nome in HOSTS_LOCAIS or nome.endswith(".ts.net")


def _origem_ok(req: web.Request) -> bool:
    """Bloqueia sites estranhos (inclusive DNS rebinding): o Host tem que ser o próprio PC
    ou o endereço .ts.net, e a origem tem que ser o app ou esse mesmo endereço."""
    if not _host_ok(req.host):
        return False
    origem = req.headers.get("Origin", "")
    if not origem:
        return False
    if origem in ORIGENS_APP:
        return True
    partes = urlsplit(origem)
    if (partes.hostname or "").endswith(".ts.net") and partes.scheme == "https":
        return True
    return partes.netloc.lower() == req.host.lower()


class Sessao:
    def __init__(self, estado: Estado, ws: web.WebSocketResponse):
        self.e, self.ws = estado, ws
        self.fila = FrameQueue()
        self.tem_quadro = asyncio.Event()
        self.video = None
        self.jpeg = False
        self.sel = None
        self.janelas = []
        self.area = None
        self.watch = PingWatch(estado.inputs)
        self.em_voo = 0
        self._ajustar_janela()
        self.tarefas: list[asyncio.Task] = []

    # ---- envio ----
    async def enviar(self, obj):
        if not self.ws.closed:
            try:
                await self.ws.send_str(json.dumps(obj))
            except ConnectionError:
                pass

    def _ajustar_janela(self):
        self.janela = janela_envio(self.e.cfg.get("qualidade", "economia"))
        self.fila.maximo = self.janela * 2

    def _quadro(self, tipo, dados):
        self.fila.push(bytes([tipo]) + dados, tipo != 2)
        self.tem_quadro.set()

    def _config(self, cfg):
        asyncio.get_running_loop().create_task(self.enviar({"t": "config", **cfg}))

    async def _remetente(self):
        """Só manda quadro novo quando o celular confirma os anteriores (ack).
        Se a rede estiver lenta, a fila enche e descarta até o próximo quadro-chave."""
        while not self.ws.closed:
            await self.tem_quadro.wait()
            self.tem_quadro.clear()
            while self.em_voo < self.janela and len(self.fila):
                q, _ = self.fila.itens.pop(0)
                self.em_voo += 1
                try:
                    await self.ws.send_bytes(q)
                except ConnectionError:
                    return

    # ---- janelas / área ----
    def _publico(self):
        return [{"id": j["id"], "label": j["label"]} for j in self.janelas]

    def _atualizar_janelas(self) -> bool:
        """Retorna True se a área de captura mudou."""
        self.janelas = self.e.listar_janelas()
        if self.sel is not None and not any(j["id"] == self.sel for j in self.janelas):
            self.sel = None
        nova = area_captura(self.sel, self.janelas, self.e.principal(), self.e.desktop())
        mudou = nova != self.area
        self.area = nova
        return mudou

    def _sel_hwnd(self):
        if self.sel is not None:
            return self.sel
        return self.janelas[0]["id"] if self.janelas else None

    def _frente(self):
        h = self._sel_hwnd()
        if h is not None:
            try:
                self.e.trazer_frente(h)
            except Exception:
                log.exception("trazer_frente")

    async def _reiniciar_video(self):
        self._ajustar_janela()
        if self.video:
            await self.video.start(self.e.cfg.get("qualidade", "economia"), self.area, self.jpeg)

    async def _vigia_teclas(self):
        """Laço curto, sem esperar rede: se o celular sumir, solta tudo."""
        while not self.ws.closed:
            await asyncio.sleep(0.5)
            if self.watch.check():
                asyncio.get_running_loop().create_task(self.enviar({"t": "soltou"}))

    async def _relogio(self):
        while not self.ws.closed:
            await asyncio.sleep(3)
            try:
                antes = self._publico()
                if self._atualizar_janelas():
                    await self._reiniciar_video()
                if self._publico() != antes:
                    await self.enviar({"t": "janelas", "janelas": self._publico(), "sel": self.sel})
            except Exception:
                log.exception("relogio")

    # ---- comandos ----
    async def tratar(self, m: dict):
        t = m.get("t")
        i = self.e.inputs
        self.watch.ping()
        if t == "ping":
            await self.enviar({"t": "pong"})
            return
        if t == "ack":
            self.em_voo = max(0, self.em_voo - 1)
            self.tem_quadro.set()
            return
        if t == "video":
            if m.get("on"):
                self.jpeg = bool(m.get("jpeg"))
                if not self.video:
                    self.video = self.e.video_factory(self._quadro, self._config)
                await self._reiniciar_video()
            elif self.video:
                await self.video.stop()
                self.video = None
        elif t == "quality":
            q = m.get("q")
            if q in PRESETS:
                self.e.cfg["qualidade"] = q
                if self.e.ao_mudar_qualidade:
                    self.e.ao_mudar_qualidade(q)
                await self._reiniciar_video()
        elif t == "select":
            self.sel = m.get("id")
            self._atualizar_janelas()
            self._frente()
            await self._reiniciar_video()
            await self.enviar({"t": "janelas", "janelas": self._publico(), "sel": self.sel})
        elif not self.e.ligado:
            return
        elif t == "key":
            if m.get("down"):
                self._frente()
            i.key(str(m.get("code", "")), bool(m.get("down")))
        elif t == "mouse_abs":
            i.mouse_abs(m.get("x", 0), m.get("y", 0), self.area)
        elif t == "mouse_btn":
            if m.get("down"):
                self._frente()
            i.mouse_btn(str(m.get("button")), bool(m.get("down")))
        elif t == "tap":
            # move o mouse, espera ~2 quadros (o jogo precisa "ver" o mouse ali), e só então clica
            self._frente()
            b = str(m.get("button", "left"))
            i.mouse_abs(m.get("x", 0), m.get("y", 0), self.area)
            await asyncio.sleep(0.05)
            i.mouse_btn(b, True)
            await asyncio.sleep(0.03)
            i.mouse_btn(b, False)
        elif t == "click":
            self._frente()
            i.click(str(m.get("button", "left")))
        elif t == "mouse_rel":
            dx = max(-500, min(500, int(m.get("dx", 0))))
            dy = max(-500, min(500, int(m.get("dy", 0))))
            i.mouse_rel(dx, dy)
        elif t == "wheel":
            i.wheel(m.get("n", 0))
        elif t == "text":
            self._frente()
            i.text(str(m.get("s", "")), bool(m.get("enter")))
        elif t == "release":
            i.release_all()

    async def rodar(self):
        self._atualizar_janelas()
        await self.enviar({"t": "hello", "janelas": self._publico(), "sel": self.sel,
                           "qualidade": self.e.cfg.get("qualidade", "economia"),
                           "ligado": self.e.ligado, "alertas": self.e.alertas})
        self.tarefas = [asyncio.create_task(self._remetente()), asyncio.create_task(self._relogio()),
                        asyncio.create_task(self._vigia_teclas())]
        try:
            async for msg in self.ws:
                if msg.type == WSMsgType.TEXT:
                    try:
                        m = json.loads(msg.data)
                    except ValueError:
                        continue
                    if isinstance(m, dict):
                        try:
                            await self.tratar(m)
                        except Exception:
                            log.exception("comando %r", m)
        finally:
            await self.limpar()

    async def limpar(self):
        self.e.inputs.release_all()
        for t in self.tarefas:
            t.cancel()
        self.tem_quadro.set()
        if self.video:
            await self.video.stop()
            self.video = None

    async def encerrar(self, code, motivo):
        """Solta tudo e para o vídeo na hora; fecha o socket velho sem travar quem chegou."""
        await self.limpar()

        async def fechar():
            try:
                await asyncio.wait_for(self.ws.close(code=code, message=motivo.encode()), 1.5)
            except Exception:
                pass
        self.e._fechando.add(asyncio.get_running_loop().create_task(fechar()))


def criar_app(estado: Estado, web_dir) -> web.Application:
    web_dir = Path(web_dir)

    async def ws_handler(req: web.Request):
        if not _origem_ok(req):
            log.warning("conexao recusada: host=%r origin=%r", req.host, req.headers.get("Origin"))
            return web.Response(status=403, text="origem nao permitida")
        ws = web.WebSocketResponse(heartbeat=20, max_msg_size=1 << 16, timeout=1.5)
        await ws.prepare(req)
        if not estado.ligado:
            await ws.close(code=4003, message=b"desligado no PC")
            return ws
        if estado.sessao:
            await estado.sessao.encerrar(4001, "outro aparelho conectou")
        s = Sessao(estado, ws)
        estado.sessao = s
        log.info("celular conectou: host=%r origin=%r", req.host, req.headers.get("Origin"))
        try:
            await s.rodar()
        finally:
            log.info("celular desconectou (code=%s)", ws.close_code)
            if estado.sessao is s:
                estado.sessao = None
        return ws

    async def index(_):
        return web.FileResponse(web_dir / "index.html", headers={"Cache-Control": "no-cache"})

    app = web.Application()
    app.router.add_get("/ws", ws_handler)
    app.router.add_get("/", index)
    app.router.add_static("/", web_dir, show_index=False)
    return app
