"""Agente Superfiltro da Lotofácil. Rode na raiz do projeto: python agente.py"""
import csv
import shutil
import sqlite3
from itertools import combinations
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).parent
BANCO = RAIZ / "data" / "lotofacil.db"
SAIDA = RAIZ / "resultados" / "agente_jogos.csv"
PRIMOS = [2, 3, 5, 7, 11, 13, 17, 19, 23]
MOLDURA = [1, 2, 3, 4, 5, 6, 10, 11, 15, 16, 20, 21, 22, 23, 24, 25]


def carregar():
    if not BANCO.exists():
        raise SystemExit(f"Banco não encontrado: {BANCO}. Atualize os dados no main.py.")
    cols = ",".join(f"n{i:02d}" for i in range(1, 16))
    con = sqlite3.connect(BANCO)
    linhas = con.execute(f"SELECT concurso,{cols} FROM sorteios ORDER BY concurso").fetchall()
    con.close()
    concursos = [int(l[0]) for l in linhas]
    jogos = np.array([sorted(map(int, l[1:])) for l in linhas], dtype=np.int8)
    return concursos, jogos


def inventario(concursos, jogos):
    faltando = sorted(set(range(concursos[0], concursos[-1] + 1)) - set(concursos))
    repetidos = len(concursos) - len(set(concursos))
    ruins = [c for c, j in zip(concursos, jogos)
             if len(set(j.tolist())) != 15 or j.min() < 1 or j.max() > 25]
    print(f"\nConcursos: {len(concursos)} ({concursos[0]} a {concursos[-1]})")
    print(f"Faltando: {len(faltando)} {faltando[:10]}")
    print(f"Repetidos: {repetidos} | Com dezenas inválidas: {len(ruins)} {ruins[:10]}")


def analisar(concursos, jogos):
    print(f"\nÚltimo concurso {concursos[-1]}: {' '.join(f'{d:02d}' for d in jogos[-1])}")
    print("\nDezena | total % | últimos 20 | atraso")
    for d in range(1, 26):
        saiu = (jogos == d).any(axis=1)
        atraso = int(np.argmax(saiu[::-1])) if saiu.any() else len(saiu)
        print(f"  {d:02d}   |  {saiu.mean()*100:5.1f}  |     {int(saiu[-20:].sum()):2d}     |   {atraso}")


CORTE = [5]  # % cortada em cada ponta do historico


