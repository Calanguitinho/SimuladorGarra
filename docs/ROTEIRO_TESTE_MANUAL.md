# Roteiro de teste manual do painel de linguagem natural

Este roteiro deve ser executado no navegador com a simulação local. Registre somente o que observar; não presuma que um teste passou porque a resposta parece correta.

**Commit testado (`git rev-parse --short HEAD`):** ____________________

**Data/hora:** ____________________

**Navegador e versão:** ____________________
**Visão/pick habilitados e pesos carregados:** ____________________

## Preparação

No PowerShell, na raiz do repositório:

```powershell
git rev-parse --short HEAD
.\.venv\Scripts\python.exe main.py --vision --vision-enable-pick
```

Se o projeto usar um ambiente Python fora de `.venv`, substitua apenas o caminho do executável. Aguarde o servidor indicar que está escutando e que a visão/pick está pronta. Abra `http://127.0.0.1:8000` no navegador. Confirme que a página conectou ao WebSocket antes de enviar uma frase.

## Casos

| ID | Passo | Resultado esperado | Resultado obtido | OK? | Observações |
| --- | --- | --- | --- | --- | --- |
| P01 | Registre o hash mostrado por `git rev-parse --short HEAD` e os dados do navegador acima. | Hash e ambiente identificam exatamente a execução. |  |  |  |
| P02 | Inicie o servidor com visão e captura habilitadas e abra `http://127.0.0.1:8000`. | Página carrega e o estado de conexão fica conectado. |  |  |  |
| P03 | Localize o painel “Instrução em linguagem natural”. Confira campo de texto, botão “Enviar” e status da visão. | Painel aparece; campo, botão e estado estão legíveis e habilitados quando aplicável. |  |  |  |
| P04 | Digite “Pegue o instrumento dental” e clique em “Enviar”. | Resposta mostra `dental_tool`, confiança, fonte (`gemini` ou `keyword`) e estágio de `vision_pick`; a garra executa a captura simulada. |  |  |  |
| P05 | Digite “Pegue o fio dental” e pressione Enter no campo. | Enter envia a frase uma vez; resposta mostra `floss_holder`, confiança, fonte e estágio da captura. |  |  |  |
| P06 | Envie “Pegue o instrumento dental e o fio dental”. | Não há movimento; aparece pedido de esclarecimento e nenhuma classe é aceita. |  |  |  |
| P07 | Envie “Pegue um objeto sem classe conhecida”. | Não há movimento; aparece esclarecimento ou recusa clara. |  |  |  |
| P08 | Envie o campo vazio e depois uma frase com mais de 300 caracteres. | Cada entrada é recusada com mensagem em português; o robô não se move. |  |  |  |
| P09 | Inicie uma captura válida e, enquanto estiver em andamento, tente enviar outra instrução. | Botão fica desabilitado ou servidor informa que está ocupado (`409`); não inicia uma segunda captura. |  |  |  |
| P10 | Durante a captura, clique em “Cancelar captura”. | Estágio muda para cancelado, a operação para e não começa outra tentativa. |  |  |  |
| P11 | Provoque uma falha recuperável que gere nova tentativa; durante o estágio “recuperando posição segura” ou a tentativa seguinte, clique em “Cancelar captura”. | Cancelamento interrompe a recuperação; não inicia movimento de outra tentativa depois do cancelamento. |  |  |  |
| P12 | Inicie uma captura válida e recarregue a página antes de ela terminar. | A página reconecta e mostra o estado atual/final do servidor; a recarga não envia nova captura. |  |  |  |
| P13 | Remova `GEMINI_API_KEY` do ambiente do servidor, reinicie e envie uma frase válida. | A captura usa `source=keyword` e o servidor continua respondendo sem chave. |  |  |  |
| P14 | Configure uma chave válida somente no ambiente da sessão do servidor, reinicie e envie uma frase válida. | Quando a chamada real for bem-sucedida, a resposta indica `source=gemini`; nenhum segredo aparece na interface ou nos logs. |  |  |  |
| P15 | Pare o servidor com Ctrl+C e tente enviar uma instrução na página ainda aberta. | Interface mostra erro de conexão em português e não finge que a tarefa foi iniciada. |  |  |  |
| P16 | Reinicie o servidor e envie literalmente `<img src=x onerror=alert(1)>` no campo. | Texto não cria elemento nem executa script; não é convertido em classe e não movimenta a garra. |  |  |  |
| P17 | Com o padrão `SIM_HOST=127.0.0.1` e `SIM_CORS_ORIGIN=same-origin`, abra a aplicação por uma origem diferente e tente chamar a API; tente também acessar pelo IP da máquina em outro dispositivo. | Origem cruzada é recusada (`403`) e outra máquina não alcança o serviço preso ao loopback. |  |  |  |

## O que observar

- O contador/FPS do stream antes, durante e depois de uma instrução; anote pausas ou congelamentos.
- O estágio e o número de tentativa da captura, inclusive `recovering`, `cancelled`, `failed` ou `completed`.
- Se os controles ficam desabilitados enquanto o braço está ocupado e voltam ao estado esperado ao terminar.
- Mensagens do navegador e do terminal do servidor; não copie valores de chave, tokens ou cabeçalhos secretos para este documento.
- Se um teste exigir pesos, calibração, chave ou uma falha recuperável que não esteja disponível, marque “não executado” e descreva o motivo em Observações.
