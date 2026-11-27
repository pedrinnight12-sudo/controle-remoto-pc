from controle.janelas import rotular, area_captura

PRINC = (0, 0, 1920, 1080)

def _j(id, l, t, w=800, h=600, pid=1):
    return {"id": id, "pid": pid, "rect": (l, t, w, h)}

def test_rotulos_por_posicao():
    lista = rotular([_j(2, 900, 0), _j(1, 10, 0), _j(3, 10, 700)])
    assert [(j["id"], j["label"]) for j in lista] == [(1, "Roblox 1"), (3, "Roblox 2"), (2, "Roblox 3")]

def test_capture_region_fallback():
    lista = rotular([_j(1, 10, 20, 801, 601)])
    assert area_captura(1, lista, PRINC) == (10, 20, 800, 600)
    assert area_captura(99, lista, PRINC) == PRINC
    assert area_captura(None, [], PRINC) == PRINC

def test_sem_selecao_usa_primeira_janela():
    lista = rotular([_j(5, 100, 100)])
    assert area_captura(None, lista, PRINC) == (100, 100, 800, 600)

def test_janela_minimizada_cai_no_principal():
    lista = rotular([_j(1, -32000, -32000, 160, 28)])
    assert area_captura(1, lista, PRINC) == PRINC
