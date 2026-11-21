"""PC3 (decisão 70): o Reescrever anda pelo CAMINHO pelo mapa. A peça editada não "aparece" no destino: ela anda; arrastos (inclusive as várias paradas da P2c), comandos e a corrida até o lugar de saída da
granada seguem a polilinha, na velocidade medida; o horário de "chega às" é o do caminho; os vereditos da morte real usam esse horário; sem caminho volta a linha reta com o texto certo; o grafo só é pedido no
primeiro arrasto ou comando e o crédito da malha do jogo aparece no rodapé quando ele é usado. Round 23 da match_43, "Reescrever daqui" em 1:20."""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

from scripts.caminhos.busca import PASSO_DO_FIO_U, Caminhos  # noqa: E402
from tests.test_caminhos import _perto_de_uma_area  # noqa: E402
from tests.test_reescrever_comandos import (  # noqa: E402,F401  (fixtures e ajudas)
    FRAME, _abre_no_instante, _abre_secao, _aplica, _cartao, _escreve, _pecas, _trilha, navegador, pagina_cmd)
from tests.test_reescrever_granada_comando import _decide, _espera_biblioteca, pagina_gr  # noqa: E402,F401

RAIZ = Path(__file__).resolve().parents[1]
V_RIFLE = 210.6      # a velocidade medida correndo (as constantes da C3)


def _arrasta(pg, nome, dx=70, dy=-50):
    """Pega a peça ONDE ELA ESTÁ na tela agora (no quadro em que a sua versão está pausada, não na última parada) e a solta `dx`, `dy` px adiante."""
    xy = pg.evaluate("n => window.__reescrever().pecas.find(p => p.nome === n).tela", nome)
    pg.mouse.move(*xy); pg.mouse.down(); pg.mouse.move(xy[0] + dx, xy[1] + dy, steps=5); pg.mouse.up()
    pg.wait_for_timeout(150)


def _grafo():
    return json.loads((RAIZ / "data" / "caminhos" / "de_mirage.json").read_text(encoding="utf-8"))


def _espera_o_caminho(pg):
    pg.wait_for_function("() => window.__reescrever().caminhos === 'pronta'")
    pg.wait_for_timeout(120)


def _trechos(pg, nome):
    return _pecas(pg)[nome]["trechos"]


def _dentro_das_areas(g, pts):
    """Nenhum trecho da polilinha atravessa parede: um passo de corpus (< 2 saltos) ou a reta toda sobre áreas da malha (com a meia largura do jogador de folga)."""
    for p, q in zip(pts, pts[1:]):
        if math.dist(p, q) < 320:
            continue
        m = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) // PASSO_DO_FIO_U))
        for s in range(m + 1):
            assert _perto_de_uma_area(g, p[0] + (q[0] - p[0]) * s / m, p[1] + (q[1] - p[1]) * s / m), (p, q, s)


def _avanca(pg, quadros):
    """Toca a sua versão até `quadros` depois do quadro atual e pausa (o P2c: arrastar de novo com a versão pausada)."""
    alvo = int(pg.evaluate("window.__reescrever().quadro")) + quadros
    pg.click("#play")
    pg.wait_for_function("q => window.__reescrever().quadro >= q", arg=alvo, timeout=20000)
    pg.click("#play")
    pg.wait_for_timeout(150)


def test_a_peca_editada_anda_pelo_caminho_e_nunca_atravessa_parede(navegador, pagina_cmd):
    g = Caminhos(_grafo())
    ctx, pg, _ = _abre_no_instante(navegador, pagina_cmd)
    try:
        pg.click("#rw-entrar")
        _arrasta(pg, "ropz", dx=-170, dy=-30)
        _espera_o_caminho(pg)
        t = _trechos(pg, "ropz")[0]
        assert t["fonte"] == "caminho" and len(t["pts"]) > 2 and t["dc"] > t["d"] + 1      # a polilinha, mais longa que a reta
        assert abs(t["dur"] - t["dc"] / V_RIFLE) < 1e-6 and abs(t["f1"] - (FRAME + t["dur"] * 4)) < 1e-6      # o tempo é o do caminho, na velocidade medida
        _dentro_das_areas(g, t["pts"])
        ponto = _pecas(pg)["ropz"]["x"], _pecas(pg)["ropz"]["y"]
        assert math.dist(t["pts"][-1], ponto) < 1e-6 and math.dist(t["pts"][0], (t["ax"], t["ay"])) < 1e-6      # as pontas são a de onde partiu e a de onde soltou
    finally:
        ctx.close()


