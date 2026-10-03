"""
vitoria_bridge.py
Camada de integração entre o TITAN e o sistema vitoria-loto.
Importa src/ diretamente — sem abrir janela, sem subprocesso.

Salvar em: C:\\Users\\nome_do_usuario\\Desktop\\vitoria-loto\\_scripts\\vitoria_bridge.py

Uso no titan.py:
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1].joinpath("_scripts")))
    from vitoria_bridge import VitoriaBridge
    bridge = VitoriaBridge()
"""

import sys
import os
import io
import threading
from pathlib import Path
from contextlib import redirect_stdout
from datetime import datetime

# ── Garante que o src/ do vitoria-loto está no path ──────────────────────────
_VITORIA = Path(str(__import__("pathlib").Path(__file__).resolve().parents[1]))
if str(_VITORIA) not in sys.path:
    sys.path.insert(0, str(_VITORIA))

# ── Imports do sistema ────────────────────────────────────────────────────────
from src.data.database   import carregar_sorteios, ultimo_concurso, init_db
from src.data.scraper    import atualizar_dados
from src.analysis.stats  import (
    frequencia_geral, analise_atraso, parceiros_numero,
    padroes_dia_semana, pares_frequentes, trios_frequentes,
    analise_sequencias, repeticao_anterior, distribuicao_quadrante,
    radar_atraso_reis, exibir_mapa_calor_todos_reis, exibir_radar_unificado_reis,
)
from src.analysis.memoria import (
    init_memoria, registrar_jogo, get_conn,
)
from src.analysis.auditor_supremo import AuditorSupremo
from src.analysis.agi_core        import AGICore
from src.analysis.auditor_evolutivo import AuditorEvolutivo


# ══════════════════════════════════════════════════════════════════════════════
# UTILITÁRIO: captura saída colorama para texto limpo
# ══════════════════════════════════════════════════════════════════════════════

import re as _re

def _capturar(fn, *args, **kwargs) -> str:
    """Executa fn(*args) capturando stdout; remove códigos ANSI."""
    buf = io.StringIO()
    with redirect_stdout(buf):
        try:
            fn(*args, **kwargs)
        except Exception as e:
            return f"Erro: {e}"
    raw = buf.getvalue()
    limpo = _re.sub(r'\x1b\[[0-9;]*m', '', raw)   # remove ANSI
    limpo = _re.sub(r'[^\x20-\x7E\u00C0-\u024F\n]', '', limpo)  # remove lixo
    return limpo.strip()


def _resumir(texto: str, max_chars: int = 600) -> str:
    """Trunca texto longo para o TITAN falar."""
    if len(texto) <= max_chars:
        return texto
    return texto[:max_chars] + "... [resumido]"


def _voz_limpa(texto: str) -> str:
    """Remove símbolos, barras e markdown — deixa só texto falável."""
    texto = _re.sub(r'[█▓░│─┼┤├┬┴]', '', texto)
    texto = _re.sub(r'\*\*|__|`|#', '', texto)
    texto = _re.sub(r'\n{2,}', ' ', texto)
    texto = ' '.join(texto.split())
    return texto.strip()


# ══════════════════════════════════════════════════════════════════════════════
# BRIDGE PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════════

