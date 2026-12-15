# Sistema de Inventário e Gestão Maker — DEX0199 (v2.0)

Sistema embarcado distribuído de baixo custo para controle de inventário, empréstimos (`BANCADA` e `CASA`), gestão de aulas (experiências pedagógicas), ocorrências, conferência de estoque e coleta opcional de feedback em laboratórios Maker. O desenvolvimento físico utiliza as 4 placas embarcadas do projeto em conjunto com os recursos disponíveis nas **3 caixas do Kit Básico de Robótica GE1 de uma escola** ([database/seeds/kit_ge1.sql](database/seeds/kit_ge1.sql)), mantendo a arquitetura de software e banco de dados preparada para replicação multi-escola na Rede Mais Ciência (DF).

## Versões dos Subsistemas

| Subsistema | Diretório | Versão | Tecnologia Principal |
| :--- | :--- | :---: | :--- |
| Servidor Local e Painel Web | [server/](server/) | `v2.0.0` | Python 3.8+ (stdlib), HTTP/HTTPS, Cookie `HttpOnly` + `scrypt` |
| Banco de Dados Relacional | [database/](database/schema/) | `Schema v4` | SQLite em modo `WAL`, triggers de imutabilidade e migração automática |
| Terminal Kiosk (`ESP32 CYD`) | [firmware-cyd/](firmware-cyd/) | `v3.0.0-uart` | `ESP32-2432S028R`, `TFT_eSPI` (`HSPI`), `PN532` I2C, `DS3231`, `LittleFS` |
| Estação Óptica (`ESP32-S3`) | [firmware-s3/](firmware-s3/) | `v3.0.0-uart` | `ESP32-S3-CAM` (`OV2640` VGA), `quirc` (`float32`), UART 1-fio (`Wi-Fi OFF`) |
| Gabinete Mecânico 3D | [hardware/3d/](hardware/3d/) | `v2.0` | 7 peças manifold em Python/OpenSCAD, porcas M3 cativas (`~292 g` PETG/PLA) |

---

## Arquitetura v2.0 (Link Serial 1-Fio + Offline-First + Multi-Escola)

Projetado para ambientes escolares com Wi-Fi instável, requisitos estritos de privacidade/LGPD envolvendo menores e manutenção simplificada, o sistema mantém o rádio Wi-Fi da câmera permanentemente desligado em operação normal e concentra a sincronização assíncrona no Terminal Kiosk:

```mermaid
flowchart LR
    subgraph S3["Estacao Optica (ESP32-S3-CAM - v3.0)"]
        S3_A["OV2640 VGA 640x480 + quirc float32 (Core 0)"]
        S3_B["Wi-Fi OFF em operacao normal (LGPD)"]
        S3_C["BOOT 3 s: SoftAP DEX-CAM-CAL (5 min) para foco"]
    end

    subgraph CYD["Terminal Kiosk (ESP32 CYD 2.8 - v3.0)"]
        CYD_A["Display HSPI + Touch VSPI + PN532 I2C + DS3231"]
        CYD_B["Audio IO26 (Buzzer Kit GE1 ou Speaker 8 Ohm) + RGB"]
        CYD_C["LittleFS 1088 KB: /catalogo.json + /fila.jsonl (UUID v4)"]
        CYD_D["BOOT 3 s: Menu MANUTENCAO (Portal NVS + Calibrar Touch)"]
    end

    subgraph SRV["Servidor Central + Painel Web (Python + SQLite WAL)"]
        SRV_A["API REST: /api/sync/lote e /api/sync/snapshot (ETag/304)"]
        SRV_B["Auth Cookie HttpOnly + scrypt + Anti-CSRF + CSP"]
        SRV_C["Schema v4 Multi-Escola + Quarentena + Backup Diario"]
    end

    S3 -->|"UART 1-fio 115200 bps (S3 TX -> CYD P3 IO35, QR/HB XOR-8)"| CYD
    CYD -->|"Wi-Fi assincrono (POST lote / GET snapshot 304)"| SRV
```

### Fundamentos Técnicos

