"""O contexto que o leitor de comandos (`dashboard/web/comandos/leitor.js`) recebe: os pontos do Pedro do mapa, os lugares da demo, os jogadores, as funções,
o relógio e os TEXTOS das perguntas (a frase da tela sai do Python, decisão 18).

Os pontos vêm de `data/reference/callouts_br.csv` (mapas de callouts do Pedro, C0b). Os lugares da demo vêm de `data/lugares/<mapa>.json` (o nome do jogo em
inglês; o leitor os entende "sem diferença de maiúscula, espaço e acento"), cada um com a primeira âncora do desenho (em unidades do jogo) como posição.
Os apelidos em português de um lugar da demo vêm da tabela da C0, sem os nomes que já são pontos do Pedro (esses são o ponto, não a área).
"""
from __future__ import annotations

import csv
import json
import re
import unicodedata
from pathlib import Path

from metrics.lugares import nome_de_exibicao, rotulos, tabela_do_mapa, texto_do_lugar
from metrics.tactics import SEGUNDOS_DO_ROUND, funcoes_da_prancheta
from metrics.tempos_de_corrida import RAIO_ORIGEM, VELOCIDADE_MAXIMA_CORRENDO_U_S

RAIZ = Path(__file__).resolve().parent.parent
CALLOUTS = RAIZ / "data" / "reference" / "callouts_br.csv"
TABELA_C0 = RAIZ / "notas" / "investigacoes" / "2026-11-09-comandos-nomes-em-portugues.csv"

# A frase de cada pergunta e de cada opção (o leitor só preenche {os campos}).
# A busca do arremesso real (C4, decisão 64): a queda a até 150 u do destino (a mesma jogada cai a 126 u do centro dela no p90), a saída a até 50 u é o mesmo lugar de
# lançamento (p99 = 44 u) e a lista junta as jogadas por ela; com menos de 5 do lado da peça e 20 ou mais do outro lado, o cartão avisa (e nunca usa o do outro lado).
GRANADA_REAL = {"raio_queda": 150.0, "raio_saida": 50.0, "poucos": 5, "muitos": 20}

