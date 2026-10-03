"""
consultar_reis.py
Módulo do TITAN — consulta desempenho dos Reis R11–R15 no banco lotofacil.db.

Uso direto:
    python consultar_reis.py R13
    python consultar_reis.py r13
    python consultar_reis.py 13

O TITAN também importa e chama: consultar_rei("R13")
"""

import sqlite3
import os
import sys

# ── Dezenas fixas de cada Rei ─────────────────────────────────────────────────
REIS = {
    "R11": {1, 2, 5, 7, 8, 10, 11, 13, 14, 17, 18, 20, 22, 24, 25},
    "R12": {1, 3, 4, 6, 7, 9, 11, 12, 15, 16, 18, 20, 21, 23, 25},
    "R13": {2, 4, 5, 6, 8, 10, 12, 13, 14, 16, 19, 21, 22, 23, 24},
    "R14": {1, 3, 5, 7, 9, 10, 11, 14, 15, 17, 19, 20, 22, 24, 25},
    "R15": {2, 3, 4, 6, 8, 9, 12, 13, 16, 17, 18, 21, 23, 24, 25},
}

# Caminho do banco — relativo a este script (vitoria-loto/data/lotofacil.db)
_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(_BASE, "data", "lotofacil.db")


def _normalizar_nome(nome: str) -> str | None:
    """Aceita 'R13', 'r13', '13' e devolve 'R13' ou None."""
    nome = nome.strip().upper().lstrip("R")
    chave = f"R{nome}"
    return chave if chave in REIS else None


