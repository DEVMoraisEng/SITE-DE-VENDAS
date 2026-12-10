"""O data.json é público: nome do cliente e comissão não podem sair dele (Tarefa 1 da nuvem).

REGRAS-TRAVADAS.md não muda: VENDIDA continua sendo 'cliente + DATA DA VENDA', decidido em normalize_venda.
Aqui só se garante que o que vai para o arquivo público é um booleano 'vendida'.
"""
import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fetch_notion import publicavel  # noqa: E402


def test_troca_cliente_por_vendida_e_tira_comissao():
    assert publicavel([{"cliente": "Fulano", "comissao": 5, "valorMao": 1}]) == [{"valorMao": 1, "vendida": True}]


def test_cliente_em_branco_nao_e_venda():
    assert publicavel([{"cliente": " "}]) == [{"vendida": False}]


def test_sem_cliente_nem_chave():
    assert publicavel([{"valorMao": 2}]) == [{"valorMao": 2, "vendida": False}]


def test_nao_altera_a_lista_recebida():
    rows = [{"cliente": "Fulano", "comissao": 5}]
    antes = copy.deepcopy(rows)
    publicavel(rows)
    assert rows == antes


def test_nada_pessoal_sobra():
    saida = publicavel([{"cliente": "Fulano", "comissao": 9, "endereco": "QD 1", "reservada": "SIM"}])[0]
    assert "cliente" not in saida and "comissao" not in saida
    assert saida["endereco"] == "QD 1" and saida["reservada"] == "SIM"