def medir(j, anterior):
    """Características de cada jogo (linhas de j, dezenas ordenadas)."""
    seq = atual = np.ones(len(j), dtype=np.int8)
    for i in range(1, 15):
        atual = np.where(j[:, i] == j[:, i - 1] + 1, atual + 1, 1)
        seq = np.maximum(seq, atual)
    return {
        "soma": j.sum(axis=1, dtype=np.int16),
        "impares": (j % 2).sum(axis=1),
        "primos": np.isin(j, PRIMOS).sum(axis=1),
        "moldura": np.isin(j, MOLDURA).sum(axis=1),
        "repetidas": np.isin(j, anterior).sum(axis=1) if anterior.ndim == 1
        else (j[:, :, None] == anterior[:, None, :]).any(axis=2).sum(axis=1),
        "sequencia": seq,
        "fibonacci": np.isin(j, [1, 2, 3, 5, 8, 13, 21]).sum(axis=1),
        "multiplos3": (j % 3 == 0).sum(axis=1),
        "max_linha": np.max([((j - 1) // 5 == k).sum(axis=1) for k in range(5)], axis=0),
        "max_coluna": np.max([((j - 1) % 5 == k).sum(axis=1) for k in range(5)], axis=0),
        "buraco": np.diff(j, axis=1).max(axis=1) - 1,
    }


def faixas(jogos):
    """Faixa de cada filtro: corta os 5% mais baixos e os 5% mais altos do histórico."""
    m = medir(jogos[1:], jogos[:-1])
    return {k: (int(np.percentile(v, CORTE[0])), int(np.percentile(v, 100 - CORTE[0]))) for k, v in m.items()}


def universo():
    print("Gerando as 3.268.760 combinações (só na primeira vez)...")
    plano = (d for c in combinations(range(1, 26), 15) for d in c)
    return np.fromiter(plano, dtype=np.int8).reshape(-1, 15)


def passa(m, fx, nome):
    return (m[nome] >= fx[nome][0]) & (m[nome] <= fx[nome][1])


def testar(jogos, todos):
    """Faixas definidas na 1ª metade do histórico e testadas na 2ª."""
    meio = len(jogos) // 2
    fx = faixas(jogos[:meio])
    real = medir(jogos[meio:], jogos[meio - 1:-1])
    geral = medir(todos, jogos[-1])
    # repetidas: a proporção é a mesma para qualquer sorteio anterior
    print("\nFiltro     | faixa     | sorteios que passam | combinações que passam")
    for k in fx:
        a, b = passa(real, fx, k).mean() * 100, passa(geral, fx, k).mean() * 100
        print(f"{k:10} | {fx[k][0]:3d} a {fx[k][1]:3d} |       {a:5.1f}%        |       {b:5.1f}%")
    print("\nSe as duas porcentagens são parecidas, o filtro só reduz a lista:")
    print("ele descarta sorteios reais na mesma proporção que descarta combinações.")


def superfiltro(jogos, todos):
    nivel = input("\nRigor: 1 leve, 2 medio, 3 forte (Enter = 2): ").strip()
    CORTE[0] = {"1": 5, "3": 25}.get(nivel, 10)
    fx = faixas(jogos)
    CORTE[0] = 5
    print("\nEnter mantém a faixa sugerida. Para mudar, digite: min max")
    for k, (lo, hi) in fx.items():
        r = input(f"  {k} [{lo} a {hi}]: ").split()
        if len(r) == 2 and all(x.isdigit() for x in r):
            fx[k] = (int(r[0]), int(r[1]))
    m = medir(todos, jogos[-1])
    mascara = np.ones(len(todos), dtype=bool)
    for k in fx:
        mascara &= passa(m, fx, k)
        print(f"  depois de {k:10}: {int(mascara.sum()):>9,}".replace(",", "."))
    return todos[mascara]


def escolher(filtrados, n=10, amostra=5000):
    """Escolhe jogos bem diferentes entre si."""
    rng = np.random.default_rng()
    cand = filtrados[rng.choice(len(filtrados), min(amostra, len(filtrados)), replace=False)]
    bits = np.zeros((len(cand), 25), dtype=np.int8)
    np.put_along_axis(bits, cand.astype(int) - 1, 1, axis=1)
    escolhidos, pior = [0], bits @ bits[0]
    uso = bits[0].astype(int)
    while len(escolhidos) < min(n, len(cand)):
        nota = pior * 100 + bits @ uso  # menos repetição e dezenas equilibradas
        nota[escolhidos] = 10**9
        i = int(np.argmin(nota))
        escolhidos.append(i)
        pior = np.maximum(pior, bits @ bits[i])
        uso += bits[i]
    return cand[escolhidos]


def montar(concursos, jogos, todos):
    filtrados = superfiltro(jogos, todos)
    ult = [int(d) for d in jogos[-1]]
    print(f"\n  Ultimo sorteio ({concursos[-1]}): " + " ".join(f"{d:02d}" for d in ult))
    print("  Pode fixar ate 6 delas (e/ou outras dezenas).")
    obrig = input("Dezenas obrigatorias (ex: 01 24, Enter = nenhuma): ").replace(",", " ").split()
    obrig = list(dict.fromkeys(int(x) for x in obrig if x.isdigit() and 1 <= int(x) <= 25))
    sobra = [d for d in obrig if d in ult][6:]
    if sobra:
        obrig = [d for d in obrig if d not in sobra]
        print("  Mais de 6 do ultimo sorteio. Ficaram de fora: " + " ".join(f"{d:02d}" for d in sobra))
    if obrig:
        filtrados = filtrados[np.isin(filtrados, obrig).sum(axis=1) == len(obrig)]
        nomes = " ".join(f"{d:02d}" for d in sorted(obrig))
        print(f"  com {nomes} obrigatorias: {len(filtrados):,}".replace(",", "."))
    if len(filtrados) == 0:
        return print("Nenhuma combinação passou. Alargue as faixas.")
    dez = escolher(filtrados)
    prox = concursos[-1] + 1
    print(f"\n{len(dez)} jogos para o concurso {prox}:")
    for i, j in enumerate(dez, 1):
        print(f"  Jogo {i:02d}: {' '.join(f'{d:02d}' for d in j)}")
    SAIDA.parent.mkdir(exist_ok=True)
    with open(SAIDA, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        for i, j in enumerate(dez, 1):
            w.writerow([prox, i] + j.tolist())
    print(f"Salvo em {SAIDA}")


def ver_jogos():
    if not SAIDA.exists() or SAIDA.stat().st_size < 5:
        return print("Nenhum jogo salvo ainda.")
    with open(SAIDA, encoding="utf-8-sig") as f:
        for linha in csv.reader(f, delimiter=";"):
            if linha:
                if linha[1] == "1":
                    print("\nConcurso", linha[0])
                print(" ".join(f"{int(d):02d}" for d in linha[2:]))


def apagar_jogos():
    linhas = []
    if SAIDA.exists():
        with open(SAIDA, encoding="utf-8-sig") as f:
            linhas = [l for l in csv.reader(f, delimiter=";") if l]
    if not linhas:
        return print("Nenhum jogo salvo.")
    for c in sorted({l[0] for l in linhas}):
        print(f"  Concurso {c}: {sum(l[0] == c for l in linhas)} jogos")
    alvo = input("Concurso para apagar, TUDO, ou Enter para cancelar: ").strip().upper()
    resto = [] if alvo == "TUDO" else [l for l in linhas if l[0] != alvo]
    if len(resto) == len(linhas) or input("Confirma? (s/n): ").strip().lower() != "s":
        return print("Nada apagado.")
    from datetime import datetime
    copia = SAIDA.with_name(f"agente_jogos_{datetime.now():%Y%m%d_%H%M%S}.bak.csv")
    copia.write_bytes(SAIDA.read_bytes())
    with open(SAIDA, "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f, delimiter=";").writerows(resto)
    print("Apagado. Copia guardada em", copia.name)


def copiar_jogos():
    linhas = []
    if SAIDA.exists():
        with open(SAIDA, encoding="utf-8-sig") as f:
            linhas = [l for l in csv.reader(f, delimiter=";") if l]
    if not linhas:
        return print("Nenhum jogo salvo.")
    todas = input("Copiar todas as series (Enter) ou so a ultima (U)? ").strip().upper() != "U"
    inicio = 0 if todas else max((i for i, l in enumerate(linhas) if l[1] == "1"), default=0)
    texto = "\n".join(" ".join(f"{int(d):02d}" for d in l[2:]) for l in linhas[inicio:])
    import subprocess
    subprocess.run("clip", input=texto, text=True, check=True)
    print(f"{len(linhas) - inicio} jogos do concurso {linhas[inicio][0]} copiados. Cole com Ctrl+V.")


def historico_jogos(concursos, jogos):
    linhas = []
    if SAIDA.exists():
        with open(SAIDA, encoding="utf-8-sig") as f:
            linhas = [l for l in csv.reader(f, delimiter=";") if l]
    if not linhas:
        return print("Nenhum jogo salvo.")
    print(f"\nCada jogo contra os concursos {concursos[0]} a {concursos[-1]}")
    print("Serie/Jogo  |  11 |  12 | 13 | 14 | 15")
    g = 0
    for l in linhas:
        if l[1] == "1":
            g += 1
            print(f"--- Grupo {g} ---")
        pts = np.isin(jogos, [int(d) for d in l[2:]]).sum(axis=1)
        q = np.bincount(pts, minlength=16)
        print(f"{l[0]} / {int(l[1]):02d}   | {q[11]:3d} | {q[12]:3d} | {q[13]:2d} | {q[14]:2d} | {q[15]:2d}")
    n = len(concursos)
    print(f"Esperado    | {n*0.0877:3.0f} | {n*0.0167:3.0f} | {n*0.00145:2.0f} |  0 |  0   (qualquer jogo de 15)")


def conferir_jogos():
    """Confere cada serie de jogos salva contra o concurso para o qual foi feita."""
    from collections import Counter
    premio_fixo = {11: 7.0, 12: 14.0, 13: 35.0}  # valores aproximados; 14 e 15 variam
    cols = ",".join(f"n{i:02d}" for i in range(1, 16))
    con = sqlite3.connect(Path(__file__).parent / "data" / "lotofacil.db")
    ultimo = con.execute("SELECT MAX(concurso) FROM sorteios").fetchone()[0]
    alvo_txt = input(f"Conferir contra qual concurso? Enter = ultimo ({ultimo}), 0 = o de cada serie, ou o numero: ").strip()
    alvo = ultimo if alvo_txt == "" else (int(alvo_txt) if alvo_txt.isdigit() else ultimo)
    arq = Path(__file__).parent / "resultados" / "agente_jogos.csv"
    if not arq.exists():
        return print("Nenhum jogo salvo ainda.")
    series, atual = [], []
    with open(arq, encoding="utf-8-sig") as f:
        for linha in csv.reader(f, delimiter=";"):
            if not linha:
                continue
            conc, jogo, *dz = map(int, linha)
            if jogo == 1 and atual:
                series.append(atual)
                atual = []
            atual.append((conc, jogo, set(dz)))
    if atual:
        series.append(atual)
    tot_gasto = tot_premio = 0
    for n, serie in enumerate(series, 1):
        feita = serie[0][0]
        conc = alvo or feita
        r = con.execute(f"SELECT {cols} FROM sorteios WHERE concurso=?", (conc,)).fetchone()
        print(f"\n=== Serie {n} - feita para o {feita}, conferida com o {conc} ({len(serie)} jogos) ===")
        if not r:
            print("  Concurso ainda nao esta no banco (atualize pela opcao 10 do menu).")
            continue
        sorteio = set(map(int, r))
        print("  Sorteio:", " ".join(f"{d:02d}" for d in sorted(sorteio)))
        pts = []
        for _, jogo, dz in serie:
            p = len(dz & sorteio)
            pts.append(p)
            print(f"  Jogo {jogo:02d}: {p:2d} pontos" + ("  <-- premiado" if p >= 11 else ""))
        gasto = 3.5 * len(serie)
        premio = sum(premio_fixo.get(p, 0) for p in pts)
        if conc == feita:
            tot_gasto += gasto
            tot_premio += premio
        else:
            print("  (so comparacao: esta serie nao vale premio neste concurso)")
        print(f"  Media {sum(pts)/len(pts):.1f} | {dict(sorted(Counter(pts).items(), reverse=True))}")
        extra = " (14/15 pontos: ver valor oficial)" if max(pts) >= 14 else ""
        print(f"  Gasto R$ {gasto:.2f} | premio estimado R$ {premio:.2f}{extra}")
    print(f"\nTOTAL: gasto R$ {tot_gasto:.2f} | premio estimado R$ {tot_premio:.2f}")
    con.close()


def saldo_jogos():
    """Gasto x premio das series apostadas em um concurso."""
    premio_fixo = {11: 7.0, 12: 14.0, 13: 35.0}  # valores aproximados; 14 e 15 variam
    base = Path(__file__).parent
    arq = base / "resultados" / "agente_jogos.csv"
    if not arq.exists():
        return print("Nenhum jogo salvo ainda.")
    series = []
    with open(arq, encoding="utf-8-sig") as f:
        for linha in csv.reader(f, delimiter=";"):
            if not linha:
                continue
            conc, jogo, *dz = map(int, linha)
            if jogo == 1 or not series:
                series.append([])
            series[-1].append((conc, set(dz)))
    cols = ",".join(f"n{i:02d}" for i in range(1, 16))
    con = sqlite3.connect(base / "data" / "lotofacil.db")
    ultimo = con.execute("SELECT MAX(concurso) FROM sorteios").fetchone()[0]
    t = input(f"Numero do concurso (Enter = ultimo {ultimo}): ").strip()
    conc = int(t) if t.isdigit() else ultimo
    r = con.execute(f"SELECT {cols} FROM sorteios WHERE concurso=?", (conc,)).fetchone()
    con.close()
    if not r:
        return print(f"O concurso {t or conc} nao esta no banco.")
    sorteio = set(map(int, r))
    print(f"\nConcurso {conc}:", " ".join(f"{d:02d}" for d in sorted(sorteio)))
    premios = []
    for n, serie in enumerate(series, 1):
        pts = [len(dz & sorteio) for _, dz in serie]
        premios.append(sum(premio_fixo.get(p, 0) for p in pts))
        print(f"  Serie {n} (feita p/ {serie[0][0]}): melhor {max(pts)} pontos | premio estimado R$ {premios[-1]:.2f}")
    print("\nO que digitar | Apostado    | Premio      | Saldo")
    opcoes = [[n] for n in range(1, len(series) + 1)]
    if len(series) > 1:
        opcoes.append(list(range(1, len(series) + 1)))
    for op in opcoes:
        g = sum(3.5 * len(series[n - 1]) for n in op)
        p = sum(premios[n - 1] for n in op)
        print(f"{' '.join(map(str, op)):13} | R$ {g:8.2f} | R$ {p:8.2f} | R$ {p - g:8.2f}")
    print("Enter         | nao apostou, sem gasto")
    resp = input("\nQuais SERIES voce apostou nele? (ex: 1 ou 1 2 | Enter = nenhuma): ").replace(",", " ").split()
    esc = sorted({int(x) for x in resp if x.isdigit() and 1 <= int(x) <= len(series)})
    if not esc:
        return print("Nenhuma serie marcada, sem gasto neste concurso.")
    gasto = sum(3.5 * len(series[n - 1]) for n in esc)
    premio = sum(premios[n - 1] for n in esc)
    print(f"\nSeries {esc} no concurso {conc}")
    print(f"Apostado:        R$ {gasto:.2f}")
    print(f"Premio estimado: R$ {premio:.2f}")
    print(f"Saldo estimado:  R$ {premio - gasto:.2f}")
    print("(14 e 15 pontos: some o valor oficial. Valores de 11 a 13 sao aproximados.)")


def apagar_serie():
    """Apaga uma unica serie de jogos, com copia de seguranca."""
    arq = Path(__file__).parent / "resultados" / "agente_jogos.csv"
    series = []
    if arq.exists():
        with open(arq, encoding="utf-8-sig") as f:
            for linha in csv.reader(f, delimiter=";"):
                if not linha:
                    continue
                if linha[1] == "1" or not series:
                    series.append([])
                series[-1].append(linha)
    if not series:
        return print("Nenhum jogo salvo.")
    for n, serie in enumerate(series, 1):
        primeiro = " ".join(f"{int(d):02d}" for d in serie[0][2:])
        print(f"  Serie {n}: concurso {serie[0][0]}, {len(serie)} jogos, comeca com {primeiro}")
    t = input("Numero da serie para apagar (Enter cancela): ").strip()
    if not (t.isdigit() and 1 <= int(t) <= len(series)):
        return print("Nada foi apagado.")
    shutil.copy(arq, arq.with_suffix(".bak"))
    del series[int(t) - 1]
    with open(arq, "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f, delimiter=";").writerows(l for s in series for l in s)
    print(f"Serie {t} apagada. Restam {len(series)}. Copia anterior em {arq.with_suffix('.bak').name}")


def main():
    concursos, jogos = carregar()
    if len(jogos) < 100:
        raise SystemExit("Poucos concursos no banco. Atualize o histórico no main.py.")
    todos = None
    while True:
        op = input("\n=== AGENTE SUPERFILTRO ===\n1 Conferir dados\n2 Análise das dezenas\n"
                   "3 Testar os filtros\n4 Montar 10 jogos\n5 Ver / apagar uma serie\n8 Conferir jogos\n10 Saldo (gasto x premio)\n6 Apagar jogos\n7 Copiar jogos\n9 Historico desde o concurso 1\n0 Sair\nOpção: ").strip()
        if op == "0":
            break
        if op in ("3", "4") and todos is None:
            todos = universo()
        if op == "1":
            inventario(concursos, jogos)
        elif op == "2":
            analisar(concursos, jogos)
        elif op == "3":
            testar(jogos, todos)
        elif op == "8":
            conferir_jogos()
        elif op == "10":
            saldo_jogos()
        elif op == "5":
            ver_jogos()
            apagar_serie()
        elif op == "6":
            apagar_jogos()
        elif op == "7":
            copiar_jogos()
        elif op == "9":
            historico_jogos(concursos, jogos)
        elif op == "4":
            montar(concursos, jogos, todos)


if __name__ == "__main__":
    main()
