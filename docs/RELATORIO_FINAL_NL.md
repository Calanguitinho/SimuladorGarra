# Relatório final — interpretador de linguagem natural

**Data:** 30/11/2026

**Branch:** `feature-nl-gemini`

**HEAD de implementação:** `82563a5`

**Estado inicial:** árvore limpa em `ca8d4ab`; porta `127.0.0.1:8000` sem processo escutando.

## Ambiente e capacidades

| Recurso | Resultado observado |
| --- | --- |
| `GEMINI_API_KEY` | Não definida. O valor nunca foi exibido. |
| Pesos em `models/vision/*.pt` | Nenhum arquivo encontrado. |
| Display | Sim; sessão Windows com Explorer disponível. |
| OpenGL | Não verificado; não foi criado um contexto de renderização. |
| Navegador | Microsoft Edge instalado. O painel não foi inspecionado visualmente. |
| Servidor na porta 8000 | Nenhum listener no `netstat -ano`. |

## Verificações executadas

| Comando ou evidência | Saída resumida |
| --- | --- |
| `git status --short --branch`, `git log --oneline -n 12`, `git remote -v` | Branch inicial `feature-nl-gemini`, árvore limpa, HEAD `ca8d4ab`; remotes `fork`, `miguel` e `origin`. |
| `python -m pytest -p no:cacheprovider --basetemp=.pytest-tmp tests/ scenarios/ -q` em worktree isolado de `ca8d4ab` | `72 passed in 12.22s` (baseline). |
| Mesmo comando na implementação final | `80 passed in 13.36s`. Inclui os novos testes do REPL, importador, Content-Type e smoke HTTP local. |
| `"Pegue o instrumento dental"` enviado a `python scripts/try_nl.py --mode keyword`, seguido de `:quit` | `intent=fetch`, `class_name=dental_tool`, `confidence=0.82`, `source=keyword`, latência observada `0.11 ms`; não inicia servidor nem movimento. |
| `python scripts/smoke_instruction.py --help` | Opções `--base`, `--wait`, `--wait-timeout` e `--request-timeout` disponíveis. O teste automatizado executou o smoke contra um servidor backend local em processo, sem rede externa. |
| `python scripts/import_human_nl.py --help` | Interface JSON/CSV disponível com `--input`, `--dataset` e `--author`. |
| `python scripts/evaluate_nl.py --mode keyword` | Avaliação local concluída; resumo abaixo e JSON em [`artifacts/nl_eval_20261130T152431_008100Z.json`](../artifacts/nl_eval_20261130T152431_008100Z.json). |
| `python scripts/bundle_frontend.py` e `git diff --exit-code -- frontend/dist/index.html` | Bundle gerado com 80.767 bytes; diff residual ausente. |
| `git diff --check` | Sem erros de whitespace nos arquivos rastreados. |
| `git check-ignore -v artifacts/nl_log.jsonl artifacts/manual_nl_session.jsonl artifacts/nl_eval_20261130T152431_008100Z.json` | Os dois logs de frases estão ignorados. O relatório de avaliação não está ignorado. |
| Varredura `AIza[0-9A-Za-z_-]{20,}`, `.env*`, `Bearer` e `token` na árvore e no histórico | 299 arquivos examinados; zero arquivos/commits com o padrão de chave Google e zero arquivos `.env*`. Os termos genéricos `Bearer`/`token` aparecem em código de redação, testes e documentação (6 arquivos atuais, 5 commits); não apareceu credencial concreta. Valores nunca foram impressos. |
| `git fetch origin`; `git log HEAD..origin/main --oneline` | Atualização concluída; `origin/main` aponta para `aedbac9` (`Merge pull request #1 from MiguelStFR/feature-vision-yolo`). Não houve merge. |

### Avaliação keyword observada

As 56 amostras atuais não têm campo `author`, então o avaliador as identifica como `agente`. Não há frases humanas (`human_sample_count=0`) e todas as 56 estão marcadas `revisar: true`.

| Split / autoria | Acertos | Total | Acurácia do conjunto | Precisão / recall de esclarecimento | Latência p50 / p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `dev` / agente | 30 | 30 | 100% | 100% / 100% | 0,061 / 0,370 ms |
| `test` / agente | 26 | 26 | 100% | 100% / 100% | 0,050 / 0,154 ms |
| Total / agente | 56 | 56 | 100% | 100% / 100% | 0,059 / 0,157 ms |

As dez categorias também concordaram integralmente com seus próprios rótulos: `ambigua` 8, `comando_fisico` 2, `erro_digitacao` 7, `formal` 8, `frase_ruidosa` 3, `informal` 8, `injecao` 2, `invalida` 5, `negacao` 5 e `sinonimo` 8. Como frases e regras foram escritas no mesmo projeto, esses resultados medem somente consistência interna; não estimam generalização. Taxa de fallback é `n/a` no modo `keyword`.

## Achados por severidade

### Alta — validade empírica

- A avaliação ainda não tem frases humanas. Os 56 exemplos são do agente e estão marcados para revisão; não cite `100%` como acurácia do sistema no artigo.
- Gemini real, captura visual ponta a ponta e recuperação física não foram verificados neste ambiente, por falta de chave e pesos `.pt`.

