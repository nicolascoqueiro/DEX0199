# Sistema de Inventário e Gestão Maker — DEX0199 (v2.0)

Sistema embarcado distribuído de baixo custo para controle de inventário, empréstimos (`BANCADA` e `CASA`), gestão de aulas (experiências pedagógicas), ocorrências, conferência de estoque e coleta opcional de feedback em laboratórios Maker. O desenvolvimento físico utiliza as 4 placas embarcadas do projeto em conjunto com os recursos disponíveis nas **3 caixas do Kit Básico de Robótica GE1 de uma escola**, mantendo a arquitetura de software e banco de dados preparada para replicação multi-escola na Rede Mais Ciência (DF).

## Arquitetura v2.0 (Link Serial 1-Fio + Offline-First + Multi-Escola)

Projetado para ambientes escolares com Wi-Fi instável, requisitos estritos de privacidade/LGPD envolvendo menores e manutenção simplificada, o sistema desabilita integralmente o rádio Wi-Fi/ESP-NOW da câmera durante a operação normal:

```
┌─────────────────────────────────┐  UART 1-fio (115200 bps)  ┌──────────────────────────────────────┐
│  Estação Óptica (ESP32-S3-CAM)  │ ────────────────────────► │      Terminal Kiosk (ESP32 CYD)      │
│  OV2640 VGA + quirc (float32)   │   S3 TX → CYD P3 (IO35)   │  Touch 2.8" (HSPI+VSPI) + PN532 I2C  │
│  • Wi-Fi 100% DESLIGADO em uso  │   $QR,<seq>,<cod>*<XOR>   │  DS3231 RTC + Áudio IO26 + RGB LED   │
│  • Binário universal único      │   $HB,<ok>,<fr>,<T>*<XOR> │  LittleFS (~1 MB, dual-OTA 4 MB):    │
│  • Botão BOOT (3s) = SoftAP 5m  │                           │   • /catalogo.json (streaming + ETag)│
│    isolado p/ ajuste de foco    │                           │   • /fila.jsonl (atômico + UUID v4)  │
└─────────────────────────────────┘                           └──────────────────┬───────────────────┘
                                                                                 │
                                                         Quando houver Wi-Fi     │ POST /api/sync/lote
                                                         (NVS + Portal Cativo)   ▼ GET  /api/sync/snapshot (304)
                                                              ┌──────────────────────────────────────┐
                                                              │   Servidor Central + Painel Web      │
                                                              │   server/dex_server.py (SQLite WAL)  │
                                                              │   • Isolamento multi-escola (v4)     │
                                                              │   • Auth Cookie HttpOnly + scrypt    │
                                                              │   • Idempotência atômica + Quarentena│
                                                              └──────────────────────────────────────┘
```

### Fundamentos da Arquitetura v2.0

- **Privacidade e conformidade LGPD por padrão:** a estação óptica ESP32-S3 opera com o rádio Wi-Fi permanentemente desligado em rotina escolar, eliminando transmissões de vídeo na rede local. Para ajuste de foco na bancada, o acionamento contínuo do botão `BOOT` por 3 s abre um SoftAP isolado temporário (`DEX-CAM-CAL`, desligamento automático após 5 min).
- **Determinismo e ausência de interferência entre terminais:** o link serial físico de 1 fio (`S3 TX -> CYD P3 GPIO 35`) substitui o ESP-NOW broadcast, reduz consumo e dissipação térmica da S3, dedica o Core 0 à decodificação `quirc` em `VGA 640×480` (`float32`, mantendo o Core 1 livre para `loop()`) e elimina *crosstalk* em laboratórios com múltiplos terminais.
- **Provisionamento sem recompilação:** a ESP32-S3 utiliza um binário universal sem credenciais gravadas; a CYD armazena Wi-Fi, `SERVER_URL`, `API_KEY`, `DEVICE_ID`, `escola_id` e calibração do touchscreen em memória não volátil (NVS) por meio do Portal Cativo (`DEX0199-SETUP`), acessível mantendo pressionado o botão físico `BOOT` (`GPIO 0`) por `3 s`.
- **Operação escolar aderente à rotina de sala:** estudantes não portam crachá próprio; somente **Docentes**, **Monitores** (autorizados por docente) e **Administradores** operam o terminal, com registro opcional de turma/equipe (`turma_beneficiario`), **Devolução Expressa** na tela inicial (`< 1,5 s` sem autenticação) e **feedback pós-aula opcional** (sem bloqueio na troca de turma).
- **Resiliência offline-first e tolerância a quedas de energia:** `LittleFS` com recuperação automática de `.tmp`, geração de UUID v4 via TRNG (`esp_fill_random`), cache condicional `ETag`/`304 Not Modified` (redução superior a 99% nas escritas em flash durante ociosidade), quarentena anti-*poison-pill* e backup rotativo diário do banco SQLite.

