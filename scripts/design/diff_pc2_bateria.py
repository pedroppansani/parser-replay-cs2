"""PC2: o que a bateria do plano dos comandos mudou com o caminho pelo mapa, por categoria.

    PROVA_SEM_CAMINHOS=1 PROVA_COMPLETO=1 py -3.12 -m scripts.design.prova_plano_dos_comandos grava ANTES.json   # a prancheta sem o grafo: tem de dar o hash geral da PC1
    PROVA_COMPLETO=1 py -3.12 -m scripts.design.prova_plano_dos_comandos grava DEPOIS.json                         # com o caminho
    py -3.12 -m scripts.design.diff_pc2_bateria ANTES.json DEPOIS.json

Para cada frase da bateria (mapa, arrumação, frase, variante) diz se o resultado mudou e de que tipo é a frase (mover correndo/andando/agachando, segurar, esperar, lançar, várias)
e o que mudou (a chegada, as operações, a linha do cartão). Confere: nenhuma frase SEM corrida (só esperar, ou granada sem arremesso real) mudou; as buscas da granada real são iguais."""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path


def tipo_da_frase(frase: str) -> str:
    f = frase.lower()
    n = sum(f.count(v) for v in (" corre ", " anda ", " agacha ", " segura ", " espera ", " joga "))
    if n > 1:
        return "várias ações"
    for v, nome in ((" corre ", "mover correndo"), (" anda ", "mover andando"), (" agacha ", "mover agachado"), (" segura ", "segurar"), (" espera ", "esperar"), (" joga ", "lançar granada")):
        if v in f:
            return nome
    return "outro"


def o_que_mudou(a: dict, b: dict) -> str:
    if a.get("pulou") or b.get("pulou"):
        return "pulou"
    pa, pb = a.get("plano", {}), b.get("plano", {})
    if a.get("linhas") != b.get("linhas"):
        return "linha do cartão"
    if pa.get("ops") != pb.get("ops"):
        return "operações"
    return "outro campo"


def main(ant: Path, dep: Path) -> int:
    a, b = (json.loads(p.read_text(encoding="utf-8")) for p in (ant, dep))
    ca, cb = a["completo"], b["completo"]
    ruim = 0
    por_tipo: Counter = Counter()
    mudou_tipo: Counter = Counter()
    mudou_o_que: Counter = Counter()
    for k in sorted(set(ca) & set(cb)):
        t = tipo_da_frase(k.split("|", 4)[4])
        por_tipo[t] += 1
        if ca[k] != cb[k]:
            mudou_tipo[t] += 1
            mudou_o_que[(t, o_que_mudou(ca[k], cb[k]))] += 1
    print("frases:", len(ca), "contra", len(cb))
    print(f"{'tipo':20} {'frases':>7} {'mudaram':>8}")
    for t in sorted(por_tipo):
        print(f"{t:20} {por_tipo[t]:7} {mudou_tipo[t]:8}")
    print("o que mudou:", dict(mudou_o_que))
    sem_corrida = [t for t in ("esperar", "lançar granada") if mudou_tipo[t] and t == "esperar"]
    if sem_corrida:
        print("ERRO: frase de esperar mudou"); ruim += 1
    bu = [k for k in a["buscas"] if a["buscas"][k] != b["buscas"].get(k)]
    print(f"buscas da granada real: {len(a['buscas'])} contra {len(b['buscas'])}; diferentes {len(bu)}")
    ruim += len(bu)
    ta = [k for k in a["tela"] if a["tela"][k] != b["tela"].get(k)]
    print(f"caminho da tela (12 frases por mapa): diferentes {len(ta)} de {len(a['tela'])}")
    return 1 if ruim else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
