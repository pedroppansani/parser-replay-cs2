"""PC2: capturas da prancheta andando pelo caminho, do site GERADO (`docs/`), em 3 tamanhos (375, 1366x657, 1440x900) e nos dois temas, todas com o cartão "O que entendi" aberto.

    py -3.12 -m scripts.design.capturas_pc2 PASTA_DOCS SAIDA

1-janelao-l       Mirage: "Janelão → L" com o pulo do corpus (estimado pelo caminho)
2-ct-l            Mirage: "CT → L" (estimado pelo caminho: andando, onde a C3 não mede)
3-base-meio       Mirage: "Base TR → Meio" correndo, com o tempo real da C3 (o traço segue o caminho)
4-nuke-andares    Nuke: de cima para baixo, pelo caminho que desenha a escada, sem a pergunta da chegada
5-sem-caminho     Mirage: um ponto dentro do mapa sem célula nem área por perto: "estimado: linha reta"
6-granada-levar   Mirage: smoke no Janelão com a ficha longe, "Levar até lá" pelo caminho
O relógio simulado do Playwright; as páginas abrem como arquivo local, como no site."""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from scripts.caminhos.busca import Caminhos  # noqa: E402
from scripts.comandos_contexto import contexto  # noqa: E402
from scripts.pc0.exemplos import nos_por_nome  # noqa: E402

TAMANHOS = [("375", 375, 812), ("1366", 1366, 657), ("1440", 1440, 900)]
T_INICIAL = 1_700_000_000_000
PASSOS_DA_BUSCA = 48      # a grade com que se procura um lugar sem caminho
SO = [x for x in os.environ.get("CAP_SO", "").split(",") if x]      # só estas cenas (por nome)
PECA = """([x, y, nivel, lado, rotulo]) => { const I = Prancheta._interno, S = I.S;
  I.emiteLote([["cria_peca", { peca: "demo-" + lado + rotulo, lado: lado, rotulo: rotulo, passo: S.estado.passos[0].passo, x: x, y: y, nivel: nivel }]]); I.abaDoPainel('comandos'); }"""


def abre(nav, w, h, tema, docs, mapa="de_mirage"):
    ctx = nav.new_context(viewport={"width": w, "height": h})
    ctx.add_init_script(f"try {{ localStorage.setItem('goatdemo:tema', '{tema}'); }} catch (e) {{}}")
    pg = ctx.new_page()
    pg.clock.install(time=T_INICIAL)
    pg.goto((docs / f"prancheta_{mapa}.html").as_uri())
    pg.wait_for_function("() => Prancheta._interno.S.estado !== null")
    pg.wait_for_timeout(500)
    return ctx, pg


def foto(pg, saida, nome, rotulo, tema):
    pg.wait_for_function("() => !document.getElementById('pr-cmd-carregando-caminhos') && !document.getElementById('pr-cmd-carregando')")
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(saida / f"{nome}-{rotulo}-{tema}.png"), full_page=True)


def ponto_sem_caminho(mapa: str) -> tuple[float, float]:
    """Um lugar DENTRO da imagem do radar sem célula do corpus (120 u) nem área da malha (200 u) por perto: o mais perto do centro das áreas."""
    from scripts.build_tactics_page import RADARS_DIR
    r = json.loads((RADARS_DIR / f"{mapa}.json").read_text(encoding="utf-8"))
    g = Caminhos(json.loads((RAIZ / "data" / "caminhos" / f"{mapa}.json").read_text(encoding="utf-8")))
    lado = r["width"] / r["scale_px_per_unit"]
    cx, cy = sum(g.px) / len(g.px), sum(g.py) / len(g.py)
    melhor = None
    for i in range(PASSOS_DA_BUSCA):
        for j in range(PASSOS_DA_BUSCA):
            x, y = r["origin_x"] + lado * (i + 0.5) / PASSOS_DA_BUSCA, r["origin_y"] - lado * (j + 0.5) / PASSOS_DA_BUSCA
            if g.no_do_ponto(x, y, None) is None and (melhor is None or math.hypot(x - cx, y - cy) < melhor[0]):
                melhor = (math.hypot(x - cx, y - cy), x, y)
    return melhor[1], melhor[2]


