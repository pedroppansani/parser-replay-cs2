"""PC3: capturas do Reescrever andando pelo caminho, do site GERADO (`docs/`), no round 23 da match_43, em 3 tamanhos (375, 1366x657, 1440x900) e nos dois temas, todas com o cartão aberto.

    py -3.12 -m scripts.design.capturas_pc3 PASTA_DOCS SAIDA

1-tres-arrastos      três arrastos do ropz em instantes diferentes, pelo caminho (o traço da sua versão e "O que mudou")
2-comando-meio       "ropz corre pro meio aos 1:10", pelo caminho (o cartão diz "pelo caminho, velocidade medida")
3-granada-levar      "FalleN joga smoke no janelão aos 0:57" com [Levar o FalleN até lá] pelo caminho, aplicado
4-veredito-morte     "tr 5 corre pro base tr aos 1:05": pelo caminho a corrida termina depois da morte real do ZywOo (0:52); na reta terminava antes
O relógio simulado do Playwright; as páginas abrem como arquivo local, como no site. A troca de andar (Nuke) não é desta fase: a recusa continua."""
from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from scripts.design.capturas_p2c import PRONTA, TAMANHOS, abre, arrasta, avanca, foto, partida  # noqa: E402

CAMINHO_PRONTO = "() => window.__reescrever().caminhos === 'pronta'"
PEDE_O_CAMINHO = "() => !document.getElementById('rw-cmd-carregando-caminhos')"


def entra(pg, docs, w, secao=True):
    partida(pg, docs, w)
    pg.click("#rw-entrar")
    if secao:
        pg.click("#rw-cmd-abre")
        pg.wait_for_function(PRONTA)


def frase(pg, texto):
    pg.fill("#rw-cmd-texto", texto)
    pg.click("#rw-cmd-entender")
    pg.wait_for_timeout(400)
    pg.wait_for_function(CAMINHO_PRONTO)
    pg.wait_for_function(PEDE_O_CAMINHO)
    pg.wait_for_timeout(300)


def roda(docs: Path, saida: Path) -> None:
    saida.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        nav = p.chromium.launch(channel="chrome")
        for tema in ("escuro", "claro"):
            for rotulo, w, h in TAMANHOS:
                ctx, pg = abre(nav, w, h, tema)                                    # 1: três arrastos
                entra(pg, docs, w, secao=False)
                arrasta(pg, "ropz", -60, 30)
                pg.wait_for_function(CAMINHO_PRONTO)
                avanca(pg, 12)
                arrasta(pg, "ropz", -50, 60)
                avanca(pg, 12)
                arrasta(pg, "ropz", 40, 40)
                foto(pg, saida, "1-tres-arrastos", rotulo, tema, w, "#rw-mudou")
                ctx.close()

                ctx, pg = abre(nav, w, h, tema)                                    # 2: o comando
                entra(pg, docs, w)
                frase(pg, "ropz corre pro meio aos 1:10")
                foto(pg, saida, "2-comando-meio", rotulo, tema, w, "#rw-cmd-cartao")
                pg.click("#rw-cmd-aplicar")
                pg.wait_for_timeout(300)
                foto(pg, saida, "2b-comando-meio-aplicado", rotulo, tema, w, "#rw-cmd-cartao")
                ctx.close()

                ctx, pg = abre(nav, w, h, tema)                                    # 3: a granada, [Levar até lá]
                entra(pg, docs, w)
                frase(pg, "FalleN joga smoke no janelão aos 0:57")
                pg.wait_for_function("() => document.querySelector('#rw-cmd-cartao .rw-cmd-opcao')")
                pg.locator("#rw-cmd-cartao button", has_text="Levar o").first.click()
                pg.wait_for_timeout(300)
                for _ in range(2):
                    if pg.locator("#rw-cmd-cartao button", has_text="Jogar às").count():
                        pg.locator("#rw-cmd-cartao button", has_text="Jogar às").first.click()
                        pg.wait_for_timeout(200)
                foto(pg, saida, "3-granada-levar", rotulo, tema, w, "#rw-cmd-cartao")
                pg.click("#rw-cmd-aplicar")
                pg.wait_for_timeout(300)
                foto(pg, saida, "3b-granada-levar-aplicada", rotulo, tema, w, "#rw-mudou")
                ctx.close()

                ctx, pg = abre(nav, w, h, tema)                                    # 4: o veredito da morte com o horário novo
                entra(pg, docs, w)
                frase(pg, "tr 5 corre pro base tr aos 1:05")
                foto(pg, saida, "4-veredito-morte", rotulo, tema, w, "#rw-cmd-cartao")
                ctx.close()
        nav.close()


if __name__ == "__main__":
    roda(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
