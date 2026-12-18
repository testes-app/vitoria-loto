"""
Relatório de Atrasadas e Ciclos (ANTES × RESULTADO × DEPOIS) com saída no terminal e HTML.
"""
from __future__ import annotations

import html
import webbrowser
from collections import Counter
from datetime import timedelta
from pathlib import Path

import pandas as pd
from colorama import Fore, Style

NUMEROS = list(range(1, 26))
TODOS_SET = set(NUMEROS)
COLS_NUM = [f"n{i:02d}" for i in range(1, 16)]
DIAS_SEMANA_PT = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
BASE_DIR = Path(__file__).resolve().parents[2]
DIR_ANALISES = BASE_DIR / "analises"
ARQ_ULTIMO_HTML = DIR_ANALISES / "ultimo_ciclo_atrasos.html"


def _ordenar_df(df: pd.DataFrame) -> pd.DataFrame:
    df_ord = df.copy()
    df_ord["concurso"] = df_ord["concurso"].astype(int)
    return df_ord.sort_values("concurso").reset_index(drop=True)


def _extrair_sorteios(df_ord: pd.DataFrame) -> list[set[int]]:
    return [set(int(x) for x in row) for row in df_ord[COLS_NUM].values]


def _proxima_data_sorteio(dt: pd.Timestamp) -> pd.Timestamp:
    """Estima a próxima data seguindo o calendário Seg–Sex + Dom (sem sábado)."""
    dow = dt.weekday()
    if dow == 4:  # Sexta -> Domingo
        return dt + timedelta(days=2)
    return dt + timedelta(days=1)  # Seg–Qui -> próximo dia; Sáb -> Dom; Dom -> Seg


def _calcular_semana(
    df_ord: pd.DataFrame,
    sorteios: list[set[int]],
    concursos: list[int],
    idx_alvo: int,
    concurso_alvo: int,
    sorteio_alvo: set[int],
    simulacao: bool,
) -> dict | None:
    """Agrupa os sorteios da semana (Segunda a Domingo, sem sábado) até o concurso alvo."""
    if "data" not in df_ord.columns or not concursos:
        return None

    dts = pd.to_datetime(df_ord["data"], dayfirst=True, errors="coerce")
    if simulacao:
        dt_ult = dts.iloc[-1]
        if pd.isna(dt_ult):
            return None
        dt_alvo = _proxima_data_sorteio(dt_ult)
        limite_idx = len(concursos) - 1
    else:
        dt_alvo = dts.iloc[idx_alvo]
        if pd.isna(dt_alvo):
            return None
        limite_idx = idx_alvo

    segunda = (dt_alvo - timedelta(days=dt_alvo.weekday())).normalize()
    domingo = segunda + timedelta(days=6)

    entradas: list[dict] = []
    contagem = {n: 0 for n in NUMEROS}
    for i in range(limite_idx + 1):
        di = dts.iloc[i]
        if pd.isna(di):
            continue
        di_norm = di.normalize()
        if segunda <= di_norm <= domingo:
            entradas.append({
                "concurso": concursos[i],
                "data": di_norm.strftime("%d/%m"),
                "dia": DIAS_SEMANA_PT[di_norm.weekday()],
                "simulado": False,
                "alvo": (not simulacao and i == idx_alvo),
            })
            for n in sorteios[i]:
                contagem[n] += 1

    if simulacao:
        dt_norm = dt_alvo.normalize()
        entradas.append({
            "concurso": concurso_alvo,
            "data": dt_norm.strftime("%d/%m"),
            "dia": DIAS_SEMANA_PT[dt_norm.weekday()],
            "simulado": True,
            "alvo": True,
        })
        for n in sorteio_alvo:
            contagem[n] += 1

    total = len(entradas)
    if total == 0:
        return None

    max_qtd = max(contagem.values())
    grupos = []
    for q in range(max_qtd, -1, -1):
        dezs = [n for n in NUMEROS if contagem[n] == q]
        if dezs:
            grupos.append({"qtd": q, "dezenas": dezs})

    return {
        "inicio": segunda.strftime("%d/%m/%Y"),
        "fim": domingo.strftime("%d/%m/%Y"),
        "inicio_curto": segunda.strftime("%d/%m"),
        "fim_curto": domingo.strftime("%d/%m"),
        "encerrada": dt_alvo.weekday() == 6,
        "total_sorteios": total,
        "sorteios": entradas,
        "contagem": contagem,
        "grupos": grupos,
        "max_qtd": max_qtd,
        "mais_sairam": [n for n in NUMEROS if contagem[n] == max_qtd],
        "nao_sairam": [n for n in NUMEROS if contagem[n] == 0],
        "esperado": total * 0.6,
    }


