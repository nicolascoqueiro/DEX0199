# Análise Técnica Multi-Agente e Consenso Final — DEX0199

Este documento consolida a auditoria técnica realizada em **duas rodadas** por **5 agentes especialistas independentes** (um para cada frente do projeto), avaliando tudo o que é **essencial**, o que era **desnecessário, duplicado ou fora de escopo**, e os **defeitos reais** de código, banco de dados, firmware, mecânica 3D e documentação.

---

## 1. Agentes Participantes

| Agente | Escopo Auditado | Arquivos Principais |
| :--- | :--- | :--- |
| **Database Schema Auditor** | Esquema SQLite, triggers, índices, views e seeds | `database/schema/*.sql`, `database/seeds/demo.sql`, `server/db.py` |
| **Backend & Web Auditor** | API HTTP, regras de negócio, segurança, painel web e testes | `server/{dex_server,servicos,test_server}.py`, `server/static/*` |
| **CYD Firmware Auditor** | Terminal Kiosk offline-first, LittleFS, UI e ESP-NOW RX | `firmware-cyd/{firmware-cyd.ino,local_store.h,config.h,User_Setup.h,dex_espnow.h}` |
| **ESP32-S3 Firmware Auditor** | Câmera QVGA, `quirc`, FreeRTOS dual-core e ESP-NOW TX | `firmware-s3/{firmware-s3.ino,qr_reader.h,qr_reader.cpp,config.h,dex_espnow.h}` |
| **Hardware & Docs Auditor** | Modelo 3D OpenSCAD/STL, elétrica, 2D 4K e 10 READMEs | `hardware/3d/*`, `docs/**`, todos os `README.md` |

---

## 2. Matriz de Votação e Consenso Final (`P1`–`P8`)

Todas as 8 propostas estratégicas atingiram **unanimidade (5/5)** na Rodada 2:

| ID | Proposta | Decisão Final | Votos | Status |
| :---: | :--- | :--- | :---: | :---: |
| **`P1`** | Aposentar API legada v1 `/api/kiosk/*` (online-only) e tabela `sessao` | **Aprovado:** removidas **18 rotas legadas** `/api/kiosk/*`, `X-Sessao` e `sessao`. Mantidos `GET /api/kiosk/leitura` (simulador web + fallback HTTP) e `config.ttl_sessao_minutos` (snapshot da CYD). | 5/5 | Aplicado |
| **`P2`** | Enxugar tabelas, colunas, índices e configs mortos no SQLite | **Aprovado:** `24 → 19` tabelas, `16 → 11` índices, `8 → 6` chaves de `config`, `-6` colunas mortas, `schema_version = 3`. Mantidas `escola` (evita reescrever 5 FKs) e `movimentacao_quantidade` (ativa via trigger `23_`). | 5/5 | Aplicado |
| **`P3`** | Eliminar QR duplicado / "fantasma" entre ESP-NOW e fila HTTP | **Aprovado:** `firmware-s3` envia `"apenas_log": okRadio` em `POST /api/camera/leitura`; quando `true`, o servidor grava já `consumida=1` (visível no painel, fora do polling). CYD ganha `ENABLE_WEB_SIMULATOR`, `POLL_QR_MS = 2000` e dedup de `15 s` (`JANELA_LEITURA_S`). | 5/5 | Aplicado |
| **`P4`** | Correções críticas e enxugamento no `firmware-cyd` | **Aprovado:** corrigido **underflow de `unsigned long`** que deslogava o operador instantaneamente após login/toque; `servidorOK` restrito a `2xx`; escrita atômica + recuperação `.tmp` + proteção contra linha corrompida (*poison pill*) + `esp_random()` no UUID; 4 divergências offline/servidor corrigidas; fontes não usadas removidas de `User_Setup.h`. | 5/5 | Aplicado |
| **`P5`** | Robustez dual-core e enxugamento no `firmware-s3` | **Aprovado:** ACK ampliado (`45→120 ms` inicial, `25→70 ms` varredura); `HTTP_TIMEOUT_MS = 2000`; `wifiMutex` entre Core 0 e Core 1; `WiFiClientSecure` alocado no heap apenas em HTTPS; `ultimoCanalCyd` atualizado na reconexão; limpeza de memória em falha da câmera; exibido `espnow_ack` em `/`; removidos `jpeg_quality`, `eccLevel` e *dead store*. | 5/5 | Aplicado |
| **`P6`** | Revisão geométrica e de segurança no hardware 3D (`v0.3`) | **Aprovado:** corrigidos 10 defeitos mecânicos reais (detalhados na Seção 4), mantendo envelope `170 × 175 × 223 mm` (compatível com mesa `180³ mm`) e baixo custo. | 5/5 | Aplicado |
| **`P7`** | Higiene de assets e documentação | **Aprovado:** removido `desenho_tecnico_3d.svg` obsoleto; mantidos pares 4K `.svg/.png`; `totem_3d_montado_v02.png` rotulado como *render conceitual ilustrativo (v0.2)*; preservados 4 PNGs históricos em `docs/banco-de-dados/img/` com aviso de obsolescência. | 5/5 | Aplicado |
| **`P8`** | Alinhamento completo dos 10 `README.md` e `plano-execucao.md` | **Aprovado:** toda a documentação reescrita/alinhada à arquitetura v2.1 offline-first (`SERVER_URL`, `ESP-NOW + ACK`, `LittleFS`, schema v3, hardware v0.3). | 5/5 | Aplicado |

