#!/usr/bin/env python3
"""
atraso_reis.py - Ranking de atraso dos Reis (17/18/19/20 DZ x R15..R11)
Uso: python atraso_reis.py [--min 14] [--arquivo painel.txt] [--main main.py] [--semcor]
Tambem usado pela opcao 105 do menu (parsear, analisar, mostrar).
"""
import argparse
import csv
import os
import re
import subprocess
import sys

DZS = [17, 18, 19, 20]
REIS = [15, 14, 13, 12, 11]
COLUNAS = [(dz, r) for dz in DZS for r in REIS]

CORES = {17: "\x1b[96m", 18: "\x1b[92m", 19: "\x1b[93m", 20: "\x1b[91m"}
RESET = "\x1b[0m"

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
LINHA = re.compile(r"^\W*(\d{4})\b(.*)$")
PTS = re.compile(r"(\d{1,2})\s*pts", re.IGNORECASE)

USAR_COR = True


def obter_texto(args):
    if args.arquivo:
        with open(args.arquivo, encoding="utf-8", errors="replace") as f:
            return f.read()
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    entrada = f"{args.opcao}\n\n0\n\n\n"
    try:
        res = subprocess.run(
            [sys.executable, args.main], input=entrada, capture_output=True,
            text=True, encoding="utf-8", errors="replace", timeout=args.timeout, env=env,
        )
        return (res.stdout or "") + "\n" + (res.stderr or "")
    except subprocess.TimeoutExpired as e:
        return e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")


def parsear(texto):
    linhas = []
    for bruta in ANSI.sub("", texto).splitlines():
        m = LINHA.match(bruta.strip())
        if not m:
            continue
        pts = [int(x) for x in PTS.findall(m.group(2))]
        if len(pts) == len(COLUNAS):
            linhas.append((int(m.group(1)), pts))
    return linhas


def analisar(linhas, minimo):
    n = len(linhas)
    res = []
    for i, (dz, r) in enumerate(COLUNAS):
        serie = [(conc, pts[i]) for conc, pts in linhas]
        atraso, ultimo = n, None
        for k, (conc, p) in enumerate(serie):
            if p >= minimo:
                atraso, ultimo = k, conc
                break
        valores = [p for _, p in serie]
        hits = sum(1 for p in valores if p >= minimo)
        interv = (n / hits) if hits else None
        ratio = (atraso / interv) if interv else None
        res.append({
            "dz": dz, "rei": f"{dz}DZ R{r}", "atraso": atraso, "ultimo": ultimo,
            "maior": max(valores), "media": sum(valores) / n, "hits": hits,
            "interv": interv, "ratio": ratio, "nunca": ultimo is None,
        })
    res.sort(key=lambda x: (-x["atraso"], x["media"]))
    return res


def mostrar(res, linhas, minimo):
    print(f"\nRANKING DE ATRASO DOS REIS - concursos {linhas[-1][0]} a {linhas[0][0]} ({len(linhas)} sorteios)")
    print(f"Criterio: concursos desde o ultimo resultado >= {minimo} pts (0 = acertou no ultimo)\n")
    cab = f"{'#':>2}  {'Rei':<9} {'Atraso':>7}  {'Ultimo':>7}  {'Hits':>4}  {'Interv':>6}  {'VsNorm':>6}  {'Maior':>5}  {'Media':>5}"
    print(cab)
    print("-" * len(cab))
    for pos, x in enumerate(res, 1):
        atraso = f"+{x['atraso']}" if x["nunca"] else str(x["atraso"])
        ultimo = "-" if x["ultimo"] is None else str(x["ultimo"])
        interv = f"{x['interv']:.1f}" if x["interv"] else "-"
        ratio = f"{x['ratio']:.1f}x" if x["ratio"] is not None else "-"
        linha = (f"{pos:>2}  {x['rei']:<9} {atraso:>7}  {ultimo:>7}  {x['hits']:>4}  "
                 f"{interv:>6}  {ratio:>6}  {x['maior']:>5}  {x['media']:>5.1f}")
        print((CORES[x["dz"]] + linha + RESET) if USAR_COR else linha)
    print("\nCores: 17DZ ciano | 18DZ verde | 19DZ amarelo | 20DZ vermelho")
    print("Atraso '+N' = nunca atingiu o criterio na janela.")
    print("Interv = a cada quantos concursos o rei costuma atingir o criterio (janela / hits).")
    print("VsNorm = atraso atual / Interv (acima de 1.0x = mais atrasado que o normal dele).")
    print("Atraso nao preve o proximo sorteio: cada concurso e independente.")


def main():
    global USAR_COR
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=int, default=13, dest="min")
    ap.add_argument("--arquivo")
    ap.add_argument("--main", default="main.py")
    ap.add_argument("--opcao", default="80")
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--semcor", action="store_true")
    args = ap.parse_args()
    USAR_COR = not args.semcor

    linhas = parsear(obter_texto(args))
    if not linhas:
        print("Nao consegui ler o painel. Salve a saida da opcao 80 em painel.txt e rode:")
        print("  python atraso_reis.py --arquivo painel.txt")
        sys.exit(1)

    res = analisar(linhas, args.min)
    mostrar(res, linhas, args.min)

    with open("atraso_reis.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["pos", "rei", "atraso", "ultimo_concurso", "hits", "intervalo_medio", "atraso_vs_normal", "maior_pts", "media_pts"])
        for pos, x in enumerate(res, 1):
            w.writerow([pos, x["rei"], x["atraso"], x["ultimo"] or "", x["hits"],
                        f"{x['interv']:.2f}" if x["interv"] else "",
                        f"{x['ratio']:.2f}" if x["ratio"] is not None else "",
                        x["maior"], f"{x['media']:.2f}"])
    print("CSV salvo em atraso_reis.csv")


if __name__ == "__main__":
    main()
