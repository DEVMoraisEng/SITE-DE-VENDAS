# -*- coding: utf-8 -*-
"""22/12/2026: o mapa lê do Supabase, pelo portal (ROBOS_FONTE=banco). Falha ou base vazia nunca mexe no data.json."""
import json
import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
RODA = """
import runpy, sys, json
sys.path.insert(0, %r)
import notion_portal
RESP = json.loads(%r)
def pedir(self, metodo, caminho, corpo=None):
    assert metodo == "GET"
    r = RESP.get(caminho)
    if r is None:
        raise notion_portal.ErroPortal("portal 404 em " + caminho[:8])
    return dict(r, base=caminho)
notion_portal.Portal._pedir = pedir
runpy.run_path(%r, run_name="__main__")
"""


def rodar(tmp, resp, env):
    limpo = {k: v for k, v in os.environ.items() if not k.startswith(("NOTION_", "PORTAL_", "ROBOS_"))}
    return subprocess.run([sys.executable, "-c", RODA % (str(RAIZ), json.dumps(resp), str(RAIZ / "fetch_notion.py"))], cwd=tmp,
                          env=dict(limpo, ROBOS_FONTE="banco", PYTHONIOENCODING="utf-8", **env), capture_output=True, text=True,
                          encoding="utf-8")


def pg(i, criado, **props):
    return {"id": i * 32, "criado_em": criado, "editado_em": criado, "props": props}

V, D = "33cc5ab532d38047ae3aee8b87ac1f4d", "33dc5ab532d38091b927d7659f98612c"
ESQ = {"ENDEREÇO": {"tipo": "title"}, "CASA": {"tipo": "number"}, "SETOR": {"tipo": "select"}, "CLIENTES ": {"tipo": "rich_text"},
       " VALOR NA MÃO ": {"tipo": "number"}, "ARMAZENOU CONTRATO COMPRA E VENDA?": {"tipo": "select"}}
RESP = {V: {"esquema": ESQ, "paginas": [
            pg("a", "2026-01-01T00:00:00+00:00", **{"ENDEREÇO": "RUA A", "CASA": 1, "SETOR": "RAVENA", " VALOR NA MÃO ": 10}),
            pg("b", "2026-02-01T00:00:00+00:00", **{"ENDEREÇO": "RUA B", "CASA": 2, "SETOR": "RAVENA", " VALOR NA MÃO ": 10,
                                                    "CLIENTES ": "FULANO"}),
            pg("c", "2026-02-01T00:00:00+00:00", **{"ENDEREÇO": "RUA C", "CASA": 3, "SETOR": "RAVENA", " VALOR NA MÃO ": 10,
                                                    "CLIENTES ": "FULANO", "ARMAZENOU CONTRATO COMPRA E VENDA?": "SIM"})]},
        D: {"esquema": {"SETOR": {"tipo": "title"}}, "paginas": [pg("d", "2026-01-01T00:00:00+00:00", SETOR="RAVENA")]}}
ENV = {"NOTION_DATABASE_ID": V}


def test_le_do_portal_com_a_mesma_regra_e_a_ordem_de_antes(tmp_path):
    cid = "-".join(["c" * 8, "c" * 4, "c" * 4, "c" * 4, "c" * 12])
    (tmp_path / "data.json").write_text(json.dumps({"rows": [{"id": cid}, {"id": cid.replace("c", "b")}]}), encoding="utf-8")
    r = rodar(tmp_path, RESP, ENV)
    assert r.returncode == 0, r.stderr
    txt = (tmp_path / "data.json").read_text(encoding="utf-8")
    d = json.loads(txt)
    assert [x["endereco"] for x in d["rows"]] == ["RUA C", "RUA B", "RUA A"]
    assert [(x["vendida"], x["reservada"]) for x in d["rows"]] == [(True, ""), (False, "SIM"), (False, "")]
    assert d["disponibilidades"][0]["qtd"] == 1
    assert "FULANO" not in txt


def test_portal_fora_ou_base_vazia_nao_mexe_no_data_json(tmp_path):
    for resp in ({}, {V: RESP[V]}, {V: {"esquema": ESQ, "paginas": []}, D: RESP[D]}):
        (tmp_path / "data.json").write_text("{}", encoding="utf-8")
        r = rodar(tmp_path, resp, ENV)
        assert r.returncode != 0
        assert (tmp_path / "data.json").read_text(encoding="utf-8") == "{}"