def _calcular_historico_ciclos_e_atraso(
    df_ord: pd.DataFrame,
    idx_alvo: int,
    sorteio_override: set[int] | None = None,
) -> dict:
    """
    Calcula atrasos e estado dos ciclos imediatamente ANTES e DEPOIS do índice `idx_alvo`.
    Se `sorteio_override` for informado, simula um novo concurso após o último linha do df.
    """
    sorteios = _extrair_sorteios(df_ord)
    concursos = df_ord["concurso"].astype(int).tolist()
    datas = df_ord["data"].astype(str).tolist() if "data" in df_ord.columns else [""] * len(sorteios)

    atraso_antes = {n: 0 for n in NUMEROS}
    ciclos_fechados: list[dict] = []
    vistos: set[int] = set()
    num_ciclo = 1
    inicio_ciclo = concursos[0] if concursos else 1
    qtd_no_ciclo = 0

    for i in range(idx_alvo):
        s = sorteios[i]
        for n in NUMEROS:
            atraso_antes[n] = 0 if n in s else atraso_antes[n] + 1

        vistos |= s
        qtd_no_ciclo += 1
        if len(vistos) == 25:
            ciclos_fechados.append({
                "ciclo": num_ciclo,
                "inicio": inicio_ciclo,
                "fim": concursos[i],
                "concursos": qtd_no_ciclo,
                "aberto": False,
            })
            num_ciclo += 1
            vistos = set()
            qtd_no_ciclo = 0
            if i + 1 < len(concursos):
                inicio_ciclo = concursos[i + 1]
            else:
                inicio_ciclo = concursos[i] + 1

    # Informações do concurso analisado (ou simulado)
    if sorteio_override is not None:
        concurso_alvo = (concursos[-1] + 1) if concursos else 1
        data_alvo = "SIMULAÇÃO"
        sorteio_alvo = set(sorteio_override)
        simulacao = True
    else:
        concurso_alvo = concursos[idx_alvo]
        data_alvo = datas[idx_alvo]
        sorteio_alvo = sorteios[idx_alvo]
        simulacao = False

    sorteio_anterior = sorteios[idx_alvo - 1] if idx_alvo > 0 else set()
    concurso_anterior = concursos[idx_alvo - 1] if idx_alvo > 0 else None

    # Se um ciclo acabou de fechar exatamente no sorteio anterior,
    # o concurso alvo inicia um novo ciclo.
    iniciou_ciclo_novo = qtd_no_ciclo == 0
    if iniciou_ciclo_novo:
        inicio_ciclo = concurso_alvo

    faltavam_antes = sorted(TODOS_SET - vistos)
    vistos_depois = vistos | sorteio_alvo
    faltam_depois = sorted(TODOS_SET - vistos_depois)
    fechou_agora = len(vistos_depois) == 25
    qtd_no_ciclo_depois = qtd_no_ciclo + 1
    sairam_das_faltantes = sorted(set(faltavam_antes) & sorteio_alvo)

    # Tabela de ciclos (inclui o ciclo alvo no topo)
    ciclos_tabela = list(ciclos_fechados)
    ciclos_tabela.append({
        "ciclo": num_ciclo,
        "inicio": inicio_ciclo,
        "fim": concurso_alvo if fechou_agora else None,
        "concursos": qtd_no_ciclo_depois,
        "aberto": not fechou_agora,
    })

    # Média histórica considerando apenas ciclos fechados antes ou inclusive este
    fechados_ate_agora = [c["concursos"] for c in ciclos_tabela if not c["aberto"]]
    media_ciclo = sum(fechados_ate_agora) / len(fechados_ate_agora) if fechados_ate_agora else 0.0
    max_ciclo = max(fechados_ate_agora) if fechados_ate_agora else 0
    min_ciclo = min(fechados_ate_agora) if fechados_ate_agora else 0
    dist_ciclos = dict(sorted(Counter(fechados_ate_agora).items()))

    # Atrasos depois
    atraso_depois = {n: (0 if n in sorteio_alvo else atraso_antes[n] + 1) for n in NUMEROS}

    # Separação das 10 ausentes (atraso >= 1 antes do sorteio) vs 15 do sorteio anterior
    if idx_alvo > 0:
        ausentes_antes = sorted(
            [n for n in NUMEROS if n not in sorteio_anterior],
            key=lambda n: (-atraso_antes[n], n),
        )
        atrasadas_sairam = [
            {"num": n, "atraso_antes": atraso_antes[n], "atraso_depois": 0}
            for n in ausentes_antes if n in sorteio_alvo
        ]
        atrasadas_ficaram = [
            {"num": n, "atraso_antes": atraso_antes[n], "atraso_depois": atraso_depois[n]}
            for n in ausentes_antes if n not in sorteio_alvo
        ]
        repetidas_sairam = sorted(sorteio_anterior & sorteio_alvo)
        repetidas_ficaram = sorted(sorteio_anterior - sorteio_alvo)
    else:
        atrasadas_sairam = []
        atrasadas_ficaram = []
        repetidas_sairam = []
        repetidas_ficaram = []

    return {
        "concurso": concurso_alvo,
        "concurso_anterior": concurso_anterior,
        "data": data_alvo,
        "simulacao": simulacao,
        "sorteio": sorted(sorteio_alvo),
        "sorteio_anterior": sorted(sorteio_anterior),
        "iniciou_ciclo_novo": iniciou_ciclo_novo,
        "ciclo_num": num_ciclo,
        "ciclo_inicio": inicio_ciclo,
        "ciclo_qtd_antes": qtd_no_ciclo,
        "ciclo_qtd_depois": qtd_no_ciclo_depois,
        "faltavam_antes": faltavam_antes,
        "sairam_das_faltantes": sairam_das_faltantes,
        "faltam_depois": faltam_depois,
        "fechou_agora": fechou_agora,
        "vistos_antes": sorted(vistos),
        "vistos_depois": sorted(vistos_depois),
        "atraso_antes": atraso_antes,
        "atraso_depois": atraso_depois,
        "atrasadas_sairam": atrasadas_sairam,
        "atrasadas_ficaram": atrasadas_ficaram,
        "repetidas_sairam": repetidas_sairam,
        "repetidas_ficaram": repetidas_ficaram,
        "ciclos_fechados_total": len(fechados_ate_agora),
        "media_ciclo": media_ciclo,
        "min_ciclo": min_ciclo,
        "max_ciclo": max_ciclo,
        "dist_ciclos": dist_ciclos,
        "ultimos_ciclos": list(reversed(ciclos_tabela[-15:])),
        "total_concursos_base": len(concursos),
        "ultimo_concurso_base": concursos[-1],
        "semana": _calcular_semana(
            df_ord, sorteios, concursos, idx_alvo, concurso_alvo, sorteio_alvo, simulacao,
        ),
    }


