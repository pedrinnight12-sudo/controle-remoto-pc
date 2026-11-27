from controle import sistema

NOME = "ControleRemotoPC_TESTE"
EXE = r"C:\x\app.exe"


def test_autostart_liga_e_desliga():
    try:
        sistema.set_autostart(True, EXE, nome=NOME)
        assert sistema.autostart_ativo(nome=NOME) is True
        assert sistema.autostart_valor(nome=NOME) == f'"{EXE}"'
        sistema.set_autostart(False, nome=NOME)
        assert sistema.autostart_ativo(nome=NOME) is False
    finally:
        sistema.set_autostart(False, nome=NOME)


def test_desligar_sem_existir_nao_quebra():
    sistema.set_autostart(False, nome=NOME)


def test_roblox_elevado_retorna_bool():
    assert sistema.processo_elevado(0) in (True, False)
