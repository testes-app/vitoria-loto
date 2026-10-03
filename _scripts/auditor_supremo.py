"""
auditor_supremo.py
==================
Valida um jogo Lotofácil contra o protocolo do Auditor Supremo
e anexa o resultado ao Registro de Auditoria no vault Obsidian.

USO:
  Último concurso do banco (automático):
    python _scripts\auditor_supremo.py --ultimo

  Concurso específico:
    python _scripts\auditor_supremo.py --concurso 3678

  Jogo manual (15 dezenas):
    python _scripts\auditor_supremo.py 1 3 5 7 8 10 11 13 14 17 18 20 22 24 25
"""

import sys
import sqlite3
import argparse
from pathlib import Path
from datetime import datetime

# ══════════════════════════════════════════════════════════
#  CAMINHOS — detecta automaticamente pelo Desktop
# ══════════════════════════════════════════════════════════

def encontrar_pasta(nome: str) -> Path:
    desktop = Path.home() / "Desktop"
    pasta   = desktop / nome
    if pasta.exists():
        return pasta
    # Fallback para o caso de o nome ser diferente (case sensitivity ou traço vs espaço)
    for p in desktop.iterdir():
        if p.is_dir() and p.name.lower().replace('-', ' ').replace('_', ' ') == nome.lower().replace('-', ' ').replace('_', ' '):
            return p
            
    raise FileNotFoundError(f"Pasta '{nome}' não encontrada no Desktop: {desktop}")

try:
    DB_PATH   = encontrar_pasta("vitoria-loto") / "data" / "lotofacil.db"
    NOTA_PATH = encontrar_pasta("VITORIA_LOTO") / "vitoria" / "wiki" / "analises" / "Auditor-Supremo.md"
except FileNotFoundError as e:
    print(f"ERRO de configuração: {e}")
    # Se falhar, tenta usar caminhos relativos ao script como último recurso
    SCRIPT_DIR = Path(__file__).resolve().parent
    ROOT_DIR   = SCRIPT_DIR.parent
    DESKTOP    = ROOT_DIR.parent
    DB_PATH    = ROOT_DIR / "data" / "lotofacil.db"
    NOTA_PATH  = DESKTOP / "VITORIA_LOTO" / "vitoria" / "wiki" / "analises" / "Auditor-Supremo.md"

PARES = {2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24}

# Garante suporte a UTF-8 no terminal Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError:
        pass

# ══════════════════════════════════════════════════════════
#  LEITURA DO BANCO
# ══════════════════════════════════════════════════════════

def carregar_sorteio(concurso: int = None) -> tuple[int, set[int]]:
    conn = sqlite3.connect(DB_PATH)
    cur  = conn.cursor()
    if concurso:
        cur.execute("""
            SELECT concurso, n01,n02,n03,n04,n05,n06,n07,n08,
                   n09,n10,n11,n12,n13,n14,n15
            FROM sorteios WHERE concurso = ?
        """, (concurso,))
    else:
        cur.execute("""
            SELECT concurso, n01,n02,n03,n04,n05,n06,n07,n08,
                   n09,n10,n11,n12,n13,n14,n15
            FROM sorteios ORDER BY concurso DESC LIMIT 1
        """)
    row = cur.fetchone()
    conn.close()
    if not row:
        raise ValueError(f"Concurso {concurso} não encontrado no banco.")
    return row[0], set(row[1:])

# ══════════════════════════════════════════════════════════
#  AUDITORIA
# ══════════════════════════════════════════════════════════

def paridade(dezenas: set[int]) -> tuple[int, int]:
    p = sum(1 for d in dezenas if d in PARES)
    return p, len(dezenas) - p

def auditar(jogo: set[int], anterior: set[int]) -> dict:
    repetidas = jogo & anterior
    novas     = jogo - anterior
    p_rep, i_rep = paridade(repetidas)
    p_nov, i_nov = paridade(novas)
    swap         = bool(jogo & {14, 16})

    checks = {
        "O jogo possui exatamente 15 dezenas" : len(jogo) == 15,
        "Foram selecionadas 9 repetidas"       : len(repetidas) == 9,
        "A paridade das repetidas é 5P/4I"     : (p_rep == 5 and i_rep == 4),
        "Foram selecionadas 6 novas"           : len(novas) == 6,
        "A paridade das novas é 3P/3I"         : (p_nov == 3 and i_nov == 3),
        "A dezena de swap (14 ou 16) acionada" : swap,
    }

    return {
        "jogo": sorted(list(jogo)), "repetidas": sorted(list(repetidas)), "novas": sorted(list(novas)),
        "p_rep": p_rep, "i_rep": i_rep, "p_nov": p_nov, "i_nov": i_nov,
        "swap": swap, "checks": checks, "aprovado": all(checks.values()),
    }

