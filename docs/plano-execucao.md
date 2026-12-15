# Plano de Execução e Validação — DEX0199 v2.0

Este documento estabelece o roteiro técnico de montagem, validação em bancada, operação piloto em **uma unidade escolar** (utilizando as 4 placas embarcadas do projeto em conjunto com as 3 caixas do **Kit Básico de Robótica GE1** da escola) e critérios de padronização para futura replicação na rede.

---

## 1. Riscos Técnicos Mitigados na Arquitetura v2.0

| Risco Identificado na Revisão Anterior (v0.1/v1) | Mitigação Implementada na Revisão v2.0 |
| :--- | :--- |
| **Stream de câmera HTTP exposto na rede escolar (LGPD/ECA)** | Rádio Wi-Fi da ESP32-S3 mantido permanentemente desligado (`WiFi.mode(WIFI_OFF)`); SoftAP isolado `DEX-CAM-CAL` ativa apenas sob retenção física de `BOOT` por 3 s com desligamento automático em 5 min. |
| **Conflito de canal Wi-Fi/ESP-NOW e *crosstalk* entre terminais** | Substituição integral por **link serial UART 1-fio** (`S3 TX -> CYD P3 GPIO 35`, `115200 bps 8N1` com checksum XOR-8). Ausência total de rádio na S3. |
| **Conflito `VSPI` na CYD e expiração prematura de sessão** | Definição obrigatória de `#define USE_HSPI_PORT` em `User_Setup.h`, remoção de IRQ no `GPIO 36` (Errata ESP32 §3.11) e controle temporal consistente em `loop()`. |
| **Instabilidade de energia (`4×AA + MP1584EN`) e sobrecarga na `CR2032`** | Alimentação regulada por fonte USB-C `5 V / 3 A` INMETRO + `PTC 2,0 A` + `TVS SMBJ5.0A` + capacitores `470 µF/100 nF` (Caixa 1 do Kit GE1); remoção obrigatória de `R4` (`200 Ω`) no `DS3231 ZS-042`; alimentação do `PN532` pelo barramento `+5V_SYS`. |
| **Iluminação fraca de LEDs brancos diretamente em `3,3 V`** | Acionamento dos 2 LEDs brancos `5 mm` (Caixa 1) em `+5V_SYS` por meio de transistor `BC547` (Caixa 1) + resistor de base `1 kΩ` (Caixa 2), consumindo apenas `2,6 mA` do `GPIO 2` da S3. |
| **Recompilação de firmware por unidade escolar** | Binário universal único para a S3 e binário universal para a CYD com provisionamento via Portal Cativo (`DEX0199-SETUP`) em NVS, calibração de touch em 4 pontos e tabela `partitions.csv` dual-OTA. |
| **Gargalo operacional em trocas de turma** | **Devolução Expressa** (`< 1,5 s` sem autenticação), troca rápida de operador, **feedback pós-aula opcional** (`feedback_obrigatorio = '0'`) e campo opcional `turma_beneficiario`. |
| **Desgaste de Flash LittleFS e corrupção por corte de energia** | Uso de `ETag`/`304 Not Modified` (redução superior a 99% em escritas ociosas), gravação atômica por streaming (`/catalogo.tmp`), recuperação `.tmp`, quarentena anti-*poison-pill* e UUID v4 via TRNG (`esp_fill_random`). |
| **Falhas geométricas e ópticas na estrutura 3D v0.1** | Redesign v2.0 em 7 peças planas (`~292 g`, mesa `>= 180×180 mm`) com `0` colisões, `0` arestas não-manifold, furos M3 com erro `0,000 mm` e óptica `VGA @ 175 mm` decodificando QR de `20–30 mm` (`>= 3,36 px/mód`). |

---

## 2. Roteiro de Execução e Validação (4 Marcos)

```mermaid
flowchart LR
    M1["Marco 1: Validacao de Bancada e Unidade 1"] --> M2["Marco 2: Ensaios Offline e Resiliencia"]
    M2 --> M3["Marco 3: Operacao Piloto na Escola"]
    M3 --> M4["Marco 4: Padronizacao para Replicacao na Rede"]
```

### Marco 1 — Validação de Software, Impressão 3D e Montagem da Unidade de Referência

