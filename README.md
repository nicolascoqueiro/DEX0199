# Sistema de Inventário e Gestão Maker — DEX0199 (v2.0 / DF)

Sistema embarcado distribuído de **baixo custo** para controle de inventário, empréstimos (`BANCADA` e `CASA`), gestão de aulas (experiências pedagógicas), ocorrências, conferência de estoque e coleta opcional de feedback em laboratórios Maker — projetado com as peças disponíveis no laboratório da UnB para implantação na **Rede Mais Ciência (15 escolas públicas do DF + UnB)**.

## Arquitetura Enxuta v2.0 (Link Serial 1-Fio + Offline-First + Multi-Escola)

Pensado para **ambientes escolares com Wi-Fi instável, requisitos estritos de privacidade/LGPD com menores e manutenção simplificada**, o sistema elimina o rádio Wi-Fi/ESP-NOW na câmera durante a operação normal:

```
┌─────────────────────────────────┐  UART 1-fio (115200 bps)  ┌──────────────────────────────────────┐
│  Estação Óptica (ESP32-S3-CAM)  │ ────────────────────────► │      Terminal Kiosk (ESP32 CYD)      │
│  OV2640 VGA + quirc (float32)   │   S3 TX → CYD P3 (IO35)   │  Touch 2.8" (HSPI+VSPI) + PN532 I2C  │
│  • Wi-Fi 100% DESLIGADO em uso  │   $QR,<seq>,<cod>*<XOR>   │  DS3231 RTC + Áudio IO26 + RGB LED   │
│  • 1 binário único (Rede DF)   │   $HB,<ok>,<fr>,<T>*<XOR> │  LittleFS (~1 MB, dual-OTA 4 MB):    │
│  • Botão BOOT (3s) = SoftAP 5m  │                           │   • /catalogo.json (streaming + ETag)│
│    isolado só p/ ajustar foco   │                           │   • /fila.jsonl (atômico + UUID v4)  │
└─────────────────────────────────┘                           └──────────────────┬───────────────────┘
                                                                                 │
                                                         Quando houver Wi-Fi     │ POST /api/sync/lote
                                                         (NVS + Portal Cativo)   ▼ GET  /api/sync/snapshot (304)
                                                              ┌──────────────────────────────────────┐
                                                              │   Servidor Central + Painel Web      │
                                                              │   server/dex_server.py (SQLite WAL)  │
                                                              │   • Multi-escola (Rede DF)           │
                                                              │   • Auth Cookie HttpOnly + scrypt    │
                                                              │   • Idempotência atômica + Quarentena│
                                                              └──────────────────────────────────────┘
```

### Por que essa arquitetura (v2.0)?
- **Privacidade e LGPD por padrão (escolas com menores):** a câmera ESP32-S3 opera com **Wi-Fi 100% desligado** — não existe stream de câmera aberto na rede escolar. Para calibrar o foco na montagem, basta segurar o botão `BOOT` por 3 s para abrir um SoftAP isolado temporário (`DEX-CAM-CAL`, desliga sozinho em 5 min).
- **Zero conflito de canal e zero *crosstalk* entre totens:** o link por 1 fio (`S3 TX → CYD P3 GPIO35`) substitui o ESP-NOW broadcast, corta o consumo/calor da S3 pela metade, libera o Core 1 para `quirc` em **VGA 640×480 (`float32`)** e permite instalar vários totens na mesma sala sem interferência.
- **Zero recompilação na Rede DF (15 escolas + UnB):** a ESP32-S3 recebe um único binário universal sem senhas; a CYD grava Wi-Fi, `SERVER_URL`, `API_KEY`, `DEVICE_ID`, `escola_id` e calibração do touch em **NVS** via **Portal Cativo** (`DEX0199-SETUP`, acessado segurando o botão físico `BOOT` interno por 3 s).
- **Política escolar prática:** alunos **não** portam crachá próprio — apenas **Docentes**, **Monitores** (autorizados pelo docente) e **Administradores** operam o terminal, com campo opcional de turma/equipe (`turma_beneficiario`), **Devolução Expressa** na tela inicial (<1,5 s sem login) e **feedback pós-aula opcional** (não trava troca de turma).
- **100% offline-first e resistente a quedas de energia:** `LittleFS` com recovery automático de `.tmp`, UUID v4 por TRNG (`esp_fill_random`), `ETag`/`304 Not Modified` (reduz desgaste de flash em >99%), quarentena anti-*poison-pill* e backup automático diário do SQLite.

