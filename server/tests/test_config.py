import json
from controle import config

def test_cria_com_padroes(tmp_path):
    p = tmp_path / "config.json"
    cfg = config.load(p)
    assert p.exists()
    assert cfg["porta"] == 8765
    assert cfg["webhook_url"] == ""
    assert cfg["healthchecks_url"] == ""
    assert cfg["minutos_parado"] == 5
    assert cfg["vigia"] is True

def test_preserva_extras_e_completa(tmp_path):
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"porta": 9000, "extra": 1}), encoding="utf-8")
    cfg = config.load(p)
    assert cfg["porta"] == 9000 and cfg["extra"] == 1 and cfg["minutos_parado"] == 5

def test_json_quebrado_volta_padrao(tmp_path):
    p = tmp_path / "config.json"
    p.write_text("{quebrado", encoding="utf-8")
    assert config.load(p)["porta"] == 8765
