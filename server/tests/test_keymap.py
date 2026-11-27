from controle.keymap import scan_code

def test_letras_e_espaco():
    assert scan_code("KeyW") == (0x11, False)
    assert scan_code("KeyA") == (0x1E, False)
    assert scan_code("Space") == (0x39, False)
    assert scan_code("Digit1") == (0x02, False)
    assert scan_code("Digit0") == (0x0B, False)

def test_setas_sao_estendidas():
    assert scan_code("ArrowUp") == (0x48, True)

def test_desconhecido():
    assert scan_code("Nada") is None
