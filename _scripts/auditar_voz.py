"""
auditar_voz.py
Módulo do TITAN — audita um jogo falado por voz contra o protocolo do Auditor Supremo.

Fluxo:
  1. Usuário fala: "auditar jogo 1 3 5 7 8 10 11 13 14 17 18 20 22 24 25"
  2. TITAN extrai as dezenas do texto reconhecido
  3. Confirma em voz alta: "Entendi: 01 02 03... Confirma?"
  4. Usuário fala: "sim" / "confirma" / "não" / "cancela"
  5. Se confirmado: roda auditoria e fala o resultado
  6. Grava no Obsidian (mesmo formato do auditor_supremo.py)

Uso direto (teste):
    python auditar_voz.py "1 3 5 7 8 10 11 13 14 17 18 20 22 24 25"
"""

import sqlite3
import os
import sys
import re
from datetime import datetime

# ── Caminhos ──────────────────────────────────────────────────────────────────
_BASE        = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH      = os.path.join(_BASE, "data", "lotofacil.db")
VAULT_PATH   = __import__("os").environ.get("VITORIA_VAULT", str(__import__("pathlib").Path(__file__).resolve().parents[1].parent / "VITORIA_LOTO"))
OBSIDIAN_MD  = os.path.join(VAULT_PATH, "vitoria", "wiki", "analises", "Auditor-Supremo.md")

# ── Palavras por extenso → número (STT às vezes transcreve assim) ─────────────
_PALAVRAS = {
    "um": 1, "uma": 1, "dois": 2, "duas": 2, "três": 3, "tres": 3,
    "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "oito": 8, "nove": 9,
    "dez": 10, "onze": 11, "doze": 12, "treze": 13, "quatorze": 14,
    "catorze": 14, "quinze": 15, "dezesseis": 16, "dezessete": 17,
    "dezoito": 18, "dezenove": 19, "vinte": 20,
    "vinte e um": 21, "vinte e uma": 21, "vinte e dois": 22, "vinte e duas": 22,
    "vinte e três": 23, "vinte e tres": 23, "vinte e quatro": 24,
    "vinte e cinco": 25,
}


# ══════════════════════════════════════════════════════════════════════════════
# 1. EXTRAÇÃO DE DEZENAS DO TEXTO DE VOZ
# ══════════════════════════════════════════════════════════════════════════════

def extrair_dezenas(texto: str) -> list[int]:
    """
    Extrai até 15 números válidos (1–25) de um texto transcrito pelo STT.
    Aceita dígitos e palavras por extenso.
    Retorna lista ordenada, sem duplicatas.
    """
    texto = texto.lower().strip()

    # Remover palavras de ativação do comando
    for gatilho in ["auditar jogo", "auditar", "jogo"]:
        texto = texto.replace(gatilho, " ")

    numeros = []

    # Primeiro: tentar palavras compostas ("vinte e cinco")
    for palavra, valor in sorted(_PALAVRAS.items(), key=lambda x: -len(x[0])):
        if palavra in texto:
            if valor not in numeros:
                numeros.append(valor)
            texto = texto.replace(palavra, " ")

    # Depois: capturar dígitos restantes
    for token in re.findall(r"\b\d+\b", texto):
        valor = int(token)
        if 1 <= valor <= 25 and valor not in numeros:
            numeros.append(valor)

    return sorted(numeros)


def frase_confirmacao(dezenas: list[int]) -> str:
    """Gera frase natural para o TITAN confirmar o que entendeu."""
    if not dezenas:
        return "Não entendi nenhuma dezena. Pode repetir?"

    formatadas = " - ".join(f"{d:02d}" for d in dezenas)
    n = len(dezenas)

    if n == 15:
        return f"Entendi {n} dezenas: {formatadas}. Confirma?"
    elif n < 15:
        return f"Entendi apenas {n} dezenas: {formatadas}. Faltaram {15 - n}. Repete o jogo completo?"
    else:
        return f"Entendi {n} dezenas, mas a Lotofácil usa 15. As dezenas foram: {formatadas}. Confirma?"


# ══════════════════════════════════════════════════════════════════════════════
# 2. LÓGICA DE AUDITORIA (protocolo Auditor Supremo)
# ══════════════════════════════════════════════════════════════════════════════

