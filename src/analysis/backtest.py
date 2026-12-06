"""
BACKTEST WALK-FORWARD — Lotofácil Pro

Mede se uma estratégia teria acertado mais que jogos aleatórios, usando
SOMENTE dados anteriores a cada sorteio (sem olhar o futuro).

Para cada concurso t da janela de teste:
  1. a estratégia recebe apenas os sorteios [0 .. t-1];
  2. gera N jogos de 15 dezenas;
  3. os jogos são conferidos contra o sorteio t (que ela nunca viu).

Referência: um jogo aleatório de 15 dezenas acerta em média 9,0 pontos
(distribuição hipergeométrica, desvio-padrão ~1,22). Uma estratégia só
"funciona" se a média dela ficar acima de 9,0 com significância estatística
(p baixo) e se isso se repetir em outras janelas de teste.

Uso (na raiz do projeto):
    python -m src.analysis.backtest
ou pelo menu (veja instruções de instalação).
"""
import csv
import json
import math
import random
from collections import Counter
from pathlib import Path

import numpy as np

try:
    from colorama import Fore, Style
except Exception:  # colorama é opcional aqui
    class _Sem:
        def __getattr__(self, _):
            return ""
    Fore = Style = _Sem()

COLS = [f"n{i:02d}" for i in range(1, 16)]
CUSTO_JOGO = 3.50
# Mesmos valores de src/analysis/memoria.py. Os prêmios de 15 e 14 pontos
# variam a cada concurso; aqui são só uma referência.
PREMIOS = {15: 1_000_000.00, 14: 1_500.00, 13: 30.00, 12: 14.00, 11: 7.00}
MEDIA_ALEATORIA = 9.0          # 15 * 15 / 25
VARIANCIA_ALEATORIA = 1.5      # 15 * 0.6 * 0.4 * 10 / 24


# ──────────────────────────────────────────────────────────────
# Teoria: o que um jogo aleatório rende
# ──────────────────────────────────────────────────────────────
def prob_aleatoria(k: int) -> float:
    """P(acertar exatamente k pontos) com 15 dezenas contra um sorteio de 15."""
    if k < 5 or k > 15:
        return 0.0
    return math.comb(15, k) * math.comb(10, 15 - k) / math.comb(25, 15)


def p_valor_bilateral(z: float) -> float:
    return math.erfc(abs(z) / math.sqrt(2))


# ──────────────────────────────────────────────────────────────
# Ciclo: UMA definição, a clássica (reinicia quando o grupo completa)
# ──────────────────────────────────────────────────────────────
def ciclo_classico_estados(sorteios: list, alvo) -> list:
    """
    estados[i] = dezenas do `alvo` ainda pendentes DEPOIS do sorteio i.
    Quando todas saem, o ciclo fecha e recomeça do zero (pendentes = alvo).
    """
    alvo = frozenset(alvo)
    vistos = set()
    estados = []
    for s in sorteios:
        vistos |= (s & alvo)
        if vistos == alvo:
            vistos = set()
        estados.append(frozenset(alvo - vistos))
    return estados


def ciclo_atual(sorteios: list, concursos: list, alvo) -> dict:
    """Estado do ciclo clássico agora (mesma regra de ciclo_classico_estados)."""
    alvo = frozenset(alvo)
    vistos = set()
    inicio = 0
    for i, s in enumerate(sorteios):
        vistos |= (s & alvo)
        if vistos == alvo:
            vistos = set()
            inicio = i + 1
    fechou_agora = inicio == len(sorteios)
    return {
        "pendentes": sorted(alvo - vistos),
        "inicio": concursos[inicio] if inicio < len(concursos) else concursos[-1] + 1,
        "concursos": len(sorteios) - inicio,
        "fechou_agora": fechou_agora,
    }


