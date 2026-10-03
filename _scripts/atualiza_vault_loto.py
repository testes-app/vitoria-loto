"""
atualiza_vault_loto.py
======================
Lê o banco SQLite do Lotofácil, analisa os Reis (R11–R15)
e grava/atualiza uma nota Markdown no vault Obsidian.

Coloca este arquivo em:
  VITORIA_LOTO/_scripts/atualiza_vault_loto.py

Execute:
  python _scripts/atualiza_vault_loto.py
"""

import sys
import sqlite3
from pathlib import Path
from datetime import datetime

# Garante suporte a UTF-8 no terminal Windows para os emojis
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError:
        pass # Para versões muito antigas de Python 3

# ══════════════════════════════════════════════════════════
#  CONFIGURAÇÃO — Caminhos automáticos baseados na localização do script
# ══════════════════════════════════════════════════════════

# Consideramos que o script está em VITORIA_LOTO/_scripts/
# Então o Vault é o diretório pai do diretório onde o script está.
BASE_DIR     = Path(__file__).resolve().parent.parent
VAULT        = BASE_DIR / "obsidian"
DB_PATH      = BASE_DIR / "data" / "lotofacil.db"
NOTA_SAIDA   = VAULT / "04. Auditorias" / "Auditor-Supremo-Auto.md"

# Quantos concursos recentes analisar
JANELA       = 30

# ── Definição dos Reis (R11–R15) ──────────────────────────
REIS = {
    "R11": [1, 2, 5, 7, 8, 10, 11, 13, 14, 17, 18, 20, 22, 24, 25],
    "R12": [1, 3, 4, 6, 7, 9,  11, 12, 15, 16, 18, 20, 21, 23, 25],
    "R13": [2, 4, 5, 6, 8, 10, 12, 13, 14, 16, 19, 21, 22, 23, 24],
    "R14": [1, 3, 5, 7, 9, 10, 11, 14, 15, 17, 19, 20, 22, 24, 25],
    "R15": [2, 3, 4, 6, 8,  9, 12, 13, 16, 17, 18, 21, 23, 24, 25],
}

# ══════════════════════════════════════════════════════════
#  FUNÇÕES
# ══════════════════════════════════════════════════════════

def carregar_sorteios(db: Path, janela: int) -> list[dict]:
    """Retorna os últimos N sorteios do banco SQLite."""
    if not db.exists():
        print(f"❌ Banco não encontrado em: {db}")
        return []
        
    conn = sqlite3.connect(db)
    cur  = conn.cursor()

    # Ajustado para o esquema do banco real: n01, n02, ..., n15
    try:
        cur.execute("""
            SELECT concurso, data, n01, n02, n03, n04, n05, n06, n07, n08, n09, n10, n11, n12, n13, n14, n15
            FROM sorteios
            ORDER BY concurso DESC
            LIMIT ?
        """, (janela,))
        rows = cur.fetchall()
    except sqlite3.OperationalError:
        # Fallback para o formato do script original caso o banco seja diferente
        try:
            cur.execute("""
                SELECT concurso, data, bolas
                FROM sorteios
                ORDER BY concurso DESC
                LIMIT ?
            """, (janela,))
            rows = cur.fetchall()
        except sqlite3.OperationalError as e:
            print(f"❌ Erro ao acessar a tabela 'sorteios': {e}")
            conn.close()
            return []
    
    conn.close()

    sorteios = []
    for row in rows:
        concurso = row[0]
        data = row[1]
        
        # Se tiver 17 colunas, as bolas são de row[2] em diante (n01-n15)
        if len(row) > 3:
            bolas = set(row[2:])
        else:
            # Caso o banco use a coluna 'bolas' como string
            bolas_raw = row[2]
            if isinstance(bolas_raw, str):
                bolas = set(map(int, bolas_raw.replace(',', ' ').split()))
            else:
                bolas = set(map(int, str(bolas_raw).split()))
                
        sorteios.append({"concurso": concurso, "data": data, "bolas": bolas})

    return sorted(sorteios, key=lambda x: x["concurso"])


