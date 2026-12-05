# Sistema de Inventário e Gestão Maker — DEX0199

Sistema embarcado distribuído para controle de inventário, empréstimos (`BANCADA` e `CASA`), gestão de aulas (experiências pedagógicas), ocorrências, conferência de estoque e coleta de feedback em laboratórios Maker.

## Arquitetura do MVP (Offline-First + Sincronização Automática)

Pensado para **ambientes escolares onde o Wi-Fi falha**, o sistema opera **100% offline** nas placas e sincroniza automaticamente com o servidor central (local ou na nuvem) assim que encontra conexão:

```
┌─────────────────────────────┐   ESP-NOW (sem Wi-Fi!)   ┌──────────────────────────────────┐
│  Estação Óptica (ESP32-S3)  │ ───────────────────────► │    Terminal Kiosk (ESP32 CYD)    │
│  Câmera + QrReader (quirc)  │                          │  Touch 2.8" + NFC PN532 + RTC    │
└─────────────────────────────┘                          │  LittleFS (~900 KB):             │
                                                         │   • /catalogo.json (cache local) │
                                                         │   • /fila.jsonl (eventos offline)│
                                                         └────────────────┬─────────────────┘
                                                                          │
                                                Quando houver Wi-Fi       │ POST /api/sync/lote
                                                (HTTP local ou HTTPS)     ▼ GET  /api/sync/snapshot
                                                         ┌──────────────────────────────────┐
                                                         │   Servidor Central + Painel Web  │
                                                         │   server/dex_server.py (SQLite)  │
                                                         │   • Ordem cronológica (RTC)      │
                                                         │   • Idempotência por UUID        │
                                                         └──────────────────────────────────┘
```

### Por que essa arquitetura?
- **Funciona sem internet e sem roteador:** a CYD valida login, empréstimos, devoluções, aulas, ocorrências e conferências direto na flash interna (`LittleFS`, ~900 KB = milhares de eventos), enquanto a câmera S3 envia os QR Codes direto para a CYD via rádio **ESP-NOW** (~5 ms).
- **Sincronização automática e segura:** ao reconectar no Wi-Fi, a CYD envia a fila `/fila.jsonl` em lotes para `/api/sync/lote` (processados em **ordem cronológica** pelo horário do RTC e sem duplicação graças ao UUID de cada evento), remove apenas os confirmados e atualiza seu catálogo local (`/api/sync/snapshot`).
- **Servidor configurável (escola ou nuvem):** o servidor Python + SQLite (zero dependências externas) aceita tanto IP local (`http://192.168.1.100:8000`) quanto URL na nuvem (`https://...`), bastando ajustar `SERVER_URL` no `config.h`.

---

## Casos de Uso (UML)

Fontes PlantUML e detalhes dos atores em [docs/casos-de-uso/uml/](docs/casos-de-uso/uml/README.md).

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
Na raiz do repositório, execute:

```bash
python server/dex_server.py
```

Ao iniciar, o servidor:
- Cria automaticamente o banco SQLite a partir de `database/schema/*.sql` e carrega dados de demonstração (`database/seeds/demo.sql`), incluindo os dois crachás NFC já usados nos testes (`4D:87:4E:07` como Professor e `C0:3E:35:5C` como Monitor) e 5 itens de exemplo (`DEX-0001` a `DEX-0005`);
- Imprime no terminal o **IP local** (ex.: `192.168.1.100`), a porta (`8000`) e a `API_KEY`;
- Disponibiliza o painel web em `http://localhost:8000/` (usuário `admin`, senha `admin` — configurável em [server/config.json](server/config.json)).

> **Dica Windows:** na primeira execução, permita o acesso do Python no Firewall do Windows para redes privadas, para que as ESP32 consigam alcançar a porta `8000`.