---

## 3. O Que Foi Removido (Fora de Escopo / Morto / Duplicado)

### Banco de Dados (`database/schema/` — `schema_version: 2 → 3`)
- **5 tabelas removidas:** `permissao` (`02_`), `experiencia_docente` (`03_`, *write-only*), `sessao` (`04_`, legada v1), `sync_estado` e `sync_fila` (`11_`, substituídas por `sync_evento_aplicado` + fila na `LittleFS` da CYD).
- **6 colunas mortas removidas:** `escola.sincronizado_em`, `autorizacao_sessao.sem_autorizacao`, `pesquisa.experiencia_id`, `feedback.enviado`, `movimentacao_quantidade.observacao`, `auditoria.enviado_syslog`. *(Nota: `escola` e `movimentacao_quantidade` foram mantidas por integridade referencial/triggers.)*
- **5 índices redundantes/mortos removidos:** `idx_sessao_usuario`, `idx_auditoria_enviado`, `idx_sync_fila_pendente`, `idx_registro_experiencia`, `idx_registro_item`.
- **2 chaves de `config` removidas:** `ultima_sync_ntp`, `janela_relogio_horas`.

### Backend e Painel Web (`server/`)
- **18 rotas legadas `/api/kiosk/*` removidas** (restou apenas `GET /api/kiosk/leitura`), mais header CORS `X-Sessao`, parser `form-urlencoded` não usado e autenticação insegura via `?key=` / bypass com `api_key == ""`.
- **`servicos.py` (`-101` linhas líquidas):** removidos `hashlib`, `secrets`, `ESTADOS_ITEM`, `linha()`, `Ctx.sessao_id` e 10 funções exclusivas do modo v1 online-only.
- **`dex_server.py` (`-95` linhas líquidas):** removido `threading` não usado; `VERSAO = "2.1.0"`.
- **`style.css` / `index.html`:** removidas 4 variáveis CSS não usadas (`--primary-h`, `--ok`, `--warn`, `--danger`), seletor `textarea`, `id`s ociosos (`form-config`, `form-simular`) e argumento `event` morto em `fecharModal()`.

### Firmwares (`firmware-cyd/` e `firmware-s3/`)
- **`User_Setup.h`:** removidas fontes não utilizadas (`LOAD_FONT2/4/6/7/8`, `LOAD_GFXFF`, `SMOOTH_FONT`, `SPI_TOUCH_FREQUENCY`), reduzindo tamanho do binário em flash.
- **`dex_espnow.h` (ambas as cópias idênticas):** removido `#include <string.h>` não utilizado (`SHA-256` validado igual entre `firmware-cyd/` e `firmware-s3/`).
- **`firmware-cyd.ino`:** removidos 13 protótipos redundantes, duplicidade de `#define TFT_BL 21` e caixa de status vazia na tela de feedback.
- **`firmware-s3`:** removidos `cfg.jpeg_quality = 12` (ignorado em `PIXFORMAT_GRAYSCALE`), `QrReadResult::eccLevel` e *dead store* em `qr_reader.cpp`.

### Hardware e Assets
- **Excluído:** `docs/hardware/img/desenho_tecnico_3d.svg` (diagrama v0.2 órfão).
- **Removido de `gerar_stl.py`:** constante morta `PATH_SVG`.

---

## 4. Principais Bugs Corrigidos

### Críticos / Segurança
1. **Logout instantâneo na CYD (`firmware-cyd.ino`):** `agora - inicioAtividade > sessaoTtlMs` causava *underflow* em `unsigned long` (`~4,29×10⁹ ms`) sempre que toque ou login atualizava `inicioAtividade = millis()` depois da leitura de `agora`. Corrigido usando `millis() - inicioAtividade`.
2. **Escalação silenciosa para `admin` no sync (`server/servicos.py`):** eventos em `POST /api/sync/lote` com `usuario_tag` vazia ou desconhecida caíam no usuário técnico do painel. Agora são **rejeitados como `sync_conflito`** com alerta em auditoria.
3. **Crash offline em trigger SQL (`21_trg_alerta_sem_autorizacao.sql`):** monitor sem autorização emprestando com `relogio_confiavel = 0` falhava no `INSERT INTO auditoria` (violando sanidade temporal). Corrigido propagando `NEW.relogio_confiavel`.
4. **Auth HTTP antes da leitura do corpo (`server/dex_server.py`):** removida aceitação de `?key=` na URL e bypass de chave vazia; validação movida para antes de `_ler_corpo()`, com `Handler.timeout = 15 s` e tratamento de `Content-Length` inválido (`400`).
5. **XSS / quebra por apóstrofo no painel web (`server/static/app.js`):** substituído `onclick='abrirModal*(${JSON.stringify(...)})'` por lookup via `itensCache`, `tiposCache` e `usuariosCache` por `id`, além de escapar `'` (`&#39;`) em `esc()`.