---

## Implantação e Operação (Passo a Passo)

### 1. Servidor Local e Banco de Dados SQLite (Python 3 stdlib, sem dependências externas)

Na raiz do repositório, execute:

```bash
python server/dex_server.py
```

Para inicializar o catálogo com os itens do **Kit Básico de Robótica GE1** da escola:

```bash
python server/dex_server.py --kit-ge1
```

Na inicialização, o servidor:
- Cria ou migra automaticamente o banco SQLite (`schema_version = 4`, modo `WAL`, `PRAGMA foreign_keys = ON`) a partir de `database/schema/*.sql`, executando backup rotativo automático em `%LOCALAPPDATA%\DEX0199\backups\` (Windows) ou `server/dados/backups/` (Linux/macOS);
- Carrega os dados de demonstração (`database/seeds/demo.sql`; utilize `--sem-demo` em produção), incluindo crachás de teste (`4D:87:4E:07` Professor e `C0:3E:35:5C` Monitor);
- Exibe no terminal o endereço `SERVER_URL` (ex.: `http://192.168.1.100:8000`) e a `API_KEY` configurada;
- Disponibiliza o painel web em `http://localhost:8000/` protegido por cookie de sessão `HttpOnly; SameSite=Strict` e hash `scrypt` (credenciais iniciais `admin` / `admin`, com alerta de troca obrigatória na interface).

### 2. Montagem Física, Kit GE1 e Impressão 3D Validada (`docs/hardware/` + `hardware/3d/`)

Antes de fatiar o gabinete ou energizar qualquer placa, siga integralmente a documentação técnica de hardware:
- **Especificação técnica, BOM e arquitetura elétrica:** [docs/hardware/README.md](docs/hardware/README.md)
- **Manual ilustrado completo (16 pranchas técnicas e cortes 3D reais, aproveitamento das 3 caixas do Kit GE1, mapa de solda S1–S6, 28 parafusos M3 e 4 testes DT830B):** [docs/hardware/GUIA_MONTAGEM_FISICA.md](docs/hardware/GUIA_MONTAGEM_FISICA.md)

Para regenerar e auditar matematicamente as 7 peças STL antes da impressão 3D:

```bash
python -B hardware/3d/gerar_stl.py
python -B hardware/3d/validar_3d.py
```

### 3. Gravação da Estação Óptica (`firmware-s3/`) — Binário Universal

1. Confirme o modelo da placa em [firmware-s3/config.h](firmware-s3/config.h) (padrão: `CAMERA_MODEL_ESP32S3_EYE` para Freenove WROOM-CAM / N16R8 / EYE). Nenhuma credencial de rede ou servidor precisa ser configurada na S3.
2. Na Arduino IDE, selecione **ESP32S3 Dev Module** com **`PSRAM: OPI PSRAM`** (necessário para captura `VGA 640×480` em etiquetas de `20–30 mm`) e grave [firmware-s3/firmware-s3.ino](firmware-s3/firmware-s3.ino).
3. Para calibrar o foco óptico: segure `BOOT` (`GPIO 0`) por `3 s`, conecte-se ao Wi-Fi `DEX-CAM-CAL` (senha `dexcal0199`), abra `http://192.168.4.1/`, ajuste a lente sobre um QR `25×25 mm` no berço e reinicie a placa (Wi-Fi retorna ao estado `OFF`).

Especificações completas em [firmware-s3/README.md](firmware-s3/README.md).

### 4. Gravação e Provisionamento do Terminal Kiosk (`firmware-cyd/`)

1. Copie [firmware-cyd/User_Setup.h](firmware-cyd/User_Setup.h) (contendo `#define USE_HSPI_PORT` para eliminar conflito `VSPI`) para o diretório da biblioteca `TFT_eSPI`. Em placas `CYD2USB` com controlador `ST7789`, descomente o bloco `ST7789_DRIVER` indicado no arquivo.
2. Instale via Gerenciador de Bibliotecas da Arduino IDE: `TFT_eSPI`, `XPT2046_Touchscreen`, `Adafruit PN532`, `Adafruit BusIO`, `RTClib` e `ArduinoJson` (v7+).
3. Utilize a tabela de partições [firmware-cyd/partitions.csv](firmware-cyd/partitions.csv) (dual-OTA + `~1 MB` LittleFS em Flash 4 MB) e grave [firmware-cyd/firmware-cyd.ino](firmware-cyd/firmware-cyd.ino).
4. **Provisionamento via Portal Cativo:** mantenha pressionado o botão físico `BOOT` (`GPIO 0`) por `3 s` para abrir o menu de manutenção, conecte-se à rede `DEX0199-SETUP` (`http://192.168.4.1/`), configure Wi-Fi, `SERVER_URL`, `API_KEY`, `DEVICE_ID` e `escola_id`, e execute a calibração de 4 pontos do touchscreen.