# ══════════════════════════════════════════════════════════
#  FORMATACAO MARKDOWN
# ══════════════════════════════════════════════════════════

def gerar_bloco(resultado: dict, concurso_ref: int) -> str:
    agora   = datetime.now().strftime("%Y-%m-%d %H:%M")
    c       = resultado["checks"]
    ok      = lambda v: "OK" if v else "FALHOU"
    dezenas = " - ".join(f"{d:02d}" for d in resultado["jogo"])
    rep_fmt = " - ".join(f"{d:02d}" for d in resultado["repetidas"])
    nov_fmt = " - ".join(f"{d:02d}" for d in resultado["novas"])
    status  = "APROVADO" if resultado["aprovado"] else "REPROVADO"

    return f"""
---

### Auditoria {agora} | Ref: concurso {concurso_ref}

**Jogo:** {dezenas}
**Resultado:** {status}

| # | Critério | Apurado | Status |
|---|----------|---------|--------|
| 1 | 15 dezenas? | {len(resultado['jogo'])} dezenas | {ok(c['O jogo possui exatamente 15 dezenas'])} |
| 2 | 9 repetidas? | {len(resultado['repetidas'])} -> {rep_fmt} | {ok(c['Foram selecionadas 9 repetidas'])} |
| 3 | Paridade rep 5P/4I? | {resultado['p_rep']}P / {resultado['i_rep']}I | {ok(c['A paridade das repetidas é 5P/4I'])} |
| 4 | 6 novas? | {len(resultado['novas'])} -> {nov_fmt} | {ok(c['Foram selecionadas 6 novas'])} |
| 5 | Paridade novas 3P/3I? | {resultado['p_nov']}P / {resultado['i_nov']}I | {ok(c['A paridade das novas é 3P/3I'])} |
| 6 | Swap (14 ou 16)? | {'Sim' if resultado['swap'] else 'Não'} | {ok(c['A dezena de swap (14 ou 16) acionada'])} |
"""

def anexar_na_nota(bloco: str):
    if not NOTA_PATH.exists():
        print(f"ERRO: Nota não encontrada em: {NOTA_PATH}")
        sys.exit(1)
    conteudo = NOTA_PATH.read_text(encoding="utf-8")
    marcador = "## Registro de Auditoria"
    if marcador not in conteudo:
        conteudo += f"\n\n{marcador}\n"
    partes = conteudo.split(marcador, 1)
    novo   = partes[0] + marcador + partes[1] + bloco
    NOTA_PATH.write_text(novo, encoding="utf-8")
    print(f"Nota atualizada: {NOTA_PATH.name}")

# ══════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Auditor Supremo - Lotofácil")
    parser.add_argument("dezenas", nargs="*", type=int)
    parser.add_argument("--concurso", type=int, default=None)
    parser.add_argument("--ultimo", action="store_true",
                        help="Audita automaticamente o último concurso do banco")
    args = parser.parse_args()

    print("Conectando ao banco...")
    try:
        ultimo_concurso, ultimo_sorteio = carregar_sorteio()
        print(f"Último concurso no banco: {ultimo_concurso}")
    except Exception as e:
        print(f"ERRO: {e}")
        sys.exit(1)

    if args.ultimo:
        # Pega o último e o penúltimo como referência
        jogo         = ultimo_sorteio
        _, anterior  = carregar_sorteio(ultimo_concurso - 1)
        concurso_ref = ultimo_concurso - 1
        print(f"Modo automático: auditando concurso {ultimo_concurso}")
    elif args.concurso:
        _, jogo     = carregar_sorteio(args.concurso)
        _, anterior = carregar_sorteio(args.concurso - 1)
        concurso_ref = args.concurso - 1
    elif args.dezenas:
        if len(args.dezenas) != 15:
            print(f"ERRO: Informe exatamente 15 dezenas.")
            sys.exit(1)
        jogo         = set(args.dezenas)
        anterior     = ultimo_sorteio
        concurso_ref = ultimo_concurso
    else:
        print("ERRO: Use --ultimo, --concurso N, ou passe 15 dezenas.")
        parser.print_help()
        sys.exit(1)

    print("\nAnalisando...")
    resultado = auditar(jogo, anterior)

    print()
    for criterio, ok in resultado["checks"].items():
        sinal = "OK    " if ok else "FALHOU"
        print(f"  [{sinal}] {criterio}")

    print()
    print(f"  Resultado: {'APROVADO' if resultado['aprovado'] else 'REPROVADO'}")

    print("\nAtualizando Obsidian...")
    bloco = gerar_bloco(resultado, concurso_ref)
    anexar_na_nota(bloco)
    print("Concluído!")

if __name__ == "__main__":
    main()