### Integridade de Dados e Paridade Offline ↔ Servidor
- **Triggers SQL:** `20_trg_emprestimo.sql` agora bloqueia `UPDATE estado='removido'` de item com empréstimo aberto; `24_trg_ocorrencias.sql` impede ressuscitar item `removido` e faz `trg_encontro_parcial` abater **apenas a perda aberta mais antiga** (populando `resolvida_por`/`resolucao`).
- **Transações aninhadas (`server/db.py`):** `transacao(conn)` passou a suportar `SAVEPOINT`, garantindo atomicidade de cada evento + `sync_evento_aplicado` em `sync_lote`.
- **Regras de negócio:** empréstimo `casa` não vincula nem trava `experiencia` aberta; devolução de `removido_pendente` permitida (e 2ª remoção bloqueada com `409`); paridade restaurada na CYD para `casa` por quantidade, aula do docente correto, bloqueio de `perdido`/`furto` repetido e conferência por chave única (sem duplicar por rótulo).
- **Seed offline (`local_store.h`):** alinhado a `database/seeds/demo.sql` (incluído `DEX-CX-RES` `500/500` e rótulo `"Protoboard 830 pts #1"`).

### Hardware 3D (`hardware/3d/totem_dex0199.scad` e `gerar_stl.py` — v0.3)
1. **Torres M3 da CYD flutuando `1.2 mm`:** ancoradas no fundo do rebaixo (`Y = 1.8 mm`, altura `6.2 mm`).
2. **Colisão `Jack P4 / KCD1 × 6×AA`:** baia `6×AA` deslocada para **`Y = 90..154 mm`** (**`18 mm` livres atrás**!), guia rebaixada para `9 mm` e rasgo `12×7 mm`.
3. **Caixa da `ESP32-S3` pequena (`40×26 mm` int.):** ampliada para **`66 × 36 × 26 mm` ext. (`60 × 30 × 23 mm` int.)** + `LENS_OFFSET_X = 0.0` paramétrico (comporta Freenove/N16R8 e XIAO; altura total `223.0 mm`).
4. **Torres da tampa traseira sobrepondo a tampa:** recuadas para `Y = 166..172 mm` com furos coaxiais (`4.5/158.5`, `4.5/40.5`).
5. **Furos M3 do braço dentro do mastro oco:** movidos para **abas externas acessíveis** (`Y = 24..72 mm`, furos em `X = 146/162, Y = 28/68`).
6. **Guias `PN532` apertadas (`41.0 < 42.0 mm`):** vão livre ampliado para **`42.5 mm`**.
7. **Clip `T5` cortado a `-35°`:** reposicionado em `z = 7.0, d = 6.0, h = 4.5 mm` (livre do recorte e abaixo do PCB da CYD); textos internos fundidos em `Y = WALL`; folga de `0.5 mm` entre batente QR (`Y=96.0`) e flange do painel (`Y=96.5`).
8. **Parafusos da CYD no BOM:** reduzidos de `M3×10` para **`M3×6 mm`** (evita trincar o vidro do touchscreen!), somados `4× M3×6 mm` (placa de energia) e `8× porcas M3`.
9. **Alças *zip-tie* e gravações:** folga interna ampliada (`5.4 × 3.8 mm`) e texto `T1/T2` afastado de `Z3`.
10. **Paridade `gerar_stl.py`:** fechada fresta de `3 mm` na parede NFC, aberto passa-cabo `10×10 mm` no teto sob o mastro, recorte real em `Z ≥ BASE_H + WALL` (painel `65.3 mm`), `KCD1` corrigido (`15 → 13 mm`) e adicionadas as 5 frestas de ventilação na tampa.

---

## 5. Recomendações Futuras (Pós-Piloto)

Itens **intencionalmente deixados fora do MVP** para manter baixo custo e simplicidade:
- Trocar senha padrão (`admin`/`admin`) e `API_KEY` em `server/config.json` (ou variáveis `DEX_*`) antes de expor em rede escolar/nuvem;
- Em deploy HTTPS na nuvem, substituir `clientSec->setInsecure()` por certificado raiz (CA pinning) nos firmwares;
- Validar foco da câmera (`LENS_OFFSET_X` / `CAM_HEIGHT_ABOVE_PAD`) e calibração do touch (`TOUCH_*`) com paquímetro e o lote real de placas antes da impressão definitiva (ver [docs/plano-execucao.md](plano-execucao.md)).
- Se necessário em futuras versões, persistir sessão de conferência de inventário em `LittleFS` (hoje volátil em RAM durante a leitura na CYD).
