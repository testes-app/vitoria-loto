# Vitória-Loto

Sistema de análise da Lotofácil (menu "LOTOFÁCIL PRO — Super Analyzer"). Combina estatística, machine learning (Ensemble e LSTM), algoritmo genético e relatórios em HTML, tudo acessado por um menu de terminal.

> Este README foi montado a partir da estrutura de pastas. Itens marcados com **(conferir)** foram deduzidos pelos nomes e precisam ser revisados.

## Como rodar

1. Crie e ative o ambiente virtual:

   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

2. Instale as dependências **(conferir: não há `requirements.txt` na raiz; gere um com `pip freeze > requirements.txt`)**.

3. Configure as variáveis de ambiente:

   ```powershell
   Copy-Item .env.example .env
   ```

   Edite o `.env` com seus valores. Ele não vai para o Git.

4. Inicie o menu principal:

   ```powershell
   python main.py
   ```

   Também há atalhos em `iniciar.bat` e `auto_jogos.bat` **(conferir)**.

## Estrutura do projeto

| Pasta / arquivo | Conteúdo |
| --- | --- |
| `main.py` | Menu principal do sistema |
| `app.py` | Aplicação web (templates em `templates/`) **(conferir)** |
| `auto.py`, `agendador.py` | Execução e agendamento automáticos **(conferir)** |
| `src/` | Código principal: `analysis`, `data`, `features`, `models`, `ui`, `config.py`, `ml_models.py` |
| `_scripts/` | Scripts de apoio: auditorias, consulta dos "Reis", painel no terminal e `vitoria_bridge.py` (integração com o TITAN) |
| `data/` | Banco `lotofacil.db`, JSONs de análise e Hall da Fama, logs e cache |
| `models/` | Modelos treinados (`ensemble.pkl`, `lstm_model.keras`) |
| `analises/` | Relatórios gerados em HTML e TXT |
| `resultados/` | CSVs de índice preditivo e score |
| `04. Auditorias/` | Relatórios de auditoria em Markdown |
| `terra-nova/` | Dashboard em HTML (sincronizado por `sincronizar_dashboard.py`) |
| `config/` | Configurações (`settings.yaml`) |
| `scratch/` | Experimentos e scripts de teste (ignorada pelo Git) |
| `backups/`, `logs/` | Cópias de segurança e logs (ignorados pelo Git) |
| `_obsidian_arquivado/` | Vault do Obsidian arquivado |

## O que o Git ignora

Definido no `.gitignore`: `.env`, ambientes virtuais (`venv/`, `venv_linux/`), `__pycache__/`, bancos `*.db`, `backups/`, `registros/`, `resultados/` e `scratch/`. Se você clonar o projeto em outra máquina, o banco de dados e os modelos precisam ser recriados ou copiados à parte **(conferir quais arquivos de `models/` e `data/` estão versionados)**.

## Fluxo de trabalho com Git

```powershell
git status
git add .
git commit -m "Descreva a mudança"
git push
```

O repositório está em `testes-app/vitoria-loto`. Se houver duas contas no `gh`, confira a ativa com `gh auth status` e troque com `gh auth switch --user testes-app`.