# ──────────────────────────────────────────────────────────────
# Estratégias: f(hist, n_jogos, rng) -> lista de jogos (15 dezenas)
# `hist` é a lista de sorteios (frozenset) ANTERIORES ao concurso testado.
# ──────────────────────────────────────────────────────────────
def _jogos_por_scores(scores: dict, n_jogos: int, rng: random.Random) -> list:
    """1º jogo = 15 maiores scores; os demais variam com ruído nos scores."""
    ordem = sorted(scores, key=lambda d: (-scores[d], d))
    jogos = [sorted(ordem[:15])]
    desvio = float(np.std(list(scores.values()))) or 1.0
    tentativas = 0
    while len(jogos) < n_jogos and tentativas < 200:
        tentativas += 1
        ruidoso = {d: scores[d] + rng.gauss(0, desvio * 0.75) for d in scores}
        j = sorted(sorted(ruidoso, key=lambda d: -ruidoso[d])[:15])
        if j not in jogos:
            jogos.append(j)
    while len(jogos) < n_jogos:          # último recurso: completa com aleatórios
        jogos.append(sorted(rng.sample(range(1, 26), 15)))
    return jogos


def est_aleatorio(hist, n_jogos, rng):
    return [sorted(rng.sample(range(1, 26), 15)) for _ in range(n_jogos)]


def est_frequencia(hist, n_jogos, rng):
    c = Counter()
    for s in hist:
        c.update(s)
    return _jogos_por_scores({d: c.get(d, 0) for d in range(1, 26)}, n_jogos, rng)


def est_recente(hist, n_jogos, rng, janela=20):
    c = Counter()
    for s in hist[-janela:]:
        c.update(s)
    return _jogos_por_scores({d: c.get(d, 0) for d in range(1, 26)}, n_jogos, rng)


def est_atraso(hist, n_jogos, rng):
    atraso = {}
    for d in range(1, 26):
        a = 0
        for s in reversed(hist):
            if d in s:
                break
            a += 1
        atraso[d] = a
    return _jogos_por_scores(atraso, n_jogos, rng)


def est_ultimo_sorteio(hist, n_jogos, rng):
    ult = hist[-1]
    return _jogos_por_scores({d: 1.0 if d in ult else 0.0 for d in range(1, 26)}, n_jogos, rng)


def criar_est_ciclo(sorteios_todos: list, alvo, janela_reforco: int = 50):
    """
    Caçador de Ciclo: pendentes do Rei ficam fixas; completa com dezenas do
    Rei que já saíram no ciclo (as mais frequentes nos últimos `janela_reforco`).
    Os estados do ciclo só dependem do passado de cada ponto (sem vazamento).
    """
    alvo = frozenset(alvo)
    estados = ciclo_classico_estados(sorteios_todos, alvo)

    def est_ciclo(hist, n_jogos, rng):
        pend = sorted(estados[len(hist) - 1])
        recentes = Counter()
        for s in hist[-janela_reforco:]:
            recentes.update(s & alvo)
        ja_sairam = sorted(alvo - set(pend), key=lambda d: -recentes.get(d, 0))
        jogos = []
        for _ in range(n_jogos):
            if len(pend) >= 15:
                jogo = sorted(rng.sample(pend, 15))
            else:
                falta = 15 - len(pend)
                if len(ja_sairam) >= falta:
                    jogo = sorted(pend + rng.sample(ja_sairam, falta))
                else:
                    outras = [d for d in range(1, 26) if d not in set(pend) | set(ja_sairam)]
                    jogo = sorted(pend + ja_sairam + rng.sample(outras, falta - len(ja_sairam)))
            jogos.append(jogo)
        return jogos

    return est_ciclo


def carregar_rei(base_dir, elite: str = "20", rei: str = "15"):
    arq = {"17": "hall_of_fame.json"}.get(elite, f"hall_of_fame_{elite}.json")
    p = Path(base_dir) / "data" / arq
    if not p.exists():
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return [int(x) for x in d[rei]["dezenas"]]
    except Exception:
        return None


# ──────────────────────────────────────────────────────────────
# Motor do backtest
# ──────────────────────────────────────────────────────────────
def _preparar(df):
    df = df.sort_values("concurso").reset_index(drop=True)
    arr = df[COLS].to_numpy(dtype=int)
    sorteios = [frozenset(int(x) for x in linha) for linha in arr]
    concursos = df["concurso"].astype(int).tolist()
    return sorteios, concursos