def test_tres_arrastos_em_instantes_diferentes_seguem_o_caminho_com_corte_e_desfazer(navegador, pagina_cmd):
    g = Caminhos(_grafo())
    ctx, pg, _ = _abre_no_instante(navegador, pagina_cmd)
    try:
        pg.click("#rw-entrar")
        _arrasta(pg, "ropz", dx=-150, dy=-20)
        _espera_o_caminho(pg)
        _avanca(pg, 12)
        _arrasta(pg, "ropz", dx=60, dy=70)
        _avanca(pg, 12)
        _arrasta(pg, "ropz", dx=-40, dy=60)
        ts = _trechos(pg, "ropz")
        assert len(ts) == 3, ts
        for t in ts:      # o caminho existe onde a busca o acha (a referência em Python); onde ela não acha (o destino fora de qualquer área) vale a reta
            ref = g.caminho((t["ax"], t["ay"], None), (t["bx"], t["by"], None)) if t["d"] >= 64 else None
            assert t["fonte"] == ("caminho" if ref else "reta"), (t["d"], t["fonte"])
        assert sum(t["fonte"] == "caminho" for t in ts) >= 2
        for a, b in zip(ts, ts[1:]):      # cada trecho parte de onde a peça estava na polilinha do anterior
            assert min(math.dist((b["ax"], b["ay"]), q) for q in _ao_longo(a["pts"])) < 2.0
        for t in ts:
            if t["fonte"] == "caminho":      # a polilinha nunca atravessa parede (a reta de quem não tem caminho é a de sempre)
                _dentro_das_areas(g, t["pts"])
        # corte: voltar a um quadro antes da última parada e arrastar tira o que vinha depois (e a trilha continua pelo caminho)
        f3 = ts[2]["f0"]
        pg.evaluate("f => { const s = document.getElementById('scrub'); s.value = f; s.dispatchEvent(new Event('input')); }", f3 - 4)
        pg.wait_for_timeout(200)
        _arrasta(pg, "ropz", dx=30, dy=-40)
        cortada = _trechos(pg, "ropz")
        assert len(cortada) == 3 and abs(cortada[2]["f0"] - (f3 - 4)) < 1.0
        d0 = pg.evaluate("window.__reescrever().comandos.desfazer")
        for esperado in range(d0 - 1, -1, -1):      # cada Desfazer desfaz UM arrasto (o último), até a peça voltar ao real
            pg.click("#rw-desfazer"); pg.wait_for_timeout(100)
            assert pg.evaluate("window.__reescrever().comandos.desfazer") == esperado
        assert not _pecas(pg)["ropz"]["editada"] and _trechos(pg, "ropz") == []
    finally:
        ctx.close()


