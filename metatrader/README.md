# MetaTrader Bridge

Esta pasta contem a ponte inicial entre o MetaTrader 5 e o backend do Perspect.

## Arquivos
- `mt5/Experts/PerspectTickBridge.mq5`: Expert Advisor para enviar ticks ao backend.

## Fluxo
1. Copie `PerspectTickBridge.mq5` para a pasta `MQL5/Experts` do terminal.
2. Compile o EA no MetaEditor.
3. No MetaTrader 5, abra `Tools > Options > Expert Advisors`.
4. Marque `Allow WebRequest for listed URL`.
5. Adicione a URL do backend:

```text
http://127.0.0.1:8000
```

Se estiver usando Docker com a API publicada na maquina host, essa URL continua valida.

## Como usar
1. Anexe o EA ao grafico do ativo que deseja capturar.
2. Ajuste os inputs se quiser mudar a URL, tamanho do lote ou intervalo de flush.
3. Verifique a coleta no backend:

```text
GET http://localhost:8000/collection/status
GET http://localhost:8000/collection/ticks/recent?limit=10
```

## Observacoes
- Esta primeira versao envia ticks por HTTP em lotes pequenos.
- O armazenamento do backend ainda e em memoria, ideal para validar o pipeline.
- O passo seguinte pode ser persistir os ticks em banco e adicionar reconexao/telemetria.
