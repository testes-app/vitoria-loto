"""
Módulo 4 — Memória da AGI
Salva e consulta o histórico de jogos apostados, resultados e saldo.
"""
import sqlite3
import pandas as pd
from pathlib import Path
from datetime import datetime
from colorama import Fore, Back, Style
from src.data.scraper import buscar_concurso, _descobrir_ultimo_concurso

DB_PATH = Path(__file__).parent.parent.parent / "data" / "lotofacil.db"

PREMIOS = {
    15: 1_000_000.00,
    14: 1_500.00,
    13: 30.00,
    12: 14.00,
    11: 7.00,
}


def get_conn():
    return sqlite3.connect(DB_PATH)


def init_memoria():
    """Cria tabela de memória se não existir."""
    conn = get_conn()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS memoria_jogos (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            data        TEXT,
            concurso    INTEGER,
            dia_semana  TEXT,
            dezenas     TEXT,
            acertos     INTEGER DEFAULT 0,
            premio      REAL DEFAULT 0.0,
            custo       REAL DEFAULT 3.50,
            saldo       REAL DEFAULT -3.50,
            conferido   INTEGER DEFAULT 0,
            semana      TEXT
        )
    """)
    conn.commit()
    conn.close()


def registrar_jogo(dezenas: list, concurso: int = 0,
                    data: str = None, dia_semana: str = None, label: str = "", conn=None) -> int:
    """Registra um jogo apostado. Retorna o ID."""
    if not concurso:
        import sqlite3
        from pathlib import Path
        _db = sqlite3.connect(Path(__file__).resolve().parents[2] / "data" / "lotofacil.db")
        concurso = (_db.execute("SELECT MAX(concurso) FROM sorteios").fetchone()[0] or 0) + 1
        _db.close()
        print(f"  Sem concurso informado: salvo no {concurso}")
    fechar_ao_sair = False
    if conn is None:
        init_memoria()
        conn = get_conn()
        fechar_ao_sair = True

    if data is None:
        data = datetime.now().strftime("%d/%m/%Y")
    if dia_semana is None:
        dias = ["Segunda","Terça","Quarta","Quinta","Sexta","Sábado","Domingo"]
        dia_semana = dias[datetime.now().weekday()]
    semana = datetime.now().strftime("%Y-W%W")
    dz_str = "-".join(f"{n:02d}" for n in sorted(dezenas))

    cursor = conn.execute("""
        INSERT INTO memoria_jogos
        (data, concurso, dia_semana, dezenas, custo, saldo, semana, label)
        VALUES (?, ?, ?, ?, 3.50, -3.50, ?, ?)
    """, [data, concurso, dia_semana, dz_str, semana, label])
    jogo_id = cursor.lastrowid
    
    if fechar_ao_sair:
        conn.commit()
        conn.close()
    return jogo_id


def registrar_jogos_memoria(jogos: list, concurso: int = 0):
    """Registra uma lista de jogos apostados de uma vez (BATCH MODE)."""
    if not jogos: return
    init_memoria()
    conn = get_conn()
    try:
        for jogo in jogos:
            registrar_jogo(jogo, concurso=concurso, conn=conn)
        conn.commit()
    finally:
        conn.close()


def conferir_resultado(jogo_id: int, acertos: int, conn=None):
    """Atualiza resultado de um jogo após o sorteio."""
    premio = PREMIOS.get(acertos, 0.0)
    saldo = premio - 3.50

    fechar_em_seguida = False
    if conn is None:
        conn = get_conn()
        fechar_em_seguida = True

    conn.execute("""
        UPDATE memoria_jogos
        SET acertos=?, premio=?, saldo=?, conferido=1
        WHERE id=?
    """, [acertos, premio, saldo, jogo_id])
    
    if fechar_em_seguida:
        conn.commit()
        conn.close()


def resumo_semana(semana: str = None) -> dict:
    """Retorna resumo financeiro da semana."""
    if semana is None:
        semana = datetime.now().strftime("%Y-W%W")

    conn = get_conn()
    df = pd.read_sql("""
        SELECT * FROM memoria_jogos WHERE semana=?
    """, conn, params=[semana])
    conn.close()

    if df.empty:
        return {"semana": semana, "jogos": 0, "custo": 0, "premio": 0, "saldo": 0}

    return {
        "semana": semana,
        "jogos": len(df),
        "custo": df["custo"].sum(),
        "premio": df["premio"].sum(),
        "saldo": df["saldo"].sum(),
        "acertos_medio": df[df["conferido"]==1]["acertos"].mean() if df["conferido"].sum() > 0 else 0,
        "melhor": df["acertos"].max(),
        "jogos_conferidos": df["conferido"].sum(),
    }


def historico_completo() -> pd.DataFrame:
    """Retorna todo o histórico de jogos."""
    init_memoria()
    conn = get_conn()
    df = pd.read_sql("""
        SELECT * FROM memoria_jogos ORDER BY id DESC
    """, conn)
    conn.close()
    return df


def exibir_memoria(ultimos_n: int = 10):
    """Exibe os últimos N jogos registrados."""
    df = historico_completo()

    print(f"\n{Fore.CYAN}{'═'*65}")
    print(f"  🧠 MEMÓRIA — HISTÓRICO DE JOGOS")
    print(f"{'═'*65}{Style.RESET_ALL}")

    if df.empty:
        print(f"  {Fore.YELLOW}Nenhum jogo registrado ainda.{Style.RESET_ALL}")
        print(f"  Use a opção 28 para registrar um jogo!")
        return

    print(f"\n  {'ID':>4}  {'Data':>12}  {'Conc':>6}  {'Ac':>3}  {'Prêmio':>10}  {'Dezenas':<45}")
    print(f"  {'─'*4}  {'─'*12}  {'─'*6}  {'─'*3}  {'─'*10}  {'─'*45}")

    for _, row in df.head(ultimos_n).iterrows():
        ac = int(row["acertos"])
        conf = bool(row["conferido"])
        premio = float(row["premio"])
        saldo = float(row["saldo"])

        if not conf:
            ac_str = f"{Fore.YELLOW}?{Style.RESET_ALL}"
            pr_str = f"{Fore.YELLOW}pendente{Style.RESET_ALL}"
        elif ac >= 13:
            ac_str = f"{Fore.GREEN}{ac}{Style.RESET_ALL}"
            pr_str = f"{Fore.GREEN}R${premio:.2f}{Style.RESET_ALL}"
        elif ac >= 11:
            ac_str = f"{Fore.YELLOW}{ac}{Style.RESET_ALL}"
            pr_str = f"{Fore.YELLOW}R${premio:.2f}{Style.RESET_ALL}"
        else:
            ac_str = f"{Fore.RED}{ac}{Style.RESET_ALL}"
            pr_str = f"{Fore.RED}R$0,00{Style.RESET_ALL}"

        dz_fmt = str(row["dezenas"]).replace("-", " ")
        label = str(row["label"]) if row["label"] else ""
        
        # Se for VERDE, pintamos a linha toda de verde brilhante
        if label == "VERDE":
            cor_linha = Fore.GREEN + Style.BRIGHT
            label_display = f" {Back.GREEN}{Fore.BLACK} [ESTRATÉGIA CICLO] {Style.RESET_ALL}"
        else:
            cor_linha = Fore.WHITE
            label_display = ""

        print(f"  {cor_linha}{int(row['id']):>4}  {row['data']:>12}  "
              f"{int(row['concurso']) if row['concurso'] else '?':>6}  "
              f"{ac_str:>3}  {pr_str:>10}  {dz_fmt:<45}{Style.RESET_ALL}{label_display}")

    # Resumo semanal
    sem = resumo_semana()
    conn = get_conn()
    total_db = conn.execute("SELECT COUNT(*) FROM memoria_jogos").fetchone()[0]
    conn.close()

    print(f"\n{Fore.CYAN}  ── ESTATÍSTICAS DA MEMÓRIA ─────────────────{Style.RESET_ALL}")
    print(f"  Total Acumulado (Histórico): {Fore.YELLOW}{total_db} jogos{Style.RESET_ALL}")
    print(f"  Jogos nesta semana: {sem['jogos']}  |  Custo semanal: R${sem['custo']:.2f}")
    
    saldo_sem = sem['saldo']
    cor = Fore.GREEN if saldo_sem >= 0 else Fore.RED
    sinal = "+" if saldo_sem >= 0 else ""
    print(f"  Prêmios da semana: R${sem['premio']:.2f}  |  {cor}Saldo: {sinal}R${saldo_sem:.2f}{Style.RESET_ALL}")
    print(f"{Fore.CYAN}{'═'*65}{Style.RESET_ALL}")


def registrar_jogo_interativo():
    """Interface para registrar um jogo manualmente."""
    print(f"\n{Fore.CYAN}  📝 REGISTRAR JOGO{Style.RESET_ALL}")
    print(f"  Digite as 15 dezenas separadas por espaço:")
    entrada = input(f"  {Fore.GREEN}> {Style.RESET_ALL}").strip()

    try:
        dezenas = [int(x) for x in entrada.split()]
        if len(dezenas) != 15:
            print(f"  {Fore.RED}❌ Digite exatamente 15 números!{Style.RESET_ALL}")
            return
        if not all(1 <= n <= 25 for n in dezenas):
            print(f"  {Fore.RED}❌ Números entre 1 e 25!{Style.RESET_ALL}")
            return
    except ValueError:
        print(f"  {Fore.RED}❌ Entrada inválida!{Style.RESET_ALL}")
        return

    conc = input(f"  Concurso (Enter para deixar em branco): ").strip()
    concurso = int(conc) if conc.isdigit() else 0

    jogo_id = registrar_jogo(dezenas, concurso)
    dz_fmt = " ".join(f"{n:02d}" for n in sorted(dezenas))
    print(f"\n  {Fore.GREEN}✅ Jogo #{jogo_id} registrado!{Style.RESET_ALL}")
    print(f"  Dezenas: {Fore.CYAN}{dz_fmt}{Style.RESET_ALL}")
    print(f"  {Fore.YELLOW}Após o sorteio use a opção 29 para conferir o resultado.{Style.RESET_ALL}")


def conferir_resultado_interativo():
    """Interface para conferir resultado de um jogo com busca automática (suporta MULTI-CHECK)."""
    df = historico_completo()
    pendentes = df[df["conferido"] == 0]

    if pendentes.empty:
        print(f"  {Fore.YELLOW}Nenhum jogo pendente de conferência.{Style.RESET_ALL}")
        return

    print(f"\n{Fore.CYAN}  ── JOGOS PENDENTES ──{Style.RESET_ALL}")
    for _, row in pendentes.iterrows():
        print(f"  #{int(row['id']):<4} | {row['data']} | {row['dezenas']} | Conc: {int(row['concurso']) if row['concurso'] else '?'}")

    print(f"\n  {Fore.WHITE}DICAS: Digite 'TUDO', uma lista (1,2,3) ou faixa (140-150){Style.RESET_ALL}")
    entrada = input(f"  {Fore.GREEN}ID(s) para conferir (ou Enter p/ cancelar): {Style.RESET_ALL}").strip().upper()
    
    if not entrada: return

    ids_alvo = []
    if entrada == "TUDO":
        ids_alvo = pendentes["id"].tolist()
    else:
        # Parse entrada (suporta virgula e hifen)
        partes = entrada.replace(" ", "").split(",")
        for p in partes:
            if "-" in p:
                try:
                    inicio, fim = map(int, p.split("-"))
                    ids_alvo.extend(range(min(inicio, fim), max(inicio, fim) + 1))
                except: continue
            elif p.isdigit():
                ids_alvo.append(int(p))

    # Filtra os que já estão conferidos e os que ainda estão pendentes
    ja_conferidos = df[df["id"].isin(ids_alvo) & (df["conferido"] == 1)]
    jogos_para_conferir = pendentes[pendentes["id"].isin(ids_alvo)]
    
    if jogos_para_conferir.empty:
        if not ja_conferidos.empty:
            print(f"  {Fore.YELLOW}ℹ️ Os jogos {ids_alvo} já foram conferidos.{Style.RESET_ALL}")
            print(f"  {Fore.YELLOW}Use a opção 30 no menu para ver o histórico.{Style.RESET_ALL}")
        else:
            print(f"  {Fore.RED}❌ Nenhum ID válido ou pendente selecionado!{Style.RESET_ALL}")
        return

    print(f"\n  {Fore.CYAN}🔍 Iniciando conferência de {len(jogos_para_conferir)} jogo(s)...{Style.RESET_ALL}")
    
    # Cache de resultados para não repetir API calls (Conc -> (conc, data, dezenas))
    cache_resultados = {}
    total_premio = 0
    total_tentados = len(jogos_para_conferir)
    processados = 0
    falhas = 0
    
    from src.data.scraper import parse_concurso  # Import local para evitar circular

    # Conexão única para o lote de atualizações (evita Disk I/O Error no Windows)
    conn = get_conn()
    try:
        for _, jogo in jogos_para_conferir.iterrows():
            jogo_id = int(jogo["id"])
            num_aposta = [int(n) for n in str(jogo["dezenas"]).split("-")]
            conc_alvo = int(jogo["concurso"]) if jogo["concurso"] else 0
            
            # Se não tem concurso definido no registro, tenta o último disponível
            if conc_alvo == 0:
                if "ultimo" not in cache_resultados:
                    print(f"  {Fore.CYAN}📡 Descobrindo último concurso...{Style.RESET_ALL}")
                    cache_resultados["ultimo"] = _descobrir_ultimo_concurso()
                conc_alvo = cache_resultados["ultimo"]
                
            if not conc_alvo:
                print(f"  {Fore.RED}❌ #{jogo_id}: Concurso não determinado.{Style.RESET_ALL}")
                falhas += 1
                continue

            # Busca/Parse do resultado (com cache)
            if conc_alvo not in cache_resultados:
                res_api = buscar_concurso(conc_alvo)
                if res_api:
                    cache_resultados[conc_alvo] = parse_concurso(res_api)
                else:
                    cache_resultados[conc_alvo] = None

            resultado = cache_resultados.get(conc_alvo)
            if not resultado:
                print(f"  {Fore.RED}❌ #{jogo_id:03d}: Resultado do concurso {conc_alvo} indisponível.{Style.RESET_ALL}")
                falhas += 1
                continue

            conc_oficial, data_oficial, dezenas_oficiais = resultado
            
            # Cálculo de acertos
            acertos = len(set(num_aposta) & set(dezenas_oficiais))
            
            # Atualiza no banco usando a conexão aberta
            conferir_resultado(jogo_id, acertos, conn=conn)
            
            premio = PREMIOS.get(acertos, 0.0)
            total_premio += premio
            processados += 1
            
            # Feedback individual simplificado
            cor_ac = Fore.GREEN if acertos >= 11 else Fore.WHITE
            print(f"  {Fore.WHITE}#{jogo_id:03d}{Style.RESET_ALL} | Conc {conc_oficial} | "
                f"Acertos: {cor_ac}{acertos:02d}{Style.RESET_ALL} | Prêmio: R${premio:7.2f}")
        
        conn.commit() # Salva tudo de uma vez
    except Exception as e:
        print(f"  {Fore.RED}❌ Erro durante o processo: {e}{Style.RESET_ALL}")
        conn.rollback()
    finally:
        conn.close()

    # Resumo final
    custo_total = processados * 3.50
    saldo_total = total_premio - custo_total
    cor_saldo = Fore.GREEN if saldo_total >= 0 else Fore.RED
    
    print(f"\n  {Fore.GREEN}✅ Processo concluído!{Style.RESET_ALL}")
    print(f"  Foram processados {processados} de {total_tentados} selecionados.")
    if falhas > 0:
        print(f"  {Fore.YELLOW}Atenção: {falhas} jogos foram pulados (resultado indisponível).{Style.RESET_ALL}")
        
    if processados > 0:
        print(f"  Total Prêmios: {Fore.GREEN}R${total_premio:.2f}{Style.RESET_ALL}")
        print(f"  {cor_saldo}Saldo da operação: R${saldo_total:+.2f}{Style.RESET_ALL}")
    
    print(f"\n  Pressione ENTER para continuar...")
    input()


def limpar_memoria():
    """Apaga todos os jogos registrados e reseta o saldo."""
    print(f"\n{Fore.RED}{Style.BRIGHT}  ⚠️  CUIDADO: Isso apagará TODO o histórico de jogos e prêmios!{Style.RESET_ALL}")
    confirmar = input(f"  Digite {Fore.RED}'LIMPAR'{Style.RESET_ALL} para confirmar: ").strip().upper()
    
    if confirmar == "LIMPAR":
        conn = get_conn()
        try:
            conn.execute("DELETE FROM memoria_jogos")
            # Reseta o contador de ID (sqlite_sequence)
            conn.execute("DELETE FROM sqlite_sequence WHERE name='memoria_jogos'")
            conn.commit()
            print(f"\n  {Fore.GREEN}✅ Memória zerada com sucesso! Pronto para começar de novo.{Style.RESET_ALL}")
        except Exception as e:
            print(f"  {Fore.RED}❌ Erro ao limpar: {e}{Style.RESET_ALL}")
        finally:
            conn.close()
    else:
        print(f"\n  {Fore.YELLOW}Ação cancelada.{Style.RESET_ALL}")

    print(f"\n  Pressione ENTER para continuar...")
    input()
