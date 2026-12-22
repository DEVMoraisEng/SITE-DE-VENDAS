# -*- coding: utf-8 -*-
"""Leitura dos JSON que o portal publica (dist/*.json), pelos robôs, nos dois endereços que convivem.

- Sem credencial: endereço antigo (GitHub Pages), como sempre foi.
- Com credencial: SÓ o endereço novo (portal.moraisengenhariaeconstrucao.com, atrás do Cloudflare Access), com
  CF-Access-Client-Id e CF-Access-Client-Secret, sem seguir redirecionamento (o login do Access é erro, e o segredo
  não acompanha ninguém) e sem nunca voltar ao antigo.
- Credencial: variáveis PORTAL_ACESSO_ID e PORTAL_ACESSO_SEGREDO (GitHub Actions) ou, no servidor, o cofre do
  Windows (keyring, serviço "portal-acesso", usuários client_id e client_secret). Só metade = erro de configuração.
- FALHA FECHADA: resposta que não é JSON válido pelo `validar` de quem chama (login em HTML, página de erro, lista
  vazia) levanta LeituraPortalFalhou. Nunca devolve "vazio" no lugar do erro, e a mensagem nunca leva o segredo.
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

BASE_ANTIGA = "https://devmoraiseng.github.io/PORTAL-MORAIS/"
BASE_NOVA = "https://portal.moraisengenhariaeconstrucao.com/PORTAL-MORAIS/"
SERVICO_ACESSO = "portal-acesso"
MAX_BYTES = 50 * 1024 * 1024


class LeituraPortalFalhou(RuntimeError):
    pass


def _ler_cofre(usuario):
    """Valor do cofre do Windows, ou None se não há / o cofre não responde (ex.: GitHub Actions)."""
    return _ler_cofre_de(SERVICO_ACESSO, usuario)


def _ler_cofre_de(servico, usuario):
    try:
        import keyring
        v = keyring.get_password(servico, usuario)
    except Exception:  # noqa: BLE001
        return None
    return v.strip() if v and v.strip() else None


def credenciais(var_id="PORTAL_ACESSO_ID", var_seg="PORTAL_ACESSO_SEGREDO", cofre=SERVICO_ACESSO):
    """(id, segredo) ou None se não há nenhuma (usa o antigo). Só metade levanta erro."""
    cid = (os.environ.get(var_id) or "").strip() or None
    seg = (os.environ.get(var_seg) or "").strip() or None
    if not (cid or seg):
        ler = _ler_cofre if cofre == SERVICO_ACESSO else (lambda u: _ler_cofre_de(cofre, u))
        cid, seg = ler("client_id"), ler("client_secret")
    if cid and seg:
        return cid, seg
    if cid or seg:
        raise LeituraPortalFalhou("credencial do portal incompleta (falta o id ou o segredo do token de serviço)")
    return None


class _SemRedirecionar(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _loopback(url):
    return (urllib.parse.urlsplit(url).hostname or "") in ("127.0.0.1", "localhost", "::1")


def _limpar(texto, cred):
    for s in cred or ():
        texto = texto.replace(s, "***")
    return texto


def ler_json(caminho, validar, *, caminho_robo=None, timeout=60, user_agent="Mozilla/5.0 (robo morais)", consulta=""):
    """GET de <base>/<caminho>; devolve validar(json). `validar` levanta ValueError se o conteúdo não presta.

    Com credencial lê `caminho_robo` (cópia só para robôs, em /PORTAL-MORAIS/robos/..., onde o Access libera o token
    de serviço); sem credencial lê `caminho` (dist/..., endereço antigo)."""
    cred = credenciais()
    base = BASE_NOVA if cred else BASE_ANTIGA
    if cred and caminho_robo:
        caminho = caminho_robo
    url = base + caminho + consulta
    cab = {"User-Agent": user_agent, "Accept": "application/json", "Cache-Control": "no-cache"}
    try:
        if cred:
            if not url.startswith("https://") and not _loopback(url):
                raise ValueError("endereço com token precisa ser https")
            cab["CF-Access-Client-Id"], cab["CF-Access-Client-Secret"] = cred
            abrir = urllib.request.build_opener(_SemRedirecionar).open
        else:
            abrir = urllib.request.urlopen
        with abrir(urllib.request.Request(url, headers=cab), timeout=timeout) as r:
            corpo = r.read(MAX_BYTES + 1)
        if len(corpo) > MAX_BYTES:
            raise ValueError("resposta grande demais")
        try:
            dados = json.loads(corpo.decode("utf-8"))
        except ValueError:
            raise ValueError("resposta não é JSON (login do Access ou página de erro?)") from None
        return validar(dados)
    except urllib.error.HTTPError as e:
        t = "HTTP %d" % e.code + (" (redirecionamento: login do Access?)" if 300 <= e.code < 400 else "")
    except urllib.error.URLError as e:
        t = "conexão: " + type(e.reason).__name__
    except Exception as e:  # noqa: BLE001
        t = str(e)[:120]
    raise LeituraPortalFalhou("%s (%s)" % (caminho, _limpar(t, cred))) from None


# ---------- leitura do BANCO pelo Worker (tarefa 8.3) ----------
# GET https://portal.../api/servico/base/<id da base>: o espelho do banco, com o token de serviço do PRÓPRIO robô
# (cada robô tem o seu, e o banco só libera as bases e colunas cadastradas para ele em portal_api.servico_leitura).
# Resposta: {"base", "titulo", "esquema": {coluna: {"tipo"}}, "paginas": [{"id", "props": {coluna: valor simples}}]}.
API_SERVICO = "https://portal.moraisengenhariaeconstrucao.com/api/servico/base/"


def _validar_base(d):
    if not isinstance(d, dict) or not isinstance(d.get("paginas"), list) or not isinstance(d.get("esquema"), dict):
        raise ValueError("resposta do banco em formato inesperado")
    return d


def ler_base(base_id, *, cofre, var_id, var_seg, timeout=60, user_agent="Mozilla/5.0 (robo morais)", url_base=None):
    """Base do banco pelo Worker. FALHA FECHADA (LeituraPortalFalhou), sem cair no Notion nem no endereço antigo.
    Sem credencial = erro: quem chama só vem aqui com a chave do robô ligada."""
    b = str(base_id or "").replace("-", "")
    if len(b) != 32 or any(c not in "0123456789abcdef" for c in b):
        raise LeituraPortalFalhou("id de base inválido")
    cred = credenciais(var_id, var_seg, cofre)
    if not cred:
        raise LeituraPortalFalhou("sem o token de serviço do robô (%s/%s ou cofre \"%s\")" % (var_id, var_seg, cofre))
    url = (url_base or API_SERVICO) + b
    try:
        if not url.startswith("https://") and not _loopback(url):
            raise ValueError("endereço com token precisa ser https")
        cab = {"User-Agent": user_agent, "Accept": "application/json", "Cache-Control": "no-cache",
               "CF-Access-Client-Id": cred[0], "CF-Access-Client-Secret": cred[1]}
        with urllib.request.build_opener(_SemRedirecionar).open(urllib.request.Request(url, headers=cab), timeout=timeout) as r:
            corpo = r.read(MAX_BYTES + 1)
        if len(corpo) > MAX_BYTES:
            raise ValueError("resposta grande demais")
        try:
            dados = json.loads(corpo.decode("utf-8"))
        except ValueError:
            raise ValueError("resposta não é JSON (login do Access ou página de erro?)") from None
        return _validar_base(dados)
    except urllib.error.HTTPError as e:
        t = "HTTP %d" % e.code + (" (redirecionamento: login do Access?)" if 300 <= e.code < 400 else "")
    except urllib.error.URLError as e:
        t = "conexão: " + type(e.reason).__name__
    except Exception as e:  # noqa: BLE001
        t = str(e)[:120]
    raise LeituraPortalFalhou("banco %s (%s)" % (b[:8], _limpar(t, cred))) from None