def _ultimo_sorteio() -> tuple[int, list[int]] | tuple[None, None]:
    """Retorna (concurso, [dezenas]) do último sorteio no banco."""
    if not os.path.exists(DB_PATH):
        return None, None
    conn = sqlite3.connect(DB_PATH)
    cur  = conn.cursor()
    cur.execute(
        "SELECT concurso, n01,n02,n03,n04,n05,n06,n07,n08,n09,n10,n11,n12,n13,n14,n15 "
        "FROM sorteios ORDER BY concurso DESC LIMIT 1"
    )
    row = cur.fetchone()
    conn.close()
    if not row:
        return None, None
    return row[0], list(row[1:])


def _paridade(dezenas: list[int]) -> tuple[int, int]:
    """Retorna (pares, ímpares)."""
    pares   = sum(1 for d in dezenas if d % 2 == 0)
    impares = len(dezenas) - pares
    return pares, impares


def auditar(dezenas: list[int]) -> dict:
    """
    Executa os 6 critérios do protocolo Auditor Supremo.
    Retorna dict com resultado completo.
    """
    concurso_ref, sorteio_ref = _ultimo_sorteio()
    if sorteio_ref is None:
        return {"erro": "Banco de dados não encontrado ou sem sorteios."}

    set_jogo    = set(dezenas)
    set_sorteio = set(sorteio_ref)

    repetidas = sorted(set_jogo & set_sorteio)
    novas     = sorted(set_jogo - set_sorteio)

    rep_p, rep_i  = _paridade(repetidas)
    nov_p, nov_i  = _paridade(novas)
    tem_swap      = bool({14, 16} & set_jogo)

    criterios = [
        {
            "num": 1,
            "descricao": "15 dezenas?",
            "apurado": f"{len(dezenas)} dezenas",
            "ok": len(dezenas) == 15,
        },
        {
            "num": 2,
            "descricao": "9 repetidas?",
            "apurado": f"{len(repetidas)} -> {' - '.join(f'{d:02d}' for d in repetidas)}",
            "ok": len(repetidas) == 9,
        },
        {
            "num": 3,
            "descricao": "Paridade rep 5P/4I?",
            "apurado": f"{rep_p}P / {rep_i}I",
            "ok": rep_p == 5 and rep_i == 4,
        },
        {
            "num": 4,
            "descricao": "6 novas?",
            "apurado": f"{len(novas)} -> {' - '.join(f'{d:02d}' for d in novas)}",
            "ok": len(novas) == 6,
        },
        {
            "num": 5,
            "descricao": "Paridade novas 3P/3I?",
            "apurado": f"{nov_p}P / {nov_i}I",
            "ok": nov_p == 3 and nov_i == 3,
        },
        {
            "num": 6,
            "descricao": "Swap (14 ou 16)?",
            "apurado": "Sim" if tem_swap else "Não",
            "ok": tem_swap,
        },
    ]

    aprovado      = all(c["ok"] for c in criterios)
    falhas        = [c for c in criterios if not c["ok"]]

    return {
        "aprovado":      aprovado,
        "concurso_ref":  concurso_ref,
        "dezenas":       dezenas,
        "criterios":     criterios,
        "falhas":        falhas,
        "repetidas":     repetidas,
        "novas":         novas,
    }


# ══════════════════════════════════════════════════════════════════════════════
# 3. FORMATAÇÃO DE SAÍDA
# ══════════════════════════════════════════════════════════════════════════════

def frase_resultado_voz(resultado: dict) -> str:
    """Frase curta e natural para o TITAN falar em voz alta."""
    if "erro" in resultado:
        return resultado["erro"]

    if resultado["aprovado"]:
        return (
            f"Jogo APROVADO pelo Auditor Supremo! "
            f"Todos os 6 critérios passaram. "
            f"Referência: concurso {resultado['concurso_ref']}."
        )
    else:
        nomes = ", ".join(
            f"critério {f['num']}" for f in resultado["falhas"]
        )
        return (
            f"Jogo REPROVADO. "
            f"{len(resultado['falhas'])} critério{'s' if len(resultado['falhas']) > 1 else ''} falharam: {nomes}. "
            f"Referência: concurso {resultado['concurso_ref']}."
        )


