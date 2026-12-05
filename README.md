# Sistema de Inventário e Gestão Maker — DEX0199

Sistema embarcado distribuído, **de baixo custo e offline-first**, para controle de inventário, empréstimos (`BANCADA` e `CASA`), gestão de aulas (experiências pedagógicas), ocorrências, conferência de estoque e coleta de feedback em laboratórios Maker escolares.

## Arquitetura (v2.1 — Offline-First + ESP-NOW + Sincronização Automática)

Pensado para **ambientes escolares onde o Wi-Fi ou a energia falham**, o totem opera **100% offline** (inclusive com failover automático por `6× pilhas AA` + regulador Buck `5.00V`) e sincroniza automaticamente com o servidor central (local ou na nuvem) assim que encontra conexão:

```text
┌─────────────────────────────┐  ESP-NOW + ACK (sem Wi-Fi!) ┌──────────────────────────────────┐
│  Estação Óptica (ESP32-S3)  │ ◄─────────────────────────► │    Terminal Kiosk (ESP32 CYD)    │
│  Câmera + QrReader (quirc)  │  (varredura auto de canal)  │  Touch 2.8" + NFC PN532 + RTC    │
└──────────────┬──────────────┘                             │  LittleFS (~900 KB):             │
               │ opcional (log apenas_log=true              │   • /catalogo.json (cache local) │
               │ ou fallback HTTP se sem ACK)               │   • /fila.jsonl (eventos offline)│
               ▼                                            │   • /meta.json (seq + relógio)   │
┌───────────────────────────────────────────────────────────┴────────────────┬─────────────────┘
│                         Quando houver Wi-Fi (HTTP local ou HTTPS)          │ POST /api/sync/lote
│                                                                            ▼ GET  /api/sync/snapshot
│                                    ┌───────────────────────────────────────────────┐
│                                    │        Servidor Central + Painel Web          │
│                                    │        server/dex_server.py (SQLite v3)       │
│                                    │   • Ordem cronológica (RTC DS3231)            │
│                                    │   • Idempotência por UUID (19 tabelas)        │
└────────────────────────────────────┴───────────────────────────────────────────────┘
```

### Destaques da Arquitetura
- **Funciona sem internet e sem roteador:** a CYD valida login, empréstimos, devoluções, aulas, ocorrências e conferências direto na flash interna (`LittleFS`, ~900 KB = milhares de eventos), enquanto a câmera S3 envia os QR Codes direto para a CYD via **ESP-NOW bidirecional com ACK (`13 bytes`) e varredura automática de canal**.
- **Sem duplicação de QR:** quando a CYD confirma o ACK via ESP-NOW, a S3 envia `apenas_log: true` para o servidor (aparece em *Últimas Leituras* no painel sem reenfileirar no Kiosk). Se o ACK falhar e houver Wi-Fi, entra como fallback HTTP.
- **Sincronização segura e idempotente:** ao reconectar, a CYD envia `/fila.jsonl` em lotes para `POST /api/sync/lote` (ordenados cronologicamente pelo RTC, transacionais por evento, com rejeição de `usuario_tag` desconhecida como `sync_conflito`), remove apenas os UUIDs confirmados e baixa o catálogo atualizado (`GET /api/sync/snapshot`).
- **Failover elétrico regulado (`v0.3`):** `Fonte 12V/2A + 6×AA (3×2) → 2× SS34 (OR-ing) → Buck MP1584EN (5.00V)`, mantendo o totem ligado durante quedas de energia sem *brownout*.

---

## Casos de Uso (UML)

Fontes PlantUML e detalhes dos atores em [docs/casos-de-uso/uml/](docs/casos-de-uso/uml/README.md). Diagramas de sequência e estados em [docs/uml/](docs/uml/README.md).

### Visão geral
![Visão geral dos casos de uso](docs/casos-de-uso/uml/01_visao_geral.svg)

<details>
<summary><b>Empréstimo e devolução</b></summary>

