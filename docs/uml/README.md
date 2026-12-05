# Diagramas UML e Fluxos (v2.1 — Offline-First)

> Para os diagramas PlantUML de casos de uso e descrição dos atores, consulte [docs/casos-de-uso/uml/README.md](../casos-de-uso/uml/README.md).

## Fluxo de Empréstimo Offline-First (`ESP32-S3` + `CYD` + Sync)

```mermaid
sequenceDiagram
    actor Op as Operador (Prof/Monitor)
    participant CYD as Terminal Kiosk (ESP32 CYD)
    participant FS as LittleFS + RTC DS3231
    participant S3 as Estação Óptica (ESP32-S3)
    participant SRV as Servidor Central (Python + SQLite)

    Op->>CYD: Aproxima crachá NFC (PN532 0x24)
    CYD->>FS: Consulta UID em /catalogo.json
    FS-->>CYD: Perfil local (PROFESSOR / MONITOR / ADMIN)
    CYD-->>Op: Exibe boas-vindas e Menu Principal (TTL deslizante)

    Op->>CYD: Seleciona EMPRESTIMO (BANCADA ou CASA)
    Op->>S3: Posiciona QR Code no berço (foco 145 mm)
    S3->>S3: Decodifica QR via quirc (QVGA, Core 0)

    S3->>CYD: ESP-NOW DexQrPacket (canal atual ou varredura 1..13)
    CYD-->>S3: ESP-NOW DexAckPacket (13 bytes + canal)

    opt Quando S3 está conectada ao Wi-Fi
        S3->>SRV: POST /api/camera/leitura {codigo, origem:"qr", apenas_log: okRadio}
        SRV-->>S3: 200 {ok:true} (consumida=1 se apenas_log=true)
    end

    alt Fluxo alternativo: Simulador Web ou Fallback HTTP (ENABLE_WEB_SIMULATOR=1)
        CYD->>SRV: GET /api/kiosk/leitura (a cada 2000 ms)
        SRV-->>CYD: 200 {codigo, origem:"qr"}
    end

    CYD->>FS: Valida regras locais, atualiza /catalogo.json (.tmp)
    CYD->>FS: Carimba data do DS3231 + UUID e grava em /fila.jsonl
    CYD-->>Op: Exibe EMPRESTADO / DEVOLVIDO (PEND:N)

    opt Sincronização automática ao conectar Wi-Fi (a cada 15 s)
        CYD->>SRV: POST /api/sync/lote {dispositivo, eventos:[...]}
        SRV->>SRV: Ordena por data, aplica atomicamente (SAVEPOINT) e garante idempotência por UUID
        SRV-->>CYD: 200 {confirmados:[...], aplicados, conflitos, epoch, tz_offset_s}
        CYD->>FS: Remove UUIDs confirmados de /fila.jsonl e ajusta RTC
        CYD->>SRV: GET /api/sync/snapshot (quando fila vazia)
        SRV-->>CYD: 200 {usuarios, tipos, itens, aulas, autorizacoes}
        CYD->>FS: Atualiza /catalogo.json atomicamente (.tmp)
    end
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
