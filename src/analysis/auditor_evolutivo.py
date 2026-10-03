"""
AUDITOR EVOLUTIVO - v1.0
Desenvolvimento passo a passo conforme instruções do usuário.
"""
import pandas as pd
import json
from pathlib import Path
from colorama import Fore, Style, Back, init

init(autoreset=True)

class AuditorEvolutivo:
    def __init__(self, df: pd.DataFrame, base_path: Path):
        self.df = df
        self.base_path = base_path
        self.sorteios = self._preparar_sorteios()
        self.concursos = df['concurso'].tolist()
        # Carregar os 4 arquivos de elite
        self.halls = {
            "17": self._carregar_json("hall_of_fame.json"),
            "18": self._carregar_json("hall_of_fame_18.json"),
            "19": self._carregar_json("hall_of_fame_19.json"),
            "20": self._carregar_json("hall_of_fame_20.json")
        }

    def _carregar_json(self, filename):
        path = self.base_path / "data" / filename
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def _preparar_sorteios(self):
        num_cols = [f"n{i:02d}" for i in range(1, 16)]
        return [set(row[num_cols].astype(int)) for _, row in self.df.iterrows()]

    def analisar_ciclo_interno(self, target_set):
        target = set(target_set)
        vistos = set()
        inicio_idx = 0
        
        # Encontra o início do ciclo atual voltando no tempo
        for i in range(len(self.sorteios)-1, -1, -1):
            vistos.update(self.sorteios[i] & target)
            if vistos == target:
                inicio_idx = i + 1
                break
        
        vistos_atual = set()
        cronologia = {}
        for i in range(inicio_idx, len(self.sorteios)):
            acertos = self.sorteios[i] & target
            if acertos:
                vistos_atual.update(acertos)
                cronologia[self.concursos[i]] = sorted(list(acertos))
            else:
                cronologia[self.concursos[i]] = []
            
        return {
            "pendentes": target - vistos_atual,
            "vistos": vistos_atual,
            "inicio_conc": self.concursos[inicio_idx] if inicio_idx < len(self.concursos) else self.concursos[-1],
            "cronologia": cronologia
        }
        
    def calcular_score_rapido(self):
        # Lógica simplificada para o dashboard inicial
        score = {n: 0 for n in range(1, 26)}
        for elite in self.halls.values():
            for rei in elite.values():
                for d in rei["dezenas"]:
                    score[d] += 1
        return sorted(score.items(), key=lambda x: x[1], reverse=True)[:10]

    def iniciar_auditoria(self):
        print(f"\n{Fore.MAGENTA}╔{'═'*118}╗")
        print(f"║ 🔮 AUDITOR EVOLUTIVO v1.0 — O VEREDITO DAS ELITES                                                         ║")
        print(f"╚{'═'*118}╝{Style.RESET_ALL}")
        
        # Coletor para o ranking final
        oportunidades = []
        
        # Chama a jornada e coleta as métricas
        self.exibir_jornada_detalhada(oportunidades)
        
        # Exibe o Ranking Final
        self.exibir_ranking_oportunidades(oportunidades)

    def exibir_jornada_detalhada(self, oportunidades):
        # Itera sobre as elites (17, 18, 19, 20)
        for elite_label, dados in self.halls.items():
            if not dados: continue
            
            print(f"\n{Fore.CYAN}🎞️  JORNADA DAS {elite_label} DEZENAS (ORDEM DE CHEGADA):{Style.RESET_ALL}")
            
            # Itera sobre os Reis (15, 14, 13, 12, 11)
            for k in ["15", "14", "13", "12", "11"]:
                rei = dados.get(k)
                if not rei: continue
                
                target = rei["dezenas"]
                res = self.analisar_ciclo_interno(target)
                
                # Salva para o ranking
                oportunidades.append({
                    "titulo": f"{rei['titulo']} ({elite_label} DZ)",
                    "faltam": sorted(list(res["pendentes"])),
                    "vistos": len(res["vistos"]),
                    "total": len(target)
                })
                
                # --- CÁLCULOS DO CICLO COMPLETO ---
                cron = res["cronologia"]
                # Mostramos TODOS os concursos desde o início do ciclo atual
                janela = sorted(list(cron.keys()))
                
                vistos_no_ciclo = res["vistos"]
                num_vistos = len(vistos_no_ciclo)
                total_dz = len(target)
                
                # 1. DEZENAS DO REI EM CIMA (AMARELO)
                print(f"\n  {Fore.YELLOW}👑 {rei['titulo']} {Style.RESET_ALL} ({num_vistos}/{total_dz} Vistos):")
                dz_str = "  "
                for d in sorted(target):
                    # Se a dezena falta no ciclo, destaca mais
                    if d in res["pendentes"]:
                        dz_str += f"{Back.YELLOW}{Fore.BLACK} {d:02d} {Style.RESET_ALL} "
                    else:
                        dz_str += f"{Fore.YELLOW}{d:02d}{Style.RESET_ALL} "
                print(dz_str)
                
                # 2. EM BAIXO O CICLIS (JORNADA COMPLETA COMPACTA)
                vistos_na_janela_local = set()
                line_jornada = f"     └─ JORNADA: "
                
                for idx_c, conc in enumerate(janela):
                    acertos = cron.get(conc, [])
                    parts = []
                    for n in acertos:
                        cor = Fore.WHITE if n in vistos_na_janela_local or idx_c == 0 else Fore.GREEN + Style.BRIGHT
                        parts.append(f"{cor}{n:02d}{Style.RESET_ALL}")
                        vistos_na_janela_local.add(n)
                    
                    ac_str = ",".join(parts) if parts else "--"
                    # Versão compacta: 3670:01,02|
                    line_jornada += f"{Fore.CYAN}{str(conc)[-4:]}:{Style.RESET_ALL}{ac_str}|"
                
                # Faltantes no final
                faltam = sorted(list(res["pendentes"]))
                f_parts = [f"{Fore.RED}{n:02d}{Style.RESET_ALL}" for n in faltam]
                f_str = ",".join(f_parts) if f_parts else f"{Fore.GREEN}FECHADO{Style.RESET_ALL}"
                
                line_jornada += f" {Fore.RED}[FALTAM]:{f_str}{Style.RESET_ALL}"
                print(line_jornada)
            
            print(f"\n  {Fore.CYAN}{'─'*110}{Style.RESET_ALL}")

    def exibir_ranking_oportunidades(self, oportunidades):
        print(f"\n{Fore.BLACK}{Back.YELLOW}  🏆 PAINEL DE OPORTUNIDADES SUPREMAS (POR CATEGORIA)  {Style.RESET_ALL}")
        print(f"  {Fore.YELLOW}Abaixo, as melhores oportunidades de cada nível de Elite.{Style.RESET_ALL}\n")
        
        # Agrupar por categoria
        categorias = ["17", "18", "19", "20"]
        
        for cat in categorias:
            # Filtra os reis dessa categoria e ordena pelos que faltam menos
            res_cat = [o for o in oportunidades if f"({cat} DZ)" in o["titulo"]]
            res_cat = sorted(res_cat, key=lambda x: len(x["faltam"]))[:5] # Top 5 da categoria (Mostra do 15 ao 11)
            
            if not res_cat: continue
            
            print(f"  {Fore.CYAN}⭐ ELITE {cat} DEZENAS:{Style.RESET_ALL}")
            for opt in res_cat:
                num_faltam = len(opt["faltam"])
                color_badge = Fore.RED + Style.BRIGHT if num_faltam <= 2 else Fore.YELLOW
                
                dz_faltam = ",".join(f"{n:02d}" for n in opt["faltam"])
                barra = "■" * (opt["total"] - num_faltam) + "□" * num_faltam
                
                # Nome do Rei simplificado para caber na tela
                nome_simples = opt["titulo"].split(" (")[0]
                
                print(f"    │ {nome_simples:15} │ {color_badge}FALTAM {num_faltam:02d}{Style.RESET_ALL} │ {barra} │ {Fore.RED}{dz_faltam}{Style.RESET_ALL}")
            print(f"    └{'─'*95}")
        
        print(f"\n  {Fore.GREEN}💡 DICA: Combine as dezenas que faltam nas Elites 17 e 18 para fixas imbatíveis!{Style.RESET_ALL}")

def rodar_auditoria_evolutiva(df, base_path):
    auditor = AuditorEvolutivo(df, base_path)
    auditor.iniciar_auditoria()