---

## Como Colocar Tudo para Funcionar (Passo a Passo)

### 1. Subir o Servidor Local e o Banco SQLite (Python 3 stdlib, zero dependências externas)
Na raiz do repositório, execute:

```bash
python server/dex_server.py
```

Ao iniciar, o servidor:
- Cria ou **migra automaticamente** o banco SQLite (`schema_version = 4`, WAL + `PRAGMA foreign_keys = ON`) a partir de `database/schema/*.sql` (já pré-populando as 15 escolas do DF + UnB; use `--kit-ge1` para carregar também o catálogo do Kit Básico de Robótica GE1), realizando backup rotativo automático em `%LOCALAPPDATA%\DEX0199\backups\`;
- Carrega os dados de demonstração (`database/seeds/demo.sql` — use `--sem-demo` em produção), incluindo os crachás de teste (`4D:87:4E:07` Professor e `C0:3E:35:5C` Monitor) e 5 itens + resistores;
- Imprime no terminal o **`#define SERVER_URL`** (ex.: `http://192.168.1.100:8000`) e a `API_KEY`;
- Disponibiliza o painel web em `http://localhost:8000/` com autenticação por **cookie `HttpOnly; SameSite=Strict`** e hash **`scrypt`** (primeiro acesso `admin` / `admin` com alerta obrigatório para troca de senha na própria tela).

> **Testes automatizados (16 suítes — segurança, concorrência, triggers, sync, multi-escola, v4 e migração):**
> ```bash
> python -B -W error server/test_server.py
> ```

### 2. Gravar a Estação Óptica (`firmware-s3/`) — 1 Binário Universal
1. Verifique o modelo da sua placa em [firmware-s3/config.h](firmware-s3/config.h) (padrão: `CAMERA_MODEL_ESP32S3_EYE` para Freenove WROOM-CAM / N16R8 / EYE). **Não é necessário configurar Wi-Fi nem servidor na S3.**
2. Selecione **ESP32S3 Dev Module** com **PSRAM: OPI PSRAM** (habilita captura `VGA 640×480` para leitura de QRs de 20–30 mm) e grave [firmware-s3/firmware-s3.ino](firmware-s3/firmware-s3.ino).
3. Para ajustar o foco da lente: segure `BOOT` (`GPIO 0`) por 3 s → conecte o celular ao Wi-Fi `DEX-CAM-CAL` (senha `dexcal0199`) → abra `http://192.168.4.1/` → ajuste o foco em um QR `25×25 mm` no berço → reinicie (Wi-Fi volta a ficar 100% desligado).

Detalhes em [firmware-s3/README.md](firmware-s3/README.md).