def ponto_longe_da_saida(docs, nav, alvo, minimo=400):
    """Um ponto do Pedro de onde a saída mais perto do arremesso real fica a `minimo` u ou mais: a ficha posta ali precisa ser LEVADA até o lugar de saída."""
    ctx, pg = abre(nav, 1440, 900, "escuro", docs)
    try:
        pg.evaluate("() => Prancheta._interno.abaDoPainel('comandos')")      # a aba carrega o plano, os tempos e a biblioteca
        pg.wait_for_function("([al]) => Prancheta._interno.cmdBuscaReal('smoke', al, 't', { x: 0, y: 0 }).estado === 'ok'", arg=[alvo])
        for q in contexto("de_mirage", so_conferidos=True)["pontos"]:
            b = pg.evaluate("([al, x, y]) => { const b = Prancheta._interno.cmdBuscaReal('smoke', al, 't', { x: x, y: y }); return b.grupos.length ? b.grupos[0].dist : 0; }", [alvo, q["x"], q["y"]])
            if b >= minimo:
                return q
    finally:
        ctx.close()
    raise AssertionError("nenhum ponto do Pedro fica longe da saída")


def roda(docs: Path, saida: Path) -> None:
    saida.mkdir(parents=True, exist_ok=True)
    c = contexto("de_mirage", so_conferidos=True)
    nos = nos_por_nome(c["pontos"])
    sem_x, sem_y = ponto_sem_caminho("de_mirage")
    cn = contexto("de_nuke", so_conferidos=False)
    baixo = next(a for a in cn["areas"] if a.get("andar") == "baixo")
    cima = next(a for a in cn["areas"] if a.get("andar") != "baixo")
    ps = [q for q in c["pontos"] if q["nome"] == "Janelão"]
    alvo_janelao = {"tipo": "ponto", "id": ps[0]["id"], "ids": [q["id"] for q in ps], "nome": "Janelão", "x": ps[0]["x"], "y": ps[0]["y"], "andar": "único"}
    with sync_playwright() as p:
        nav = p.chromium.launch(channel="chrome")
        for tema in ("escuro", "claro"):
            for rotulo, w, h in TAMANHOS:
                def cena(nome, mapa, x, y, nivel, frase, antes=None):
                    if SO and nome not in SO:
                        return
                    ctx, pg = abre(nav, w, h, tema, docs, mapa)
                    pg.evaluate(PECA, [x, y, nivel, "t", "2"])
                    pg.fill("#pr-cmd-texto", frase)
                    pg.click("#pr-cmd-entender")
                    pg.wait_for_function("() => document.querySelectorAll('#pr-cmd-entendi li').length === 1")
                    if antes:
                        antes(pg)
                    foto(pg, saida, nome, rotulo, tema)
                    ctx.close()
                jan, l_, ct, base, meio = nos["Janelão"][0], nos["L"][0], nos["CT"][0], nos["Base TR"][0], nos["Meio"][0]
                cena("1-janelao-l", "de_mirage", jan["x"], jan["y"], 0, "tr 2 anda pro l aos 1:30")
                cena("2-ct-l", "de_mirage", ct["x"], ct["y"], 0, "tr 2 anda pro l aos 1:30")
                cena("3-base-meio", "de_mirage", base["x"], base["y"], 0, "tr 2 corre pro meio aos 1:30")
                cena("4-nuke-andares", "de_nuke", cima["x"], cima["y"], 0, f"tr 2 anda pro {baixo['texto']} aos 1:30")
                cena("5-sem-caminho", "de_mirage", sem_x, sem_y, 0, "tr 2 anda pro meio aos 1:30")

                def levar(pg):
                    if pg.locator("#pr-cmd-pergunta-granada [data-escolha=levar]").count():
                        pg.click("#pr-cmd-pergunta-granada [data-escolha=levar]")
                    if pg.locator("#pr-cmd-pergunta-granada [data-escolha=tarde]").count():
                        pg.click("#pr-cmd-pergunta-granada [data-escolha=tarde]")
                    pg.wait_for_timeout(300)
                longe = ponto_longe_da_saida(docs, nav, alvo_janelao)
                cena("6-granada-levar", "de_mirage", longe["x"], longe["y"], 0, "tr 2 joga smoke no janelão aos 1:20", levar)
        nav.close()


if __name__ == "__main__":
    roda(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
