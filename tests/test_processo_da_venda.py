"""REGRA TRAVADA (ver REGRAS-TRAVADAS.md), acréscimo do Morais em 15/12/2026: o clique em CASA VENDIDA (PROCESSO DA
VENDA) deixa a casa RESERVADA sem prazo no mapa, mesmo sem cliente, até o contrato ser armazenado."""
import os
import sys
from pathlib import Path

os.environ.setdefault("NOTION_TOKEN", "x")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fetch_notion as F  # noqa: E402


def _pagina(processo=None, armazenou="NÃO", cliente=""):
    sel = lambda x: {"type": "select", "select": {"name": x} if x else None}  # noqa: E731
    return {"id": "a", "properties": {
        "ENDEREÇO": {"type": "title", "title": [{"plain_text": "RR 17 QD 02 LT 26"}]},
        "CLIENTES ": {"type": "rich_text", "rich_text": [{"plain_text": cliente}] if cliente else []},
        "PROCESSO DA VENDA": sel(processo), "ARMAZENOU CONTRATO COMPRA E VENDA?": sel(armazenou), "RESERVADA": sel("NÃO"),
        "DATA DA RESERVA": {"type": "date", "date": None}}}


def test_processo_reserva_sem_prazo():
    for p in ("INICIADO", "FINALIZADO"):
        r = F.normalize_venda(_pagina(p))
        assert (r["reservada"], r["dataReserva"], r["motivoReserva"], r["cliente"] or "") == ("SIM", None, "CLIENTE", "")


def test_sem_processo_ou_com_contrato_nao_reserva():
    assert F.normalize_venda(_pagina())["reservada"] == "NÃO"
    r = F.normalize_venda(_pagina("FINALIZADO", "SIM", "FULANO"))
    assert r["motivoReserva"] == "" and r["cliente"] == "VENDIDA"
