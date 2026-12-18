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

- **Integridade do banco:** `3.857` concursos únicos (`1` a `3857`, de `29/09/2003` a `17/12/2026`), `0` buracos na sequência, `0` duplicatas, todas as bolas entre `1` e `25`, `15` distintas por concurso. Isso cobre `0,12%` das `3.268.760` combinações possíveis de 15 dezenas.
- **Atraso (opção `2`) e independência:**
  - `13` estava com atraso `3` em `17/12/2026`.
  - Frequência histórica do `13`: `2.352/3.857` (`60,98%`).
  - Após `13` atrasado `>= 3`: saiu no próximo em `140/220` (`63,64%`).
  - Após **qualquer** número atrasado `>= 3`: saiu no próximo em `3.724/6.035` (`61,71%`) — alinhado aos `60%` teóricos.
- **Parceiros testados:**
  - Grupo `[13]`: `2.352/3.857` (esperado por restante `58,33%`). Top: `20` (`1.451x / 61,69%`).
  - Grupo `[13, 16, 21]`: `767/3.857` (`19,89%`, esperado `19,78%`). Top: `20` (`442x / 57,63% / +3,08 pp`). Correlação 1ª metade vs. 2ª metade (`22` restantes): `r = +0,198` (fraca).
  - Grupo `[13, 16, 21, 23]`: `405/3.857` (`10,50%`, esperado `10,79%`). Top: `11` (`226x / 55,80%`).
  - Grupo `[03, 07, 10, 11, 13, 16, 20, 21, 23, 24]` (10 atrasadas em `17/12/2026`): `3/3.857` (`0,08%`, esperado `3,5 / 0,09%`, concursos `1122, 1862, 3181`). Alerta de amostra pequena: `19` deu `3/3 (100%)` apenas por coincidência de amostra pequena (no geral saiu `2.299/3.857 = 59,61%`).
- **Backtest walk-forward da opção `106` e 10 ausentes:**
  - Das `10` ausentes no sorteio anterior (`3.856` transições): média **`6,027/10`** (esperado `6,000`); `10/10` aconteceu apenas `1x (0,03%)`.
  - Walk-forward nos últimos `500` concursos (3 mais atrasadas + parceiros calculados só com o passado): Top 5 = **`3,022/5 (60,44%)`**, Bottom 5 = **`2,986/5 (59,72%)`**, 5 aleatórias = **`2,958/5 (59,16%)`**. Jogos de 15 (`3 atrasadas + 12`): Top 12 = `50/500 (10,00%, 0x 13+)`, Bottom 12 = `48/500 (9,60%, 1x 13pts)`, Aleat. = `45/500 (9,00%)` — compatível com acaso puro (`60%` / `10,59%`).