def _carregar_sorteios(limit: int = None) -> list[dict]:
    """Lê todos (ou os últimos N) sorteios do banco."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    query = "SELECT concurso, data, n01,n02,n03,n04,n05,n06,n07,n08,n09,n10,n11,n12,n13,n14,n15 FROM sorteios ORDER BY concurso DESC"
    if limit:
        query += f" LIMIT {limit}"
    try:
        if cur.execute(query):
            rows = cur.fetchall()
        else:
            rows = []
    except sqlite3.OperationalError:
        query_fallback = "SELECT concurso, data, bolas FROM sorteios ORDER BY concurso DESC"
        if limit:
            query_fallback += f" LIMIT {limit}"
        cur.execute(query_fallback)
        rows = cur.fetchall()
    conn.close()
    
    sorteios = []
    for r in rows:
        concurso = r[0]
        data = r[1]
        if len(r) > 3:
            dezenas = set(r[2:])
        else:
            bolas_raw = r[2]
            if isinstance(bolas_raw, str):
                dezenas = set(map(int, bolas_raw.replace(',', ' ').split()))
            else:
                dezenas = set(map(int, str(bolas_raw).split()))
        sorteios.append({"concurso": concurso, "data": data, "dezenas": dezenas})
    return sorteios


def _calcular_stats(dezenas_rei: set, sorteios: list[dict]) -> dict:
    """Calcula estatísticas de acertos de um Rei contra os sorteios."""
    acertos_por_concurso = []
    contagem = {11: 0, 12: 0, 13: 0, 14: 0, 15: 0}

    for s in sorteios:
        acertos = len(dezenas_rei & s["dezenas"])
        acertos_por_concurso.append((s["concurso"], s["data"], acertos))
        if acertos >= 11:
            contagem[acertos] += 1

    total = len(acertos_por_concurso)
    if total == 0:
        return {}

    media = sum(a for _, _, a in acertos_por_concurso) / total
    melhor = max(acertos_por_concurso, key=lambda x: x[2])
    ultimo = acertos_por_concurso[0]  # já ordenado DESC
    recentes = acertos_por_concurso[:10]

    return {
        "total_concursos": total,
        "media": round(media, 2),
        "melhor_acertos": melhor[2],
        "melhor_concurso": melhor[0],
        "melhor_data": melhor[1],
        "ultimo_concurso": ultimo[0],
        "ultimo_data": ultimo[1],
        "ultimo_acertos": ultimo[2],
        "contagem": contagem,
        "recentes": recentes,
    }


def consultar_rei(nome: str, ultimos: int = None) -> str:
    """
    Retorna texto pronto para o TITAN falar/exibir.

    Parâmetros:
        nome    — 'R13', 'r13' ou '13'
        ultimos — se informado, analisa apenas os últimos N concursos
    """
    chave = _normalizar_nome(nome)
    if not chave:
        return f"Rei '{nome}' não encontrado. Use R11, R12, R13, R14 ou R15."

    if not os.path.exists(DB_PATH):
        return f"Banco de dados não encontrado em: {DB_PATH}"

    dezenas = REIS[chave]
    sorteios = _carregar_sorteios(limit=ultimos)

    if not sorteios:
        return "Nenhum sorteio encontrado no banco de dados."

    st = _calcular_stats(dezenas, sorteios)
    periodo = f"últimos {ultimos} concursos" if ultimos else f"todos os {st['total_concursos']} concursos"

    # ── Texto para o TITAN falar ──────────────────────────────────────────────
    linhas = [
        f"=== Desempenho do {chave} ===",
        f"Período analisado : {periodo}",
        f"Média de acertos  : {st['media']} por concurso",
        "",
        f"Último concurso   : {st['ultimo_concurso']} ({st['ultimo_data']}) — {st['ultimo_acertos']} acertos",
        f"Melhor resultado  : {st['melhor_acertos']} acertos no concurso {st['melhor_concurso']} ({st['melhor_data']})",
        "",
        "Distribuição de prêmios:",
        f"  15 acertos (Sena)  : {st['contagem'][15]}x",
        f"  14 acertos (Quina) : {st['contagem'][14]}x",
        f"  13 acertos (Quadra): {st['contagem'][13]}x",
        f"  12 acertos         : {st['contagem'][12]}x",
        f"  11 acertos         : {st['contagem'][11]}x",
        "",
        "Últimos 10 concursos:",
    ]

    for concurso, data, acertos in st["recentes"]:
        barra = "█" * (acertos - 10) if acertos >= 11 else "·"
        premio = ""
        if acertos == 15:
            premio = " 🏆 SENA"
        elif acertos == 14:
            premio = " ★ quina"
        elif acertos == 13:
            premio = " ◆ quadra"
        linhas.append(f"  {concurso} ({data}): {acertos} acertos {barra}{premio}")

    return "\n".join(linhas)


def frase_para_voz(nome: str) -> str:
    """
    Versão curta e natural para o TITAN falar em voz alta.
    Sem símbolos — só texto limpo.
    """
    chave = _normalizar_nome(nome)
    if not chave:
        return f"Rei {nome} não encontrado."

    if not os.path.exists(DB_PATH):
        return "Banco de dados não encontrado."

    sorteios = _carregar_sorteios(limit=20)
    if not sorteios:
        return "Sem dados no banco."

    st = _calcular_stats(REIS[chave], sorteios)

    return (
        f"{chave}: nos últimos {st['total_concursos']} concursos analisados, "
        f"média de {st['media']} acertos. "
        f"Último concurso, {st['ultimo_acertos']} acertos. "
        f"Melhor resultado foi {st['melhor_acertos']} acertos "
        f"no concurso {st['melhor_concurso']}."
    )


# ── Execução direta (teste / linha de comando) ────────────────────────────────
if __name__ == "__main__":
    # Garante suporte a UTF-8 no terminal Windows para os emojis
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding='utf-8')
        except AttributeError:
            pass
            
    if len(sys.argv) < 2:
        print("Uso: python consultar_reis.py R13 [ultimos_N]")
        print("Exemplo: python consultar_reis.py R13 50")
        sys.exit(1)

    rei_arg = sys.argv[1]
    ultimos_arg = int(sys.argv[2]) if len(sys.argv) > 2 else None

    print(consultar_rei(rei_arg, ultimos=ultimos_arg))
    print()
    print("[ Frase de voz ]")
    print(frase_para_voz(rei_arg))