def rodar_backtest(df, n_teste: int = 300, n_jogos: int = 6, seed: int = 42,
                   estrategias: dict = None, base_dir=None) -> dict:
    """
    Retorna {"resumo": [...], "detalhe": [...], "n_teste": int, "n_jogos": int}.
    `estrategias` = {nome: f(hist, n_jogos, rng)}. Se None, usa as padrão.
    """
    sorteios, concursos = _preparar(df)
    n = len(sorteios)
    if n_teste >= n - 30:
        raise ValueError("Poucos sorteios no banco para essa janela de teste.")

    if estrategias is None:
        estrategias = {
            "aleatorio": est_aleatorio,
            "frequencia": est_frequencia,
            "recente_20": est_recente,
            "atraso": est_atraso,
            "ultimo_sorteio": est_ultimo_sorteio,
        }
        rei = carregar_rei(base_dir, "20", "15") if base_dir else None
        if rei:
            estrategias["ciclo_rei20_15*"] = criar_est_ciclo(sorteios, rei)

    inicio = n - n_teste
    resumo, detalhe = [], []

    for nome, fn in estrategias.items():
        rng = random.Random(seed)            # mesma semente para todas
        medias, contagem, premios = [], Counter(), 0.0
        for t in range(inicio, n):
            hist = sorteios[:t]              # só o passado
            real = sorteios[t]
            jogos = fn(hist, n_jogos, rng)
            acertos = [len(real & set(j)) for j in jogos]
            medias.append(float(np.mean(acertos)))
            for a in acertos:
                contagem[a] += 1
                premios += PREMIOS.get(a, 0.0)
            detalhe.append({"estrategia": nome, "concurso": concursos[t],
                            "media": round(medias[-1], 3), "melhor": max(acertos)})

        T = len(medias)
        media = float(np.mean(medias))
        desvio = float(np.std(medias, ddof=1)) or 1e-9
        z = (media - MEDIA_ALEATORIA) / (desvio / math.sqrt(T))
        total_jogos = T * n_jogos
        custo = total_jogos * CUSTO_JOGO
        premios_baixos = sum(PREMIOS[k] * contagem[k] for k in (11, 12, 13))
        resumo.append({
            "estrategia": nome,
            "media": media,
            "z": z,
            "p": p_valor_bilateral(z),
            "pct_11mais": 100 * sum(contagem[k] for k in range(11, 16)) / total_jogos,
            "pct_13mais": 100 * sum(contagem[k] for k in range(13, 16)) / total_jogos,
            "n14": contagem[14], "n15": contagem[15],
            "retorno_baixo": premios_baixos / custo,   # só prêmios de 11 a 13
            "retorno_total": premios / custo,
            "custo": custo,
        })

    return {"resumo": resumo, "detalhe": detalhe, "n_teste": n_teste, "n_jogos": n_jogos,
            "janela": (concursos[inicio], concursos[-1])}


# ──────────────────────────────────────────────────────────────
# Saída
# ──────────────────────────────────────────────────────────────
def _linha_teorica(n_jogos):
    p11 = sum(prob_aleatoria(k) for k in range(11, 16)) * 100
    p13 = sum(prob_aleatoria(k) for k in range(13, 16)) * 100
    ret = sum(PREMIOS[k] * prob_aleatoria(k) for k in (11, 12, 13)) / CUSTO_JOGO
    return p11, p13, ret


