# Arquitetura da Aplicação (v2.1 — Offline-First)

O DEX0199 adota uma arquitetura **offline-first em 3 camadas**, capaz de operar integralmente sem Wi-Fi ou internet no laboratório escolar e sincronizar automaticamente com um servidor local ou na nuvem (`HTTP` ou `HTTPS`):

## 1. Camada de Borda e Interface Física (`firmware-cyd/` + `firmware-s3/`)
- **Estação Óptica (`firmware-s3`):**
  - Captura frames QVGA (`320×240`) em escala de cinza no **Core 0** e decodifica QR Codes localmente com `quirc`.
  - Transmite cada leitura **diretamente para a CYD via rádio ESP-NOW** (`dex_espnow.h`), aguardando **ACK de 13 bytes** (com varredura automática nos canais `1, 6, 11, 2..13` quando sem Wi-Fi).
  - Quando conectada ao Wi-Fi, envia `POST /api/camera/leitura` com `"apenas_log": true` (se o ACK ESP-NOW foi confirmado, evitando leitura duplicada) ou `"apenas_log": false` (fallback HTTP se o ACK falhou), além de `heartbeat` a cada 20 s e página de diagnóstico/foco em `http://<IP_DA_S3>/`.
- **Terminal Kiosk (`firmware-cyd`):**
  - Opera **100% localmente** sobre a flash interna **`LittleFS`** (`~900 KB` com partição `Huge APP`):
    - `/catalogo.json` — cache local de usuários, tipos, itens, aulas e autorizações;
    - `/fila.jsonl` — fila persistente de eventos offline (1 JSON por linha, com UUID + `esp_random()` e timestamp do **RTC `DS3231`** ou fallback estimado);
    - `/meta.json` — contador de sequência e último horário sincronizado.
  - Autentica crachás NFC (`PN532`, endereço `0x24`), aplica regras de negócio no cache local, recebe QR via ESP-NOW (e opcionalmente do simulador web via `GET /api/kiosk/leitura` quando `ENABLE_WEB_SIMULATOR = 1`).
  - Quando o Wi-Fi está disponível, envia lotes via `POST /api/sync/lote` (a cada 15 s) e atualiza o catálogo via `GET /api/sync/snapshot` (a cada 60 s, somente com a fila vazia).

## 2. Camada de Serviço e Persistência (`server/` + `database/`)
- **`server/dex_server.py` (`v2.1.0`):** servidor HTTP multithread (`ThreadingHTTPServer`, stdlib Python, timeout `15 s`) com autenticação `X-Api-Key` + `X-Dispositivo` para as ESP32 (sem query param `?key=` e sem rotas legadas `X-Sessao`) e HTTP Basic Auth para o painel administrativo.
- **`server/servicos.py`:** regras de negócio transacionais, normalização de UID NFC, ordenação cronológica e idempotência por UUID em `sync_lote` (rejeitando `usuario_tag` desconhecida como `sync_conflito` com alerta em auditoria).
- **`server/db.py`:** inicialização automática do SQLite (`schema_version = 3`, 19 tabelas) em modo `WAL`, `PRAGMA foreign_keys = ON`, `busy_timeout`, `synchronous = NORMAL` e transações aninhadas via `SAVEPOINT`.

## 3. Camada de Gestão Web (`server/static/`)
SPA estática sem dependências externas (`index.html`, `app.js`, `style.css`), protegida por HTTP Basic, com **11 abas**:
1. **Visão Geral** — contadores em tempo real (auto-refresh 5 s), status Online/Offline do servidor, dispositivos ESP32 (`cyd-01`/`s3-01` + pendências de sync), aulas abertas, estoque por quantidade e últimas leituras (QR / Simulador).
2. **Empréstimos** — empréstimos abertos (`bancada`/`casa`), indicador de atraso e devolução manual.
3. **Inventário** — CRUD de itens individuais, filtros por busca e estado (incluindo `removido_pendente` e `removido`).
4. **Tipos & Estoque** — CRUD de tipos individuais e caixas controladas por quantidade.
5. **Aulas (Experiências)** — histórico de aulas, pendências, feedback (`1`–`5`) e cancelamento de aula aberta.
6. **Ocorrências** — filtro de abertas e resolução (*retornar ao estoque* ou *dar baixa*).
7. **Usuários (Crachás)** — cadastro exclusivo de docentes, monitores e administradores com UID NFC.
8. **Conferências** — sessões de inventário e detalhamento de itens faltantes.
9. **Histórico** — log unificado e filtrável de todas as movimentações (`registro`).
10. **Auditoria & Alertas** — eventos críticos (`emprestimo_sem_autorizacao`, `sync_conflito`) com botão *Reconhecer*.
11. **Configuração & Teste** — edição de TTLs e prazo `casa`, snippet pronto de `SERVER_URL`/`API_KEY`, download de `/backup.db` e **simulador de leitura QR**.

Consulte os diagramas de fluxo em [docs/uml/README.md](../uml/README.md) e o relatório de decisões técnicas em [docs/analise-consenso.md](../analise-consenso.md).
