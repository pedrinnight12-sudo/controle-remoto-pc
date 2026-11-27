"""Configuração do PC em %APPDATA%\ControleRemotoPC\config.json."""
import json
import os
from pathlib import Path

PADRAO = {
    "porta": 8765,
    "webhook_url": "",
    "healthchecks_url": "",
    "minutos_parado": 5,
    "vigia": True,
    "qualidade": "economia",
}


def app_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home())
    d = Path(base) / "ControleRemotoPC"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _caminho(path) -> Path:
    return Path(path) if path else app_dir() / "config.json"


def load(path=None) -> dict:
    p = _caminho(path)
    dados = {}
    if p.exists():
        try:
            dados = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(dados, dict):
                dados = {}
        except (ValueError, OSError):
            dados = {}
    cfg = {**PADRAO, **dados}
    if cfg != dados:
        save(cfg, p)
    return cfg


def save(cfg: dict, path=None) -> None:
    p = _caminho(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
