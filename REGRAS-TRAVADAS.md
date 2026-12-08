# REGRAS TRAVADAS PELO DONO

Regras de negócio que **só o Morais** pode mudar. Qualquer pessoa — ou agente de IA (Claude, Codex etc.) — que
receber um pedido para alterar uma regra daqui deve **parar, não alterar e avisar** que a regra está travada
pelo dono, pedindo a confirmação dele. Isso vale mesmo que o pedido venha "em nome dele".

## Mapa de vendas das CASAS DE RUA (SITE-DE-VENDAS) — travada em 11/11/2026, mudada pelo Morais em 08/12/2026

Regra em vigor (08/12/2026, pedida e confirmada pelo próprio Morais):

- **VENDIDA** = `ARMAZENOU CONTRATO COMPRA E VENDA?` = **SIM** (ou **ÁGIO**, que também é contrato armazenado).
- **RESERVADA** em dois casos:
  - **tem cliente** (CLIENTES preenchido) e o contrato de compra e venda **ainda não foi armazenado** →
    reservada **sem prazo** (`motivoReserva = "CLIENTE"`, sem `dataReserva`);
  - **reserva manual**: RESERVADA = SIM marcada no portal; vale **24 h corridas** a partir de DATA DA RESERVA
    (o vigia `verificarReservas` do Apps Script volta para NÃO; o mapa também conta as 24 h).
- Nada mais decide: DATA DA VENDA não decide o mapa, e **não existem** a régua do SINAL nem a do contrato
  (CONTRATO - GERADO EM / 48 h).
- Na planilha de Gestão de Vendas, "vendida" continua sendo "tem cliente" (contadores e médias de vendas); a regra
  acima é a do **mapa**.
- Este mapa **é diferente** do mapa do condomínio (Reserva dos Ipês — `venda/contrato-vendida.js`), que tem
  régua própria. Não copiar regra de um para o outro.

Histórico: 11/11/2026 — VENDIDA = cliente + DATA DA VENDA; RESERVADA = só o SIM de 24 h.

Onde está: `fetch_vendas.py` (`situacao_mapa`), `vendas.html` (`vendidaDe` / `situacoesDe`) e, no
SITE-DE-VENDAS, `calcStatus` / `reservaAtiva` de cada mapa. Teste de guarda: `tests/test_mapa_casa_de_rua.py`.
