# -*- coding: utf-8 -*-
"""Compara dois data.json (Notion x Supabase). Imprime SÓ contagens, nomes de campo e ids: nunca valores."""
import json
import sys

a, b = (json.load(open(p, encoding="utf-8")) for p in sys.argv[1:3])
total = 0
for lista in sorted(k for k in set(a) | set(b) if isinstance(a.get(k, b.get(k)), list) and k != "eventos"):
    x, y = ({r["id"]: r for r in d.get(lista) or []} for d in (a, b))
    campos = {}
    for i in x.keys() & y.keys():
        for c in x[i].keys() | y[i].keys():
            if x[i].get(c) != y[i].get(c):
                campos.setdefault(c, []).append(i)
    so_a, so_b = sorted(x.keys() - y.keys()), sorted(y.keys() - x.keys())
    mesma = [r["id"] for r in a.get(lista) or []] == [r["id"] for r in b.get(lista) or []]
    total += len(so_a) + len(so_b) + sum(map(len, campos.values()))
    print(f"{lista}: Notion {len(x)} | Supabase {len(y)} | só Notion {so_a[:5]} | só Supabase {so_b[:5]} | mesma ordem: {mesma}")
    for c, ids in sorted(campos.items()):
        print(f"   campo {c}: {len(ids)} diferente(s), ex.: {ids[:3]}")
if "snapshot_atual" in a:
    s, t = a["snapshot_atual"], b["snapshot_atual"]
    n = sum(s.get(k) != t.get(k) for k in set(s) | set(t))
    total += n
    print(f"retrato dos lotes: {len(s)} x {len(t)} | {n} diferente(s)")
print("TOTAL de diferenças:", total)