def exibir_resultado(res: dict):
    p11, p13, ret_teo = _linha_teorica(res["n_jogos"])
    ini, fim = res["janela"]
    print(f"\n{Fore.CYAN}{'═'*86}")
    print(f"  BACKTEST WALK-FORWARD — concursos {ini} a {fim} "
          f"({res['n_teste']} sorteios × {res['n_jogos']} jogos)")
    print(f"{'═'*86}{Style.RESET_ALL}")
    print(f"  {'ESTRATÉGIA':<18}│{'MÉDIA':>7} │{'z':>6} │{'p':>7} │{'≥11 %':>7} │{'≥13 %':>7} │{'14/15':>6} │{'RETORNO*':>9}")
    print(f"  {'─'*18}┼{'─'*8}┼{'─'*7}┼{'─'*8}┼{'─'*8}┼{'─'*8}┼{'─'*7}┼{'─'*9}")
    print(f"  {'(teórico aleat.)':<18}│{MEDIA_ALEATORIA:>7.3f} │{'—':>6} │{'—':>7} │{p11:>7.2f} │{p13:>7.3f} │{'—':>6} │{ret_teo:>8.1%}")
    for r in sorted(res["resumo"], key=lambda x: -x["media"]):
        cor = Fore.GREEN if (r["p"] < 0.01 and r["z"] > 0) else Fore.WHITE
        print(f"  {cor}{r['estrategia']:<18}{Style.RESET_ALL}│{r['media']:>7.3f} │{r['z']:>6.2f} │{r['p']:>7.3f} │"
              f"{r['pct_11mais']:>7.2f} │{r['pct_13mais']:>7.3f} │{r['n14']+r['n15']:>6d} │{r['retorno_baixo']:>8.1%}")
    k = len(res["resumo"])
    print(f"\n  {Fore.YELLOW}Como ler:{Style.RESET_ALL}")
    print(f"  • MÉDIA acima de 9,000 só importa se p < 0,01. Com {k} estratégias testadas,")
    print(f"    é normal uma ter p < 0,05 por pura sorte (~{k*0.05:.1f} falsos positivos esperados).")
    print(f"  • Verde = p < 0,01 e média acima do aleatório. Repita em outra janela para confirmar.")
    print(f"  • *RETORNO = prêmios de 11 a 13 pontos ÷ custo (R$ {CUSTO_JOGO:.2f}/jogo). Prêmios de 14/15")
    print(f"    são raros e variam muito, por isso ficam fora desse número.")
    print(f"  • Estratégias com * (ex.: Rei) têm viés: o conjunto do Rei foi escolhido olhando todo o histórico,")
    print(f"    inclusive os sorteios testados. O resultado real tende a ser pior que o mostrado.")
    print(f"{Fore.CYAN}{'═'*86}{Style.RESET_ALL}")


def salvar_csv(res: dict, base_dir):
    out = Path(base_dir) / "resultados"
    out.mkdir(parents=True, exist_ok=True)
    p1, p2 = out / "backtest_resumo.csv", out / "backtest_detalhe.csv"
    with open(p1, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(res["resumo"][0].keys()))
        w.writeheader()
        w.writerows(res["resumo"])
    with open(p2, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["estrategia", "concurso", "media", "melhor"])
        w.writeheader()
        w.writerows(res["detalhe"])
    return p1, p2


def _pedir_int(prompt, padrao, minv, maxv):
    try:
        txt = input(prompt).strip()
        if not txt:
            return padrao
        return max(minv, min(maxv, int(txt)))
    except Exception:
        return padrao


def exibir_backtest(df, base_dir=None):
    """Ponto de entrada para o menu."""
    base_dir = Path(base_dir) if base_dir else Path(__file__).resolve().parents[2]
    print(f"\n{Fore.CYAN}  BACKTEST WALK-FORWARD{Style.RESET_ALL}")
    n_teste = _pedir_int("  Quantos concursos testar? [300]: ", 300, 50, max(50, len(df) - 100))
    n_jogos = _pedir_int("  Jogos por concurso? [6]: ", 6, 1, 50)
    print("  Rodando (leva alguns segundos)...")
    res = rodar_backtest(df, n_teste=n_teste, n_jogos=n_jogos, base_dir=base_dir)
    exibir_resultado(res)
    p1, p2 = salvar_csv(res, base_dir)
    print(f"  📁 Salvo: {p1.name}, {p2.name} (pasta resultados)")


if __name__ == "__main__":
    from src.data.database import carregar_sorteios
    _df = carregar_sorteios()
    if _df.empty:
        print("Banco vazio. Atualize os dados primeiro (opção 10 do menu).")
    else:
        exibir_backtest(_df)