def _ao_longo(pts, passo=1.0):
    for p, q in zip(pts, pts[1:]):
        n = max(1, int(math.dist(p, q) // passo))
        for k in range(n + 1):
            yield (p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n)


def test_o_comando_usa_o_caminho_e_o_cartao_diz_pelo_caminho_velocidade_medida(navegador, pagina_cmd):
    g = Caminhos(_grafo())
    ctx, pg, _ = _abre_no_instante(navegador, pagina_cmd)
    try:
        _abre_secao(pg)
        _escreve(pg, "ropz corre pro meio aos 1:10")
        _espera_o_caminho(pg)
        pg.wait_for_function("() => /pelo caminho, velocidade medida/.test(document.getElementById('rw-cmd-cartao').textContent)")
        assert "linha reta" not in _cartao(pg)
        _aplica(pg)
        t = _trechos(pg, "ropz")[0]
        assert t["fonte"] == "caminho" and len(t["pts"]) > 2 and abs(t["dur"] - t["dc"] / V_RIFLE) < 1e-6
        _dentro_das_areas(g, t["pts"])
        assert pg.evaluate("window.__reescrever().comandos.desfazer") == 1
        pg.click("#rw-desfazer")
        assert _trechos(pg, "ropz") == []      # o Desfazer devolve a peça ao real, com o caminho e tudo
    finally:
        ctx.close()


def test_a_granada_leva_a_peca_ate_o_lugar_de_saida_pelo_caminho(navegador, pagina_gr):
    ctx, pg, _ = _abre_no_instante(navegador, pagina_gr)
    try:
        _abre_secao(pg)
        _escreve(pg, "FalleN joga smoke no janelão aos 0:57")
        _espera_biblioteca(pg)
        _espera_o_caminho(pg)
        pg.wait_for_function("() => /cerca de \\d+ s correndo/.test(document.getElementById('rw-cmd-cartao').textContent)")
        _decide(pg)
        assert "pelo caminho, velocidade medida" in _cartao(pg) and "linha reta" not in _cartao(pg)
        _aplica(pg)
        t = _trechos(pg, "FalleN")[-1]
        assert t["fonte"] == "caminho" and len(t["pts"]) > 2
        mudou = pg.inner_text("#rw-mudou")
        assert "Antes disso, FalleN corre até o lugar de saída, chegando às 0:57 (pelo caminho, velocidade medida)." in mudou
        e = pg.evaluate("window.__reescrever().trocas.trocas[0].sai")
        assert abs(e - t["f1"]) <= 1      # a granada sai quando a peça CHEGA ao lugar de saída, pelo caminho
    finally:
        ctx.close()


def test_o_veredito_da_morte_real_usa_o_horario_pelo_caminho(navegador, pagina_cmd, tmp_path_factory):
    """ZywOo (TR 5) morre às 0:52. "corre pro base tr aos 1:05" chega às 0:54 em linha reta (antes da morte, sem veredito) e às 0:49 pelo caminho (depois dela: "termina depois da morte")."""
    frase = "tr 5 corre pro base tr aos 1:05"
    ctx, pg, _ = _abre_no_instante(navegador, pagina_cmd)
    try:
        _abre_secao(pg)
        _escreve(pg, frase)
        _espera_o_caminho(pg)
        pg.wait_for_function("() => document.querySelector('#rw-cmd-cartao [data-codigo=termina_depois_da_morte]')")
        assert "morreu" in _cartao(pg) and not pg.is_disabled("#rw-cmd-aplicar")      # aplicado, com o aviso
    finally:
        ctx.close()
    sem = tmp_path_factory.mktemp("sem_grafo")      # a mesma página sem o arquivo do grafo: a reta de sempre
    for f in pagina_cmd.parent.iterdir():
        if f.name != "caminhos":
            shutil.copytree(f, sem / f.name) if f.is_dir() else shutil.copy(f, sem / f.name)
    ctx, pg, _ = _abre_no_instante(navegador, sem / pagina_cmd.name)
    try:
        _abre_secao(pg)
        _escreve(pg, frase)
        pg.wait_for_function("() => window.__reescrever().caminhos === 'erro'")
        pg.wait_for_timeout(200)
        assert pg.locator("#rw-cmd-cartao [data-codigo=termina_depois_da_morte]").count() == 0
        assert "(linha reta, velocidade medida)" in _cartao(pg) and "pelo caminho" not in _cartao(pg)
        assert pg.locator("#rw-cmd-sem-caminhos").count() == 1      # e o cartão diz que o grafo não carregou
        _aplica(pg)
        assert _trechos(pg, "ZywOo")[0]["fonte"] == "reta"
    finally:
        ctx.close()


def test_um_ponto_sem_caminho_volta_para_a_reta(navegador, pagina_cmd):
    """Um arrasto de menos de uma célula (64 u) não busca caminho: a reta, na velocidade medida."""
    ctx, pg, _ = _abre_no_instante(navegador, pagina_cmd)
    try:
        pg.click("#rw-entrar")
        _arrasta(pg, "ropz", dx=3, dy=0)
        _espera_o_caminho(pg)
        t = _trechos(pg, "ropz")
        assert t and t[0]["fonte"] == "reta" and len(t[0]["pts"]) == 2 and abs(t[0]["dur"] - t[0]["d"] / V_RIFLE) < 1e-6
    finally:
        ctx.close()


def test_o_grafo_so_e_pedido_no_primeiro_arrasto_ou_comando_e_o_credito_aparece_no_rodape(navegador, pagina_cmd):
    def abre():
        ctx, pg, _ = _abre_no_instante(navegador, pagina_cmd)
        pedidos = []
        ctx.on("request", lambda r: pedidos.append(r.url))      # os pedidos de rede a partir daqui (a página já abriu)
        return ctx, pg, lambda: [u for u in pedidos if "caminho" in u]
    ctx, pg, caminhos = abre()
    try:
        assert pg.locator(".rw-credito").count() == 0
        _abre_secao(pg)      # entra no Reescrever e abre a seção dos comandos
        pg.wait_for_timeout(300)
        assert caminhos() == []      # nada pedido ao abrir a partida, nem ao entrar no Reescrever, nem ao abrir a seção
        assert pg.locator(".rw-credito").count() == 0
        _arrasta(pg, "ropz", dx=-120, dy=-20)      # o primeiro arrasto pede o grafo
        _espera_o_caminho(pg)
        assert any(u.endswith("comandos/caminho.js") for u in caminhos()) and any(u.endswith("caminhos/de_mirage.js") for u in caminhos())
        assert pg.inner_text(".rw-credito") == "Caminhos derivados dos arquivos de navegação do CS2 (Valve), uso não comercial."
    finally:
        ctx.close()
    ctx, pg, caminhos = abre()      # o primeiro COMANDO também pede
    try:
        _abre_secao(pg)
        assert caminhos() == []
        _escreve(pg, "ropz corre pro meio aos 1:10")
        _espera_o_caminho(pg)
        assert any(u.endswith("caminhos/de_mirage.js") for u in caminhos()) and pg.locator(".rw-credito").count() == 1
    finally:
        ctx.close()


def test_a_linha_do_arrasto_em_o_que_mudou_diz_a_fonte_do_horario(navegador, pagina_cmd, tmp_path_factory):
    """"chega às 1:15, 4,7 s depois (pelo caminho, velocidade medida)"; sem caminho, "(linha reta, velocidade medida)"."""
    import re
    linha = re.compile(r"^ropz sai (?:de .+ )?às \d:\d\d e vai até .+: chega às \d:\d\d, [\d,]+ s depois \((.+)\)\.$")
    ctx, pg, _ = _abre_no_instante(navegador, pagina_cmd)
    try:
        pg.click("#rw-entrar")
        _arrasta(pg, "ropz", dx=-150, dy=-20)
        _espera_o_caminho(pg)
        pg.wait_for_timeout(150)
        itens = [l for l in pg.inner_text("#rw-mudou").split("\n") if l.startswith("ropz sai")]
        assert _trechos(pg, "ropz")[0]["fonte"] == "caminho" and itens and linha.match(itens[0]).group(1) == "pelo caminho, velocidade medida", itens
    finally:
        ctx.close()
    ctx, pg, _ = _abre_no_instante(navegador, pagina_cmd)      # menos de uma célula (64 u) do ponto de partida: a reta
    try:
        pg.click("#rw-entrar")
        _arrasta(pg, "ropz", dx=3, dy=0)
        _espera_o_caminho(pg)
        pg.wait_for_timeout(150)
        itens = [l for l in pg.inner_text("#rw-mudou").split("\n") if l.startswith("ropz sai")]
        assert _trechos(pg, "ropz")[0]["fonte"] == "reta" and itens and linha.match(itens[0]).group(1) == "linha reta, velocidade medida", itens
    finally:
        ctx.close()


ATRASA_O_GRAFO = """() => { const orig = Node.prototype.appendChild;
  Node.prototype.appendChild = function (n) { if (n && n.tagName === 'SCRIPT' && /caminhos\//.test(n.src || '')) { const self = this; setTimeout(() => orig.call(self, n), 800); return n; } return orig.call(this, n); }; }"""


def test_o_grafo_chegando_depois_do_entender_nao_tira_o_veredito_de_vista(navegador, pagina_cmd):
    """O grafo chega DEPOIS de o cartão mostrar o veredito (rede lenta, como no CI): o cartão refaz a conta e o bloco continua à vista (a rolagem do cartão não volta ao topo)."""
    from tests.test_reescrever_comandos import _entende_sem_rolar
    ctx, pg, _ = _abre_no_instante(navegador, pagina_cmd, 1366, 657)
    try:
        pg.evaluate(ATRASA_O_GRAFO)
        _abre_secao(pg)
        _entende_sem_rolar(pg, "ZywOo roda pra B aos 0:50")
        assert pg.evaluate("window.__reescrever().caminhos") == "carregando" and pg.evaluate("document.getElementById('rw-cmd-cartao').scrollTop") > 0
        pg.wait_for_function("() => window.__reescrever().caminhos === 'pronta'", timeout=10000)
        pg.wait_for_timeout(200)
        r = pg.evaluate("""() => { const c = document.getElementById('rw-cmd-cartao'), b = c.querySelector('[data-codigo="comeca_depois_da_morte"]'), k = c.getBoundingClientRect(), q = b.getBoundingClientRect();
            return { rolagem: c.scrollTop, topo: q.top - k.top, fim: q.bottom - k.top, altura: c.clientHeight, max: c.scrollHeight - c.clientHeight }; }""")
        assert r["rolagem"] > 0 and r["topo"] >= 0 and (r["topo"] <= 12 or r["rolagem"] >= r["max"] - 1) and r["fim"] <= r["altura"], r      # o bloco inteiro à vista: no alto do cartão, ou o cartão rolado até o fim
    finally:
        ctx.close()