- **Privacidade e conformidade LGPD por padrão:** a estação óptica ESP32-S3 executa com `WiFi.mode(WIFI_OFF)` em rotina escolar, eliminando transmissões de vídeo na rede local. Para ajuste óptico na bancada, a retenção física do botão `BOOT` (`GPIO 0`) por `3 s` habilita um SoftAP temporário isolado (`DEX-CAM-CAL`, desligamento automático em `5 min`).
- **Determinismo e ausência de interferência entre terminais:** o link serial físico de 1 fio (`S3 TX -> CYD P3 GPIO 35`) substitui o ESP-NOW broadcast, reduz consumo e aquecimento da S3, dedica o `Core 0` à decodificação `quirc` em `VGA 640×480` (`float32`, mantendo o `Core 1` livre para `loop()`) e elimina *crosstalk* entre bancadas.
- **Provisionamento sem recompilação:** a ESP32-S3 utiliza binário universal sem credenciais gravadas; a CYD persiste Wi-Fi primário/secundário, `SERVER_URL`, `API_KEY`, `DEVICE_ID`, `escola_id` e calibração do touchscreen em NVS pelo menu `MANUTENCAO`, acessível mantendo pressionado o botão físico `BOOT` (`GPIO 0`) por `3 s`.
- **Operação escolar aderente à rotina de sala:** estudantes não portam crachá próprio; somente **Docentes**, **Monitores** (autorizados por docente) e **Administradores** operam o terminal, com campo opcional de turma/equipe (`turma_beneficiario`), **Devolução Expressa** na tela inicial (`< 1,5 s` sem autenticação) e **feedback pós-aula opcional** (`feedback_obrigatorio = '0'`).
- **Resiliência offline-first e tolerância a quedas de energia:** armazenamento em `LittleFS` com recuperação automática de `.tmp`, geração de UUID v4 por TRNG (`esp_fill_random`), cache condicional `ETag`/`304 Not Modified` (redução superior a 99% nas escritas em flash durante ociosidade), quarentena anti-*poison-pill* e backup rotativo diário do SQLite.

---

## Implantação e Operação (Passo a Passo)

### 1. Servidor Local e Banco de Dados SQLite (Python 3.8+ stdlib, sem dependências externas)

Execute um dos comandos abaixo a partir da raiz do repositório:

```bash
# 1) Ambiente de demonstracao (cria o banco inicial com dados de teste)
python server/dex_server.py

# 2) Demonstracao + catalogo do Kit Basico de Robotica GE1 (use --reset se o banco ja existir)
python server/dex_server.py --reset --kit-ge1

# 3) Ambiente de producao limpo com o catalogo do Kit GE1 (sem dados de demonstracao)
python server/dex_server.py --reset --sem-demo --kit-ge1
```

> **Nota sobre `--kit-ge1` e `--sem-demo`:** essas opções são aplicadas na criação do banco SQLite. Caso o arquivo `.db` já exista de uma execução anterior, informe `--reset` para recriá-lo (ou especifique um novo caminho com `--db`). Para personalizar porta, `api_key` ou TLS/HTTPS, copie [server/config.example.json](server/config.example.json) para `server/config.json`.

Na inicialização, o servidor:
- Cria ou migra automaticamente o banco SQLite (`schema_version = 4`, modo `WAL`, `PRAGMA foreign_keys = ON`) a partir de `database/schema/*.sql`, salvando-o por padrão em `%LOCALAPPDATA%\DEX0199\dex0199.db` (Windows, fora do OneDrive) ou `server/dados/dex0199.db` (Linux/macOS), com backups rotativos diários na subpasta `backups/`;
- Quando iniciado sem `--sem-demo`, carrega [database/seeds/demo.sql](database/seeds/demo.sql) (crachás de teste `4D:87:4E:07` Professor e `C0:3E:35:5C` Monitor, 5 itens físicos e caixas de jumpers/resistores);
- Imprime no terminal o endereço `SERVER_URL` de rede local (ex.: `http://192.168.1.100:8000`) e a `API_KEY` ativa;
- Disponibiliza o painel web em `http://localhost:8000/` protegido por cookie de sessão `HttpOnly; SameSite=Strict` e hash `scrypt` (credenciais iniciais `admin` / `admin`, com troca obrigatória recomendada no primeiro acesso).

Detalhes completos em [server/README.md](server/README.md) e [docs/banco-de-dados/README.md](docs/banco-de-dados/README.md).

### 2. Montagem Física, Kit GE1 e Impressão 3D Validada (`docs/hardware/` + `hardware/3d/`)

