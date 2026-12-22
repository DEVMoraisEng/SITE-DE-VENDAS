"""
fetch_notion.py
Busca registros das duas bases (vendas + disponibilidades) e salva data.json na raiz do repositório.
22/12/2026: com ROBOS_FONTE=banco (é como o workflow roda) lê do Supabase, pelo portal (notion_portal.py), e não do
Notion. Só muda DE ONDE vem o dado: as regras do mapa (REGRAS-TRAVADAS.md) são as mesmas.
Executado pelo GitHub Actions automaticamente.
"""
import json
import os
import urllib.request
import urllib.error
from datetime import datetime, timezone

import notion_portal

TOKEN_VENDAS  = os.environ.get("NOTION_TOKEN", "")
TOKEN_DISP    = os.environ.get("NOTION_TOKEN_DISP", "") or TOKEN_VENDAS
DB_VENDAS     = os.environ.get("NOTION_DATABASE_ID", "")
DB_DISP       = os.environ.get("NOTION_DATABASE_ID_DISP", "33dc5ab532d38091b927d7659f98612c")
OUTPUT        = "data.json"

def make_headers(token):
    return {
        "Authorization": "Bearer " + token,
        "Notion-Version": "2022-06-28",
        "Content-Type": "application/json",
    }

def fetch_banco(db_id):
    """A base inteira pelo portal, das mais novas para as mais antigas (a ordem em que o Notion devolvia).
    Portal fora, base não liberada ou vazia = para tudo e o data.json fica como estava (nunca publica mapa vazio)."""
    try:
        paginas = notion_portal.portal().ler(db_id)
    except (notion_portal.ErroPortal, notion_portal.acesso_portal.LeituraPortalFalhou) as e:
        raise SystemExit("ERRO: " + str(e))
    if not paginas:
        raise SystemExit("ERRO: a base " + db_id[:8] + " veio vazia do portal")
    try:
        with open(OUTPUT, encoding="utf-8") as f:
            velho = json.load(f)
        ordem = {r["id"]: i for i, r in enumerate((velho.get("rows") or []) + (velho.get("disponibilidades") or []))}
    except (OSError, ValueError, KeyError):
        ordem = {}
    paginas.sort(key=lambda p: ordem.get(p["id"], -1))
    paginas.sort(key=lambda p: p.get("created_time") or "", reverse=True)
    return paginas


