"""
painel_reis_terminal.py
Abre o painel de performance dos Reis num terminal dedicado.
Chamado pelo TITAN via voz: "painel dos reis"
"""
import os
os.system("")  # ativa processamento ANSI no Windows
os.environ["PYTHONIOENCODING"] = "utf-8"

from colorama import init
init(convert=True)  # convert=True força tradução ANSI no Windows

import sys, json
from pathlib import Path

BASE = Path(str(__import__("pathlib").Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(BASE))

from src.data.database import carregar_sorteios
from src.analysis.stats import exibir_mapa_calor_todos_reis

mapa = {
    "17": "hall_of_fame.json",
    "18": "hall_of_fame_18.json",
    "19": "hall_of_fame_19.json",
    "20": "hall_of_fame_20.json",
}

dados_halls = {}
for elite, arq in mapa.items():
    p = BASE / "data" / arq
    if p.exists():
        dados_halls[elite] = json.loads(p.read_text(encoding="utf-8"))

if not dados_halls:
    print("Nenhum arquivo de Hall da Fama encontrado.")
    input("\nPressione Enter para fechar...")
    sys.exit(1)

df = carregar_sorteios()
exibir_mapa_calor_todos_reis(df, dados_halls)

input("\nPressione Enter para fechar...")