![Empréstimo e devolução](docs/casos-de-uso/uml/02_emprestimo.svg)
</details>

<details>
<summary><b>Gestão de aula</b></summary>

![Gestão de aula](docs/casos-de-uso/uml/03_aula.svg)
</details>

<details>
<summary><b>Inventário, cadastro e ocorrências</b></summary>

![Inventário, cadastro e ocorrências](docs/casos-de-uso/uml/04_inventario_ocorrencias.svg)
</details>

<details>
<summary><b>Administração pelo painel web</b></summary>

![Painel web](docs/casos-de-uso/uml/05_painel_web.svg)
</details>

---

## Como Colocar Tudo para Funcionar (Passo a Passo)

### 1. Subir o Servidor Local e o Banco SQLite
Na raiz do repositório, execute (requer apenas **Python 3.8+**, zero dependências externas):

```bash
python server/dex_server.py
```

Ao iniciar, o servidor:
- Cria automaticamente o banco SQLite (`schema_version = 3`, 19 tabelas) a partir de `database/schema/*.sql` e carrega dados de demonstração (`database/seeds/demo.sql`):
  - **2 crachás NFC:** `4D:87:4E:07` (Professor) e `C0:3E:35:5C` (Monitor);
  - **5 itens individuais:** `DEX-0001` a `DEX-0005` (`Arduino Uno #1/#2`, `ESP32 DevKit #1`, `Protoboard 830 pts #1`, `Multimetro #1`);
  - **2 tipos controlados por quantidade:** `DEX-CX-JUMP` (`200` jumpers) e `DEX-CX-RES` (`500` resistores).
- Imprime no terminal o snippet pronto de `#define SERVER_URL "http://<IP>:8000"` e `API_KEY`;
- Disponibiliza o painel web em `http://localhost:8000/` (usuário `admin`, senha `admin` — configurável em [server/config.json](server/config.json) ou variáveis `DEX_*`).

> **Dica Windows:** na primeira execução, permita o acesso do Python no Firewall do Windows para redes privadas, para que as ESP32 alcancem a porta `8000`.

### 2. Gravar o Terminal Kiosk (`firmware-cyd/`)
> [!CAUTION]
> **Desconecte a fonte `12V` e desligue a chave `KCD1` das pilhas** antes de plugar o cabo USB no computador!

1. Edite [firmware-cyd/config.h](firmware-cyd/config.h) com `WIFI_SSID`, `WIFI_PASS` (opcionalmente `WIFI_SSID_2`/`WIFI_PASS_2`), **`SERVER_URL`** (sem `/` no final) e `API_KEY`.
2. Copie [firmware-cyd/User_Setup.h](firmware-cyd/User_Setup.h) para dentro da pasta da biblioteca `TFT_eSPI`.
3. Instale via Gerenciador de Bibliotecas da Arduino IDE: `TFT_eSPI`, `XPT2046_Touchscreen`, `Adafruit PN532`, `Adafruit BusIO`, `RTClib`, `ArduinoJson` (v7).
4. Selecione **Board:** `ESP32 Dev Module` e **Partition Scheme:** **`Huge APP (3MB No OTA/1MB SPIFFS)`**, depois grave [firmware-cyd/firmware-cyd.ino](firmware-cyd/firmware-cyd.ino).

Detalhes completos em [firmware-cyd/README.md](firmware-cyd/README.md).

### 3. Gravar a Estação Óptica (`firmware-s3/`)
1. Edite [firmware-s3/config.h](firmware-s3/config.h) com `WIFI_SSID`, `WIFI_PASS`, **`SERVER_URL`**, `API_KEY` e descomente o modelo da sua placa `ESP32-S3`.
2. Instale apenas `ArduinoJson` (v7) — o decodificador `quirc` já está embutido em `firmware-s3/src/quirc/`.
3. Selecione **Board:** `ESP32S3 Dev Module`, **PSRAM:** **`OPI PSRAM`** (obrigatório em placas com PSRAM octal, ex. N16R8), **Partition Scheme:** **`Huge APP (3MB No OTA/1MB SPIFFS)`** e **USB CDC On Boot:** **`Enabled`**, depois grave [firmware-s3/firmware-s3.ino](firmware-s3/firmware-s3.ino).
4. Com Wi-Fi ativo, acesse `http://<IP_DA_S3>/` para ver o preview da câmera, ajustar o foco e conferir `ESP-NOW TX/ACK`.