class VitoriaBridge:
    """
    Ponto único de acesso do TITAN ao vitoria-loto.
    Todos os métodos retornam (frase_voz: str, relatorio_terminal: str).
    """

    def __init__(self):
        init_db()
        init_memoria()
        self._df   = None          # carregado sob demanda e cacheado
        self._lock = threading.Lock()
        self._base = _VITORIA

    # ── DataFrame cacheado ────────────────────────────────────────────────────
    def _get_df(self, forcar_reload=False):
        with self._lock:
            if self._df is None or forcar_reload:
                self._df = carregar_sorteios()
            return self._df

    # ══════════════════════════════════════════════════════════════════════════
    # DADOS
    # ══════════════════════════════════════════════════════════════════════════

    def atualizar_banco(self) -> tuple[str, str]:
        """Opção 10 — baixa novos sorteios da internet."""
        try:
            df_antes = self._get_df()
            conc_antes = int(df_antes['concurso'].max()) if not df_antes.empty else 0

            atualizar_dados()
            self._df = None          # invalida cache
            df_depois = self._get_df(forcar_reload=True)
            conc_depois = int(df_depois['concurso'].max()) if not df_depois.empty else 0

            novos = conc_depois - conc_antes
            if novos > 0:
                frase = f"Banco atualizado! {novos} novo{'s' if novos > 1 else ''} concurso{'s' if novos > 1 else ''} adicionado{'s' if novos > 1 else ''}. Último concurso: {conc_depois}."
            else:
                frase = f"Banco já estava atualizado. Último concurso: {conc_depois}."
            return frase, frase
        except Exception as e:
            msg = f"Erro ao atualizar banco: {e}"
            return msg, msg

    def status_banco(self) -> tuple[str, str]:
        """Opção 12 — status do banco de dados."""
        try:
            df = self._get_df()
            total   = len(df)
            primeiro = int(df['concurso'].min())
            ultimo  = int(df['concurso'].max())
            data_ult = df[df['concurso'] == ultimo]['data'].values[0] if 'data' in df.columns else "?"
            frase = (
                f"Banco com {total} concursos. "
                f"Do {primeiro} ao {ultimo}. "
                f"Último sorteio em {data_ult}."
            )
            return frase, frase
        except Exception as e:
            msg = f"Erro ao verificar banco: {e}"
            return msg, msg

    # ══════════════════════════════════════════════════════════════════════════
    # ANÁLISES ESTATÍSTICAS
    # ══════════════════════════════════════════════════════════════════════════════

    def frequencia(self) -> tuple[str, str]:
        """Opção 1 — frequência geral de todos os números."""
        df = self._get_df()
        rel = _capturar(frequencia_geral, df)
        # Extrai top 5 para voz
        linhas = [l for l in rel.splitlines() if 'Nº' in l][:5]
        top = ", ".join(
            _re.search(r'Nº\s*(\d+).*?(\d+)x', l).group(0)
            for l in linhas
            if _re.search(r'Nº\s*(\d+).*?(\d+)x', l)
        )
        frase = f"Top 5 números mais sorteados: {top}." if top else "Frequência calculada. Veja o terminal."
        return _voz_limpa(frase), rel

    def atraso(self) -> tuple[str, str]:
        """Opção 2 — análise de atraso."""
        df = self._get_df()
        rel = _capturar(analise_atraso, df)
        # Extrai o número com maior atraso
        matches = _re.findall(r'Nº\s*(\d+).*?(\d+)\s*concurso', rel)
        if matches:
            num, atr = matches[0]
            frase = f"Número com maior atraso: {num}, ausente há {atr} concursos."
        else:
            frase = "Análise de atraso concluída. Veja o terminal."
        return _voz_limpa(frase), rel

    def parceiros(self, numero: int) -> tuple[str, str]:
        """Opção 3 — parceiros de um número."""
        df = self._get_df()
        rel = _capturar(parceiros_numero, df, numero)
        linhas = [l for l in rel.splitlines() if _re.search(r'Nº\s*\d+', l)][:3]
        top = ", ".join(l.strip() for l in linhas)
        frase = f"Principais parceiros do {numero:02d}: {top}." if top else f"Parceiros do {numero} calculados."
        return _voz_limpa(frase), rel

    def padroes_dia(self) -> tuple[str, str]:
        """Opção 4 — padrões por dia da semana."""
        df = self._get_df()
        rel = _capturar(padroes_dia_semana, df)
        frase = "Padrões por dia da semana calculados. Veja o terminal."
        return frase, rel

    def pares(self) -> tuple[str, str]:
        """Opção 5 — pares mais frequentes."""
        df = self._get_df()
        rel = _capturar(pares_frequentes, df)
        linhas = [l for l in rel.splitlines() if _re.search(r'\d+.*\d+.*\d+x', l)][:3]
        top = " | ".join(l.strip() for l in linhas)
        frase = f"Pares mais frequentes: {top}." if top else "Pares calculados."
        return _voz_limpa(frase), rel

    def trios(self) -> tuple[str, str]:
        """Opção 6 — trios mais frequentes."""
        df = self._get_df()
        rel = _capturar(trios_frequentes, df)
        frase = "Trios mais frequentes calculados. Veja o terminal."
        return frase, rel

    def sequencias(self) -> tuple[str, str]:
        """Opção 7 — análise de sequências consecutivas."""
        df = self._get_df()
        rel = _capturar(analise_sequencias, df)
        frase = "Análise de sequências concluída. Veja o terminal."
        return frase, rel

    def repeticao(self) -> tuple[str, str]:
        """Opção 8 — repetição do sorteio anterior."""
        df = self._get_df()
        rel = _capturar(repeticao_anterior, df)
        # Extrai média de repetições
        m = _re.search(r'[Mm]édia.*?([\d,.]+)', rel)
        media = m.group(1) if m else "?"
        frase = f"Média de repetições do sorteio anterior: {media} números."
        return _voz_limpa(frase), rel

    def quadrante(self) -> tuple[str, str]:
        """Opção 9 — distribuição por quadrante."""
        df = self._get_df()
        rel = _capturar(distribuicao_quadrante, df)
        frase = "Distribuição por quadrante calculada. Veja o terminal."
        return frase, rel

    def radar_atraso(self) -> tuple[str, str]:
        """Opção 81 — radar de atraso unificado dos Reis."""
        df = self._get_df()
        rel = _capturar(exibir_radar_unificado_reis, df)
        frase = "Radar de atraso dos Reis calculado. Veja o terminal."
        return frase, rel

    def painel_reis(self) -> tuple[str, str]:
        import subprocess
        script = str(__import__("pathlib").Path(__file__).resolve().parents[1].joinpath("_scripts", "painel_reis_terminal.py"))
        subprocess.Popen(
            ['cmd', '/c', 'start', 'cmd', '/k', 'python ' + script],
            creationflags=subprocess.CREATE_NEW_CONSOLE
        )
        return "Painel dos Reis aberto no terminal.", ""

    # ══════════════════════════════════════════════════════════════════════════
    # MEMÓRIA E CONFERÊNCIA
    # ══════════════════════════════════════════════════════════════════════════════

    def registrar_jogo_voz(self, dezenas: list, concurso: int = 0) -> tuple[str, str]:
        """Opção 28 — registra um jogo na memória."""
        try:
            jogo_fmt = " ".join(f"{d:02d}" for d in sorted(dezenas))
            jid = registrar_jogo(dezenas, concurso=concurso)
            frase = f"Jogo {jogo_fmt} registrado na memória com ID {jid}."
            return frase, frase
        except Exception as e:
            msg = f"Erro ao registrar jogo: {e}"
            return msg, msg

    def ver_memoria(self) -> tuple[str, str]:
        """Opção 30 — jogos salvos na memória."""
        try:
            conn = get_conn()
            cur  = conn.cursor()
            cur.execute(
                "SELECT id, data, concurso, dezenas, acertos, premio, conferido "
                "FROM memoria_jogos ORDER BY id DESC LIMIT 10"
            )
            rows = cur.fetchall()
            conn.close()

            if not rows:
                return "Nenhum jogo na memória.", "Nenhum jogo na memória."

            linhas = ["=== Últimos jogos na memória ==="]
            for r in rows:
                conf = "✓" if r[6] else "·"
                linhas.append(
                    f"  [{conf}] ID {r[0]} | {r[1]} | Conc {r[2]} | "
                    f"{r[3]} | {r[4]} acertos | R$ {r[5]:.2f}"
                )
            rel = "\n".join(linhas)
            total = len(rows)
            frase = f"Você tem {total} jogos recentes na memória. ID mais recente: {rows[0][0]}, concurso {rows[0][2]}."
            return frase, rel
        except Exception as e:
            msg = f"Erro ao ler memória: {e}"
            return msg, msg

    def conferir_resultado(self) -> tuple[str, str]:
        """Opção 29 — confere resultados não conferidos."""
        try:
            conn = get_conn()
            cur  = conn.cursor()
            cur.execute(
                "SELECT id, concurso, dezenas, acertos, conferido "
                "FROM memoria_jogos WHERE conferido = 0 ORDER BY id DESC LIMIT 5"
            )
            rows = cur.fetchall()
            conn.close()

            if not rows:
                return "Todos os jogos já foram conferidos.", "Todos os jogos já foram conferidos."

            frase = f"{len(rows)} jogo{'s' if len(rows) > 1 else ''} pendente{'s' if len(rows) > 1 else ''} de conferência. IDs: {', '.join(str(r[0]) for r in rows)}."
            rel   = frase + "\nUse o main.py opção 29 para conferir automaticamente."
            return frase, rel
        except Exception as e:
            msg = f"Erro ao conferir resultado: {e}"
            return msg, msg

    def saldo_carteira(self) -> tuple[str, str]:
        """Resumo financeiro da carteira."""
        try:
            conn = get_conn()
            cur  = conn.cursor()
            cur.execute("SELECT orcamento, meta_semanal, saldo_acumulado FROM carteira_config LIMIT 1")
            row = cur.fetchone()
            conn.close()
            if not row:
                return "Carteira não configurada.", "Carteira não configurada."
            frase = (
                f"Orçamento: R$ {row[0]:.2f}. "
                f"Meta semanal: R$ {row[1]:.2f}. "
                f"Saldo acumulado: R$ {row[2]:.2f}."
            )
            return frase, frase
        except Exception as e:
            msg = f"Erro ao ler carteira: {e}"
            return msg, msg

    # ══════════════════════════════════════════════════════════════════════════
    # INTELIGÊNCIA UNIFICADA — AUDITOR SUPREMO
    # ══════════════════════════════════════════════════════════════════════════════

    def auditor_supremo_ultimo(self) -> tuple[str, str]:
        """Opção 60 — Auditor Supremo no último concurso."""
        try:
            df = self._get_df()
            auditor = AuditorSupremo(df, self._base)
            rel = _capturar(auditor.exibir_auditoria_completa)
            # Extrai resultado final
            aprovado = "APROVADO" in rel.upper()
            ultimo = int(df['concurso'].max())
            frase = (
                f"Auditor Supremo no concurso {ultimo}: "
                f"{'APROVADO' if aprovado else 'REPROVADO'}."
            )
            return frase, rel
        except Exception as e:
            msg = f"Erro no Auditor Supremo: {e}"
            return msg, msg

    # ══════════════════════════════════════════════════════════════════════════
    # AGI CORE
    # ══════════════════════════════════════════════════════════════════════════════

    def agi_analisar(self) -> tuple[str, str]:
        """Opção 100 — AGI Controlador, análise das dezenas."""
        try:
            df  = self._get_df()
            agi = AGICore(df, self._base)
            rel = _capturar(agi.analisar_vida_dezenas)
            frase = "AGI analisou o DNA de todas as dezenas. Relatório no terminal."
            return frase, rel
        except Exception as e:
            msg = f"Erro na AGI: {e}"
            return msg, msg

    # ══════════════════════════════════════════════════════════════════════════
    # AUDITOR EVOLUTIVO
    # ══════════════════════════════════════════════════════════════════════════════

    def auditor_evolutivo(self, dezenas: list = None) -> tuple[str, str]:
        """Opção 101 — Auditor Evolutivo."""
        try:
            df  = self._get_df()
            evo = AuditorEvolutivo(df, self._base)

            if dezenas:
                rel = _capturar(evo.analisar_ciclo_interno, dezenas)
                frase = "Análise evolutiva do ciclo concluída. Veja o terminal."
            else:
                # Usa último sorteio como referência
                ultimo_row = df[df['concurso'] == df['concurso'].max()].iloc[0]
                cols = [f"n{i:02d}" for i in range(1, 16)]
                dez  = [int(ultimo_row[c]) for c in cols]
                rel  = _capturar(evo.analisar_ciclo_interno, dez)
                frase = f"Auditor Evolutivo no último concurso. Veja o terminal."

            return frase, rel
        except Exception as e:
            msg = f"Erro no Auditor Evolutivo: {e}"
            return msg, msg