def analisar_rei(nome: str, dezenas: list[int], sorteios: list[dict]) -> dict:
    """Calcula acertos de um Rei em cada sorteio."""
    resultados = []
    for s in sorteios:
        acertos = len(set(dezenas) & s["bolas"])
        resultados.append({
            "concurso": s["concurso"],
            "data":     s["data"],
            "acertos":  acertos,
        })

    acertos_lista = [r["acertos"] for r in resultados]
    if not acertos_lista:
        return {}
        
    return {
        "nome":       nome,
        "dezenas":    dezenas,
        "resultados": resultados,
        "media":      sum(acertos_lista) / len(acertos_lista),
        "max":        max(acertos_lista),
        "min":        min(acertos_lista),
        "dist":       {n: acertos_lista.count(n) for n in sorted(set(acertos_lista))},
        "ultimos5":   resultados[-5:],
    }


def tabela_distribuicao(dist: dict) -> str:
    """Formata distribuição de acertos como tabela Markdown."""
    linhas = ["| Acertos | Freq. |", "|---------|-------|"]
    for k, v in sorted(dist.items(), reverse=True):
        linhas.append(f"| {k:^7} | {v:^5} |")
    return "\n".join(linhas)


def linha_ultimos(ultimos: list[dict]) -> str:
    """Formata os últimos 5 sorteios como tabela."""
    linhas = ["| Concurso | Data | Acertos |", "|----------|------|---------|"]
    for r in reversed(ultimos):
        linhas.append(f"| {r['concurso']} | {r['data']} | {r['acertos']} |")
    return "\n".join(linhas)


def gerar_nota(analises: list[dict], janela: int) -> str:
    """Monta o conteúdo Markdown completo da nota."""
    agora = datetime.now().strftime("%Y-%m-%d %H:%M")

    linhas = [
        "---",
        "tags: [auditoria, reis, auto-gerado]",
        f"atualizado: {agora}",
        f"janela: {janela} concursos",
        "---",
        "",
        "# 🔍 Auditor Supremo — Auto",
        "",
        f"> Gerado automaticamente em **{agora}**  ",
        f"> Análise dos últimos **{janela} concursos**",
        "",
        "---",
    ]

    # Tabela resumo geral
    linhas += [
        "",
        "## 📊 Resumo Geral",
        "",
        "| Rei | Média | Máx | Mín |",
        "|-----|-------|-----|-----|",
    ]
    for a in analises:
        if not a: continue
        linhas.append(f"| {a['nome']} | {a['media']:.2f} | {a['max']} | {a['min']} |")

    # Detalhes por Rei
    for a in analises:
        if not a: continue
        dezenas_fmt = " · ".join(f"{d:02d}" for d in sorted(a["dezenas"]))
        linhas += [
            "",
            f"---",
            "",
            f"## 👑 {a['nome']}",
            "",
            f"**Dezenas:** `{dezenas_fmt}`",
            "",
            "### Distribuição de Acertos",
            "",
            tabela_distribuicao(a["dist"]),
            "",
            "### Últimos 5 Concursos",
            "",
            linha_ultimos(a["ultimos5"]),
        ]

    linhas += ["", "---", "", f"*Script: `_scripts/{Path(__file__).name}`*"]
    return "\n".join(linhas)


# ══════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════

def main():
    print(f"📂 Vault : {VAULT}")
    print(f"🗄️  Banco : {DB_PATH}")
    print(f"📋 Nota  : {NOTA_SAIDA}")
    print()

    if not DB_PATH.exists():
        print("❌ Banco de dados não encontrado.")
        print(f"   Esperado em: {DB_PATH}")
        return

    print(f"📥 Carregando últimos {JANELA} sorteios...")
    sorteios = carregar_sorteios(DB_PATH, JANELA)
    
    if not sorteios:
        print("❌ Nenhum sorteio encontrado no banco.")
        return
        
    print(f"   ✔ {len(sorteios)} sorteios carregados "
          f"(concurso {sorteios[0]['concurso']} → {sorteios[-1]['concurso']})")

    print("\n🔎 Analisando Reis...")
    analises = []
    for nome, dezenas in REIS.items():
        a = analisar_rei(nome, dezenas, sorteios)
        if a:
            analises.append(a)
            print(f"   {nome}: média {a['media']:.2f}  máx {a['max']}  mín {a['min']}")

    if not analises:
        print("❌ Nenhuma análise pôde ser realizada.")
        return

    print("\n✍️  Gerando nota Markdown...")
    conteudo = gerar_nota(analises, JANELA)

    NOTA_SAIDA.parent.mkdir(parents=True, exist_ok=True)
    NOTA_SAIDA.write_text(conteudo, encoding="utf-8")
    print(f"   ✔ Nota gravada em: {NOTA_SAIDA.name}")

    print("\n✅ Concluído! Abra o Obsidian para ver a nota atualizada.")


if __name__ == "__main__":
    main()