Antes de fatiar o gabinete ou energizar qualquer placa, siga integralmente a documentação de hardware (incluindo a remoção obrigatória do resistor `R4` de `200 Ω` no `DS3231 ZS-042` e o teste `<= 3,40 V` no `PN532`):

- **Especificação técnica, BOM integrada ao Kit GE1 e pinagem:** [docs/hardware/README.md](docs/hardware/README.md)
- **Manual ilustrado completo (16 pranchas técnicas e cortes 3D reais A-A/B-B/C-C, mapa de solda S1–S6, driver `BC547`, 28 parafusos M3 e 4 testes `DT830B`):** [docs/hardware/GUIA_MONTAGEM_FISICA.md](docs/hardware/GUIA_MONTAGEM_FISICA.md)

Para regenerar e auditar matematicamente as 7 peças STL antes da impressão FDM:

```bash
python -B hardware/3d/gerar_stl.py
python -B hardware/3d/validar_3d.py
```

### 3. Gravação da Estação Óptica (`firmware-s3/`) — Binário Universal

1. Instale a biblioteca **`ArduinoJson` (v7+)** pelo Gerenciador de Bibliotecas da Arduino IDE.
2. Confirme o modelo da placa em [firmware-s3/config.h](firmware-s3/config.h) (padrão: `CAMERA_MODEL_ESP32S3_EYE` para Freenove WROOM-CAM / N16R8 / EYE; suporta também `CAMERA_MODEL_XIAO_ESP32S3` e `CAMERA_MODEL_ESP32S3_CAM_LCD`). Nenhuma credencial Wi-Fi ou de servidor precisa ser gravada na S3.
3. Configure na Arduino IDE: **Board: `ESP32S3 Dev Module`**, **`PSRAM: OPI PSRAM`** (obrigatório para captura `VGA 640×480` em etiquetas de `20–30 mm`), **`USB CDC On Boot: Enabled`** e **`Partition Scheme: Default 4MB`** (ou `Huge APP`), e grave [firmware-s3/firmware-s3.ino](firmware-s3/firmware-s3.ino).
4. **Calibração do foco óptico:** mantenha `BOOT` (`GPIO 0`) pressionado por `3 s`, conecte-se ao SoftAP `DEX-CAM-CAL` (senha `dexcal0199`), abra `http://192.168.4.1/`, ajuste a lente sobre um QR `25×25 mm` no berço (`d = 175 mm`) e selecione **Concluir e Desligar Wi-Fi** (ou pressione `BOOT` novamente; timeout automático de `5 min`).

Especificações completas em [firmware-s3/README.md](firmware-s3/README.md).

### 4. Gravação e Provisionamento do Terminal Kiosk (`firmware-cyd/`)

1. Instale pelo Gerenciador de Bibliotecas da Arduino IDE: `TFT_eSPI`, `XPT2046_Touchscreen`, `Adafruit PN532`, `Adafruit BusIO`, `RTClib` e `ArduinoJson` (v7+).
2. Substitua `Documents\Arduino\libraries\TFT_eSPI\User_Setup.h` pelo arquivo [firmware-cyd/User_Setup.h](firmware-cyd/User_Setup.h) (contém `#define USE_HSPI_PORT` obrigatório para evitar conflito com o touchscreen em `VSPI`). Em placas `CYD2USB` com controlador `ST7789`, comente `#define ILI9341_2_DRIVER` e descomente as 3 linhas do bloco `ST7789_DRIVER` no mesmo arquivo.
3. Configure na Arduino IDE: **Board: `ESP32 Dev Module`** e **`Partition Scheme: Custom`** utilizando [firmware-cyd/partitions.csv](firmware-cyd/partitions.csv) (dual-OTA + `1088 KB` LittleFS em Flash `4 MB`; fallback compatível com `Huge APP`), e grave [firmware-cyd/firmware-cyd.ino](firmware-cyd/firmware-cyd.ino).
4. **Provisionamento e calibração (sem recompilar):** mantenha pressionado o botão físico **`BOOT` (`GPIO 0`) por `3 s`** para abrir a tela **`MANUTENCAO`**:
   - Toque em **`PORTAL WI-FI`** para iniciar o SoftAP **`DEX0199-SETUP`** (senha **`dex0199setup`**, timeout `10 min`), acesse `http://192.168.4.1/` e salve Wi-Fi, `SERVER_URL`, `API_KEY`, `DEVICE_ID` e `escola_id` na NVS;
   - Toque em **`CALIBRAR TOUCH`** na tela de manutenção para executar a calibração interativa de 4 pontos diretamente no display da CYD.