TEXTOS = {
    "pergunta_quem": 'Quem faz "{trecho}"?',
    "pergunta_quem_lado": 'De qual time é "{ref}"?',
    # o nick que também é lugar do mapa (CR1c): só aparece quando o contexto traz o nick dos jogadores (o Reescrever); o leitor é o mesmo, então os textos moram aqui
    "pergunta_quem_ou_lugar": '"{nome}" é o jogador ou o lugar do mapa?',
    "opcao_nick_jogador": "{nick}, o jogador ({lado} {num})",
    "opcao_nick_lugar": "{nome}, o lugar do mapa",
    "pergunta_quem_funcao": 'Não achei "{ref}" na tática. Quem é?',
    "pergunta_granada": 'Qual granada em "{trecho}"?',
    "pergunta_acao": 'Não entendi "{trecho}". O que o jogador faz?',
    "pergunta_qual": 'Qual "{nome}"?',
    "pergunta_onde": 'Em que lugar? ("{trecho}")',
    "pergunta_onde_desconhecido": 'Não achei o lugar "{trecho}" neste mapa. Qual destes?',
    "pergunta_quando": 'Quando começa "{trecho}"?',
    "pergunta_quando_segundos": "{n} segundos contados como?",
    "pergunta_horario_invalido": "O horário {horario} não existe no round.",
    "pergunta_espera": 'Quanto tempo espera em "{trecho}"?',
    "opcao_jogador": "{lado} {num}",
    "opcao_mover": "Mover até {lugar}",
    "opcao_segurar": "Segurar {lugar}",
    "opcao_relogio_n": "{n} s no relógio do round ({h})",
    "opcao_inicio_n": "{n} s depois do início do round",
    "granada_smoke": "Smoke", "granada_flash": "Flash", "granada_molotov": "Molotov", "granada_he": "HE",
    # a aba Comandos da prancheta (C2)
    "ui_aba": "Comandos",
    "ui_titulo": "Comandos",
    "ui_dica": "Escreva o que cada jogador faz. Nada muda no mapa até você aplicar.",
    "ui_exemplo": "Ex.: tr 2 joga smoke no B aos 1:30 e depois corre até o meio",
    "ui_rotulo": "O que acontece, em uma frase",
    "ui_entender": "Entender",
    "ui_aplicar": "Aplicar",
    "ui_corrigir": "Corrigir",
    "ui_confirmar": "Confirmar",
    "ui_entendi": "O que entendi",
    "ui_vazio": "Escreva uma frase e toque em Entender.",
    "ui_horario": "ex.: 1:20 ou 40 s do início",
    "ui_sem_nomes": "Os nomes de lugar deste mapa ainda não foram conferidos: valem os nomes do jogo, em inglês.",
    "ui_sem_nenhum": "Este mapa ainda não tem nomes de lugar conferidos, então não há onde mandar o jogador.",
    "ui_corrija": "Corrija a frase e toque em Entender de novo.",
    "ui_round": "Neste round as fichas têm o nome do jogador: ainda não dá para mandar por número (TR 2). Comece uma tática nova para usar os comandos.",
    "linha_lancar": "{quem} · {granada} em {alvo} · {quando}",
    "linha_mover": "{quem} · {modo} até {alvo} · {quando}",
    "linha_segurar": "{quem} · segura {alvo} · {quando}",
    "linha_segurar_ate": "{quem} · segura {alvo} · {quando} · até {fim}",
    "q_agora": "desde agora",
    "q_agora_h": "desde {h}",
    "aviso_segura_curto": "{quem} só chega em {alvo} às {h}, depois de {fim}: o \"até {fim}\" não deixa tempo de segurar.",
    "linha_esperar": "{quem} · espera {n} s · {quando}",
    "linha_incompleta": "{quem} · ainda falta dizer o que faz",
    "aviso_origem": "Sem arremesso real: a granada sai de onde o jogador está nesse horário.",
    "aviso_sem_real": "Não achei arremesso real de {lado} para este lugar: a granada é posta sem arremesso real e sai de onde o jogador está nesse horário.",
    "aviso_sem_biblioteca": "Este mapa não tem arremessos reais na biblioteca: a granada é posta sem arremesso real e sai de onde o jogador está nesse horário.",
    "aviso_poucos_do_lado": "Achei {n} {arremessos} de {lado} aqui. Este lugar recebe muita {granada} de {outro} ({m}): confira se o jogador é do lado certo.",
    "aviso_nenhum_do_lado": "Não achei arremesso real de {lado} aqui. Este lugar recebe muita {granada} de {outro} ({m}): confira se o jogador é do lado certo.",
    "ui_carregando_granadas": "Carregando os arremessos reais…",
    "granada_real": "lugar de saída {i} de {n} ({lado}), {partida}, round {round}: a granada parte de {onde} às {h} e cai por volta de {hc}",
    "granada_real_sem_voo": "lugar de saída {i} de {n} ({lado}), {partida}, round {round}: a granada parte de {onde} às {h}; não sei quando ela cai",
    "granada_levar": "antes disso o {quem} corre até o ponto de saída, chegando às {h} (estimado: linha reta)",
    "pergunta_granada_longe": "O {quem} está a cerca de {s} s correndo ({d} u) do lugar de saída {i} de {n} ({onde}). O que fazer?",
    "pergunta_granada_tarde": "O {quem} só chega ao lugar de saída {i} de {n} ({onde}) não antes de {h} (estimado: linha reta). Jogar às {h}?",
    "opcao_levar": "Levar o {quem} até lá",
    "opcao_jogar_as": "Jogar às {h}",
    "opcao_outro_arremesso": "Usar outro arremesso",
    "opcao_sem_arremesso": "Pôr a granada sem arremesso real",
    "q_depois_h": "depois, por volta de {h}",
    "cortado_por": "cortado pelo comando {n}",
    "chegada_real_pontos": "chega entre {h1} e {h2}, por volta de {h} (cerca de {d} s; tempo real entre os pontos: {n} casos em {p} partidas)",
    "chegada_real_areas": "chega entre {h1} e {h2}, por volta de {h} (cerca de {d} s; tempo real entre as áreas da demo: {n} casos em {p} partidas)",
    "chegada_real_pontos_unico": "chega por volta de {h} (cerca de {d} s, quase sempre o mesmo tempo; tempo real entre os pontos: {n} casos em {p} partidas)",
    "chegada_real_areas_unico": "chega por volta de {h} (cerca de {d} s, quase sempre o mesmo tempo; tempo real entre as áreas da demo: {n} casos em {p} partidas)",
    "aviso_corte_granada": "O comando {n2} corta o caminho do comando {n1}. A {granada} das {h} foi mantida: confira se ainda faz sentido.",
    "chegada_caminho": "chega por volta de {h} (estimado pelo caminho pelo mapa, na velocidade do jeito de andar)",
    "granada_levar_caminho": "antes disso o {quem} corre até o ponto de saída, chegando às {h} (estimado pelo caminho)",
    "pergunta_granada_tarde_caminho": "O {quem} só chega ao lugar de saída {i} de {n} ({onde}) por volta das {h} (estimado pelo caminho). Jogar às {h}?",
    "ui_carregando_caminhos": "Carregando os caminhos do mapa…",
    "aviso_caminhos_falhou": "Os caminhos do mapa não carregaram: os tempos abaixo são estimados em linha reta. Recarregue a página para tentar de novo.",
    "credito_caminhos": "Caminhos derivados dos arquivos de navegação do CS2 (Valve), uso não comercial.",
    "chegada_piso": "chega não antes de {h} (estimado: linha reta; o caminho real costuma ser mais longo, e bem mais quando contorna paredes)",
    "ui_carregando_tempos": "Carregando os tempos reais de corrida…",
    "ui_carregando_plano": "Carregando os comandos…",
    "aviso_plano_falhou": "Não consegui carregar os comandos desta aba. Recarregue a página.",
    "aviso_tempos_falhou": "Os tempos reais não carregaram: os tempos abaixo são estimados em linha reta. Recarregue a página para tentar de novo.",
    "q_relogio": "aos {h}", "q_inicio": "aos {n} s do início", "q_depois": "depois", "q_junto": "ao mesmo tempo", "q_sem": "sem horário",
    "quem_vazio": "quem?", "onde_vazio": "onde?",
    "aviso_duracao_imposta": "Você pediu {n} s de corrida. O site não confere esse tempo: usa a corrida estimada.",
    "aviso_ordem_invertida": "O horário desta ação vem antes do da anterior, mas a frase diz “depois”.",
    "aviso_depende_do_deslocamento": "O comando {n} tem horário fixo ({h}): ele não espera o {quem} chegar.",
    "aviso_horario_fixo_corta": "O comando {n} tem horário fixo ({h}): ele corta {os_comandos}, mesmo que o {quem} ainda não tenha chegado.",
    "aviso_palavra_sobrando": "Não entendi: {trechos}.",
    "pergunta_chegada": "{quem} muda de andar para ir a {alvo}. Não estimei o tempo por causa da troca de andar. Quando chega?",
    "ui_ver_mapa": "Ver no mapa ↑",
    "ok_ver_mapa": "O mapa está à vista.",
    "ok_aplicado": "Aplicado ({n} operações). Desfazer volta tudo de uma vez.",
    "erro_sem_peca": "{quem} ainda não está no mapa. Ponha a ficha no mapa e aplique de novo.",
    "erro_sem_horario": "{quem}: não sei de que horário esta ação parte. Corrija a frase.",
    "erro_inicio": "{quem}: a frase põe uma ação depois de outra, mas a anterior não tem horário. Corrija a frase.",
}