### 2. Gravar o Terminal Kiosk (`firmware-cyd/`)
1. Edite [firmware-cyd/config.h](firmware-cyd/config.h) com seu `WIFI_SSID`, `WIFI_PASS` e o `SERVER_HOST` impresso pelo servidor.
2. Copie [firmware-cyd/User_Setup.h](firmware-cyd/User_Setup.h) para dentro da pasta da biblioteca `TFT_eSPI`.
3. Instale via Gerenciador de Bibliotecas da Arduino IDE: `TFT_eSPI`, `XPT2046_Touchscreen`, `Adafruit PN532`, `Adafruit BusIO`, `RTClib`, `ArduinoJson`.
4. Selecione a placa **ESP32 Dev Module** e faça o upload de [firmware-cyd/firmware-cyd.ino](firmware-cyd/firmware-cyd.ino).

Mais detalhes de pinagem e calibração em [firmware-cyd/README.md](firmware-cyd/README.md).

### 3. Gravar a Estação Óptica (`firmware-s3/`)
1. Edite [firmware-s3/config.h](firmware-s3/config.h) com seu `WIFI_SSID`, `WIFI_PASS`, `SERVER_HOST` e selecione o modelo da sua placa ESP32-S3 com câmera.
2. Instale apenas `ArduinoJson` (o decodificador de QR Code `quirc` já está embutido em `firmware-s3/src/quirc/`).
3. Selecione **ESP32S3 Dev Module** (com **PSRAM: OPI PSRAM** se sua placa tiver PSRAM) e faça o upload de [firmware-s3/firmware-s3.ino](firmware-s3/firmware-s3.ino).
4. Acesse `http://<IP_DA_S3>/` no navegador para ver a imagem da câmera e ajustar o foco.

Mais detalhes em [firmware-s3/README.md](firmware-s3/README.md).

### 4. Testar o Fluxo Completo
1. Abra o painel web (`http://localhost:8000/`) e veja `cyd-01` e `s3-01` ficarem **online** em **Visão Geral**.
2. Aproxime um crachá NFC no leitor PN532 do CYD (se for um crachá novo, o UID aparecerá na tela do CYD e em *Últimas Leituras* no painel — basta cadastrá-lo em **Usuários**).
3. No menu do CYD:
   - Toque em **AULA → INICIAR AULA** (como professor);
   - Toque em **EMPRESTIMO**, escolha `BANCADA` ou `CASA` e aponte um QR Code (ex.: `DEX-0001`) para a câmera ESP32-S3 ou aproxime uma tag NFC;
   - Para devolver, basta ler o mesmo item novamente;
   - Teste também **CADASTRAR**, **INVENTARIO**, **OCORRENCIA**, **CONFERIR** e encerramento de aula com **FEEDBACK (1 a 5)**.

---

## Estrutura do Repositório

| Pasta / Arquivo | Descrição |
| :--- | :--- |
| [server/](server/) | Servidor local Python (stdlib), API REST, painel web e testes automatizados (`test_server.py`). |
| [database/schema/](database/schema/) | Esquema SQLite modular (tabelas, triggers, índices, views e dados iniciais). |
| [database/seeds/](database/seeds/) | Dados de demonstração (`demo.sql`). |
| [firmware-cyd/](firmware-cyd/) | Firmware do Terminal Kiosk (ESP32-2432S028 / Cheap Yellow Display). |
| [firmware-s3/](firmware-s3/) | Firmware da Estação Óptica (ESP32-S3 + câmera + `quirc` embutido). |
| [hardware/3d/](hardware/3d/) | Protótipo 3D paramétrico (`totem_dex0199.scad`), gerador Python e STLs prontos. |
| [docs/](docs/) | Documentação de hardware, banco de dados, aplicação e casos de uso. |
| [docs/plano-execucao.md](docs/plano-execucao.md) | Plano de execução em 5 fases e análise de riscos para implantação escolar. |

## Licença

Distribuído sob a licença MIT. Consulte [LICENSE](LICENSE).
