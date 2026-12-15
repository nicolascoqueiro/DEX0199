# Diagramas UML e Fluxos Operacionais

## Fluxo de Empréstimo Offline-First (Câmera ESP32-S3 -> UART -> Kiosk CYD -> Sync)

```mermaid
sequenceDiagram
    actor Op as Operador (Prof/Monitor)
    participant S3 as Estação Óptica (ESP32-S3, Wi-Fi OFF)
    participant CYD as Terminal Kiosk (ESP32 CYD + LittleFS)
    participant SRV as Servidor Central (Python + SQLite)

    Op->>CYD: Aproxima crachá NFC (PN532)
    CYD->>CYD: Valida crachá no /catalogo.json local (offline)

    Op->>CYD: Seleciona EMPRESTIMO (BANCADA ou CASA)
    Op->>S3: Apresenta QR Code do item no berço
    S3->>S3: Decodifica QR via quirc (VGA 640x480)
    S3->>CYD: UART 1-fio ($QR,<seq>,<codigo>*<XOR>)
    CYD->>CYD: Atualiza /catalogo.json e grava evento em /fila.jsonl
    CYD-->>Op: Exibe confirmação visual + sinal sonoro

    Note over CYD,SRV: Quando houver Wi-Fi (assíncrono)
    CYD->>SRV: POST /api/sync/lote (X-Api-Key, X-Dispositivo, X-Escola-Id)
    SRV-->>CYD: 200 {confirmados, rejeitados, epoch}
    CYD->>SRV: GET /api/sync/snapshot (If-None-Match: ETag)
    SRV-->>CYD: 200 (ou 304 Not Modified)
```

## Ciclo de Estados de um Item Físico

```mermaid
stateDiagram-v2
    [*] --> disponivel: Cadastro (Kiosk / Painel)
    disponivel --> emprestado: Empréstimo (Bancada / Casa)
    emprestado --> disponivel: Devolução
    disponivel --> manutencao: Ocorrência (danificado)
    disponivel --> perdido: Ocorrência (perdido / furto)
    emprestado --> perdido: Encerramento de aula (com_pendencia)
    manutencao --> disponivel: Resolvida no Painel (retornar)
    manutencao --> removido: Resolvida no Painel (baixa)
    perdido --> disponivel: Ocorrência (encontrado) / Painel
    perdido --> removido: Resolvida no Painel (baixa)
    disponivel --> removido: Remoção no Painel
    emprestado --> removido_pendente: Remoção durante empréstimo
    removido_pendente --> removido: Ao devolver o item
```