def formatar_markdown(resultado: dict) -> str:
    """Gera bloco markdown no formato do Auditor Supremo para gravar no Obsidian."""
    if "erro" in resultado:
        return f"\n> ERRO: {resultado['erro']}\n"

    agora     = datetime.now().strftime("%Y-%m-%d %H:%M")
    jogo_fmt  = " - ".join(f"{d:02d}" for d in sorted(resultado["dezenas"]))
    status    = "APROVADO" if resultado["aprovado"] else "REPROVADO"

    linhas = [
        f"\n---\n",
        f"### Auditoria {agora} | Ref: concurso {resultado['concurso_ref']} | Via voz",
        f"**Jogo:** {jogo_fmt}",
        f"**Resultado:** {status}",
        "| # | Critério | Apurado | Status |",
        "|---|----------|---------|--------|",
    ]

    for c in resultado["criterios"]:
        st = "OK" if c["ok"] else "FALHOU"
        linhas.append(f"| {c['num']} | {c['descricao']} | {c['apurado']} | {st} |")

    return "\n".join(linhas) + "\n"


def gravar_obsidian(resultado: dict) -> bool:
    """Anexa o resultado na nota Auditor-Supremo.md do Obsidian."""
    if not os.path.exists(OBSIDIAN_MD):
        return False
    try:
        bloco = formatar_markdown(resultado)
        with open(OBSIDIAN_MD, "a", encoding="utf-8") as f:
            f.write(bloco)
        return True
    except Exception:
        return False


def formatar_terminal(resultado: dict) -> str:
    """Saída completa para o terminal do TITAN."""
    if "erro" in resultado:
        return f"ERRO: {resultado['erro']}"

    status = "✅ APROVADO" if resultado["aprovado"] else "❌ REPROVADO"
    jogo   = " - ".join(f"{d:02d}" for d in sorted(resultado["dezenas"]))

    linhas = [
        f"=== Auditor Supremo | Concurso ref: {resultado['concurso_ref']} ===",
        f"Jogo  : {jogo}",
        f"Status: {status}",
        "",
        f"{'#':<3} {'Critério':<25} {'Apurado':<45} {'Status'}",
        "-" * 85,
    ]
    for c in resultado["criterios"]:
        st = "OK" if c["ok"] else "FALHOU"
        linhas.append(f"{c['num']:<3} {c['descricao']:<25} {c['apurado']:<45} {st}")

    if resultado["falhas"]:
        linhas.append("")
        linhas.append("Falhas:")
        for f in resultado["falhas"]:
            linhas.append(f"  • {f['descricao']} — obtido: {f['apurado']}")

    return "\n".join(linhas)


# ══════════════════════════════════════════════════════════════════════════════
# 4. DETECÇÃO DE COMANDO (para usar no titan.py)
# ══════════════════════════════════════════════════════════════════════════════

_GATILHOS = re.compile(
    r"\b(auditar\s+jogo|auditar\s+esse\s+jogo|conferir\s+jogo|verificar\s+jogo)\b",
    re.IGNORECASE,
)

def detectar_comando_auditoria(texto: str) -> bool:
    """Retorna True se o texto contém um comando de auditoria por voz."""
    return bool(_GATILHOS.search(texto))


# ══════════════════════════════════════════════════════════════════════════════
# 5. EXECUÇÃO DIRETA (teste sem TITAN)
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python auditar_voz.py \"1 3 5 7 8 10 11 13 14 17 18 20 22 24 25\"")
        sys.exit(1)

    texto_teste = " ".join(sys.argv[1:])
    print(f"Texto recebido: '{texto_teste}'")

    dezenas = extrair_dezenas(texto_teste)
    print(f"\n{frase_confirmacao(dezenas)}")

    if len(dezenas) == 15:
        resultado = auditar(dezenas)
        print()
        print(formatar_terminal(resultado))
        print()
        print("[ Frase de voz ]")
        print(frase_resultado_voz(resultado))

        gravou = gravar_obsidian(resultado)
        print(f"\nObsidian: {'gravado' if gravou else 'não gravado (verifique o caminho)'}")