### 3. Gravar o Terminal Kiosk (`firmware-cyd/`)
1. Copie [firmware-cyd/User_Setup.h](firmware-cyd/User_Setup.h) (já inclui `#define USE_HSPI_PORT` corrigindo conflito `VSPI`!) para a pasta da biblioteca `TFT_eSPI`. Se sua placa for `CYD2USB` com tela `ST7789`, descomente o bloco `ST7789_DRIVER` indicado no arquivo.
2. Instale via Arduino IDE: `TFT_eSPI`, `XPT2046_Touchscreen`, `Adafruit PN532`, `Adafruit BusIO`, `RTClib`, `ArduinoJson` (**v7+**).
3. Use a tabela de partições [firmware-cyd/partitions.csv](firmware-cyd/partitions.csv) (suporta dual-OTA + ~1 MB LittleFS em Flash 4 MB) e grave [firmware-cyd/firmware-cyd.ino](firmware-cyd/firmware-cyd.ino).
4. **Provisionamento sem cabo USB (para cada escola da rede):** segure o botão físico **`BOOT`** interno por 3 s para abrir o **Portal Cativo `DEX0199-SETUP`** (`http://192.168.4.1/`) e configurar Wi-Fi, `SERVER_URL`, `API_KEY`, `DEVICE_ID` e `escola_id`, além da **calibração interativa do touch em 4 pontos**.

Detalhes em [firmware-cyd/README.md](firmware-cyd/README.md).

### 4. Montagem Elétrica e Impressão 3D Validada (`hardware/3d/` + `docs/hardware/`)
Antes de imprimir ou energizar qualquer placa, siga integralmente o guia de fiação segura e impressão sem suportes em [docs/hardware/README.md](docs/hardware/README.md) (incluindo a **remoção obrigatória do resistor `R4` de 200 Ω do módulo `DS3231 ZS-042`** antes de inserir a pilha `CR2032`).

Para regenerar e validar matematicamente todos os 7 STLs antes de enviar à impressora 3D:
```bash
python -B hardware/3d/gerar_stl.py
python -B hardware/3d/validar_3d.py
```

---

## Estrutura do Repositório

| Pasta / Arquivo | Descrição |
| :--- | :--- |
| [server/](server/) | Servidor Python (stdlib), API REST segura (cookie `HttpOnly`, anti-CSRF, CSP, rate limit, ETag/304), painel web responsivo com gerador de etiquetas QR + exportação CSV e 16 suítes de testes (`test_server.py`). |
| [database/schema/](database/schema/) | Esquema SQLite v4 modular (tabelas, triggers de integridade/imutabilidade, índices compostos, views, 15 escolas DF + UnB e dados iniciais). |
| [database/seeds/](database/seeds/) | Dados de demonstração (`demo.sql`) e catálogo oficial do Kit Básico de Robótica GE1 (`kit_ge1.sql`). |
| [firmware-cyd/](firmware-cyd/) | Firmware v3.0 do Terminal Kiosk (`ESP32-2432S028R`), `dex_link.h` (UART RX `GPIO35`), áudio `GPIO26`, RGB `4/16/17`, PWM `GPIO21`, portal cativo NVS, LittleFS atômico e `partitions.csv`. |
| [firmware-s3/](firmware-s3/) | Firmware v3.0 da Estação Óptica (`ESP32-S3-CAM`), `dex_link.h` (UART TX), `quirc` em `float32` + PSRAM + VGA, Wi-Fi OFF por padrão e modo calibração `BOOT` 5 min. |
| [hardware/3d/](hardware/3d/) | Estrutura 3D v2.0 simplificada (7 peças planas **0% suportes**, mesa `180×180 mm`, ~291 g PLA), kernel manifold puro em Python (`cad_kernel.py`, `dimensoes_v2.py`, `gerar_stl.py`), OpenSCAD 1:1 (`totem_dex0199.scad`) e validador computacional pré-impressão (`validar_3d.py`). |
| [docs/](docs/) | Guia completo de hardware/fiação/BOM ([docs/hardware/README.md](docs/hardware/README.md)), banco, aplicação, casos de uso UML e plano de implantação DF ([docs/plano-execucao.md](docs/plano-execucao.md)). |
| [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) | Licenças e atribuições completas de todas as bibliotecas de terceiros (`quirc` ISC, `arduino-esp32` LGPL-2.1, ESP-IDF Apache-2.0, etc.). |

## Licença

Distribuído sob a licença MIT — consulte [LICENSE](LICENSE) e [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