def fetch_all(db_id, token):
    if notion_portal.ativo():
        return fetch_banco(db_id)
    url = "https://api.notion.com/v1/databases/" + db_id + "/query"
    headers = make_headers(token)
    results, cursor = [], None
    while True:
        body = {}
        if cursor:
            body["start_cursor"] = cursor
        req = urllib.request.Request(
            url, data=json.dumps(body).encode(), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            raise RuntimeError("Notion API error " + str(e.code) + ": " + e.read().decode())
        results.extend(data.get("results", []))
        if data.get("has_more"):
            cursor = data["next_cursor"]
        else:
            break
    return results

def get_prop(page, name):
    p = page.get("properties", {}).get(name)
    if p is None:
        return None
    t = p.get("type")
    if t == "title":
        return "".join(x["plain_text"] for x in p.get("title", []))
    if t == "rich_text":
        return "".join(x["plain_text"] for x in p.get("rich_text", []))
    if t == "number":
        return p.get("number")
    if t == "select":
        sel = p.get("select")
        return sel.get("name") if sel else None
    if t == "multi_select":
        return ", ".join(s["name"] for s in p.get("multi_select", []))
    if t == "date":
        return (p.get("date") or {}).get("start")
    if t == "checkbox":
        return p.get("checkbox")
    if t == "url":
        return p.get("url")
    if t == "formula":
        f = p.get("formula", {})
        return f.get("string") or f.get("number")
    if t == "rollup":
        arr = (p.get("rollup") or {}).get("array", [])
        if arr:
            return arr[0].get("number") or arr[0].get("string")
        return None
    return None

def gp_(page, *nomes):
    """Primeira propriedade que existir, entre variações de nome.

    A base de VENDAS tem coluna com espaço sobrando e grafia que muda
    ("DATA DA RESERVA" / "DATA RESERVA"). Sem isso, renomear a coluna no
    Notion faria o site parar de pintar as reservas em silêncio.
    """
    for n in nomes:
        v = get_prop(page, n)
        if v is not None:
            return v
    return None


def normalize_venda(page):
    return {
        "id":       page["id"],
        "endereco": get_prop(page, "ENDEREÇO") or "",
        "casa":     get_prop(page, "CASA") or "",
        "ref":      get_prop(page, "REF") or "",
        "setor":    get_prop(page, "SETOR") or "",
        "tipo":     get_prop(page, "TIPO"),
        "modelo":   get_prop(page, "MODELO?") or "",
        # REGRA TRAVADA (Morais, versão de 08/12/2026): VENDIDA = ARMAZENOU CONTRATO COMPRA E VENDA? = SIM/ÁGIO.
        # Com cliente e sem contrato armazenado = RESERVADA sem prazo (ver abaixo e REGRAS-TRAVADAS.md).
        "cliente":  "VENDIDA" if _armazenou(page) else "",
        "avaliacao":get_prop(page, "AVALIAÇÃO"),
        "valorMao": get_prop(page, " VALOR NA MÃO "),
        "entregou": get_prop(page, "ENTEGOU A CASA E PEGOU TERMO DE ENTREGA?") or "",
        "fotos":    get_prop(page, "FOTOS") or "",
        "layout":   get_prop(page, "LAYOUT") or "",
        "localizacao": get_prop(page, "LOCALIZAÇÃO") or "",
        "comissao":  get_prop(page, "COMISSÃO") or get_prop(page, "COMISSAO"),
        "valorVenda": get_prop(page, "VALOR DE COMPRA E VENDA NO CONTRATO (VENDIDA)"),
        # RESERVADA (item 2 do pedido): SIM pinta a casa de azul no mapa.
        # dataReserva é quando o SIM foi marcado — é dela que sai a contagem
        # das 24h na tela. Quem preenche essa data é o Apps Script
        # (verificarReservas), não a pessoa; se a coluna ainda não existir no
        # Notion, vem vazia e o site só mostra "Reservada 24h", sem contagem.
        "reservada": "SIM" if _reserva_cliente(page) else (gp_(page, "RESERVADA", "RESERVADA?", "RESERVADA ") or ""),
        "dataReserva": None if _reserva_cliente(page) else gp_(page, "DATA DA RESERVA", "DATA RESERVA",
                                                               "DATA DA RESERVA ", "INÍCIO DA RESERVA"),
        "motivoReserva": "CLIENTE" if _reserva_cliente(page) else "",
    }


def _sem_acento(x):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(x or "")) if unicodedata.category(c) != "Mn").strip().upper()


def _armazenou(page):
    return _sem_acento(gp_(page, "ARMAZENOU CONTRATO COMPRA E VENDA?", "ARMAZENOU CONTRATO COMPRA E VENDA? ")) in ("SIM", "AGIO")


def _em_processo(page):
    """PROCESSO DA VENDA = INICIADO/FINALIZADO: a esteira grava no clique em CASA VENDIDA e limpa no distrato."""
    return _sem_acento(gp_(page, "PROCESSO DA VENDA")) in ("INICIADO", "FINALIZADO")


def _reserva_cliente(page):
    """Tem cliente, ou o processo da venda começou (CASA VENDIDA, 15/12/2026), e o contrato de compra e venda ainda não
    foi armazenado -> RESERVADA (sem prazo)."""
    return (bool(str(get_prop(page, "CLIENTES ") or "").strip()) or _em_processo(page)) and not _armazenou(page)


def publicavel(rows):
    """Linhas do que vai para o data.json, que é PÚBLICO: sem nome de cliente e sem comissão.

    O mapa só precisa saber se a casa está vendida; cada tela converte `vendida` em `cliente` na função
    `adaptar`. A regra de VENDIDA (REGRAS-TRAVADAS.md) já foi aplicada em normalize_venda, que só preenche
    `cliente` ('VENDIDA') quando ARMAZENOU CONTRATO COMPRA E VENDA? = SIM/ÁGIO. Não altera a lista recebida.
    """
    saida = []
    for r in rows:
        n = {k: v for k, v in r.items() if k not in ("cliente", "comissao")}
        n["vendida"] = bool(str(r.get("cliente") or "").strip())
        saida.append(n)
    return saida