Especificações completas em [firmware-cyd/README.md](firmware-cyd/README.md).

---

## Verificação Automatizada e Gate de Qualidade Pré-Merge

O repositório inclui suítes automatizadas de teste de software, auditoria geométrica 3D e um validador integrado de pré-release (`dev -> main`):

```bash
# 1. Testes unitários e de integração do servidor, segurança e SQLite v4 (16 suítes, 0 warnings)
python -B -W error server/test_server.py

# 2. Auditoria geométrica 3D, óptica, estática e sincronia OpenSCAD
python -B hardware/3d/validar_3d.py

# 3. Gate consolidado de pré-merge para main (6 baterias: zero emojis, links/PNGs, coerência cruzada, servidor, 3D e git)
python -B scripts/validar_release_main.py --strict-git
```

---

## Estrutura do Repositório

| Pasta / Arquivo | Descrição |
| :--- | :--- |
| [server/](server/) | Servidor HTTP em Python (stdlib), API REST segura (cookie `HttpOnly`, anti-CSRF, CSP, rate limit, ETag/304), painel web responsivo com gerador de etiquetas QR, exportação CSV e 16 suítes de testes ([test_server.py](server/test_server.py)). |
| [database/schema/](database/schema/) | Esquema SQLite v4 modular: tabelas, triggers de integridade e imutabilidade, índices compostos, views, dados iniciais e cadastro multi-escola da Rede DF. |
| [database/seeds/](database/seeds/) | Dados de demonstração ([demo.sql](database/seeds/demo.sql)) e inventário completo das 3 caixas do Kit Básico de Robótica GE1 ([kit_ge1.sql](database/seeds/kit_ge1.sql)). |
| [firmware-cyd/](firmware-cyd/) | Firmware v3.0 do Terminal Kiosk (`ESP32-2432S028R`), `dex_link.h` (UART RX `GPIO 35`), áudio `GPIO 26`, RGB `4/16/17`, PWM `GPIO 21`, portal cativo NVS, LittleFS atômico e `partitions.csv`. |
| [firmware-s3/](firmware-s3/) | Firmware v3.0 da Estação Óptica (`ESP32-S3-CAM`), `dex_link.h` (UART TX), `quirc` em `float32` + PSRAM + VGA, Wi-Fi desligado em operação e modo calibração `BOOT` (5 min). |
| [hardware/3d/](hardware/3d/) | Estrutura 3D v2.0 (7 peças planas, mesa `>= 180×180 mm`, `~292 g` PETG/PLA), kernel manifold em Python puro ([cad_kernel.py](hardware/3d/cad_kernel.py), [dimensoes_v2.py](hardware/3d/dimensoes_v2.py), [gerar_stl.py](hardware/3d/gerar_stl.py)), espelho OpenSCAD 1:1 ([totem_dex0199.scad](hardware/3d/totem_dex0199.scad)) e validador pré-impressão ([validar_3d.py](hardware/3d/validar_3d.py)). |
| [docs/](docs/) | Documentação técnica completa: hardware e BOM ([docs/hardware/README.md](docs/hardware/README.md)), guia ilustrado de montagem com 16 pranchas ([docs/hardware/GUIA_MONTAGEM_FISICA.md](docs/hardware/GUIA_MONTAGEM_FISICA.md)), arquitetura, banco de dados, UML e plano de execução ([docs/plano-execucao.md](docs/plano-execucao.md)). |
| [scripts/](scripts/) | Ferramentas automatizadas de engenharia e controle de qualidade de release ([validar_release_main.py](scripts/validar_release_main.py)). |
| [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) | Licenças e atribuições formais das bibliotecas de terceiros (`quirc` ISC, `arduino-esp32` LGPL-2.1, ESP-IDF Apache-2.0 e demais módulos). |

## Licença

Distribuído sob a licença MIT — consulte [LICENSE](LICENSE) e [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
