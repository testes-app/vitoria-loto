import csv, sqlite3
from collections import Counter

PREMIO = {11: 7.0, 12: 14.0, 13: 35.0}  # valores fixos aproximados; 14 e 15 variam
cols = ",".join(f"n{i:02d}" for i in range(1, 16))
con = sqlite3.connect("data/lotofacil.db")
series, atual = [], []
with open("resultados/agente_jogos.csv", encoding="utf-8-sig") as f:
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
    conc = serie[0][0]
    r = con.execute(f"SELECT {cols} FROM sorteios WHERE concurso=?", (conc,)).fetchone()
    print(f"\n=== Serie {n} - concurso {conc} ({len(serie)} jogos) ===")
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
    premio = sum(PREMIO.get(p, 0) for p in pts)
    tot_gasto += gasto
    tot_premio += premio
    print(f"  Media {sum(pts)/len(pts):.1f} | distribuicao {dict(sorted(Counter(pts).items(), reverse=True))}")
    extra = " (14/15 pontos: ver valor oficial)" if max(pts) >= 14 else ""
    print(f"  Gasto R$ {gasto:.2f} | premio estimado R$ {premio:.2f}{extra}")
print(f"\nTOTAL: gasto R$ {tot_gasto:.2f} | premio estimado R$ {tot_premio:.2f}")