- [ ] **Gate automatizado de software e 3D:** executar `python -B scripts/validar_release_main.py --strict-git` e confirmar aprovação em todos os 6 gates (`16/16` suítes do servidor com `-W error` e `100% PASS` em `hardware/3d/validar_3d.py`).
- [ ] **Separação de recursos do Kit GE1 da escola:** conferir os itens disponíveis nas Caixas 1, 2 e 3 conforme o [Guia Técnico de Montagem Física](hardware/GUIA_MONTAGEM_FISICA.md) (`2× 470 µF`, `2× 100 nF`, `2× LED 5 mm`, `1× BC547`, `2× 220 Ω`, `1× buzzer passivo`, resistores `1 kΩ`/`100 Ω`/`150 Ω`, multímetro `DT830B`, alicates/pinças ESD, velcro e etiquetas NTAG).
- [ ] **Preparo obrigatório de segurança (`S1` e `S3`):** remover `R4` (`200 Ω`) do `DS3231 ZS-042` e confirmar `0,00 V` no suporte da `CR2032`; soldar os 4 pinos do `PN532`, configurar DIP `1/0` e validar `SDA/SCL <= 3,40 V` no `DT830B`.
- [ ] **Impressão 3D e integração mecânica:** fatiar e imprimir as 7 peças de `hardware/3d/stl/` (`0,20 mm`, 3 perímetros, `20%` Gyroid, suporte *tree* apenas na Peça 02) e montar utilizando os 28 parafusos M3 (respeitando `M3×6 mm + arruela` nos furos cegos da CYD), 16 porcas M3 cativas, lastro isolado de `500 g` e 4 pés de silicone.
- [ ] **Gravação e calibração:**
  1. Gravar `firmware-s3` com `PSRAM: OPI PSRAM`; acionar `BOOT` por `3 s` (`DEX-CAM-CAL` -> `http://192.168.4.1/`), focar a lente em um QR `25×25 mm` no berço e reiniciar (Wi-Fi OFF).
  2. Gravar `firmware-cyd` com `User_Setup.h` (`USE_HSPI_PORT`) e `partitions.csv`; manter pressionado o botão físico `BOOT` (`GPIO 0`) por `3 s` para abrir o menu de manutenção, calibrar os 4 pontos do touchscreen e provisionar Wi-Fi, `SERVER_URL`, `API_KEY`, `DEVICE_ID` e `escola_id` pelo Portal Cativo `DEX0199-SETUP`.

### Marco 2 — Ensaio de Resiliência Offline, Energia e Sincronização

- [ ] Iniciar o servidor local (`python server/dex_server.py --kit-ge1`), alterar a senha inicial `admin` no painel web e confirmar na barra de status da CYD: `S3:OK`, `NFC:OK` e `RTC HH:MM`.
- [ ] Simular perda de conectividade (desconectar Wi-Fi): autenticar docente via crachá NFC (ou etiqueta NTAG do Kit GE1), iniciar aula, registrar 3 empréstimos (QR `25 mm`, NFC e item por quantidade), **interromper a alimentação na tomada e religar**, confirmar preservação de `Fila:N` (e `PEND:N` no cabeçalho) em `LittleFS`, executar **Devolução Expressa** na tela inicial e encerrar a aula pulando o feedback.
- [ ] Restabelecer o Wi-Fi e validar drenagem completa (`Fila:0`), respostas `304 Not Modified` nos snapshots subsequentes, ausência de itens na aba **Quarentena Sync** e integridade do histórico no banco SQLite.

### Marco 3 — Operação Piloto no Laboratório da Escola

- [ ] Gerar e imprimir `15` a `20` etiquetas QR (`25×25 mm` ou `30×30 mm`) pela função **Etiquetas QR** do painel web em material BOPP/poliéster fosco (ou papel laminado fosco), além de etiquetas NFC anti-metal para ferramentas metálicas.
- [ ] Fixar o totem na bancada do laboratório (altura ergonômica recomendada de `0,80` a `0,95 m`), utilizando os pés de silicone ou ancoragem pelas 2 orelhas laterais (`Ø4,5 mm`) da Tampa Inferior 05.
- [ ] Acompanhar durante 1 semana letiva os indicadores operacionais:
  - Tempo médio de **Devolução Expressa**: meta `< 5 s` por item;
  - Taxa de decodificação QR na primeira apresentação: meta `> 95%`;
  - Integridade de eventos sob quedas de Wi-Fi ou energia: meta `0` eventos perdidos.

### Marco 4 — Padronização Documental para Replicação Futura na Rede

- [ ] Consolidar o protocolo de inspeção de bancada (checklist de `10 min/unidade`: remoção de `R4`, validação `<= 3,40 V` do `PN532`, os 4 testes `DT830B`, gravação dos binários universais, calibração `DEX-CAM-CAL`, validação de áudio `GPIO 26` e teste de sincronização via Portal Cativo).
- [ ] Utilizar a estrutura multi-escola já implementada no Schema v4 (`91_escolas_rede_df.sql`, isolamento por `escola_id` e contas administrativas escopadas) caso o projeto seja expandido para outras unidades escolares da rede com seus respectivos kits GE1.
- [ ] Estabelecer rotina semanal de acompanhamento das abas **Quarentena Sync**, **Alertas** e verificação da pasta de backups automáticos do banco SQLite.
