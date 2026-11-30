# Coleta de frases humanas

Cada participante deve escrever pedidos como realmente falaria à bancada, sem copiar frases do dataset ou consultar o mapa de sinônimos do interpretador. Não mostre `backend/nl_interpreter.py` ao grupo antes de concluir a coleta.

Incluam frases formais e informais, gírias, abreviações e erros de digitação; pedidos curtos e longos; português com termos em inglês; frases ambíguas; negações e pedidos que não são de pegar uma ferramenta. Não inventem classe nova: as classes válidas são `dental_tool` e `floss_holder`. Se não houver uma única classe clara, use `expected_class: null` e `expected_clarification: true`.

Copiem `datasets/nl_commands_humanos.template.json`, apaguem os três registros marcados como exemplos e preencham frases próprias. O arquivo pode ser JSON com uma lista ou objeto `phrases`, ou CSV com as mesmas colunas:

`text`, `expected_class`, `expected_clarification`, `category`, `author`, `notes`.

Identifiquem o autor com o nome acordado pelo grupo (ou um código, se preferirem). Marquem a categoria em linguagem simples, por exemplo `formal`, `informal`, `erro_digitacao`, `ingles_misturado`, `ambigua`, `negacao` ou `fora_de_escopo`. Em `notes`, registrem apenas contexto necessário para entender a intenção; não incluam dados pessoais ou segredos.

Após revisar as etiquetas em grupo, importem sem sobrescrever o dataset:

```powershell
.\.venv\Scripts\python.exe scripts/import_human_nl.py --input .\datasets\nl_commands_humanos.json
```

Cada frase nova será acrescentada somente ao split `test`; duplicatas são ignoradas. O avaliador separa métricas por autoria. Não usem resultados humanos de `test` para ajustar sinônimos ou prompt.