Detalhes completos em [firmware-s3/README.md](firmware-s3/README.md).

### 4. Testar o Fluxo Completo
1. Execute `python server/test_server.py` para validar o servidor e o banco SQLite.
2. Abra `http://localhost:8000/` e confirme `cyd-01` e `s3-01` **online** em **Visão Geral**.
3. Aproxime o crachá NFC no leitor `PN532` da CYD (crachás novos exibem o UID na tela para cadastro em **Usuários** no painel web).
4. No menu da CYD: inicie uma **AULA** (professor), faça **EMPRESTIMO** (`BANCADA` ou `CASA`) lendo NFC ou QR (`DEX-0001`, `DEX-CX-JUMP`), leia novamente para devolver e teste **CADASTRAR**, **INVENTARIO**, **OCORRENCIA**, **CONFERIR** e encerramento com **FEEDBACK (1 a 5)**.

---

## Estrutura do Repositório e Documentação

| Pasta / Documento | Descrição |
| :--- | :--- |
| [server/README.md](server/README.md) | Servidor Python (stdlib), API REST v2.1, painel web, `DEX_*` e `test_server.py`. |
| [database/schema/](database/schema/) | Esquema SQLite modular (`schema_version = 3`, 19 tabelas, triggers, views). |
| [database/seeds/demo.sql](database/seeds/demo.sql) | Dados de demonstração (crachás, 5 itens individuais e 2 tipos por quantidade). |
| [firmware-cyd/README.md](firmware-cyd/README.md) | Firmware Terminal Kiosk (`ESP32-2432S028` / CYD, offline-first + `LittleFS`). |
| [firmware-s3/README.md](firmware-s3/README.md) | Firmware Estação Óptica (`ESP32-S3` + câmera + `quirc` + ESP-NOW ACK). |
| [hardware/3d/](hardware/3d/) | Protótipo 3D v0.3 (`totem_dex0199.scad`, `gerar_stl.py` e 5 STLs em `stl/`). |
| [docs/hardware/README.md](docs/hardware/README.md) | BOM de baixo custo, elétrica `5.00V` (OR-ing + Buck), 3D v0.3 e prancha 2D 4K. |
| [docs/hardware/cabos_e_conexoes.md](docs/hardware/cabos_e_conexoes.md) | Guia dos 20 cabos (`C01`–`C20`), trilhas 3D (`T1`–`T7`), `RF01` e mapa 4K. |
| [docs/aplicacao/README.md](docs/aplicacao/README.md) | Arquitetura offline-first em 3 camadas e abas do painel web. |
| [docs/banco-de-dados/README.md](docs/banco-de-dados/README.md) | Detalhamento do schema SQLite v3 (19 tabelas, triggers, views e PRAGMAs). |
| [docs/casos-de-uso/README.md](docs/casos-de-uso/README.md) | Matriz de casos de uso e regras principais do MVP. |
| [docs/casos-de-uso/uml/README.md](docs/casos-de-uso/uml/README.md) | Diagramas PlantUML de casos de uso e descrição dos atores. |
| [docs/uml/README.md](docs/uml/README.md) | Diagrama de sequência offline-first e máquina de estados dos itens. |
| [docs/plano-execucao.md](docs/plano-execucao.md) | Plano de execução em 5 fases e análise de riscos para implantação escolar. |
| [docs/analise-consenso.md](docs/analise-consenso.md) | Relatório da auditoria técnica multi-agente e consenso final (`P1`–`P8`). |

## Licença

Distribuído sob a licença MIT. Consulte [LICENSE](LICENSE).
