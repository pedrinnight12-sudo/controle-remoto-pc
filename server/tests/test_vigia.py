from controle.vigia import Vigia, Evento, diferente

A = bytes([10] * 576)
B = bytes([200] * 576)


def test_diferente_tolera_ruido():
    quase = bytes([11] * 576)
    assert not diferente(A, quase)
    assert diferente(A, B)


def test_primeira_amostra_sem_evento():
    v = Vigia(minutos_parado=5)
    assert v.amostra(0, {1: ("Roblox 1", A)}) == []


def test_parado_uma_vez_e_voltou():
    v = Vigia(minutos_parado=5)
    v.amostra(0, {1: ("Roblox 1", A)})
    assert v.amostra(299, {1: ("Roblox 1", A)}) == []
    assert v.amostra(300, {1: ("Roblox 1", A)}) == [Evento("parado", "Roblox 1")]
    assert v.amostra(310, {1: ("Roblox 1", A)}) == []
    assert v.amostra(320, {1: ("Roblox 1", B)}) == [Evento("voltou", "Roblox 1")]


def test_movimento_reinicia_contagem():
    v = Vigia(minutos_parado=5)
    v.amostra(0, {1: ("Roblox 1", A)})
    v.amostra(200, {1: ("Roblox 1", B)})
    assert v.amostra(450, {1: ("Roblox 1", B)}) == []
    assert v.amostra(500, {1: ("Roblox 1", B)}) == [Evento("parado", "Roblox 1")]


def test_watch_closed_names_window():
    v = Vigia(minutos_parado=5)
    v.amostra(0, {1: ("Roblox 1", A), 2: ("Roblox 2 (PID 1234)", A)})
    assert v.amostra(10, {1: ("Roblox 1", B)}) == [Evento("fechou", "Roblox 2 (PID 1234)")]


def test_abriu_depois_da_primeira():
    v = Vigia(minutos_parado=5)
    v.amostra(0, {})
    assert v.amostra(10, {7: ("Roblox 1", A)}) == [Evento("abriu", "Roblox 1")]


def test_miniatura_falhou_ignora():
    v = Vigia(minutos_parado=5)
    v.amostra(0, {1: ("Roblox 1", A)})
    assert v.amostra(400, {1: ("Roblox 1", None)}) == []
