"""
Testes do backtest. Rode na raiz do projeto:
    python -m pytest tests/test_backtest.py -q
ou, sem pytest:
    python tests/test_backtest.py
"""
import math
import random
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.analysis import backtest as bt


def df_sintetico(n=1200, seed=7):
    """Sorteios 100% aleatórios: nenhuma estratégia pode ganhar do acaso."""
    rng = random.Random(seed)
    linhas = []
    for c in range(1, n + 1):
        nums = sorted(rng.sample(range(1, 26), 15))
        linhas.append([c, f"01/01/2020"] + nums)
    return pd.DataFrame(linhas, columns=["concurso", "data"] + bt.COLS)


def test_probabilidades_somam_um():
    assert abs(sum(bt.prob_aleatoria(k) for k in range(5, 16)) - 1) < 1e-12
    media = sum(k * bt.prob_aleatoria(k) for k in range(5, 16))
    assert abs(media - 9.0) < 1e-9
    var = sum((k - 9) ** 2 * bt.prob_aleatoria(k) for k in range(5, 16))
    assert abs(var - 1.5) < 1e-9


def test_ciclo_classico_exemplo_do_chat():
    # Rei {A,B,C} = {1,2,3}; saem: 1 | 2 | 3 (fecha) | 1 | 1
    s = [frozenset({1}), frozenset({2}), frozenset({3}), frozenset({1}), frozenset({1})]
    est = bt.ciclo_classico_estados(s, {1, 2, 3})
    assert est[2] == frozenset({1, 2, 3})        # fechou e recomeçou
    assert est[3] == frozenset({2, 3})           # saiu o 1
    assert est[4] == frozenset({2, 3})           # 1 de novo, continuam 2 e 3
    r = bt.ciclo_atual(s, [10, 11, 12, 13, 14], {1, 2, 3})
    assert r["pendentes"] == [2, 3]
    assert r["inicio"] == 13 and r["concursos"] == 2 and not r["fechou_agora"]


def test_sem_vazamento_do_futuro():
    df = df_sintetico(400)
    vistos = []

    def espiao(hist, n_jogos, rng):
        vistos.append(len(hist))
        return [list(range(1, 16))] * n_jogos

    bt.rodar_backtest(df, n_teste=50, n_jogos=1, estrategias={"espiao": espiao})
    # a estratégia deve ver exatamente 350, 351, ..., 399 sorteios (nunca o do próprio concurso)
    assert vistos == list(range(350, 400))


def test_estrategias_nao_ganham_do_acaso_em_dados_aleatorios():
    df = df_sintetico(1500)
    res = bt.rodar_backtest(df, n_teste=600, n_jogos=3, seed=1)
    for r in res["resumo"]:
        # em dados aleatórios, |z| grande seria sinal de bug ou vazamento
        assert abs(r["z"]) < 3.5, (r["estrategia"], r["z"])
        assert 8.6 < r["media"] < 9.4, (r["estrategia"], r["media"])


def test_estrategia_trapaceira_e_detectada():
    """Prova que o teste enxerga vazamento: quem 'vê' o sorteio acerta 15."""
    df = df_sintetico(300)
    sorteios, _ = bt._preparar(df)
    t_atual = {"i": 250}

    def trapaca(hist, n_jogos, rng):
        real = sorteios[len(hist)]           # olha o futuro de propósito
        return [sorted(real)] * n_jogos

    res = bt.rodar_backtest(df, n_teste=50, n_jogos=1, estrategias={"trapaca": trapaca})
    assert res["resumo"][0]["media"] == 15.0
    assert res["resumo"][0]["p"] < 1e-9


def test_ciclo_gera_jogos_validos():
    df = df_sintetico(500)
    sorteios, _ = bt._preparar(df)
    rei = list(range(1, 21))
    f = bt.criar_est_ciclo(sorteios, rei)
    rng = random.Random(0)
    for t in (50, 200, 499):
        for j in f(sorteios[:t], 4, rng):
            assert len(j) == 15 and len(set(j)) == 15 and all(1 <= d <= 25 for d in j)


if __name__ == "__main__":
    for nome, fn in list(globals().items()):
        if nome.startswith("test_"):
            fn()
            print("ok ", nome)