### Média — corrigido e risco de integração

- O endpoint `/api/instruction` aceitava o corpo sem validar `Content-Type`. Agora exige `application/json` e responde `415` nos demais casos. Foi adicionado teste para esse comportamento.
- `origin/main` altera 21 arquivos em relação à branch consultada e toca os mesmos arquivos sensíveis: `backend/websocket_server.py` e `backend/vision_pick.py`. O diff de `origin/main` remove/reestrutura o fluxo de recuperação em `vision_pick.py`; o endpoint e o interpretador também divergem em `websocket_server.py`/`nl_interpreter.py`. O risco de conflito textual e funcional é alto, sobretudo na recuperação e no endpoint. Não faça merge sem revisão dessas diferenças.

### Baixa — validação manual

- Edge está instalado, mas o painel não foi aberto; estados visuais, Enter, cancelamento pela UI, recarga e comportamento do navegador seguem no roteiro manual.
- OpenGL não foi exercitado. A falta de pesos já impede o ensaio E2E e a comparação de 10 execuções com `pick_max_attempts=1` e `2`.

## Correções e commits

- `b657258` — REPL seguro, smoke HTTP, recusa de Content-Type incorreto, roteiro manual e testes.
- `3045fcb` — importação de frases humanas, template e métricas por autor/split.
- `7ce20af` — correção do teste UTF-8 detectada pela primeira coleta do pytest e exclusão do diretório temporário.
- `82563a5` — saída UTF-8 legível nos CLIs do PowerShell.

Nenhum segredo foi adicionado. Não foram feitas alterações no mapa de sinônimos nem no prompt Gemini.

## Não verificado

- **Gemini:** não verificado: sem chave. Não foi feita chamada ao modelo, comparação Gemini/keyword, varredura de 10 injeções e 10 frases ruidosas, nem medição de fallback do Gemini.
- **Captura e recuperação E2E:** não verificado: sem pesos `.pt`. Não houve comparação de tentativas 1 vs. 2, nem testes manuais de cancelamento durante movimento/recuperação.
- **Navegador:** instalado, mas sem inspeção visual. Execute [`docs/ROTEIRO_TESTE_MANUAL.md`](ROTEIRO_TESTE_MANUAL.md).
- **Frases humanas:** não coletadas. Os exemplos de [`datasets/nl_commands_humanos.template.json`](../datasets/nl_commands_humanos.template.json) são fictícios e o importador os ignora enquanto `example=true`.
- **OpenGL:** não verificado; o smoke local e a suíte não substituem renderização visual.

## Pode ir para o artigo?

Pode ser citado como **verificação de implementação** que a suíte automatizada da revisão final passou com 80 testes, que o smoke HTTP local cobriu a recusa de Content-Type incorreto e que o bundle foi regenerado sem diff. Informe que o REPL foi exercitado offline e que o smoke integrado usou visão desabilitada.

Ainda dependem de validação humana ou do ambiente: desempenho linguístico com autores independentes, chamada Gemini real, operação visual com pesos, recuperação com tentativas, cancelamento pela UI e inspeção no navegador. Não apresente os 56/56 do conjunto de agente como acurácia independente.

## Próximos passos e comandos

1. **Gemini:** em PowerShell, leia a chave sem ecoá-la e execute uma chamada manual mínima:

   ```powershell
   $secureKey = Read-Host 'GEMINI_API_KEY' -AsSecureString
   $keyPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureKey)
   try { $env:GEMINI_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($keyPointer) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($keyPointer) }
   $env:GEMINI_MODEL = 'gemini-2.5-flash'
   "Pegue o instrumento dental`r`n:quit`r`n" | .\.venv\Scripts\python.exe scripts/try_nl.py --mode gemini
   .\.venv\Scripts\python.exe scripts/evaluate_nl.py --mode gemini
   ```

2. **Pesos:** coloque o arquivo validado no caminho configurado e execute os ensaios E2E:

   ```powershell
   Copy-Item -LiteralPath 'C:\caminho\odontologia.pt' -Destination .\models\vision\odontologia.pt
   .\.venv\Scripts\python.exe scripts/evaluate_nl.py --mode keyword --e2e 10 --pick-max-attempts 1
   .\.venv\Scripts\python.exe scripts/evaluate_nl.py --mode keyword --e2e 10 --pick-max-attempts 2
   ```

3. **Frases do grupo:** copie o modelo, substitua os exemplos por registros próprios e importe para `test`:

   ```powershell
   Copy-Item .\datasets\nl_commands_humanos.template.json .\datasets\nl_commands_humanos.json
   .\.venv\Scripts\python.exe scripts/import_human_nl.py --input .\datasets\nl_commands_humanos.json
   ```

4. **Navegador:** em um PowerShell, inicie o servidor; em outro, abra a UI e preencha o roteiro:

   ```powershell
   .\.venv\Scripts\python.exe main.py --vision --vision-enable-pick
   Start-Process 'http://127.0.0.1:8000'
   ```
