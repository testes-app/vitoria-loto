import re, sqlite3
PREMIO = {11: 7, 12: 14, 13: 35}
con = sqlite3.connect("data/lotofacil.db")
cols = ",".join(f"n{i:02d}" for i in range(1, 16))
sorteios = {l[0]: {int(x) for x in l[1:]} for l in con.execute(f"SELECT concurso,{cols} FROM sorteios")}
grupos, sem = {}, 0
for conc, dz, custo in con.execute("SELECT concurso, dezenas, custo FROM memoria_jogos"):
    if not conc:
        sem += 1
        continue
    jogo = {int(x) for x in re.findall(r"\d+", str(dz))}
    grupos.setdefault(conc, []).append((jogo, custo or 0))
for conc, jogos in sorted(grupos.items()):
    print(f"\nConcurso {conc}: {len(jogos)} jogos, R$ {sum(c for _, c in jogos):.2f}")
    if conc not in sorteios:
        print("  aguardando resultado")
        continue
    premio = a_conferir = 0
    for i, (j, _) in enumerate(jogos, 1):
        pts = len(j & sorteios[conc])
        print(f"  Jogo {i:02d} ({len(j)} dz): {pts} pontos")
        if pts >= 14 or (len(j) > 15 and pts >= 11):
            a_conferir += 1
        elif len(j) == 15:
            premio += PREMIO.get(pts, 0)
    print(f"  Premio fixo: R$ {premio:.2f}")
    if a_conferir:
        print(f"  {a_conferir} jogo(s): conferir o valor na Caixa")
print(f"\nSem concurso (fora da conta): {sem} jogos")