def analisar_concurso(
    df: pd.DataFrame,
    concurso: int | None = None,
    sorteio_simulado: list[int] | set[int] | None = None,
) -> dict:
    """Retorna o dicionário completo da análise para o concurso informado (ou último)."""
    if df.empty:
        raise ValueError("Banco de sorteios vazio.")
    df_ord = _ordenar_df(df)
    concursos = df_ord["concurso"].astype(int).tolist()

    if sorteio_simulado is not None:
        s_set = {int(x) for x in sorteio_simulado if 1 <= int(x) <= 25}
        if len(s_set) != 15:
            raise ValueError(f"A simulação precisa de exatamente 15 dezenas distintas (recebeu {len(s_set)}).")
        return _calcular_historico_ciclos_e_atraso(df_ord, len(df_ord), sorteio_override=s_set)

    if concurso is None:
        idx = len(df_ord) - 1
    else:
        if concurso not in concursos:
            raise ValueError(f"Concurso {concurso} não encontrado (disponível: {concursos[0]} a {concursos[-1]}).")
        idx = concursos.index(concurso)

    return _calcular_historico_ciclos_e_atraso(df_ord, idx)


def _fmt_lista(nums: list[int]) -> str:
    return " ".join(f"{n:02d}" for n in nums) if nums else "—"


def exibir_resumo_terminal(d: dict) -> None:
    """Exibe um resumo organizado de atrasadas e ciclo (antes × depois) no terminal."""
    titulo_extra = " (SIMULAÇÃO)" if d["simulacao"] else f" — {d['data']}"
    print(f"\n{Fore.CYAN}{'═'*62}")
    print(f"  🔄 CONCURSO {d['concurso']}{titulo_extra}")
    print(f"{'═'*62}{Style.RESET_ALL}")
    print(f"  Dezenas sorteadas: {Fore.WHITE}{_fmt_lista(d['sorteio'])}{Style.RESET_ALL}")

    if d["concurso_anterior"] is not None:
        n_rep = len(d["repetidas_sairam"])
        n_aus = len(d["atrasadas_sairam"])
        print(f"  Placar vs {d['concurso_anterior']}: "
              f"{Fore.YELLOW}{n_rep} repetidas + {n_aus} ausentes{Style.RESET_ALL} "
              f"(média histórica: 9 + 6)")

        print(f"\n{Fore.CYAN}  ── ATRASADAS DO CONCURSO {d['concurso_anterior']} (antes → depois) ──{Style.RESET_ALL}")
        if d["atrasadas_sairam"]:
            txt_s = ", ".join(
                f"{item['num']:02d} (estava {item['atraso_antes']}→0)"
                for item in d["atrasadas_sairam"]
            )
            print(f"  {Fore.GREEN}✅ Saíram ({n_aus}/10): {txt_s}{Style.RESET_ALL}")
        else:
            print(f"  {Fore.GREEN}✅ Saíram (0/10): —{Style.RESET_ALL}")

        if d["atrasadas_ficaram"]:
            txt_f = ", ".join(
                f"{item['num']:02d} ({item['atraso_antes']}→{item['atraso_depois']})"
                for item in d["atrasadas_ficaram"]
            )
            print(f"  {Fore.RED}❌ Continuaram fora ({len(d['atrasadas_ficaram'])}/10): {txt_f}{Style.RESET_ALL}")
        else:
            print(f"  {Fore.RED}❌ Continuaram fora (0/10): —{Style.RESET_ALL}")

        print(f"  {Fore.WHITE}🔁 Repetidas ({n_rep}/15): {_fmt_lista(d['repetidas_sairam'])}{Style.RESET_ALL}")
        print(f"  {Fore.LIGHTBLACK_EX}↩️  Saíram do último ({len(d['repetidas_ficaram'])}/15): {_fmt_lista(d['repetidas_ficaram'])}{Style.RESET_ALL}")

    print(f"\n{Fore.CYAN}  ── CICLO {d['ciclo_num']} (início {d['ciclo_inicio']}) — ANTES × DEPOIS ──{Style.RESET_ALL}")
    if d["iniciou_ciclo_novo"]:
        print(f"  ANTES:  {Fore.MAGENTA}Início de novo ciclo! (0/25 sorteadas ainda){Style.RESET_ALL}")
    else:
        print(f"  ANTES:  {d['ciclo_qtd_antes']} sorteio(s) | "
              f"Faltavam {len(d['faltavam_antes'])}: {Fore.YELLOW}{_fmt_lista(d['faltavam_antes'])}{Style.RESET_ALL}")
        print(f"  SAÍRAM: {len(d['sairam_das_faltantes'])}/{len(d['faltavam_antes'])} das que faltavam "
              f"→ {Fore.GREEN}{_fmt_lista(d['sairam_das_faltantes'])}{Style.RESET_ALL}")

    if d["fechou_agora"]:
        print(f"  DEPOIS: {Fore.GREEN}✅ CICLO {d['ciclo_num']} FECHOU no {d['ciclo_qtd_depois']}º sorteio! "
              f"(média histórica: {d['media_ciclo']:.2f}){Style.RESET_ALL}")
        print(f"          Próximo concurso ({d['concurso'] + 1}) inicia o Ciclo {d['ciclo_num'] + 1}.")
    else:
        print(f"  DEPOIS: {Fore.YELLOW}⏳ CICLO {d['ciclo_num']} CONTINUA ABERTO ({d['ciclo_qtd_depois']}º sorteio) | "
              f"Faltam {len(d['faltam_depois'])}: {_fmt_lista(d['faltam_depois'])}{Style.RESET_ALL}")
        print(f"          Média histórica dos {d['ciclos_fechados_total']} ciclos fechados: {d['media_ciclo']:.2f} concursos")

    sem = d.get("semana")
    if sem:
        status_sem = "fechada" if sem["encerrada"] else "em andamento"
        dias_txt = ", ".join(
            f"{s['dia']} {s['data']} ({s['concurso']}{'*' if s['simulado'] else ''})"
            for s in sem["sorteios"]
        )
        print(f"\n{Fore.CYAN}  ── SEMANA (Seg {sem['inicio_curto']} → Dom {sem['fim_curto']} · {sem['total_sorteios']} sorteio(s), {status_sem}) ──{Style.RESET_ALL}")
        print(f"  Sorteios: {dias_txt}  [Seg–Sex + Dom, sem sábado]")
        print(f"  {Fore.GREEN}🔥 Mais saíram ({sem['max_qtd']}/{sem['total_sorteios']}): "
              f"{_fmt_lista(sem['mais_sairam'])}{Style.RESET_ALL}")
        if sem["nao_sairam"]:
            print(f"  {Fore.RED}❄️  Ainda não saíram (0/{sem['total_sorteios']}): "
                  f"{_fmt_lista(sem['nao_sairam'])}{Style.RESET_ALL}")
        else:
            print(f"  {Fore.LIGHTBLACK_EX}Todas as 25 dezenas já saíram nesta semana.{Style.RESET_ALL}")