def _norma(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn"))


def _pontos(mapa: str, so_conferidos: bool) -> list[dict]:
    saida = []
    for r in csv.DictReader(open(CALLOUTS, encoding="utf-8-sig", newline=""), delimiter=";"):
        if r["mapa"] != mapa or (so_conferidos and r["conferido"] != "sim"):
            continue
        lugar = r["lugar_da_demo"].replace(" (mais perto)", "")
        saida.append({"id": f"{mapa}:{len(saida)}", "nome": r["nome"], "apelidos": [a.strip() for a in r["apelidos"].split(" / ") if a.strip()],
                      "qualificacao": r["qualificacao"], "vertical": r["posicao_vertical"], "tipo": r["tipo"], "x": int(r["x"]), "y": int(r["y"]),
                      "andar": r["andar"], "lugar": "" if lugar.startswith("(") else texto_do_lugar(lugar) if lugar else "", "conferido": r["conferido"] == "sim"})
    return saida


def _areas(mapa: str, pontos: list[dict]) -> list[dict]:
    tab = tabela_do_mapa(mapa)
    if not tab:
        return []
    radar = json.loads((RAIZ / "assets" / "radars" / f"{mapa}.json").read_text(encoding="utf-8"))
    esc, ox, oy = radar["scale_px_per_unit"], radar["origin_x"], radar["origin_y"]
    # nomes de TODO ponto do Pedro do mapa (conferido ou não): um nome de ponto não conferido não pode entrar pela tabela de apelidos das áreas
    nomes_de_ponto = {_norma(n) for p in _pontos(mapa, False) for n in [p["nome"], p["nome"] + p["qualificacao"]] + p["apelidos"]}
    apelidos: dict[str, list[str]] = {}
    for r in csv.DictReader(open(TABELA_C0, encoding="utf-8-sig", newline=""), delimiter=";"):
        if r["mapa"] == mapa and r["apelido_br"] not in ("", "?"):
            apelidos[r["nome_do_jogo"]] = [a.strip() for a in r["apelido_br"].split(" / ") if a.strip() and _norma(a) not in nomes_de_ponto]
    areas = []
    for andar, lugares in enumerate(rotulos(tab)):
        for ix, pts in lugares:
            if not pts or any(a["nome"] == tab["nomes"][ix] for a in areas):
                continue
            nome = tab["nomes"][ix]
            areas.append({"nome": nome, "texto": texto_do_lugar(nome), "exibe": nome_de_exibicao(nome),      # a ÁREA se escreve com o nome do jogo, igual ao do botão "Lugares" ("Top of Mid"); o nome do Pedro é só dos pontos dele
                           "apelidos": apelidos.get(nome, []), "x": round(ox + pts[0][0] / esc), "y": round(oy - pts[0][1] / esc),
                          "andar": "baixo" if andar else ("cima" if len(tab["andares"]) > 1 else "único")})
    return areas


def jogadores_padrao() -> list[dict]:
    return [{"lado": lado, "num": n} for lado in ("tr", "ct") for n in range(1, 6)]


# Os textos que SÓ o Reescrever usa (CR1c): o relógio da bomba, o elenco do round real e os vereditos. A prancheta não os recebe (`contexto` não os leva). (Os três textos do nick que
# também é lugar do mapa ficam em TEXTOS: o leitor, que é o mesmo nas duas telas, os usa.)
TEXTOS_DO_REAL = {
    "opcao_jogador_do_real": "{nick} · {lado} {num}",
    "opcao_jogador_morto": "{nick} · {lado} {num}, {estado}",
    "estado_morto": "morto às {h}, antes de {inicio}",
    "pergunta_quando_relogio": "{h} é o relógio da bomba ou o do round?",
    "opcao_relogio_bomba": "Relógio da bomba: {h}, {n} s depois do plant ({s} s do início)",
    "opcao_relogio_round": "Relógio do round: {h} ({s} s do início)",
    "opcao_no_instante": "No instante ({h})",
    # os vereditos (o que o round real diz do comando): recusado ou aplicado
    "veredicto_comeca_depois_da_morte": "No real, {nick} morreu para {matador} às {h_morte}. O comando começa às {h_cmd}, depois disso, e a peça dele só existe no real: o site não refaz esse duelo.",
    "veredicto_comeca_depois_da_morte_sem_matador": "No real, {nick} morreu às {h_morte}. O comando começa às {h_cmd}, depois disso, e a peça dele só existe no real: o site não refaz essa morte.",
    "veredicto_termina_depois_da_morte": "No real, {nick} morreu para {matador} às {h_morte}. O comando termina depois disso: na sua versão a peça anda até a hora da morte e esmaece ali; o site não refaz esse duelo.",
    "veredicto_termina_depois_da_morte_sem_matador": "No real, {nick} morreu às {h_morte}. O comando termina depois disso: na sua versão a peça anda até a hora da morte e esmaece ali; o site não refaz essa morte.",
    "veredicto_ja_morto": "No real, {nick} morreu para {matador} às {h_morte}, antes de {inicio}, onde a sua versão começa: a peça dele só existe no real e o site não refaz esse duelo.",
    "veredicto_ja_morto_sem_matador": "No real, {nick} morreu às {h_morte}, antes de {inicio}, onde a sua versão começa: a peça dele só existe no real e o site não refaz essa morte.",
    "veredicto_antes_do_instante": "{h_cmd} é antes de {inicio}, onde a sua versão começa. Antes disso o real não muda.",
    "veredicto_fim_antes_do_instante": "O fim, {h_fim}, é antes de {inicio}, onde a sua versão começa. Antes disso o real não muda.",
    "botao_outro_jogador": "Escolher outro jogador",
    "botao_corrigir": "Corrigir",
    "botao_comecar_em": "Começar em {inicio}",
}


def contexto_do_real(mapa: str, so_conferidos: bool = True) -> dict:
    """O contexto do leitor no Reescrever: o do mapa (os pontos conferidos do Pedro, as áreas da demo) sem os jogadores (vêm do round: `comandos/real.js` monta o elenco) e
    com os textos do real somados."""
    c = contexto(mapa, so_conferidos=so_conferidos)
    c.pop("jogadores")
    c["textos"] = dict(c["textos"], **TEXTOS_DO_REAL)
    return c


def contexto(mapa: str, jogadores: list[dict] | None = None, so_conferidos: bool = False) -> dict:
    pontos = _pontos(mapa, so_conferidos)
    return {"mapa": mapa, "pontos": pontos, "areas": _areas(mapa, pontos), "jogadores": jogadores or jogadores_padrao(), "funcoes": funcoes_da_prancheta(),
            "segundos_do_round": int(SEGUNDOS_DO_ROUND), "velocidade_piso_correndo": VELOCIDADE_MAXIMA_CORRENDO_U_S, "raio_do_ponto_u": RAIO_ORIGEM, "granada": GRANADA_REAL, "textos": TEXTOS}
