# AGENTS.md — Vitória Loto

Arquivo de contexto persistente do projeto `vitoria-loto`. Lido automaticamente pelo Antigravity em novas conversas.

## Regras para agentes futuros

1. **Idioma:** responder sempre em português do Brasil.
2. **Antes de apagar código:** verificar se funções usadas por blocos removidos são chamadas em outros arquivos do projeto; não apagar funções compartilhadas.
3. **Validação:** após editar arquivos Python, rodar `python -m py_compile <arquivos>` para garantir que não há erro de sintaxe.
4. **Git:** nunca rodar `git add -A` sem conferir `git status --short` antes. Não incluir arquivos locais modificados/untracked sem confirmação do usuário (ver seção abaixo).
5. **Rigor estatístico:** ser sempre transparente sobre acaso vs. padrão real (falácia do apostador, correção de múltiplas comparações, teste fora da amostra / `opção 104`).
6. **Manter este arquivo atualizado:** ao concluir mudanças relevantes (novas opções, remoções, commits ou novas análises importantes), registrar aqui em "Histórico de mudanças" e/ou "Descobertas e análises".

---

## Estrutura principal verificada

- `main.py` — loop principal do menu no terminal e despacho das opções (`elif opcao == "..."`).
- `src/ui/menu.py` — exibição do menu principal (`menu_principal`, `cabecalho`, `limpar`, `pausar`).
- `src/analysis/stats.py` — análises estatísticas (`analise_atraso`, `parceiros_numero`, `calcular_atrasos`, `parceiros_grupo`, mapas de calor, radares e ciclos).
- `src/data/database.py` — acesso ao banco SQLite (`carregar_sorteios()`, colunas `concurso`, `data`, `n01`..`n15`).
- `src/analysis/backtest.py` — backtest walk-forward (`opção 104`).
- `data/lotofacil.db` — base histórica (em `18/12/2026`: `3.857` concursos únicos, de `29/09/2003` a `17/12/2026`).

---

## Arquivos locais fora do commit (não incluir sem pedir)

- Modificados localmente (`M`):
  - `data/hall_of_fame.json`
  - `data/hall_of_fame_18.json`
  - `data/hall_of_fame_19.json`
  - `data/hall_of_fame_20.json`
  - `data/hall_stats_meta.json`
- Untracked (`??`):
  - `src/ui/gerar_pdf.py` — script utilitário criado pelo usuário para exportar `.py`, `.md` e `.bat` do projeto em `C:\Users\nome_do_usuario\Desktop\vitoria-loto.pdf` (usa `fpdf2` e fonte `C:\Windows\Fonts\consola.ttf`).

---

## Histórico de mudanças (mais recentes primeiro)

### 2026-12-18
- **Commit `6a87753` (pushed em `master`):**
  - Adicionada **opção `106` — Parceiros de um grupo (manual ou atrasadas)**.
  - `src/analysis/stats.py`: novas funções `calcular_atrasos(df)` e `parceiros_grupo(df, numeros, top_n=None)`.
  - `main.py`: handler `elif opcao == "106":` aceita dezenas separadas por espaço/vírgula ou `'A'` (seleção automática por atraso mínimo, padrão `2`) e quantidade a exibir (`Enter` = todas). Mostra quantas vezes o grupo saiu junto, esperado ao acaso, e diferença em `pp` (verde acima / vermelho abaixo). Avisa quando a amostra é `< 50` concursos.
  - `src/ui/menu.py`: adicionado item `106. 👥 Parceiros de um grupo (manual ou atrasadas)` em `CONFIGURAÇÕES E UTILITÁRIOS`.
- **Commit `3e40acf` (pushed em `master`):**
  - `src/ui/menu.py`: removidas as seções `MACHINE LEARNING` (itens `13`–`19`) e `INTELIGÊNCIA UNIFICADA — O VEREDITO` (itens `60`, `80`, `81`, `82`, `85`).
  - `main.py`: removidos **apenas** os blocos `elif opcao ==` de `60`, `80`, `81`, `82` e `85` (`-67` linhas). Nenhuma definição de função foi apagada.

### Pendências / observações abertas
- Os handlers `elif opcao ==` dos itens **`13` a `19`** ainda existem em `main.py` (não foram removidos a pedido do usuário).
- O cabeçalho em `src/ui/menu.py` ainda exibe `ML + LSTM + Genético + Turbo Engine`.
- O título `CONFIGURAÇÕES E UTILITÁRIOS` em `src/ui/menu.py` tem 1 espaço extra à esquerda.
- As funções `rodar_auditoria_suprema` (`src/analysis/auditor_supremo.py`) e `rodar_fechamento_interativo` (`src/analysis/fechamento.py`) não têm mais chamada ativa em `main.py` (além do import no topo para `rodar_auditoria_suprema`), mas foram mantidas.

---

## Descobertas e análises (base `3.857` concursos até `17/12/2026`)

- **Integridade do banco:** `3.857` concursos únicos (`1` a `3857`), `0` duplicatas, todas as bolas entre `1` e `25`, `15` distintas por concurso.
- **Atraso (opção `2`) e independência:**
  - `13` estava com atraso `3` em `17/12/2026`.
  - Frequência histórica do `13`: `2.352/3.857` (`60,98%`).
  - Após `13` atrasado `>= 3`: saiu no próximo em `140/220` (`63,64%`).
  - Após **qualquer** número atrasado `>= 3`: saiu no próximo em `3.724/6.035` (`61,71%`) — alinhado aos `60%` teóricos.
- **Parceiros testados:**
  - Grupo `[13]`: `2.352/3.857` (esperado por restante `58,33%`). Top: `20` (`1.451x / 61,69%`).
  - Grupo `[13, 16, 21]`: `767/3.857` (`19,89%`, esperado `19,78%`). Top: `20` (`442x / 57,63% / +3,08 pp`). Correlação 1ª metade vs. 2ª metade (`22` restantes): `r = +0,198` (fraca).
  - Grupo `[13, 16, 21, 23]`: `405/3.857` (`10,50%`, esperado `10,79%`). Top: `11` (`226x / 55,80%`).
- **Teste de uniformidade qui-quadrado exato ($\chi^2$, `gl = 24`, correção `24/25`):**
  - Histórico completo (`3.857` sorteios): **`χ² = 55,25` (`p = 0,0003`)**, correlação 1ª vs. 2ª metade (`25` bolas) **`r = +0,472`**.
  - Maiores desvios: `16` (`2.210 / 57,30% / z = -3,42`, abaixo do limiar Bonferroni `|z| > 3,09`), `20` (`2.403 / 62,30% / z = +2,92`), `25` (`2.393 / 62,04% / z = +2,59`), `10` (`2.392 / 62,02% / z = +2,56`), `08` (`2.241 / 58,10% / z = -2,41`).
  - Par com maior desvio (`300` pares): `(11, 20)` com `1.470x` (`z = +4,05`).
  - Por época (5 blocos de ~`771` sorteios):
    - `16` ficou abaixo de `60%` nos 5 blocos (`56,7% | 57,2% | 59,4% | 55,1% | 58,1%`).
    - `20` teve pico no meio e voltou para perto da média (`58,8% | 62,0% | 65,4% | 65,5% | 59,9%`).
  - **Últimos `1.000` sorteios:** **`χ² = 20,85`** (abaixo da média esperada de `24,00` — compatível com acaso).