- **Grupos maiores mais frequentes vs. acaso puro (Poisson, `3.857` concursos):**
  - **11 dezenas** (`4.457.400` combinações, `λ = 1,18114`, `1 em 3.265,5`):
    - Máx: **`10x`** (`1` grupo, esp `2,0`): `[01 02 06 09 12 15 17 18 21 24 25]` — concursos `501, 616, 991, 1075, 1116, 2691, 2929, 3000, 3194, 3822`.
    - Distribuição: `10x: 1 (esp 2,0)`, `9x: 19 (esp 16,9)`, `8x: 149 (esp 128,5)`, `7x: 965 (esp 870,6)`, `6x: 5.377 (esp 5.159,3)`, `5x: 26.814 (esp 26.208,5)`, `4x: 112.011 (esp 110.945,9)`, `3x: 375.992 (esp 375.725,5)`, vistos ≥1x: `3.085.137 (esp 3.089.294)`.
  - **12 dezenas** (`5.200.300` combinações, `λ = 0,33747`, `1 em 11.429,2`):
    - Máx: **`6x`** (`6` grupos empatados, esp `7,61`):
      1. `[02 04 05 12 13 15 18 19 21 22 23 24]` (`118, 308, 328, 1086, 1961, 2251`)
      2. `[01 02 05 06 07 10 12 13 15 16 21 24]` (`512, 711, 953, 999, 2480, 2657`)
      3. `[02 03 08 10 13 14 16 17 18 20 24 25]` (`533, 1202, 1440, 2002, 2754, 3651`)
      4. `[02 06 07 08 10 12 14 15 16 18 23 24]` (`606, 2097, 2386, 2889, 2918, 2982`)
      5. `[02 05 08 10 11 14 15 20 21 23 24 25]` (`655, 703, 1118, 1452, 1493, 1517`)
      6. `[01 03 05 07 08 11 12 14 15 16 21 23]` (`716, 1117, 1844, 2150, 2299, 2572`)
    - Distribuição: `6x: 6 (esp 7,61)`, `5x: 155 (esp 135,35)`, `4x: 2.129 (esp 2.005,34)`, `3x: 24.040 (esp 23.769,20)`, `2x: 211.928 (esp 211.301,79)`, vistos ≥1x: `1.487.890 (esp 1.489.497)`.
  - **13 dezenas** (`5.200.300` combinações, `λ = 0,07788`, `1 em 49.526,7`):
    - Máx: **`4x`** (`8` grupos empatados, esp `7,37`):
      1. `[01 02 03 05 06 07 13 15 16 17 18 20 23]` (`78, 1015, 2561, 2906`)
      2. `[01 02 03 06 09 12 14 15 17 21 22 23 24]` (`136, 743, 1985, 3421`)
      3. `[02 05 08 10 11 13 14 15 20 21 23 24 25]` (`655, 1118, 1452, 1493`)
      4. `[02 03 04 05 07 10 11 13 15 16 22 23 24]` (`675, 1329, 1829, 3132`)
      5. `[01 03 05 07 08 11 12 14 15 16 21 23 25]` (`716, 1844, 2150, 2299`)
      6. `[03 05 07 08 14 17 18 19 20 21 23 24 25]` (`812, 2158, 2841, 3776`)
      7. `[03 04 05 07 08 10 11 12 14 15 16 24 25]` (`1098, 1200, 2077, 3261`)
      8. `[02 03 05 06 07 09 14 15 16 17 20 21 23]` (`1410, 2317, 2443, 2800`)
    - Distribuição: `4x: 8 (esp 7,37)`, `3x: 397 (esp 378,69)`, `2x: 14.725 (esp 14.588,07)`, `1x: 374.312 (esp 374.642,71)`, vistos ≥1x: `389.442 (esp 389.617)`.
  - **14 dezenas** (`4.457.400` combinações, `λ = 0,01298`, `1 em 297.160,0`):
    - Máx: **`3x`** (`1` grupo, esp `1,60`): `[02 03 04 06 12 14 15 17 19 20 21 22 24 25]` — concursos `710, 1065, 1131`.
    - Distribuição: `3x: 1 (esp 1,60)`, `2x: 366 (esp 370,62)`, `1x: 57.120 (esp 57.108,92)`, vistos ≥1x: `57.487 (esp 57.481)`.
  - **Conclusão:** para `k = 11, 12, 13, 14`, as frequências máximas e a distribuição inteira batem praticamente cravadas com o esperado ao acaso (Poisson).
  - **Sobreposição entre os 16 grupos recordistas (`1` de 11dz + `6` de 12dz + `8` de 13dz + `1` de 14dz):**
    - Interseção exata em **todos os 16**: vazia (`[]`). Nem dentro dos 6 grupos de `12` ou dos 8 de `13` há dezena fixa em todos.
    - Presentes em pelo menos 1 grupo de **cada um dos 4 tamanhos**: `8` dezenas (`02, 06, 12, 15, 17, 21, 24, 25`).
    - Mais frequentes nos 16 grupos (esperado ao acaso `8,04/16 = 50,3%`): `15` (`14/16`), `02` (`12/16`), `24` (`12/16`), `05, 14, 21, 23` (`11/16`), `03` (`10/16`). Menos frequentes: `09, 19` (`3/16`), `04, 22` (`4/16`).
    - Top pares dentro dos 16 grupos: `(02, 15)` `11/16`, `(02, 24)`, `(15, 21)`, `(15, 24)`, `(05, 15)` `10/16` — todos cravados na média histórica de `35,0%` (`34,95%` a `35,44%`).
    - **Checagem de realidade:** os recordistas de `12` e `13` compartilham `8` concursos (`655, 716, 1118, 1452, 1493, 1844, 2150, 2299`). Correlação entre frequência nos 16 recordistas e frequência histórica geral (`3.857` sorteios): **`r = -0,076`** (zero). Ex.: `15` (`14/16`) saiu `59,97%` no geral; `16` (a bola que menos saiu no geral, `57,30%`) apareceu `9/16`, acima de `20` (`7/16`), `10` (`7/16`) e `11` (`6/16`).
- **Teste de uniformidade qui-quadrado exato ($\chi^2$, `gl = 24`, correção `24/25`):**
  - Histórico completo (`3.857` sorteios): **`χ² = 55,25` (`p = 0,0003`)**, correlação 1ª vs. 2ª metade (`25` bolas) **`r = +0,472`**.
  - Maiores desvios: `16` (`2.210 / 57,30% / z = -3,42`, abaixo do limiar Bonferroni `|z| > 3,09`), `20` (`2.403 / 62,30% / z = +2,92`), `25` (`2.393 / 62,04% / z = +2,59`), `10` (`2.392 / 62,02% / z = +2,56`), `08` (`2.241 / 58,10% / z = -2,41`).
  - Par com maior desvio (`300` pares): `(11, 20)` com `1.470x` (`z = +4,05`).
  - Por época (5 blocos de ~`771` sorteios):
    - `16` ficou abaixo de `60%` nos 5 blocos (`56,7% | 57,2% | 59,4% | 55,1% | 58,1%`).
    - `20` teve pico no meio e voltou para perto da média (`58,8% | 62,0% | 65,4% | 65,5% | 59,9%`).
  - **Últimos `1.000` sorteios:** **`χ² = 20,85`** (abaixo da média esperada de `24,00` — compatível com acaso).