def normalize_disp(page):
    # Tenta variações de nome de propriedade
    def gp(*names):
        for n in names:
            v = get_prop(page, n)
            if v is not None:
                return v
        return ""

    return {
        "id":     page["id"],
        "setor":  gp("SETOR", "Setor", "setor"),
        "cidade": gp("CIDADE", "Cidade", "cidade"),
        "link":   gp("LINK", "Link", "link"),
        "obs":    gp("OBSERVAÇÕES", "Observações", "OBSERVACOES", "observacoes"),
    }

if __name__ == "__main__":
    if not DB_VENDAS or not (TOKEN_VENDAS or notion_portal.ativo()):
        raise SystemExit("ERROR: NOTION_TOKEN e NOTION_DATABASE_ID devem estar definidos.")

    # 1. Banco de vendas
    print("Buscando banco de vendas...")
    pages_vendas = fetch_all(DB_VENDAS, TOKEN_VENDAS)
    print(f"  {len(pages_vendas)} registros encontrados.")
    rows_vendas = [normalize_venda(p) for p in pages_vendas]

    # 2. Banco de disponibilidades
    print("Buscando banco de disponibilidades...")
    try:
        pages_disp = fetch_all(DB_DISP, TOKEN_DISP)
        print(f"  {len(pages_disp)} registros encontrados.")
        rows_disp = [normalize_disp(p) for p in pages_disp]
    except Exception as e:
        print(f"  AVISO: falha ao buscar disponibilidades: {e}")
        rows_disp = []

    # 3. Deduz setor pelo prefixo do REF (campo SETOR vem vazio do Notion de vendas)
    REF_PARA_SETOR = {
        "TB":  "TERRABELA CERRADO",
        "RR":  "RAVENA",
        "RPB": "PQ DOS BURITIS",
        "J":   "JOÃO BRAZ",
        "I":   "IPANEMA",
        "IT":  "ITAIPU",
        "A":   "ACROPOLE",
        "M":   "MARQUES DE ABREU",
        "EF":  "ST EFIGÊNIA",
        "FE":  "ST FÉ",
        "PS":  "PORTO SEGURO",
    }

    def setor_por_ref(ref):
        if not ref or ref == "-":
            return ""
        prefixo = "".join(c for c in ref if not c.isdigit())
        return REF_PARA_SETOR.get(prefixo, "")

    # Enriquece cada venda com o setor deduzido
    for r in rows_vendas:
        if not r.get("setor"):
            r["setor"] = setor_por_ref(r.get("ref", ""))

    # 4. Calcula contagem de disponíveis por setor
    # Regra: sem cliente E com valor (valorMao para Canedo, valorVenda para Goiânia)
    SETORES_CANEDO = {"TERRABELA CERRADO", "RAVENA", "PQ DOS BURITIS", "PORTO SEGURO"}

    contagem = {}
    for r in rows_vendas:
        setor = r.get("setor", "")
        if not setor:
            continue
        # reservada por cliente (sem contrato armazenado) também não está disponível
        sem_cliente = not bool(r.get("cliente", "").strip()) and r.get("motivoReserva") != "CLIENTE"
        if setor in SETORES_CANEDO:
            tem_valor = bool(r.get("valorMao"))
        else:
            tem_valor = bool(r.get("valorVenda")) or bool(r.get("valorMao"))
        if sem_cliente and tem_valor:
            contagem[setor] = contagem.get(setor, 0) + 1

    # 5. Enriquece disponibilidades com contagem
    for d in rows_disp:
        setor = d.get("setor", "")
        d["qtd"] = contagem.get(setor, 0)

    # 5. Salva JSON
    output = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        # a contagem de disponíveis acima já leu `cliente`; daqui para a frente o dado é público
        "rows": publicavel(rows_vendas),
        "disponibilidades": rows_disp,
    }
    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"  Salvo em {OUTPUT}.")
    print(f"  Vendas: {len(rows_vendas)} | Disponibilidades: {len(rows_disp)}")
    print(f"  Timestamp: {output['updated_at']}")
