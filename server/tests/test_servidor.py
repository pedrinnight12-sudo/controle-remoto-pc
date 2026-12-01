import asyncio
import pytest
from aiohttp import WSMsgType
from controle.inputs import InputState
from controle.servidor import Estado, criar_app
from pathlib import Path

WEB = Path(__file__).parent / "web"


class Falso:
    def __init__(self): self.ev = []
    def key(self, scan, ext, down): self.ev.append(("key", scan, down))
    def button(self, b, down): self.ev.append(("btn", b, down))
    def move_abs(self, x, y): self.ev.append(("abs", x, y))
    def move_rel(self, dx, dy): self.ev.append(("rel", dx, dy))
    def unicode(self, ch): self.ev.append(("uni", ch))


class VideoFalso:
    def __init__(self, on_frame, on_config):
        self.on_frame, self.on_config = on_frame, on_config
        self.inicios = []
        self.parado = False
    async def start(self, preset, rect, jpeg=False):
        self.inicios.append((preset, rect, jpeg))
        self.on_config({"codec": "avc1.42c01f", "jpeg": False})
        self.on_frame(1, b"KEY")
    async def stop(self):
        self.parado = True


JANELAS = [{"id": 11, "pid": 5, "rect": (0, 0, 800, 600), "label": "Roblox 1"}]


@pytest.fixture
def estado():
    videos = []
    def fab(f, c):
        v = VideoFalso(f, c); videos.append(v); return v
    e = Estado(cfg={"qualidade": "economia", "porta": 0}, inputs=InputState(Falso()),
               listar_janelas=lambda: JANELAS, principal=lambda: (0, 0, 1920, 1080),
               trazer_frente=lambda h: None, video_factory=fab)
    e.videos = videos
    return e


ORIG = {"Origin": "capacitor://localhost"}


async def _hello(ws):
    m = await ws.receive_json()
    assert m["t"] == "hello"
    return m


async def test_estaticos(aiohttp_client, estado):
    c = await aiohttp_client(criar_app(estado, WEB))
    r = await c.get("/")
    assert r.status == 200 and "ok" in await r.text()


async def test_origin_estranho_recusado(aiohttp_client, estado):
    c = await aiohttp_client(criar_app(estado, WEB))
    r = await c.get("/ws", headers={"Origin": "https://malvado.com", "Upgrade": "websocket",
                                    "Connection": "Upgrade", "Sec-WebSocket-Version": "13",
                                    "Sec-WebSocket-Key": "dGhlIHNhbXBsZSBub25jZQ=="})
    assert r.status == 403


async def test_mesmo_host_aceito(aiohttp_client, estado):
    c = await aiohttp_client(criar_app(estado, WEB))
    host = f"{c.host}:{c.port}"
    ws = await c.ws_connect("/ws", headers={"Origin": f"http://{host}"})
    m = await _hello(ws)
    assert m["janelas"] == [{"id": 11, "label": "Roblox 1"}] and m["qualidade"] == "economia"
    await ws.close()


async def test_key_chega_e_desconexao_solta(aiohttp_client, estado):
    c = await aiohttp_client(criar_app(estado, WEB))
    ws = await c.ws_connect("/ws", headers=ORIG)
    await _hello(ws)
    await ws.send_json({"t": "key", "code": "KeyW", "down": True})
    await asyncio.sleep(0.05)
    assert estado.inputs.pressed == {"KeyW"}
    await ws.close()
    await asyncio.sleep(0.05)
    assert estado.inputs.pressed == set()


async def test_video_liga_manda_config_e_quadro(aiohttp_client, estado):
    c = await aiohttp_client(criar_app(estado, WEB))
    ws = await c.ws_connect("/ws", headers=ORIG)
    await _hello(ws)
    await ws.send_json({"t": "video", "on": True, "jpeg": False})
    cfg = await ws.receive_json()
    assert cfg["t"] == "config" and cfg["codec"] == "avc1.42c01f"
    bin_ = await ws.receive()
    assert bin_.type == WSMsgType.BINARY and bin_.data == b"\x01KEY"
    assert estado.videos[-1].inicios[-1] == ("economia", (0, 0, 800, 600), False)
    await ws.close()


async def test_mouse_abs_usa_area_da_janela(aiohttp_client, estado):
    c = await aiohttp_client(criar_app(estado, WEB))
    ws = await c.ws_connect("/ws", headers=ORIG)
    await _hello(ws)
    await ws.send_json({"t": "mouse_abs", "x": 0.5, "y": 0.5})
    await asyncio.sleep(0.05)
    assert ("abs", 400, 300) in estado.inputs.b.ev
    await ws.close()


async def test_segunda_conexao_derruba_primeira(aiohttp_client, estado):
    c = await aiohttp_client(criar_app(estado, WEB))
    ws1 = await c.ws_connect("/ws", headers=ORIG)
    await _hello(ws1)
    ws2 = await c.ws_connect("/ws", headers=ORIG)
    await _hello(ws2)
    m = await ws1.receive()
    assert m.type in (WSMsgType.CLOSE, WSMsgType.CLOSED, WSMsgType.CLOSING)
    await ws2.close()


async def test_desligado_fecha_4003(aiohttp_client, estado):
    estado.ligado = False
    c = await aiohttp_client(criar_app(estado, WEB))
    ws = await c.ws_connect("/ws", headers=ORIG)
    m = await ws.receive()
    assert m.type == WSMsgType.CLOSE and m.data == 4003