def _grade_bolas_html(destaques: dict[int, tuple[str, str]]) -> str:
    """Gera grade 5×5 HTML. destaques[n] = (classe_css, badge_texto)."""
    celulas = []
    for n in NUMEROS:
        cls, badge = destaques.get(n, ("neutro", ""))
        badge_html = f'<span class="badge">{html.escape(badge)}</span>' if badge else ""
        celulas.append(f'<div class="bola {cls}">{n:02d}{badge_html}</div>')
    return '<div class="grade">' + "".join(celulas) + "</div>"


def renderizar_html(d: dict) -> str:
    """Gera o documento HTML completo para o relatório."""
    sorteio_set = set(d["sorteio"])
    faltavam_antes_set = set(d["faltavam_antes"])
    faltam_depois_set = set(d["faltam_depois"])
    sairam_faltantes_set = set(d["sairam_das_faltantes"])
    atrasadas_sairam_map = {x["num"]: x for x in d["atrasadas_sairam"]}
    atrasadas_ficaram_map = {x["num"]: x for x in d["atrasadas_ficaram"]}

    # Grade ANTES (ciclo)
    dest_antes: dict[int, tuple[str, str]] = {}
    for n in NUMEROS:
        if n in faltavam_antes_set:
            dest_antes[n] = ("faltando", f"a{d['atraso_antes'][n]}")
        else:
            dest_antes[n] = ("ja-saiu", "")

    # Grade DEPOIS (ciclo)
    dest_depois: dict[int, tuple[str, str]] = {}
    for n in NUMEROS:
        if n in sairam_faltantes_set:
            dest_depois[n] = ("fechou-bola", f"a{d['atraso_antes'][n]}→0")
        elif n in faltam_depois_set:
            dest_depois[n] = ("faltando", f"a{d['atraso_antes'][n]}→{d['atraso_depois'][n]}")
        elif n in sorteio_set:
            dest_depois[n] = ("sorteada-rep", "")
        else:
            dest_depois[n] = ("ja-saiu", "")

    # Grade das 10 que NÃO vieram no concurso atual (próximas atrasadas)
    nao_vieram_atual = sorted(n for n in NUMEROS if n not in sorteio_set)
    nao_vieram_por_atraso = sorted(nao_vieram_atual, key=lambda n: (-d["atraso_depois"][n], n))
    dest_nao_vieram: dict[int, tuple[str, str]] = {}
    for n in NUMEROS:
        if n not in sorteio_set:
            at_d = d["atraso_depois"][n]
            cls_aus = "ausente-multi" if at_d >= 2 else "ausente"
            dest_nao_vieram[n] = (cls_aus, f"a{at_d}")
        else:
            dest_nao_vieram[n] = ("saiu-apagada", "")

    # Linhas de atrasadas que saíram / continuaram fora
    def _linhas_atrasadas(itens: list[dict], tipo: str) -> str:
        if not itens:
            return '<tr><td colspan="3" class="vazio">—</td></tr>'
        rows = []
        for it in itens:
            depois_txt = "0 (saiu)" if tipo == "saiu" else f"{it['atraso_depois']} (+1)"
            cls_bola = "mini-verde" if tipo == "saiu" else "mini-vermelha"
            badge_ciclo = " · fechava ciclo" if it["num"] in faltavam_antes_set else ""
            rows.append(
                f"<tr>"
                f'<td><span class="mini {cls_bola}">{it["num"]:02d}</span>{badge_ciclo}</td>'
                f'<td>{it["atraso_antes"]} sorteio(s)</td>'
                f"<td>{depois_txt}</td>"
                f"</tr>"
            )
        return "".join(rows)

    def _chips(nums: list[int], cls: str) -> str:
        if not nums:
            return '<span class="vazio">—</span>'
        return "".join(f'<span class="chip {cls}">{n:02d}</span>' for n in nums)

    # Card semanal (Segunda → Domingo, sem sábado)
    sem = d.get("semana")
    secao_semana_html = ""
    if sem:
        tot_s = sem["total_sorteios"]
        max_q = sem["max_qtd"]
        dest_sem: dict[int, tuple[str, str]] = {}
        for n in NUMEROS:
            q = sem["contagem"][n]
            if q == 0:
                cls_s = "sem-zero"
            elif q == max_q and max_q >= 2:
                cls_s = "sem-top"
            elif q >= tot_s * 0.65:
                cls_s = "sem-alta"
            elif q >= tot_s * 0.4:
                cls_s = "sem-media"
            else:
                cls_s = "sem-baixa"
            dest_sem[n] = (cls_s, f"{q}x")

        pills_dias = "".join(
            f'<span class="dia-pill{" dia-alvo" if s["alvo"] else ""}">'
            f'{html.escape(s["dia"])} {html.escape(s["data"])} · {s["concurso"]}{" (sim)" if s["simulado"] else ""}'
            f'</span>'
            for s in sem["sorteios"]
        )

        rows_sem = []
        for g in sem["grupos"]:
            q = g["qtd"]
            pct = q / tot_s * 100
            if q == 0:
                chip_cls = "chip-fora"
            elif q == max_q and max_q >= 2:
                chip_cls = "chip-saiu"
            elif q >= tot_s * 0.65:
                chip_cls = "chip-rep"
            else:
                chip_cls = "chip-sort"
            rows_sem.append(
                f"<tr>"
                f'<td style="white-space:nowrap"><strong>{q}/{tot_s}</strong>'
                f' <span class="sub">({pct:.0f}%)</span></td>'
                f'<td><div class="chips">{_chips(g["dezenas"], chip_cls)}</div></td>'
                f"</tr>"
            )

        badge_sem = (
            '<span class="status status-ok">SEMANA FECHADA</span>'
            if sem["encerrada"]
            else f'<span class="status status-open">EM ANDAMENTO ({tot_s}/6)</span>'
        )
        secao_semana_html = f"""
  <section class="card">
    <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px">
      <h2 style="margin:0">📅 Dezenas que mais saíram na semana (Seg {html.escape(sem['inicio_curto'])} → Dom {html.escape(sem['fim_curto'])})</h2>
      {badge_sem}
    </div>
    <div class="sub" style="margin-bottom:8px">Calendário atual: <strong>Seg–Sex + Dom (sem sábado)</strong> · {tot_s} sorteio(s) contabilizado(s):</div>
    <div class="dias-wrap">{pills_dias}</div>
    <div class="two-col" style="margin-top:14px;align-items:start">
      <div>
        {_grade_bolas_html(dest_sem)}
        <div class="legenda">
          <span><i class="leg-dot" style="background:#22c55e"></i>Topo da semana ({max_q}/{tot_s})</span>
          <span><i class="leg-dot" style="background:#0ea5e9"></i>Acima da média</span>
          <span><i class="leg-dot" style="background:#475569"></i>Média</span>
          <span><i class="leg-dot" style="background:#ef4444"></i>0x na semana</span>
        </div>
      </div>
      <div>
        <table>
          <thead><tr><th>Saídas</th><th>Dezenas</th></tr></thead>
          <tbody>{''.join(rows_sem)}</tbody>
        </table>
        <div class="nota" style="margin-top:12px">
          <strong>Referência da semana:</strong> em {tot_s} sorteio(s), o esperado ao acaso por dezena é
          <strong>{sem['esperado']:.1f}x</strong> (60%). Em semanas curtas, é normal algumas dezenas saírem
          em quase todos os sorteios (ou ficarem em 0x).
        </div>
      </div>
    </div>
  </section>"""

    # Tabela últimos 15 ciclos
    rows_ciclos = []
    for c in d["ultimos_ciclos"]:
        fim_txt = "-" if c["aberto"] else str(c["fim"])
        status_cls = "row-aberto" if c["aberto"] else ("row-atual" if c["ciclo"] == d["ciclo_num"] else "")
        tag = " (aberto)" if c["aberto"] else (" (fechou aqui)" if c["ciclo"] == d["ciclo_num"] and d["fechou_agora"] else "")
        rows_ciclos.append(
            f'<tr class="{status_cls}">'
            f'<td><strong>{c["ciclo"]}</strong>{tag}</td>'
            f'<td>{c["inicio"]}</td>'
            f"<td>{fim_txt}</td>"
            f'<td>{c["concursos"]}</td>'
            f"</tr>"
        )

    # Barras de distribuição histórica de ciclos
    max_qtd_dist = max(d["dist_ciclos"].values()) if d["dist_ciclos"] else 1
    barras_dist = []
    for tam_c, qtd in d["dist_ciclos"].items():
        largura = max(2, round(qtd / max_qtd_dist * 100))
        destaque = " barra-atual" if (d["fechou_agora"] and tam_c == d["ciclo_qtd_depois"]) else ""
        barras_dist.append(
            f'<div class="dist-row">'
            f'<span class="dist-lbl">{tam_c} conc.</span>'
            f'<div class="dist-track"><div class="dist-fill{destaque}" style="width:{largura}%"></div></div>'
            f'<span class="dist-val">{qtd}x</span>'
            f"</div>"
        )

    n_rep = len(d["repetidas_sairam"])
    n_aus = len(d["atrasadas_sairam"])
    status_badge = (
        f'<span class="status status-ok">CICLO {d["ciclo_num"]} FECHOU ({d["ciclo_qtd_depois"]} conc.)</span>'
        if d["fechou_agora"]
        else f'<span class="status status-open">CICLO {d["ciclo_num"]} ABERTO ({d["ciclo_qtd_depois"]}º conc. · faltam {len(d["faltam_depois"])})</span>'
    )
    tag_sim = '<span class="status status-sim">SIMULAÇÃO</span>' if d["simulacao"] else ""
    sub_data = "Resultado simulado" if d["simulacao"] else f"Data: {html.escape(d['data'])}"

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Vitória Loto — Ciclo &amp; Atrasadas · Concurso {d['concurso']}</title>
<style>
  :root {{
    --bg: #0f172a;
    --card: #1e293b;
    --card2: #0b1220;
    --border: #334155;
    --text: #e2e8f0;
    --muted: #94a3b8;
    --green: #22c55e;
    --green-bg: rgba(34, 197, 94, .18);
    --red: #ef4444;
    --red-bg: rgba(239, 68, 68, .18);
    --amber: #f59e0b;
    --amber-bg: rgba(245, 158, 11, .18);
    --purple: #8b5cf6;
    --blue: #38bdf8;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 24px 16px 48px;
    background: var(--bg);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    line-height: 1.45;
  }}
  .container {{ max-width: 1200px; margin: 0 auto; }}
  header {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    margin-bottom: 20px;
    padding-bottom: 16px;
    border-bottom: 1px solid var(--border);
  }}
  h1 {{ margin: 0; font-size: 1.5rem; letter-spacing: -.01em; }}
  .sub {{ color: var(--muted); font-size: .92rem; margin-top: 4px; }}
  .badges {{ display: flex; flex-wrap: wrap; gap: 8px; }}
  .status {{
    padding: 6px 12px;
    border-radius: 999px;
    font-size: .82rem;
    font-weight: 700;
    letter-spacing: .02em;
  }}
  .status-ok {{ background: var(--green-bg); color: #86efac; border: 1px solid var(--green); }}
  .status-open {{ background: var(--amber-bg); color: #fcd34d; border: 1px solid var(--amber); }}
  .status-sim {{ background: rgba(56, 189, 248, .18); color: #7dd3fc; border: 1px solid var(--blue); }}

  .kpis {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
    gap: 12px;
    margin-bottom: 20px;
  }}
  .kpi {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 14px 16px;
  }}
  .kpi .lbl {{ color: var(--muted); font-size: .78rem; text-transform: uppercase; letter-spacing: .05em; }}
  .kpi .val {{ font-size: 1.45rem; font-weight: 700; margin-top: 4px; }}
  .kpi .hint {{ color: var(--muted); font-size: .8rem; margin-top: 2px; }}

  .card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 18px;
    margin-bottom: 18px;
  }}
  .card h2 {{
    margin: 0 0 12px;
    font-size: 1.05rem;
    color: #f1f5f9;
    display: flex;
    align-items: center;
    gap: 8px;
  }}
  .two-col {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
    gap: 18px;
  }}
  .three-col {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: 18px;
  }}

  .chips {{ display: flex; flex-wrap: wrap; gap: 6px; }}
  .chip {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 34px;
    height: 30px;
    padding: 0 8px;
    border-radius: 999px;
    font-weight: 700;
    font-size: .88rem;
  }}
  .chip-sort {{ background: #312e81; color: #e0e7ff; border: 1px solid #6366f1; }}
  .chip-rep {{ background: #1e3a5f; color: #bae6fd; border: 1px solid var(--blue); }}
  .chip-saiu {{ background: var(--green-bg); color: #86efac; border: 1px solid var(--green); }}
  .chip-fora {{ background: var(--red-bg); color: #fca5a5; border: 1px solid var(--red); }}

  .grade {{
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: 8px;
    max-width: 360px;
    margin: 10px 0 6px;
  }}
  .bola {{
    position: relative;
    aspect-ratio: 1 / 1;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-weight: 700;
    font-size: .95rem;
    border: 2px solid transparent;
  }}
  .bola.ja-saiu {{ background: #5b21b6; color: #ede9fe; }}
  .bola.sorteada-rep {{ background: #7c3aed; color: #fff; border-color: #c4b5fd; }}
  .bola.faltando {{ background: #f8fafc; color: #0f172a; border-color: var(--amber); }}
  .bola.fechou-bola {{ background: var(--green); color: #052e16; border-color: #bbf7d0; }}
  .bola.ausente {{ background: rgba(239, 68, 68, .28); color: #fee2e2; border-color: var(--red); }}
  .bola.ausente-multi {{ background: var(--red); color: #fff; border-color: #fecaca; }}
  .bola.saiu-apagada {{ background: #1e293b; color: #64748b; border-color: #334155; }}
  .bola.sem-top {{ background: var(--green); color: #052e16; border-color: #bbf7d0; }}
  .bola.sem-alta {{ background: rgba(14, 165, 233, .45); color: #e0f2fe; border-color: var(--blue); }}
  .bola.sem-media {{ background: #334155; color: #e2e8f0; border-color: #64748b; }}
  .bola.sem-baixa {{ background: #1e293b; color: #94a3b8; border-color: #334155; }}
  .bola.sem-zero {{ background: var(--red-bg); color: #fca5a5; border-color: var(--red); }}
  .dias-wrap {{ display: flex; flex-wrap: wrap; gap: 6px; }}
  .dia-pill {{
    background: var(--card2);
    border: 1px solid var(--border);
    color: var(--muted);
    border-radius: 999px;
    padding: 3px 10px;
    font-size: .78rem;
  }}
  .dia-pill.dia-alvo {{
    border-color: var(--blue);
    color: #bae6fd;
    font-weight: 700;
  }}
  .badge {{
    position: absolute;
    bottom: -4px;
    right: -4px;
    background: #0f172a;
    color: #e2e8f0;
    border: 1px solid var(--border);
    border-radius: 8px;
    font-size: .58rem;
    padding: 0 4px;
    line-height: 1.3;
    white-space: nowrap;
  }}
  .legenda {{ display: flex; flex-wrap: wrap; gap: 12px; font-size: .78rem; color: var(--muted); margin-top: 10px; }}
  .leg-dot {{ display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 4px; vertical-align: middle; }}

  table {{ width: 100%; border-collapse: collapse; font-size: .9rem; }}
  th, td {{ padding: 8px 10px; border-bottom: 1px solid var(--border); text-align: left; }}
  th {{ color: var(--muted); font-weight: 600; font-size: .78rem; text-transform: uppercase; }}
  .row-aberto {{ background: rgba(245, 158, 11, .12); }}
  .row-atual {{ background: rgba(34, 197, 94, .12); }}
  .mini {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    border-radius: 50%;
    font-weight: 700;
    font-size: .82rem;
  }}
  .mini-verde {{ background: var(--green); color: #052e16; }}
  .mini-vermelha {{ background: var(--red); color: #450a0a; }}
  .vazio {{ color: var(--muted); font-style: italic; }}

  .dist-row {{ display: flex; align-items: center; gap: 10px; margin-bottom: 6px; font-size: .84rem; }}
  .dist-lbl {{ width: 58px; color: var(--muted); }}
  .dist-track {{ flex: 1; height: 12px; background: var(--card2); border-radius: 999px; overflow: hidden; }}
  .dist-fill {{ height: 100%; background: var(--purple); border-radius: 999px; }}
  .dist-fill.barra-atual {{ background: var(--green); }}
  .dist-val {{ width: 42px; text-align: right; color: var(--text); font-variant-numeric: tabular-nums; }}

  .nota {{
    background: var(--card2);
    border: 1px solid var(--border);
    border-left: 4px solid var(--blue);
    border-radius: 10px;
    padding: 12px 14px;
    font-size: .84rem;
    color: var(--muted);
  }}
  .nota strong {{ color: var(--text); }}
  footer {{ text-align: center; color: var(--muted); font-size: .78rem; margin-top: 20px; }}
</style>
</head>
<body>
<div class="container">
  <header>
    <div>
      <h1>Vitória Loto — Atrasadas &amp; Ciclos · Concurso {d['concurso']}</h1>
      <div class="sub">{sub_data} · Base histórica até o concurso {d['total_concursos_base']}</div>
    </div>
    <div class="badges">{tag_sim}{status_badge}</div>
  </header>

  <section class="kpis">
    <div class="kpi">
      <div class="lbl">Repetidas + Ausentes</div>
      <div class="val">{n_rep} + {n_aus}</div>
      <div class="hint">Média teórica: 9 + 6 (exato ≈ 32,2%)</div>
    </div>
    <div class="kpi">
      <div class="lbl">Ciclo {d['ciclo_num']}</div>
      <div class="val">{'FECHOU' if d['fechou_agora'] else 'ABERTO'}</div>
      <div class="hint">Início {d['ciclo_inicio']} · {d['ciclo_qtd_depois']} concurso(s)</div>
    </div>
    <div class="kpi">
      <div class="lbl">Faltantes antes → depois</div>
      <div class="val">{len(d['faltavam_antes'])} → {len(d['faltam_depois'])}</div>
      <div class="hint">{len(d['sairam_das_faltantes'])} saiu(íram) neste concurso</div>
    </div>
    <div class="kpi">
      <div class="lbl">Média histórica de ciclo</div>
      <div class="val">{d['media_ciclo']:.2f}</div>
      <div class="hint">{d['ciclos_fechados_total']} fechados · mín {d['min_ciclo']} · máx {d['max_ciclo']}</div>
    </div>
  </section>

  <section class="card">
    <h2>🎯 Dezenas sorteadas no concurso {d['concurso']}</h2>
    <div class="chips">{_chips(d['sorteio'], 'chip-sort')}</div>
    <div class="two-col" style="margin-top:14px">
      <div>
        <div class="sub" style="margin-bottom:6px">🔁 Repetidas do concurso {d['concurso_anterior']} ({n_rep}/15)</div>
        <div class="chips">{_chips(d['repetidas_sairam'], 'chip-rep')}</div>
      </div>
      <div>
        <div class="sub" style="margin-bottom:6px">↩️ Dezenas do {d['concurso_anterior']} que ficaram de fora ({len(d['repetidas_ficaram'])}/15)</div>
        <div class="chips">{_chips(d['repetidas_ficaram'], 'chip-fora')}</div>
      </div>
    </div>
  </section>

  <section class="card">
    <h2>🔄 Ciclo {d['ciclo_num']} — ANTES × DEPOIS × 10 que NÃO vieram</h2>
    <div class="three-col">
      <div>
        <div class="sub"><strong>ANTES</strong> do concurso {d['concurso']} ({d['ciclo_qtd_antes']} concurso(s) no ciclo)</div>
        {_grade_bolas_html(dest_antes)}
        <div class="sub">{'Faltava (1): ' if len(d['faltavam_antes']) == 1 else f"Faltavam ({len(d['faltavam_antes'])}): "}<strong>{_fmt_lista(d['faltavam_antes'])}</strong></div>
      </div>
      <div>
        <div class="sub"><strong>DEPOIS</strong> do concurso {d['concurso']} ({d['ciclo_qtd_depois']} concurso(s) no ciclo)</div>
        {_grade_bolas_html(dest_depois)}
        <div class="sub">
          {'<strong style="color:#86efac">Ciclo fechado!</strong> Próximo concurso (' + str(d['concurso'] + 1) + ') abre o Ciclo ' + str(d['ciclo_num'] + 1) + '.' if d['fechou_agora'] else ('Ainda falta (1): ' if len(d['faltam_depois']) == 1 else 'Ainda faltam (' + str(len(d['faltam_depois'])) + '): ') + '<strong style="color:#fcd34d">' + _fmt_lista(d['faltam_depois']) + '</strong>'}
        </div>
      </div>
      <div>
        <div class="sub"><strong>10 QUE NÃO VIERAM</strong> no {d['concurso']} (próximo: {d['concurso'] + 1})</div>
        {_grade_bolas_html(dest_nao_vieram)}
        <div class="sub">Por atraso: <strong style="color:#fca5a5">{' '.join(f'{n:02d}(a{d["atraso_depois"][n]})' for n in nao_vieram_por_atraso)}</strong></div>
      </div>
    </div>
    <div class="legenda">
      <span><i class="leg-dot" style="background:#5b21b6"></i>Já tinha saído no ciclo</span>
      <span><i class="leg-dot" style="background:#7c3aed"></i>Repetiu neste sorteio</span>
      <span><i class="leg-dot" style="background:#f8fafc;border:1px solid #f59e0b"></i>Faltando no ciclo</span>
      <span><i class="leg-dot" style="background:#22c55e"></i>Faltava e saiu agora</span>
      <span><i class="leg-dot" style="background:rgba(239,68,68,.5);border:1px solid #ef4444"></i>Não veio (1 sorteio)</span>
      <span><i class="leg-dot" style="background:#ef4444"></i>Não veio (2+ sorteios)</span>
      <span><i class="leg-dot" style="background:#0f172a;border:1px solid #475569"></i>aN = atraso (→0 zerou)</span>
    </div>
  </section>

  <section class="two-col">
    <div class="card">
      <h2>✅ Atrasadas que SAÍRAM ({n_aus}/10)</h2>
      <table>
        <thead><tr><th>Dezena</th><th>Atraso antes</th><th>Depois</th></tr></thead>
        <tbody>{_linhas_atrasadas(d['atrasadas_sairam'], 'saiu')}</tbody>
      </table>
    </div>
    <div class="card">
      <h2>❌ Atrasadas que CONTINUARAM fora ({len(d['atrasadas_ficaram'])}/10)</h2>
      <table>
        <thead><tr><th>Dezena</th><th>Atraso antes</th><th>Depois</th></tr></thead>
        <tbody>{_linhas_atrasadas(d['atrasadas_ficaram'], 'ficou')}</tbody>
      </table>
    </div>
  </section>
{secao_semana_html}
  <section class="two-col">
    <div class="card">
      <h2>📅 Últimos 15 ciclos</h2>
      <table>
        <thead><tr><th>Ciclo</th><th>Início</th><th>Fim</th><th>Concursos</th></tr></thead>
        <tbody>{''.join(rows_ciclos)}</tbody>
      </table>
    </div>
    <div class="card">
      <h2>📊 Duração dos {d['ciclos_fechados_total']} ciclos fechados</h2>
      {''.join(barras_dist)}
      <div class="nota" style="margin-top:14px">
        <strong>Leitura estatística honesta:</strong> em cada concurso, cada dezena tem chance teórica de
        <strong>60%</strong> de sair — esteja ela atrasada ou não. O placar <strong>8–10 repetidas</strong>
        ocorre em ~<strong>78,9%</strong> dos sorteios, e <strong>9 + 6 exato</strong> em ~<strong>32,5%</strong>.
        Quando falta 1 dezena para fechar o ciclo no 3º sorteio, fechou no 4º em <strong>188/313 (60,06%)</strong>.
      </div>
    </div>
  </section>

  <footer>Vitória Loto · Opção 107 (atualizado automaticamente pela opção 10)</footer>
</div>
</body>
</html>
"""


def salvar_relatorio_html(d: dict, abrir: bool = False) -> Path:
    """Salva o HTML em `analises/` e opcionalmente abre no navegador."""
    DIR_ANALISES.mkdir(parents=True, exist_ok=True)
    conteudo = renderizar_html(d)

    if d["simulacao"]:
        caminho = DIR_ANALISES / f"simulacao_ciclo_atrasos_{d['concurso']}.html"
        caminho.write_text(conteudo, encoding="utf-8")
    else:
        caminho = DIR_ANALISES / f"ciclo_atrasos_{d['concurso']}.html"
        caminho.write_text(conteudo, encoding="utf-8")
        # Atualiza também o ponteiro fixo quando for o último concurso da base
        if d["concurso"] == d["ultimo_concurso_base"] or not ARQ_ULTIMO_HTML.exists():
            ARQ_ULTIMO_HTML.write_text(conteudo, encoding="utf-8")

    if abrir:
        webbrowser.open(caminho.resolve().as_uri())

    return caminho


def atualizar_relatorio_ultimo_concurso(df: pd.DataFrame, mostrar_resumo: bool = True) -> Path | None:
    """Chamado automaticamente pela opção 10 após atualizar o banco."""
    if df.empty:
        return None
    dados = analisar_concurso(df, concurso=None)
    caminho = salvar_relatorio_html(dados, abrir=False)
    if mostrar_resumo:
        exibir_resumo_terminal(dados)
        print(f"\n  {Fore.GREEN}📄 HTML atualizado automaticamente: {caminho}{Style.RESET_ALL}")
        print(f"  {Fore.CYAN}   (atalho fixo: {ARQ_ULTIMO_HTML}){Style.RESET_ALL}")
    return caminho
