"""PC2 (decisão 70): a aba Comandos da prancheta anda pelo CAMINHO pelo mapa (`comandos/caminho.js`).

O que se confere: a peça segue a polilinha e nunca atravessa parede; "Janelão -> L" faz o pulo do corpus; o cartão diz a fonte do tempo nos três casos ("tempo real", "estimado pelo caminho",
"estimado: linha reta"); um ponto sem caminho volta para a reta com o aviso; entre andares (Nuke) o caminho desenha a escada e não pergunta a chegada; a granada leva a peça até o lugar de saída
pelo caminho; o traço do plano e o crédito aparecem; o site entrega o grafo por arquivo, só quando a aba abre."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")

from scripts.caminhos.busca import PASSO_DO_FIO_U, VELOCIDADE_U_S, Caminhos  # noqa: E402
from tests.test_caminhos import _perto_de_uma_area  # noqa: E402
from tests.test_comandos_aba import _aplica  # noqa: E402
from tests.test_comandos_tempos import _escreve, _peca, _ponto  # noqa: E402
from tests.test_tactics_browser import (  # noqa: E402,F401  (fixtures e ajudas)
    abre, aba_do_painel, contexto, interno, navegador, pagina_do_mapa)

RAIZ = Path(__file__).resolve().parents[1]


def _dados(mapa):
    return json.loads((RAIZ / "data" / "caminhos" / f"{mapa}.json").read_text(encoding="utf-8"))


def _pagina(contexto, tmp_path_factory, mapa="de_mirage"):
    pg = abre(contexto, pagina_do_mapa(tmp_path_factory, mapa))
    pg.set_viewport_size({"width": 1440, "height": 900})
    return pg


def _linhas(pg):
    return pg.locator("#pr-cmd-entendi li").all_inner_texts()


def _trilha(pg):
    """Os pontos do caminho gravados na tática (x, y, nivel, t), na ordem do tempo."""
    return interno(pg, "Object.values(S.e3.pecas).flatMap(p => p.pontos).filter(pt => pt.caminho).map(pt => [pt.x, pt.y, pt.nivel, pt.t])")


def _ponto_do_pedro(mapa, nome):
    return _ponto(mapa, nome)


def test_o_cartao_diz_a_fonte_do_tempo_nos_tres_casos(contexto, tmp_path_factory):
    a = _ponto("de_mirage", "Base TR")
    pg = _pagina(contexto, tmp_path_factory)
    _peca(pg, a["x"], a["y"])
    _escreve(pg, "tr 2 corre pro meio aos 1:30")      # a C3 tem o par: tempo real, a primeira fonte
    assert "tempo real entre os pontos" in _linhas(pg)[0] and "estimado" not in _linhas(pg)[0]
    _escreve(pg, "tr 2 anda pro meio aos 1:30")      # andando não há tempo real: o caminho
    assert "estimado pelo caminho" in _linhas(pg)[0] and "linha reta" not in _linhas(pg)[0] and "tempo real" not in _linhas(pg)[0]
    pg2 = _pagina(contexto, tmp_path_factory)
    _peca(pg2, a["x"] + 6000, a["y"] + 6000)      # longe de qualquer célula e de qualquer área: sem caminho
    _escreve(pg2, "tr 2 anda pro meio aos 1:30")
    texto = _linhas(pg2)[0]
    assert "linha reta" in texto and "estimado pelo caminho" not in texto


def test_a_peca_segue_a_polilinha_e_nunca_atravessa_parede(contexto, tmp_path_factory):
    d = _dados("de_mirage")
    g = Caminhos(d)
    a = _ponto("de_mirage", "Base TR")
    pg = _pagina(contexto, tmp_path_factory)
    _peca(pg, a["x"], a["y"])
    _escreve(pg, "tr 2 anda pro meio aos 1:30")
    _aplica(pg)
    pts = _trilha(pg)
    assert len(pts) > 3      # a polilinha, não só a ponta
    assert all(pts[k][3] < pts[k + 1][3] for k in range(len(pts) - 1))      # o tempo só avança
    for p, q in zip(pts, pts[1:]):
        if math.dist(p[:2], q[:2]) < 2 * 160:      # um passo do corpus (a malha das áreas é testada abaixo)
            continue
        m = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) // PASSO_DO_FIO_U))
        for s in range(m + 1):
            assert _perto_de_uma_area(g, p[0] + (q[0] - p[0]) * s / m, p[1] + (q[1] - p[1]) * s / m), (p, q, s)


def test_janelao_para_l_faz_o_pulo_do_corpus(contexto, tmp_path_factory):
    """A malha dos bots daria a volta (9,7 s); o corpus tem o pulo que os jogadores fazem (3,5 s)."""
    from scripts.comandos_contexto import contexto as ctx
    from scripts.pc0.exemplos import nos_por_nome
    nos = nos_por_nome(ctx("de_mirage", so_conferidos=True)["pontos"])
    a, b = nos["Janelão"][0], nos["L"][0]
    pg = _pagina(contexto, tmp_path_factory)
    _peca(pg, a["x"], a["y"])
    _escreve(pg, "tr 2 anda pro l aos 1:30")
    assert "estimado pelo caminho" in _linhas(pg)[0]
    _aplica(pg)
    pts = _trilha(pg)
    comprimento = sum(math.dist(p[:2], q[:2]) for p, q in zip(pts, pts[1:]))
    d = _dados("de_mirage")
    cam = Caminhos(d).caminho((a["x"], a["y"], d["z_pontos"][a["chave"]]), (b["x"], b["y"], d["z_pontos"][b["chave"]]))
    assert cam["fonte"] == "corpus" and abs(comprimento - cam["comprimento"]) < cam["comprimento"] * 0.1
    assert comprimento < 5 * VELOCIDADE_U_S      # 3,4 s de corrida: bem menos que a volta da malha (9,7 s)


def test_um_ponto_sem_caminho_volta_para_a_reta_com_o_aviso(contexto, tmp_path_factory):
    a = _ponto("de_mirage", "Base TR")
    pg = _pagina(contexto, tmp_path_factory)
    _peca(pg, a["x"] + 6000, a["y"] + 6000)
    _escreve(pg, "tr 2 anda pro meio aos 1:30")
    assert "estimado: linha reta" in _linhas(pg)[0]
    _aplica(pg)
    assert len(_trilha(pg)) <= 2      # só a ponta: a reta de sempre


def test_entre_andares_o_caminho_desenha_a_escada_e_nao_pergunta_a_chegada(contexto, tmp_path_factory):
    """Na Nuke, de cima para baixo: antes (PC1) o site perguntava a chegada; agora o caminho responde, passando por onde a malha liga os andares."""
    from scripts.comandos_contexto import contexto as ctx
    mapa = "de_nuke"
    c = ctx(mapa, so_conferidos=False)
    de_baixo = next(x for x in c["areas"] if x.get("andar") == "baixo")
    de_cima = next(x for x in c["areas"] if x.get("andar") != "baixo")
    pg = _pagina(contexto, tmp_path_factory, mapa)
    _peca(pg, de_cima["x"], de_cima["y"], 0)
    _escreve(pg, f"tr 2 anda pro {de_baixo['texto']} aos 1:30")
    assert pg.locator("#pr-cmd-entendi li").count() == 1
    assert not pg.locator(".pr-cmd-pergunta").count() and "estimado pelo caminho" in _linhas(pg)[0]
    _aplica(pg)
    assert {p[2] for p in _trilha(pg)} >= {0, 1}      # a trilha muda de andar no caminho (a escada)


def test_a_granada_leva_a_peca_ao_lugar_de_saida_pelo_caminho(contexto, tmp_path_factory):
    import re
    from tests.test_comandos_granada import _alvo_do_ponto, _busca, _ponto_longe
    pg = _pagina(contexto, tmp_path_factory)
    alvo = _alvo_do_ponto("Janelão")[0]
    base = _ponto_longe(pg, "smoke", alvo, "t", 400)
    saida = _busca(pg, "smoke", alvo, "t", base["x"], base["y"])["grupos"][0]["origem"]
    _peca(pg, base["x"], base["y"])
    _escreve(pg, "tr 2 joga smoke no janelão aos 1:20")
    m = re.search(r"cerca de (\d+) s correndo \((\d+) u\)", pg.inner_text("#pr-cmd-pergunta-granada"))
    assert m and int(m.group(2)) >= math.hypot(saida[0] - base["x"], saida[1] - base["y"]) - 1      # a distância é a do caminho, nunca menor que a reta
    pg.click("[data-escolha=levar]")
    if pg.locator("#pr-cmd-pergunta-granada").count():      # o caminho pode chegar depois do horário: "Jogar às H?" também diz a fonte
        assert "estimado pelo caminho" in pg.inner_text("#pr-cmd-pergunta-granada")
        pg.click("[data-escolha=tarde]")
    assert "antes disso o TR 2 corre até o ponto de saída" in pg.locator("#pr-cmd-entendi li").all_inner_texts()[0]
    assert "estimado pelo caminho" in pg.locator("#pr-cmd-entendi li").all_inner_texts()[0]
    pg.click("#pr-cmd-aplicar")
    pts = _trilha(pg)
    assert len(pts) > 2 and math.dist(pts[-1][:2], saida[:2]) < 1      # a polilinha termina no lugar de saída
    assert interno(pg, "I.problemas(JSON.parse(JSON.stringify(S.doc)), 1)") == []


def test_o_traco_do_plano_e_o_credito_aparecem_e_o_site_entrega_o_grafo_por_arquivo(contexto, tmp_path_factory):
    a = _ponto("de_mirage", "Base TR")
    pg = _pagina(contexto, tmp_path_factory)
    _peca(pg, a["x"], a["y"])
    assert pg.is_hidden("#pr-credito") or pg.evaluate("document.getElementById('pr-credito').hidden")
    _escreve(pg, "tr 2 anda pro meio aos 1:30")
    assert interno(pg, "I.cmdTracos().length") == 1 and interno(pg, "I.cmdTracos()[0].pontos.length") > 3
    assert "Caminhos derivados dos arquivos de navegação do CS2 (Valve), uso não comercial" in pg.inner_text("#pr-credito")
    from scripts.build_tactics_page import build_html
    site = build_html("de_mirage", biblioteca_externa=True, plano_externo=True, leitor_externo=True)
    assert "caminhos/de_mirage.js" in site and "comandos/caminho.js" in site and '"nc":' not in site      # o site só leva os caminhos dos arquivos


# --------------------------------------------------------------------------------------------------------------------------------------------------------------------------
# a Nuke entre andares: a malha sozinha, com o fio de janela maior (decisão do Pedro depois da PC1)
# --------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _pares_entre_andares_da_nuke():
    from scripts.caminhos.avalia import pares_do_mapa
    pares, nos, zs = pares_do_mapa("de_nuke")
    return [(a, b, med, (*nos[a], zs.get(a)), (*nos[b], zs.get(b))) for a, b, _p25, med, *_ in pares if a in nos and b in nos and abs((zs.get(a) or 0) - (zs.get(b) or 0)) >= 150]


def test_os_24_pares_da_nuke_entre_andares_erram_menos_que_o_grafo_junto_e_menos_que_a_reta():
    import numpy as np
    g = Caminhos(_dados("de_nuke"))
    pares = _pares_entre_andares_da_nuke()
    assert len(pares) == 24
    cam, reta, real = [], [], []
    for _a, _b, med, pa, pb in pares:
        r = g.caminho(pa, pb)
        assert r is not None      # sem rota só pela malha, o grafo junto: nenhum par fica sem caminho
        cam.append(r["comprimento"] / VELOCIDADE_U_S)
        reta.append(math.hypot(pa[0] - pb[0], pa[1] - pb[1]) / VELOCIDADE_U_S)
        real.append(med)
    cam, reta, real = map(np.array, (cam, reta, real))
    erro, erro_reta = float(np.median(np.abs(cam - real) / real * 100)), float(np.median(np.abs(reta - real) / real * 100))
    assert erro <= 25.0 and erro < erro_reta, (erro, erro_reta)      # 23,8% contra 31,4% do grafo junto e 26,5% da reta (PC2)


def test_entre_andares_o_js_faz_o_mesmo_que_o_python_e_a_consulta_fica_abaixo_de_50_ms_com_a_cpu_4x_mais_lenta(navegador):
    from tests.test_caminhos import MODULO
    g = Caminhos(_dados("de_nuke"))
    consultas = [[list(pa), list(pb)] for _a, _b, _m, pa, pb in _pares_entre_andares_da_nuke()]
    esperado = [g.caminho(tuple(p), tuple(q)) for p, q in consultas]
    ctx = navegador.new_context()
    pg = ctx.new_page()
    try:
        pg.set_content("<!doctype html><meta charset=utf-8>")
        pg.context.new_cdp_session(pg).send("Emulation.setCPUThrottlingRate", {"rate": 4})
        pg.add_script_tag(content=MODULO)
        r = pg.evaluate("""([d, cs]) => { const g = CaminhoDosMapas.cria(d), out = [], ms = [];
            for (const [p, q] of cs) { const t = performance.now(); const x = g.caminho(p, q); ms.push(performance.now() - t); out.push(x && { c: x.comprimento, n: x.nos }); }
            return { out: out, max: Math.max.apply(null, ms) }; }""", [_dados("de_nuke"), consultas])
        assert r["max"] < 50, r["max"]
        for e, j in zip(esperado, r["out"]):
            assert abs(e["comprimento"] - j["c"]) < 0.01 and e["nos"] == j["n"]
    finally:
        ctx.close()


def test_cada_cria_caminho_cabe_no_teto_de_8_kb_do_servidor_do_grupo(contexto, tmp_path_factory):
    """O servidor do grupo recusa operação acima de 8.192 bytes (notas/seguranca/grupos.md): o plano limita o caminho a 80 pontos, tirando primeiro os que menos mudam o desenho."""
    from scripts.comandos_contexto import contexto as ctx
    mapa = "de_mirage"
    areas = ctx(mapa, so_conferidos=False)["areas"]
    a = max(areas, key=lambda x: x["x"] - x["y"])      # dois cantos opostos do mapa: o caminho mais longo, ida, volta e ida de novo
    b = min(areas, key=lambda x: x["x"] - x["y"])
    pg = _pagina(contexto, tmp_path_factory, mapa)
    _peca(pg, a["x"], a["y"], 0)
    _escreve(pg, f"tr 2 anda pro {b['texto']} aos 1:50. tr 2 anda pro {a['texto']} aos 1:00. tr 2 anda pro {b['texto']} aos 0:20")      # vários comandos: a trilha da peça é UMA operação
    _aplica(pg)
    ops = pg.evaluate("() => Prancheta._interno.S.doc.operacoes.filter(o => o.tipo === 'cria_caminho').map(o => [o.pontos.length, JSON.stringify(o).length])")
    assert ops and all(n <= 80 and bytes_ < 8192 for n, bytes_ in ops), ops
    assert max(n for n, _ in ops) == 80      # o caso exercita o corte: sem ele a trilha passaria de 80 pontos


# --------------------------------------------------------------------------------------------------------------------------------------------------------------------------
# o "↓" só marca queda de verdade (decisão do Pedro na PC2): ligação de um sentido só que desce mais que um degrau (18 u) ou descida acima de 64 u; seguidas, um marcador só
# --------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _quedas_do_plano(pg):
    return pg.evaluate("() => Prancheta._interno.cmdTracos().map(t => t.quedas)")


def test_janelao_para_l_tem_exatamente_um_marcador_de_queda_e_base_tr_para_meio_nenhum(contexto, tmp_path_factory):
    from scripts.comandos_contexto import contexto as ctx
    from scripts.pc0.exemplos import nos_por_nome
    nos = nos_por_nome(ctx("de_mirage", so_conferidos=True)["pontos"])
    d = _dados("de_mirage")
    g = Caminhos(d)
    for de, para, frase, esperado in (("Janelão", "L", "tr 2 anda pro l aos 1:30", 1), ("Base TR", "Meio", "tr 2 corre pro meio aos 1:30", 0)):
        a, b = nos[de][0], nos[para][0]
        pg = _pagina(contexto, tmp_path_factory)
        _peca(pg, a["x"], a["y"])
        _escreve(pg, frase)
        quedas = _quedas_do_plano(pg)
        assert len(quedas) == 1 and len(quedas[0]) == esperado, (de, para, quedas)
        py = g.caminho((a["x"], a["y"], d["z_pontos"][a["chave"]]), (b["x"], b["y"], d["z_pontos"][b["chave"]]))["quedas"]
        assert quedas[0] == py      # o JS marca onde o Python marca


def test_o_caminho_ate_o_rato_nao_marca_queda_em_degrau(contexto, tmp_path_factory):
    """O caminho até o lugar de saída (smoke no Janelão, o "Rato"): o JS marca o que o Python marca, e nenhum degrau (ligação de um sentido só que desce até 18 u) vira marcador."""
    from tests.test_comandos_granada import _alvo_do_ponto, _busca, _ponto_longe
    d = _dados("de_mirage")
    g = Caminhos(d)
    pg = _pagina(contexto, tmp_path_factory)
    alvo = _alvo_do_ponto("Janelão")[0]
    base = _ponto_longe(pg, "smoke", alvo, "t", 400)
    saida = _busca(pg, "smoke", alvo, "t", base["x"], base["y"])["grupos"][0]["origem"]
    _peca(pg, base["x"], base["y"])
    _escreve(pg, "tr 2 joga smoke no janelão aos 1:20")
    pg.click("[data-escolha=levar]")
    if pg.locator("#pr-cmd-pergunta-granada [data-escolha=tarde]").count():
        pg.click("[data-escolha=tarde]")
    quedas = _quedas_do_plano(pg)
    assert len(quedas) == 1
    pontos = pg.evaluate("() => Prancheta._interno.cmdTracos()[0].pontos")
    cam = g.caminho(tuple(pontos[0][:3]), tuple(pontos[-1][:3]))
    assert cam is not None and quedas[0] == cam["quedas"]      # o JS marca onde o Python marca
    degraus = [(u, v) for u, v in zip(cam["nos"], cam["nos"][1:]) if -18 <= g.pz[v] - g.pz[u] < 0 and u not in g.adj[v]]
    for u, v in degraus:      # um degrau de um sentido só não está em nenhum marcador
        meio = ((g.px[u] + g.px[v]) / 2, (g.py[u] + g.py[v]) / 2)
        assert all(math.dist(meio, m[:2]) > 1e-6 for m in cam["quedas"]), (u, v)