async def test_desligar_com_cliente_solta_tudo(aiohttp_client, estado):
    c = await aiohttp_client(criar_app(estado, WEB))
    ws = await c.ws_connect("/ws", headers=ORIG)
    await _hello(ws)
    await ws.send_json({"t": "key", "code": "Space", "down": True})
    await asyncio.sleep(0.05)
    await estado.desligar()
    assert estado.inputs.pressed == set()
    m = await ws.receive()
    assert m.type == WSMsgType.CLOSE and m.data == 4003


async def test_dns_rebinding_host_estranho_recusado(aiohttp_client, estado):
    c = await aiohttp_client(criar_app(estado, WEB))
    r = await c.get("/ws", headers={"Origin": "http://malvado.com:8765", "Host": "malvado.com:8765",
                                    "Upgrade": "websocket", "Connection": "Upgrade",
                                    "Sec-WebSocket-Version": "13", "Sec-WebSocket-Key": "dGhlIHNhbXBsZSBub25jZQ=="})
    assert r.status == 403


async def test_host_ts_net_aceito(aiohttp_client, estado):
    c = await aiohttp_client(criar_app(estado, WEB))
    ws = await c.ws_connect("/ws", headers={"Origin": "https://pc.exemplo.ts.net", "Host": "pc.exemplo.ts.net"})
    await _hello(ws)
    await ws.close()


async def test_localhost_puro_nao_e_origem_do_app(aiohttp_client, estado):
    c = await aiohttp_client(criar_app(estado, WEB))
    r = await c.get("/ws", headers={"Origin": "http://localhost", "Upgrade": "websocket", "Connection": "Upgrade",
                                    "Sec-WebSocket-Version": "13", "Sec-WebSocket-Key": "dGhlIHNhbXBsZSBub25jZQ=="})
    assert r.status == 403


async def test_controle_de_fluxo_so_3_quadros_sem_ack(aiohttp_client, estado):
    c = await aiohttp_client(criar_app(estado, WEB))
    ws = await c.ws_connect("/ws", headers=ORIG)
    await _hello(ws)
    await ws.send_json({"t": "video", "on": True, "jpeg": False})
    await ws.receive_json()  # config
    s = estado.sessao
    for i in range(4):
        s._quadro(2, b"D%d" % i)
    await asyncio.sleep(0.05)
    recebidos = []
    try:
        while True:
            m = await ws.receive(timeout=0.2)
            if m.type == WSMsgType.BINARY:
                recebidos.append(m.data)
    except asyncio.TimeoutError:
        pass
    assert len(recebidos) == 3  # KEY + 2 deltas, depois espera ack
    await ws.send_json({"t": "ack"})
    m = await ws.receive(timeout=1)
    assert m.type == WSMsgType.BINARY
    await ws.close()


async def test_avisa_soltou_quando_ping_some(aiohttp_client, estado):
    c = await aiohttp_client(criar_app(estado, WEB))
    ws = await c.ws_connect("/ws", headers=ORIG)
    await _hello(ws)
    await ws.send_json({"t": "key", "code": "KeyW", "down": True})
    await asyncio.sleep(0.05)
    estado.sessao.watch.ultimo -= 10
    m = await ws.receive_json(timeout=2)
    assert m == {"t": "soltou"}
    assert estado.inputs.pressed == set()
    await ws.close()


async def test_ping_responde_pong(aiohttp_client, estado):
    c = await aiohttp_client(criar_app(estado, WEB))
    ws = await c.ws_connect("/ws", headers=ORIG)
    await _hello(ws)
    await ws.send_json({"t": "ping"})
    assert (await ws.receive_json(timeout=1)) == {"t": "pong"}
    await ws.close()


async def test_recusa_fica_no_log(aiohttp_client, estado, caplog):
    import logging
    caplog.set_level(logging.WARNING)
    c = await aiohttp_client(criar_app(estado, WEB))
    await c.get("/ws", headers={"Origin": "https://malvado.com", "Upgrade": "websocket", "Connection": "Upgrade",
                                "Sec-WebSocket-Version": "13", "Sec-WebSocket-Key": "dGhlIHNhbXBsZSBub25jZQ=="})
    assert "malvado.com" in caplog.text


async def test_roda_chega_no_pc(aiohttp_client, estado):
    estado.inputs.b.wheel = lambda n: estado.inputs.b.ev.append(("wheel", n))
    c = await aiohttp_client(criar_app(estado, WEB))
    ws = await c.ws_connect("/ws", headers=ORIG)
    await _hello(ws)
    await ws.send_json({"t": "wheel", "n": -3})
    await asyncio.sleep(0.05)
    assert ("wheel", -3) in estado.inputs.b.ev
    await ws.close()


async def test_janela_de_envio_cresce_com_fps(aiohttp_client, estado):
    from controle.servidor import janela_envio
    assert janela_envio("economia") == 3
    assert janela_envio("ultra") == 12
    assert janela_envio("alta") == 6


async def test_tap_move_espera_e_clica_no_ponto(aiohttp_client, estado):
    c = await aiohttp_client(criar_app(estado, WEB))
    ws = await c.ws_connect("/ws", headers=ORIG)
    await _hello(ws)
    await ws.send_json({"t": "tap", "x": 0.5, "y": 0.5})
    await asyncio.sleep(0.3)
    ev = [e for e in estado.inputs.b.ev if e[0] in ("abs", "btn")]
    assert ev == [("abs", 400, 300), ("btn", "left", True), ("btn", "left", False)]
    await ws.close()
