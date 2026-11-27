from aiohttp import web
from controle.vigia import Evento
from controle.alertas import Limitador, formatar, enviar_discord, ping_healthchecks

P = Evento("parado", "Roblox 1")
V = Evento("voltou", "Roblox 1")
F = Evento("fechou", "Roblox 2")


def test_primeiro_alerta_sai_na_hora():
    l = Limitador(600)
    assert l.oferecer(0, [P]) == [P]


def test_junta_dentro_de_10_min_e_manda_o_mais_recente():
    l = Limitador(600)
    l.oferecer(0, [P])
    assert l.oferecer(60, [V]) is None
    assert l.oferecer(120, [F]) is None
    assert l.oferecer(600, []) == [V, F]


def test_estado_igual_ao_ultimo_enviado_some():
    l = Limitador(600)
    l.oferecer(0, [P])
    l.oferecer(60, [V]); l.oferecer(90, [P])
    assert l.oferecer(600, []) is None


def test_nada_pendente():
    assert Limitador(600).oferecer(0, []) is None


def test_formatar():
    t = formatar([P, F], minutos=5)
    assert "Roblox 1" in t and "5 min" in t and "Roblox 2" in t and "fechou" in t


async def test_discord_e_healthchecks(aiohttp_client):
    recebido = []
    async def hook(req):
        recebido.append(await req.json()); return web.Response(status=204)
    async def hc(req):
        recebido.append("hc"); return web.Response(text="OK")
    app = web.Application(); app.router.add_post("/hook", hook); app.router.add_get("/hc", hc)
    c = await aiohttp_client(app)
    base = str(c.make_url(""))
    assert await enviar_discord(base + "/hook", "oi") is True
    assert await ping_healthchecks(base + "/hc") is True
    assert recebido == [{"content": "oi"}, "hc"]
    assert await enviar_discord("", "oi") is False