Especificações completas em [firmware-cyd/README.md](firmware-cyd/README.md).

---

## Verificação Automatizada e Gate de Qualidade Pré-Merge

O repositório inclui suítes automatizadas de teste de software, auditoria geométrica 3D e um validador integrado de pré-release (`dev -> main`):

```bash
# 1. Testes unitarios e de integracao do servidor, seguranca e SQLite v4 (16 suites, 0 warnings)
python -B -W error server/test_server.py

# 2. Auditoria geometrica 3D, optica, estatica e sincronia OpenSCAD
python -B hardware/3d/validar_3d.py

# 3. Gate consolidado de pre-merge para main (6 baterias: zero emojis, links/PNGs, coerencia cruzada, servidor, 3D e git)
python -B scripts/validar_release_main.py --strict-git
```

---

## Estrutura do Repositório

| Pasta / Arquivo | Descrição |
| :--- | :--- |
| [server/](server/) | Servidor HTTP/HTTPS em Python (stdlib), API REST segura (cookie `HttpOnly`, anti-CSRF, CSP, rate limit, `ETag/304`), painel web responsivo com gerador de etiquetas QR, exportação CSV e 16 suítes de testes ([test_server.py](server/test_server.py)). |
| [database/schema/](database/schema/) | Esquema SQLite v4 modular: tabelas, triggers de integridade e imutabilidade, índices compostos, views, dados iniciais e cadastro multi-escola da Rede DF. |
| [database/seeds/](database/seeds/) | Dados de demonstração ([demo.sql](database/seeds/demo.sql)) e inventário completo das 3 caixas do Kit Básico de Robótica GE1 ([kit_ge1.sql](database/seeds/kit_ge1.sql)). |
| [firmware-cyd/](firmware-cyd/) | Firmware `v3.0.0-uart` do Terminal Kiosk (`ESP32-2432S028R`), `dex_link.h` (UART RX `GPIO 35`), áudio `GPIO 26`, RGB `4/16/17`, PWM `GPIO 21`, portal cativo NVS, `LittleFS` atômico e `partitions.csv`. |
| [firmware-s3/](firmware-s3/) | Firmware `v3.0.0-uart` da Estação Óptica (`ESP32-S3-CAM`), `dex_link.h` (UART TX), `quirc` em `float32` (`Core 0`) + PSRAM + VGA, Wi-Fi desligado em operação e calibração `BOOT` (`5 min`). |
| [hardware/3d/](hardware/3d/) | Estrutura 3D `v2.0` (7 peças manifold em [stl/](hardware/3d/stl/), 6 sem suportes + suporte *tree* interno na Peça 02, mesa `>= 180×180 mm`, `~292 g` PETG/PLA), kernel em Python puro ([cad_kernel.py](hardware/3d/cad_kernel.py), [dimensoes_v2.py](hardware/3d/dimensoes_v2.py), [gerar_stl.py](hardware/3d/gerar_stl.py)), espelho OpenSCAD 1:1 ([totem_dex0199.scad](hardware/3d/totem_dex0199.scad)) e validador pré-impressão ([validar_3d.py](hardware/3d/validar_3d.py)). |
| [docs/](docs/) | Documentação técnica completa: [hardware e BOM](docs/hardware/README.md), [guia ilustrado de montagem com 16 pranchas](docs/hardware/GUIA_MONTAGEM_FISICA.md), [arquitetura da aplicação](docs/aplicacao/README.md), [banco de dados](docs/banco-de-dados/README.md), [casos de uso](docs/casos-de-uso/README.md), [diagramas UML](docs/uml/README.md) e [plano de execução](docs/plano-execucao.md). |
| [scripts/](scripts/) | Ferramentas automatizadas de engenharia e gate de qualidade pré-merge ([validar_release_main.py](scripts/validar_release_main.py)). |
| [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) | Licenças e atribuições formais das bibliotecas de terceiros (`quirc` ISC, `arduino-esp32` LGPL-2.1, ESP-IDF Apache-2.0 e demais módulos). |

## Licença

Distribuído sob a licença MIT — consulte [LICENSE](LICENSE) e [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
