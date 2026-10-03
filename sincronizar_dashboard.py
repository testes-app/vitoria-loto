import sqlite3
import json
import re
from pathlib import Path

# --- CONFIGURAÇÕES DE CAMINHOS ---
BASE_DIR = Path(str(__import__("pathlib").Path(__file__).resolve().parents[0]))
DB_PATH = BASE_DIR / "data" / "lotofacil.db"
HOF_PATH = BASE_DIR / "data" / "hall_of_fame_19.json"
DASHBOARD_PATH = Path(r"C:\Users\nome_do_usuario\Desktop\Terra Nova Simulador\index.html")

def get_db_stats():
    """Extrai frequência e dados de ciclo do banco de dados."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Frequência
    cursor.execute("SELECT n01, n02, n03, n04, n05, n06, n07, n08, n09, n10, n11, n12, n13, n14, n15 FROM sorteios")
    sorteios = cursor.fetchall()
    from collections import Counter
    counts = Counter()
    for s in sorteios:
        counts.update(s)
    freq = {str(k): v for k, v in sorted(counts.items())}
    
    # Último concurso e Ciclo
    cursor.execute("SELECT concurso, n01, n02, n03, n04, n05, n06, n07, n08, n09, n10, n11, n12, n13, n14, n15 FROM sorteios ORDER BY concurso DESC")
    all_sorteios = cursor.fetchall()
    
    vistos = set()
    length = 0
    for s in all_sorteios:
        length += 1
        vistos.update(s[1:])
        if len(vistos) == 25:
            break
            
    last = all_sorteios[0]
    cycle_data = {
        "last_concurso": last[0],
        "last_numbers": list(last[1:]),
        "status": "FINALIZADO" if len(vistos) == 25 else "EM ANDAMENTO",
        "length": length,
        "missing": sorted(list(set(range(1, 26)) - vistos))
    }
    
    conn.close()
    return freq, cycle_data

def get_hof_data():
    """Lê os Reis do arquivo JSON."""
    if HOF_PATH.exists():
        with open(HOF_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def update_html():
    print(f"--- Iniciando Sincronizacao: {DASHBOARD_PATH.name}")
    
    # 1. Coletar dados reais
    freq, cycle = get_db_stats()
    hof = get_hof_data()
    
    # 2. Ler o HTML atual
    with open(DASHBOARD_PATH, "r", encoding="utf-8") as f:
        content = f.read()
    
    # 3. Substituir as constantes no JavaScript (usando Regex para precisao)
    content = re.sub(r"const REIS_19 = \{.*?\};", f"const REIS_19 = {json.dumps(hof)};", content, flags=re.DOTALL)
    content = re.sub(r"const FREQ = \{.*?\};", f"const FREQ = {json.dumps(freq)};", content, flags=re.DOTALL)
    content = re.sub(r"const CYCLE_DATA = \{.*?\};", f"const CYCLE_DATA = {json.dumps(cycle)};", content, flags=re.DOTALL)
    
    # 4. Atualizar o log de build no footer
    from datetime import datetime
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    content = re.sub(r"BUILD: \d{4}-\d{2}-\d{2}.*?<", f"BUILD: {now_str}<", content)
    
    # 5. Salvar o arquivo
    with open(DASHBOARD_PATH, "w", encoding="utf-8") as f:
        f.write(content)
    
    print(f"DONE: Dashboard atualizado com sucesso! (Concurso {cycle['last_concurso']})")

if __name__ == "__main__":
    try:
        update_html()
    except Exception as e:
        print(f"ERROR: Erro na sincronizacao: {e}")
