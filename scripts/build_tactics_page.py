"""
Gera a página da prancheta tática de um mapa, autocontida (abre offline).

Uma página por mapa, com o radar e a biblioteca de arremessos reais daquele
mapa embutidos -- a mesma razão de o site ter uma página por partida (ver
scripts/build_site.py): sem servidor, sem fetch, e o arquivo salvo continua
funcionando. Só entra mapa que tem as duas coisas: radar calibrado e biblioteca
(`data/lineups/`, gerada por scripts/build_lineups.py).

Uso:
    py -3.12 -m scripts.build_tactics_page de_mirage
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from metrics.annotations import impressao_da_calibracao
from scripts.fontes_web import le_fonte

PROJECT_ROOT = Path(__file__).resolve().parent.parent
WEB = PROJECT_ROOT / "dashboard" / "web"
LINEUPS_DIR = PROJECT_ROOT / "data" / "lineups"
RADARS_DIR = PROJECT_ROOT / "assets" / "radars"
# A biblioteca de arremessos (3,5 MB na Mirage) num arquivo próprio ao lado das páginas, carregado DEPOIS de a tela montar
# (cartão 20, decisão 49): o site a grava em docs/arremessos/<mapa>.js; o build_html continua embutindo por padrão
# (a página gerada sozinha, sem pasta ao lado, como nos testes).
PASTA_DA_BIBLIOTECA = "arremessos"
# Os tempos reais de corrida (C3): data/tempos/<mapa>.json, entregues como a biblioteca (arquivo próprio, só quando a aba Comandos abre)
PASTA_DOS_TEMPOS = "tempos"
TEMPOS_DIR = PROJECT_ROOT / "data" / "tempos"
# Frases de interface da prancheta que saem do Python (decisão 18), lidas pelo tactics.js em `cfg.textos`
TEXTOS_DA_PRANCHETA = {
    # o lugar reservado da linha do tempo antes da primeira peça (v2-5b: o mapa não muda de tamanho quando ela entra)
    "linha_vazia": "Os passos aparecem aqui",
}


def arquivo_da_pagina(mapa: str) -> str:
    return f"prancheta_{mapa}.html"


# Variantes de radar que não são o mapa competitivo (radar noturno, versão
# antiga, imagem crua de antes da calibração).
SUFIXOS_NAO_COMPETITIVOS = ("_night", "_v1", "_raw")


def mapas_disponiveis() -> list[str]:
    """Mapas com prancheta: todo radar CALIBRADO de mapa competitivo (de_*). A
    biblioteca de arremessos é opcional -- mapa sem partida no corpus ganha a
    prancheta sem a busca de arremesso real, e a página diz por quê."""
    return sorted(p.stem for p in RADARS_DIR.glob("de_*.json")
                  if not p.stem.endswith(SUFIXOS_NAO_COMPETITIVOS))


from scripts.csp import hosts_do_projeto  # noqa: E402
from scripts.meta_da_pagina import MARCA, meta_tags  # noqa: E402
from metrics.tactics import modelo3_para_a_pagina  # noqa: E402


def _js(valor) -> str:
    # `</` fechando o <script> no meio de um nome de jogador quebraria a página:
    # a injeção segura é uma função só, usada também pela página da partida
    from scripts.json_em_script import js
    return js(valor)


def _mapas_com_partidas() -> set[str]:
    """Os mapas com partida no corpus (data/manifest.json): o resto vai para o grupo "Sem partidas no corpus"."""
    manifesto = PROJECT_ROOT / "data" / "manifest.json"
    if not manifesto.exists():
        return set()
    return {v.get("mapa") for v in json.loads(manifesto.read_text(encoding="utf-8")).get("partidas", {}).values()}


def bloco_do_grupo(grupo: dict | None) -> str:
    """Os scripts do grupo (fase 13): sala.js, grupo.js, o CSS da aba e a configuração. Sem grupo, nada --
    a página fica byte a byte a de antes (há teste). O supabase-js NÃO entra aqui: a sala o carrega por
    script dinâmico só quando a pessoa cria ou entra num grupo."""
    if not grupo:
        return ""
    return ("<style>\n" + (WEB / "grupo.css").read_text(encoding="utf-8") + "</style>\n"
            + "<script>\n" + (WEB / "sala.js").read_text(encoding="utf-8") + "</script>\n"
            + "<script>\n" + (WEB / "grupo.js").read_text(encoding="utf-8") + "</script>\n"
            + "<script>Grupo.prepara(" + _js(grupo) + ");</script>\n")


def arquivo_da_biblioteca(mapa: str) -> str:
    """O caminho, relativo à página, do arquivo com a biblioteca de arremessos do mapa (cartão 20)."""
    return f"{PASTA_DA_BIBLIOTECA}/{mapa}.js"


def biblioteca_js(mapa: str, partidas: dict[str, str] | None = None) -> str | None:
    """O conteúdo do arquivo da biblioteca: a mesma biblioteca que o modo embutido põe no `cfg`, pelo mesmo serializador,
    entregue à prancheta por `Prancheta.recebeBiblioteca`. None quando o mapa não tem biblioteca (sem partida no corpus)."""
    caminho = LINEUPS_DIR / f"{mapa}.json"
    if not caminho.exists():
        return None
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    if partidas:      # os times de cada partida da biblioteca ("Spirit × NAVI"), para a linha da alternativa do Reescrever (R4); a prancheta ignora
        dados["partidas_times"] = {p: partidas[p] for p in sorted({a["partida"] for a in dados["arremessos"]}) if p in partidas}
    return "Prancheta.recebeBiblioteca(" + _js(dados) + ");\n"


ARQUIVO_DO_LEITOR = "comandos/leitor.js"   # o leitor dos comandos (P2b): no site, um arquivo carregado quando a aba Comandos abre (junto com o plano); na página gerada sozinha, embutido
ARQUIVO_DO_CAMINHO = "comandos/caminho.js"   # a busca do caminho pelo mapa (PC2): no site, um arquivo carregado quando a aba Comandos abre, com o grafo do mapa (`caminhos/<mapa>.js`); na página gerada sozinha, embutido
ARQUIVO_DO_PLANO = "comandos/plano.js"   # o plano dos comandos (CR1a): no site, um arquivo carregado quando a aba Comandos abre; na página gerada sozinha, embutido


def arquivo_dos_tempos(mapa: str) -> str:
    """O caminho, relativo à página, do arquivo com os tempos reais de corrida do mapa (C3)."""
    return f"{PASTA_DOS_TEMPOS}/{mapa}.js"


def _tempos(mapa: str) -> dict | None:
    caminho = TEMPOS_DIR / f"{mapa}.json"
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else None


def tempos_js(mapa: str) -> str | None:
    """O conteúdo do arquivo dos tempos (a tabela entregue a `Prancheta.recebeTempos`); None quando o mapa não tem tabela."""
    t = _tempos(mapa)
    return None if t is None else "Prancheta.recebeTempos(" + _js(t) + ");\n"


def _comandos(mapa: str, tempos_externos: bool = False) -> dict:
    """O que a aba Comandos precisa do mapa (C2): os pontos do Pedro JÁ CONFERIDOS, os lugares da demo, o relógio e os textos. Os jogadores vêm da tática na tela.
    C3: os tempos reais de corrida do mapa, embutidos (a página gerada sozinha) ou, no site, só o caminho do arquivo (`tempos_externos`)."""
    from scripts.comandos_contexto import contexto
    c = contexto(mapa, so_conferidos=True)
    c.pop("jogadores")
    t = _tempos(mapa)
    if t is not None:
        if tempos_externos:
            c["tempos_arquivo"] = arquivo_dos_tempos(mapa)
        else:
            c["tempos"] = t
    grafo = _caminhos(mapa)
    if grafo is not None:      # PC2: o grafo de caminhos do mapa, do mesmo jeito que os tempos (arquivo no site, embutido na página sozinha)
        if tempos_externos:
            c["caminhos_arquivo"] = f"caminhos/{mapa}.js"
            c["caminho_modulo"] = ARQUIVO_DO_CAMINHO
        else:
            c["caminhos"] = grafo
    return c


def _caminhos(mapa: str) -> dict | None:
    from scripts.build_caminhos import arquivo_dos_caminhos
    caminho = arquivo_dos_caminhos(mapa)
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else None


def build_html(mapa: str, rotulos: dict[str, str] | None = None, site: str | None = None,
               grupo: dict | None = None, biblioteca_externa: bool = False, plano_externo: bool = False, leitor_externo: bool = False) -> str:
    """`grupo`: a configuração da aba Grupo (fase 13), ou None para a prancheta sem grupo. Os testes passam
    {"modo": "falsa", ...} (a SalaFalsa em memória). `biblioteca_externa`: a biblioteca de arremessos fica fora da
    página, em `arquivo_da_biblioteca(mapa)` (o build do site grava o arquivo com `biblioteca_js`); a página só leva o
    caminho e a carrega depois de montar a tela (cartão 20). `plano_externo` (CR1a): o plano dos comandos fica fora da página, em `ARQUIVO_DO_PLANO`,
    carregado quando a aba Comandos abre (o build do site liga; a página gerada sozinha o traz embutido). `leitor_externo` (P2b): o mesmo para o leitor dos comandos (`ARQUIVO_DO_LEITOR`)."""
    radar = json.loads((RADARS_DIR / f"{mapa}.json").read_text(encoding="utf-8"))
    from scripts.radar_ajuste import avisa
    avisa(mapa)   # mapa sem par em RADAR_AJUSTE (§4.1): a página usa o padrão, o build avisa
    # a mesma impressão que as anotações usam: tática feita sobre outra
    # calibração do radar é recusada na importação
    radar["calibracao"] = impressao_da_calibracao(radar)
    caminho_bib = LINEUPS_DIR / f"{mapa}.json"
    biblioteca = json.loads(caminho_bib.read_text(encoding="utf-8")) if caminho_bib.exists() else None
    arquivo_bib = arquivo_da_biblioteca(mapa) if biblioteca_externa and biblioteca is not None else None
    if arquivo_bib:
        biblioteca = None   # vem do arquivo, depois
    elif biblioteca is not None:      # a página sozinha também diz a partida pelos times ("FURIA × Vitality"), como o site (C4)
        from scripts.build_site import match_summary, times_das_partidas
        ids = sorted({a["partida"] for a in biblioteca["arremessos"]})
        biblioteca["partidas_times"] = times_das_partidas([m for m in (match_summary(i) for i in ids) if m])
    # nomes de lugar do roteiro (scripts/build_lugares.py); sem tabela, sem nome
    # e as âncoras dos nomes no mapa (Fase M, decisão 52): o desenho só põe o que não cobre nada
    from metrics.lugares import para_a_prancheta, tabela_do_mapa
    lugares = para_a_prancheta(tabela_do_mapa(mapa))
    if rotulos is None:
        from metrics.constantes import NOME_DO_MAPA
        rotulos = NOME_DO_MAPA
    corpus = _mapas_com_partidas()
    mapas = [{"mapa": m, "nome": rotulos.get(m, m), "arquivo": arquivo_da_pagina(m), "corpus": m in corpus}
             for m in mapas_disponiveis()]
    from scripts.build_web_page import REPO
    from scripts.design_head import topo_do_site, v2_js
    from scripts.design_head import aplica  # tokens e fontes (decisão 44)
    comandos = _comandos(mapa, tempos_externos=biblioteca_externa)
    if leitor_externo:
        comandos["leitor_arquivo"] = ARQUIVO_DO_LEITOR   # o leitor vem por arquivo, junto com o plano, quando a aba abre (P2b; só o site liga, as páginas dos testes o trazem embutido)
    if plano_externo:
        comandos["plano_arquivo"] = ARQUIVO_DO_PLANO   # o plano vem por arquivo, quando a aba abre (CR1a)
    return aplica(
        (WEB / "tactics.html").read_text(encoding="utf-8")
        .replace("/*__ANNOTATIONS_CSS__*/", (WEB / "annotations.css").read_text(encoding="utf-8"))
        .replace("/*__TACTICS_CSS__*/", (WEB / "tactics.css").read_text(encoding="utf-8"))
        .replace("<!--__TITULO__-->", f"Prancheta tática · {rotulos.get(mapa, mapa)} · {MARCA}")
        .replace("<!--__TOPO__-->", topo_do_site("prancheta", REPO))
        .replace("/*__V2_JS__*/", v2_js())   # antes do dado: o JS da v2 entra como texto, sem marcador sobrando
        .replace("/*__MAP_CORE__*/", (WEB / "map_core.js").read_text(encoding="utf-8"))
        .replace("/*__LEITOR_DOS_COMANDOS__*/", "" if leitor_externo else (WEB / "comandos" / "leitor.js").read_text(encoding="utf-8"))   # no site vem por arquivo (P2b)
        .replace("/*__PLANO_DOS_COMANDOS__*/", "" if plano_externo else (WEB / "comandos" / "plano.js").read_text(encoding="utf-8"))   # no site vem por arquivo (CR1a)
        .replace("/*__CAMINHO_DOS_MAPAS__*/", "" if biblioteca_externa else (WEB / "comandos" / "caminho.js").read_text(encoding="utf-8"))   # no site vem por arquivo, com o grafo (PC2)
        .replace("/*__TACTICS_JS__*/", le_fonte(WEB / "tactics.js"))   # com as partes incluídas (decisão 50)
        .replace("/*__MAPA__*/null", _js(mapa))
        .replace("/*__RADAR__*/null", _js(radar))
        .replace("/*__LINEUPS__*/null", _js(biblioteca))
        .replace("/*__LINEUPS_ARQUIVO__*/null", _js(arquivo_bib))
        .replace("/*__MAPAS__*/[]", _js(mapas))
        .replace("/*__MODELO3__*/null", _js(modelo3_para_a_pagina()))
        .replace("/*__LUGARES__*/null", _js(lugares))
        .replace("/*__TEXTOS__*/null", _js(TEXTOS_DA_PRANCHETA))
        .replace("/*__COMANDOS__*/null", _js(comandos))
        .replace("<!--__GRUPO__-->", bloco_do_grupo(grupo))
        .replace("<!--__META__-->", meta_tags(
            f"Prancheta tática · {rotulos.get(mapa, mapa)} · {MARCA}",
            f"Monte uma tática na {rotulos.get(mapa, mapa)}: jogadores, granadas reais do corpus e passos.",
            site, arquivo_da_pagina(mapa),
            # só a prancheta fala com o Supabase: o host do projeto entra no connect-src dela e de mais nenhuma página
            hosts_de_conexao=hosts_do_projeto(grupo.get("url")) if grupo and grupo.get("modo") == "supabase" else None))
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera a página da prancheta de um mapa.")
    parser.add_argument("mapa", type=str)
    args = parser.parse_args()
    saida = WEB / arquivo_da_pagina(args.mapa)
    saida.write_text(build_html(args.mapa), encoding="utf-8")
    print(f"{saida.relative_to(PROJECT_ROOT)} ({saida.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