# ══════════════════════════════════════════════════════════════════════════════
# DETECÇÃO DE COMANDOS DE VOZ
# ══════════════════════════════════════════════════════════════════════════════

import re as _re2

# Mapa: padrão regex → (método_bridge, args_extras)
_COMANDOS = [
    # Dados
    (r'\b(atualizar|atualiza|baixar|baixa)\s+(banco|dados|lotofacil|sorteios?)\b',
        'atualizar_banco', []),
    (r'\b(status|situacao|estado)\s+(do\s+)?(banco|dados)\b',
        'status_banco', []),

    # Análises
    (r'\b(frequencia|frequência|quais\s+numeros?\s+(saem?|saiu|sai\s+mais))\b',
        'frequencia', []),
    (r'\b(atraso|atrasados?|ausentes?|quais\s+numeros?\s+(estao?|esta)\s+atrasados?)\b',
        'atraso', []),
    (r'\b(pares?|duplas?)\s+(mais\s+)?(frequentes?|comuns?)\b',
        'pares', []),
    (r'\b(trios?|tres\s+numeros?)\s+(mais\s+)?(frequentes?|comuns?)\b',
        'trios', []),
    (r'\b(repeticao|repetição|quantos?\s+repetem?|numeros?\s+repetidos?)\b',
        'repeticao', []),
    (r'\b(quadrante|distribuicao|distribuição)\b',
        'quadrante', []),
    (r'\b(radar\s+de?\s+atraso|atraso\s+dos?\s+reis)\b',
        'radar_atraso', []),
    (r'\b(painel\s+(dos\s+)?reis|performance\s+dos\s+reis|mapa\s+dos\s+reis|radar\s+dos\s+reis|desempenho\s+dos\s+reis)\b',
        'painel_reis', []),

    # Memória
    (r'\b(ver|mostrar|listar)\s+(minha\s+)?(memoria|memória|jogos?\s+salvos?)\b',
        'ver_memoria', []),
    (r'\b(conferir?|checar?|verificar?)\s+(resultado|resultados?|jogos?)\b',
        'conferir_resultado', []),
    (r'\b(saldo|carteira|quanto\s+tenho|financeiro)\b',
        'saldo_carteira', []),

    # Inteligência
    (r'\b(auditor\s+supremo|auditoria\s+suprema|cerebro\s+unificado)\b',
        'auditor_supremo_ultimo', []),
    (r'\b(agi|agente|controlador)\s*(analisar?|analise|analisa|dna|vida\s+das?\s+dezenas?)?\b',
        'agi_analisar', []),
    (r'\b(auditor\s+evolutivo|auditoria\s+evolutiva|evolucao|evolução)\b',
        'auditor_evolutivo', []),
]

_PARCEIRO_PATTERN = _re2.compile(r'parceiros?\s+d[oa]?\s+(?:numero\s+)?(\d+)', _re2.IGNORECASE)


def detectar_comando_vitoria(texto: str):
    """
    Analisa o texto de voz e retorna (metodo: str, args: list) ou (None, None).

    Uso no titan.py:
        metodo, args = detectar_comando_vitoria(n)
        if metodo:
            frase, rel = getattr(bridge, metodo)(*args)
            falar(frase)
            log(rel)
    """
    n = _re2.sub(r'\x1b\[[0-9;]*m', '', texto).lower()
    n = ''.join(c for c in n if c.isascii() or '\u00c0' <= c <= '\u024f')

    # Parceiros (precisa de número)
    m = _PARCEIRO_PATTERN.search(n)
    if m:
        return 'parceiros', [int(m.group(1))]

    for padrao, metodo, args in _COMANDOS:
        if _re2.search(padrao, n, _re2.IGNORECASE):
            return metodo, args

    return None, None
