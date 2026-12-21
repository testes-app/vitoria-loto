import csv, sqlite3
cols = ",".join(f"n{i:02d}" for i in range(1, 16))
con = sqlite3.connect("data/lotofacil.db")
with open("resultados/agente_jogos.csv", encoding="utf-8-sig") as f:
    for linha in csv.reader(f, delimiter=";"):
        conc, jogo, *dezenas = map(int, linha)
        r = con.execute(f"SELECT {cols} FROM sorteios WHERE concurso=?", (conc,)).fetchone()
        if not r:
            print(f"Concurso {conc} ainda não está no banco. Atualize no main.py.")
            break
        pts = len(set(dezenas) & set(map(int, r)))
        print(f"Jogo {jogo:02d}: {pts} pontos" + ("  <-- premiado" if pts >= 11 else ""))
