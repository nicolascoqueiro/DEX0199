# Hardware, Fiação Segura, Energia e Estrutura 3D Validada (v2.0)

Este documento consolida as especificações elétricas, lista de materiais (BOM), pinagem, orçamento de corrente e validação mecânica 3D da **revisão v2.0** do totem **DEX0199**, projetada para construção sem PCB customizada utilizando as **4 placas embarcadas do projeto** e o aproveitamento máximo dos componentes e ferramentas existentes nas **3 caixas do Kit Básico de Robótica GE1 de uma escola** ([database/seeds/kit_ge1.sql](../../database/seeds/kit_ge1.sql)).

> [!TIP]
> **Manual ilustrado de montagem passo a passo:**  
> Consulte o **[Guia Técnico de Montagem Física (16 Pranchas e Cortes 3D Reais)](GUIA_MONTAGEM_FISICA.md)** — contendo vistas isométricas e cortes geométricos reais (A-A, B-B e C-C), identificação de polaridade, mapa dos 6 pontos de solda (`S1` a `S6`), cabeamento por subsistema, auditoria dos 28 parafusos M3 e 4 testes obrigatórios no multímetro `DT830B`.

> [!CAUTION]
> **Duas verificações obrigatórias de segurança elétrica antes de energizar qualquer placa:**
> 1. **Módulo RTC `DS3231 ZS-042`:** remova fisicamente o resistor SMD **`R4` (`200 Ω`, marcado `201`)** ou o diodo `D1` (`1N4148`) antes de inserir uma pilha primária **`CR2032`**. Sem essa modificação, o circuito aplica aproximadamente `2,85 V` contínuos sobre a célula não recarregável, com risco de aquecimento e vazamento. Confirme **`0,00 V`** nos contatos do suporte vazio com o multímetro `DT830B`.
> 2. **Módulo `PN532 V3 Red` alimentado em `5 V`:** com a CYD desconectada, energize o `PN532` isoladamente em `5 V` (chaves DIP `SEL0=1`, `SEL1=0`) e meça `SDA -> GND` e `SCL -> GND` em `DCV 20`. A conexão direta à CYD só é aprovada se ambas as linhas medirem **`<= 3,40 V`** (regulador `3,3 V` interno). Caso o lote meça `> 3,50 V`, interponha um módulo regulador externo `AMS1117-3.3`. Nunca alimente o `PN532` pelo pino `3V3` da CYD (os pulsos de RF de `120 mA` sobrecarregam o LDO interno da placa).

---

## 1. Lista Completa de Materiais (BOM Integrada ao Kit GE1 de Uma Escola)

### 1.1 Eletrônica Principal do Projeto (4 Módulos)

| Componente | Qtd | Função na v2.0 | Especificação Técnica |
| :--- | :---: | :--- | :--- |
| **ESP32-2432S028R (CYD 2.8")** | 1 | Terminal Kiosk Touch 2.8" + Wi-Fi + LittleFS + Áudio + RGB | PCB `86×50 mm`, furos `78×42 mm`, `#define USE_HSPI_PORT` obrigatório em `User_Setup.h`. |
| **ESP32-S3-CAM (OV2640)** | 1 | Estação Óptica QR (`VGA 640×480` + `quirc float32`, Wi-Fi OFF) | Compatível com Freenove WROOM-CAM (`57×28 mm`), N16R8, S3-EYE e Seeed XIAO Sense. |
| **Leitor NFC PN532 V3 Red** | 1 | Leitura de crachás de docentes/monitores e etiquetas NFC | Chaves DIP em modo **I2C (`0x24`)**: `SEL0 = 1 (ON)`, `SEL1 = 0 (OFF)`. |
| **Módulo RTC DS3231 (ZS-042)** + pilha `CR2032` | 1 | Relógio offline de alta precisão (cabo I2C `< 4 cm`) | Remoção obrigatória de `R4` (`200 Ω`) e confirmação de `0,00 V` antes de inserir a `CR2032`. |

### 1.2 Itens Aproveitados das 3 Caixas do Kit GE1 da Escola (Custo Adicional R\$ 0,00)

| Caixa no Kit GE1 | Código (`kit_ge1.sql`) | Componente / Instrumento | Qtd | Aplicação no Totem DEX0199 v2.0 |
| :--- | :--- | :--- | :---: | :--- |
| **Caixa 1** | `ge1-cap-470u` | Capacitor eletrolítico `470 µF / 25 V` | 2 | 1× na placa de proteção `5 V` (Base) + 1× no filtro local da ESP32-S3 (Cabeçote). |
| **Caixa 1** | `ge1-cap-100n` | Capacitor cerâmico `100 nF (104) / 50 V` | 2 | 1× em paralelo na placa de proteção `5 V` + 1× no filtro local da ESP32-S3. |
| **Caixa 1** | `ge1-led-br` | LED branco `5 mm` alto brilho | 2 | Iluminação oblíqua a 45° no cabeçote S3 (cúpula lixada com grão `400–600` para difusão). |
| **Caixa 1** | `ge1-bc547` | Transistor NPN `BC547` (`TO-92`) | 1 | Chaveador *low-side* em `+5V_SYS` comandado por `S3 GPIO 2` (iluminação intensa consumindo apenas `2,6 mA` do GPIO). |
| **Caixa 1** | `ge1-r-220` | Resistor `220 Ω 0,25 W` | 2 | Limitadores de corrente dos 2 LEDs em `5 V` (`9,1 mA/LED`; alternativa: `150 Ω` da Caixa 2 para `13,3 mA/LED`). |
| **Caixa 1** | `ge1-buzzer-pass` | Buzzer passivo `5 V` | 1 | Saída de áudio primária em `CYD SPK / GPIO 26` em série com `100 Ω` da Caixa 2 (substitui alto-falante externo). |
| **Caixa 2** | `tipo-resistores` | Sortimento resistores `0,25 W 1%` | 2–4 | `1× 1 kΩ` (base `BC547`), `1× 100 Ω` (série buzzer passivo) e opcional `2× 150 Ω` (LEDs). |
| **Caixa 3** | `tipo-multimetro` / `ge1-alicate-esd` / `ge1-velcro` / `ge1-nfc-ntag` | Multímetro `DT830B`, alicates/pinças ESD, protoboard de bancada, velcro e etiquetas NFC NTAG | 1 conj. | Validações pré-energização, preparo de bancada, amarração do mastro e teste imediato do `PN532`. |

> **Itens do Kit GE1 não recomendados para o barramento `5 V`:** o regulador linear `L7805CV` (Caixa 1), a bateria `9 V` e o conjunto `4×AA` NiMH (Caixa 3) sofrem queda de tensão (*brownout*) ou dissipação térmica excessiva (`~2 W` no `7805` sob pico de `650 mA`). Utilize exclusivamente a fonte certificada `5 V / 3 A` USB-C abaixo.

### 1.3 Insumos Externos Complementares (Mínimo Necessário por Unidade)

| Componente | Qtd | Função | Estimativa |
| :--- | :---: | :--- | :---: |
| **Fonte `5 V / 3 A` certificada INMETRO** (USB-C) | 1 | Alimentação principal regulada (elimina risco de fonte `12 V` em conector P4 e previne *brownout*). | ~R\$ 30 |
| **Conector USB-C fêmea de painel** (`Rd = 5,1 kΩ` em `CC1`/`CC2`) | 1 | Entrada `5 V` na traseira da Base 01 acoplada ao labirinto prensa-cabo em S. | ~R\$ 6 |
| **Polyfuse `PTC 2,0 A` + Diodo TVS `SMBJ5.0A` + placa perfurada `3×3 cm`** | 1 kit | Proteção contra curto-circuito, sobretensão e transientes (combinada aos capacitores da Caixa 1). | ~R\$ 8 |
| **Pilha primária `CR2032` (`3,0 V`)** | 1 | Backup do relógio `DS3231` (autonomia típica de 3 a 5 anos após remoção de `R4`). | ~R\$ 4 |
| **Cabos JST `1.25 mm` (`MX1.25`)**: `3×` 4 vias + `1×` 2 vias | 4 | Conexões firmes em `P1`, `CN1`, `P3` e `SPK` da CYD (substitui jumpers frouxos dentro do gabinete). | ~R\$ 12 |
| **Fios flexíveis (`22 AWG` força, `24–26 AWG` sinal) + termo-retrátil + VHB** | 1 kit | Chicote colorido padronizado no painel, base e mastro (par trançado `22 AWG` para a S3). | ~R\$ 12 |
| **Fixadores M3 (28 parafusos + 16 porcas cativas):** `4× M3×6 mm` + `4× arruela M3`, `8× M3×8 mm`, `12× M3×12 mm`, `4× M3×14 mm`, `16× porca M3` | 1 kit | Montagem 100% em porcas M3 cativas e furos cegos respeitando o limite de `5,3 mm` da CYD. | ~R\$ 12 |
| **4× Pés de silicone (`Ø12 mm`) + lastro metálico `~500 g` isolado** | 1 kit | Estabilidade mecânica na bancada: força de deslizamento `7,79 N` e tombamento no painel `5,05 N`. | ~R\$ 10 |
| **Filamento PETG/PLA (`~292 g`)** | 1 un. | Impressão FDM das 7 peças estruturais (cor escura fosca recomendada na Base 01). | ~R\$ 25 |
| *(Opcional)* **Mini Alto-Falante `8 Ω / 0,5 W` (`Ø24 mm`)** | 0–1 | Alternativa ao buzzer passivo da Caixa 1 com encaixe direto no anel `Ø24,6 mm` da Tampa 06. | ~R\$ 6 |
| *(Opcional)* **Módulo Mini-UPS `5 V / 2 A` pronto** (célula 18650 protegida) | 0–1 | Instalável na Baia Traseira entre o TVS e os 3 ramos de saída; dispensável graças ao modo offline-first em flash. | ~R\$ 30 |

---

## 2. Arquitetura Elétrica e Mapa de Conexões Pino-a-Pino

### 2.1 Topologia Elétrica e de Sinais (Sem PCB Customizada)

```
  [Fonte USB-C 5V/3A INMETRO]
              │
     [USB-C + Rd 5.1kΩ] ──► [Polyfuse PTC 2.0A] ──► [TVS SMBJ5.0A] ──► (Opcional: Mini-UPS 5V pronto)
                                                                                  │
                         ┌────────────────────────────── +5V_SYS ─────────────────┴──────────────────────────┐
                         │                                  │                                                │
               [470µF + 100nF Cx 1]             [Par 22AWG + 470µF/100nF Cx 1]                       [PN532 V3 Red]
                         │                                  │                                        VCC ← +5V_SYS*
                         ▼                                  ▼                                        GND ← GND
                 CYD P1 (VIN / GND)               ESP32-S3-CAM (5V / GND)
                 ├─ CN1 (3V3, IO27, IO22, GND) ──► DS3231 ZS-042 (SEM R4) + PN532 (SDA/SCL)
                 ├─ P3  (IO35 RX2, GND)        ◄── 1 fio UART (115200 bps) ◄── ESP32-S3 TX (GPIO 1 / XIAO IO43)
                 ├─ SPK (IO26 amp SC8002B)     ──► Buzzer Passivo Cx 1 + 100Ω Cx 2 (ou Speaker 8Ω Ø24 mm)
                 ├─ Onboard RGB (IO4/16/17)    ──► Status visual automático (Verde/Vermelho/Azul/Âmbar)
                 ├─ Onboard BL  (IO21 PWM)     ──► Dimmer automático 25% em 60 s (reduz calor do AMS1117)
                 └─ Onboard BOOT (IO0)         ──► Segurar 3 s = Portal Cativo DEX0199-SETUP (NVS)
                                                   ESP32-S3:
                                                   ├─ GPIO 0 (BOOT) ──► Segurar 3 s = SoftAP Calibração 5 min
                                                   ├─ GPIO 2        ──► 1 kΩ (Cx 2) -> Base BC547 (Cx 1) -> 2× LEDs 5mm em +5V_SYS
                                                   └─ GPIO 48 / 21  ──► LED Status onboard por modelo
```

*\*Confirmar `SDA/SCL <= 3,40 V` no PN532 isolado antes da ligação à CYD. Desconectar obrigatoriamente a fonte `5 V` antes de plugar o cabo USB do computador para gravação.*

### 2.2 Tabelas de Pinagem

#### A. Barramento I2C (`CYD CN1` -> `DS3231` + `PN532`, `50 kHz`, comprimento `< 7 cm`)

| Pino CYD (`CN1` JST 1.25 mm) | DS3231 (`ZS-042`, sem `R4`) | PN532 V3 Red (DIP `1`/`0`) | Observação |
| :--- | :--- | :--- | :--- |
| `3V3` | `VCC` (`~4 mA`) | **Não conectar** | Mantém *pull-ups* de `4,7 kΩ` do DS3231 em `3,3 V` sem sobrecarregar o regulador `AMS1117` da CYD. |
| `GND` | `GND` | `GND` | Referência comum. |
| `IO27` | `SDA` | `SDA / TXD` | Dados I2C (`TwoWire(1)` com recuperação automática de 9 pulsos em SCL). |
| `IO22` | `SCL` | `SCL / RXD` | Clock I2C `50 kHz` (`setTimeOut(50)`). |
| *Trilho `+5V_SYS`* | — | `VCC` | Alimenta o LDO `3,3 V` interno do PN532 a partir da Base (alcance máximo de RF). |

#### B. Link Serial 1-Fio (`ESP32-S3` -> `CYD P3`, `115200 bps 8N1`)

| Origem (`ESP32-S3-CAM`) | Destino (`CYD P3` JST 1.25 mm) | Função |
| :--- | :--- | :--- |
| `GPIO 1` (Freenove / N16R8 / EYE / CAM-LCD) ou `GPIO 43` (XIAO) | `IO35` (`Serial2 RX`, *input-only*) | Transmite frames `$QR,<seq>,<cod>*<XOR>\n` e `$HB,<ok>,<fr>,<T>*<XOR>\n`. |
| `GND` | `GND` | Referência comum acompanhando o chicote do mastro. |

#### C. Driver de Iluminação 45° (`ESP32-S3 GPIO 2`, 100% Kit GE1)

| Ponto do Circuito | Componente (Kit GE1) | Ligação | Corrente Nominal |
| :--- | :--- | :--- | :--- |
| Comando base | Resistor `1 kΩ` (Caixa 2) | `S3 GPIO 2` -> Base (`Pino 2`) do `BC547` | `2,6 mA` no GPIO 2 |
| Chaveamento *low-side* | Transistor `BC547` (Caixa 1) | Coletor (`Pino 1`) nos cátodos (`-`) dos LEDs; Emissor (`Pino 3`) no `GND` | `Ic = 18,2 mA` (ou `26,6 mA`) |
| Ramo óptico (2× paralelo) | `2× LED 5 mm` + `2× 220 Ω` (Cx 1) ou `150 Ω` (Cx 2) | `+5V_SYS` -> Resistor -> Ânodo (`+`) LED -> Cátodo (`-`) -> Coletor `BC547` | `9,1 mA/LED` (`220 Ω`) ou `13,3 mA/LED` (`150 Ω`) |

### 2.3 Orçamento Real de Corrente (Wi-Fi da S3 Desligado)

- **CYD** (ESP32 + TFT com dimmer PWM + Touch + DS3231): `~160 mA` médios (`~350 mA` pico em transmissão Wi-Fi)
- **PN532 V3 Red** (polling a cada `150 ms` no trilho `+5V_SYS`): `~35 mA` médios (`~120 mA` pulso RF)
- **ESP32-S3-CAM** (OV2640 VGA + `quirc float32` + *idle throttle*, Wi-Fi OFF + driver `BC547` 2× LEDs): `~155 mA` médios (`~220 mA` pico)
- **Consumo total do totem:** **`~350 mA` contínuos (`~1,75 W`) | `~650 mA` de pico** — operando com margem superior a 4× na fonte `5 V / 3 A` INMETRO.

---

## 3. Estrutura 3D Simplificada v2.0 (Validada Computacionalmente)

![Desenho Técnico 3D v2.0](img/desenho_tecnico_3d.svg)

A estrutura v2.0 foi projetada em **7 peças planas** compatíveis com mesas **`>= 180 × 180 mm`**, massa estrutural de **`~292 g`** (PETG/PLA), fixação integral por **porcas M3 cativas** e **0% suportes** em 6 das 7 peças.

### Arquivos em [hardware/3d/](../../hardware/3d/)

- **Fonte única de parâmetros dimensionais:** [dimensoes_v2.py](../../hardware/3d/dimensoes_v2.py)
- **Kernel manifold em Python stdlib:** [cad_kernel.py](../../hardware/3d/cad_kernel.py)
- **Gerador de malhas STL e desenho SVG:** [gerar_stl.py](../../hardware/3d/gerar_stl.py)
- **Espelho paramétrico OpenSCAD 1:1:** [totem_dex0199.scad](../../hardware/3d/totem_dex0199.scad) (`18/18` parâmetros sincronizados com `0,000 mm` de divergência)
- **Validador pré-impressão:** [validar_3d.py](../../hardware/3d/validar_3d.py)

### Tabela de Impressão das 7 Peças (`hardware/3d/stl/`)

| Arquivo STL | Peça | Orientação na Mesa | Dimensões na Mesa (mm) | Massa est. |
| :--- | :--- | :--- | :---: | :---: |
| [01_base_e_berco_qr.stl](../../hardware/3d/stl/01_base_e_berco_qr.stl) | Base + Berço QR aberto + Baias | Invertida (`Z = 28`, 0% suportes) | `160,0 × 166,0 × 25,0` | ~73,1 g |
| [02_painel_frontal_cyd_nfc.stl](../../hardware/3d/stl/02_painel_frontal_cyd_nfc.stl) | Painel 35° (CYD + PN532 + DS3231) | Face frontal 35° para baixo (suporte *tree* interno) | `160,0 × 76,8 × 44,2` | ~36,9 g |
| [03_braco_camera_s3.stl](../../hardware/3d/stl/03_braco_camera_s3.stl) | Braço traseiro-esquerdo + Cabeçote S3 | Deitado em `X = 0` (0% suportes) | `161,0 × 170,0 × 94,0` | ~90,6 g |
| [04_pedestal_mastro.stl](../../hardware/3d/stl/04_pedestal_mastro.stl) | Pedestal do mastro (`32 mm` c/ duto) | Em pé (`Z = 28`, 0% suportes) | `42,0 × 42,0 × 32,0` | ~25,7 g |
| [05_tampa_inferior.stl](../../hardware/3d/stl/05_tampa_inferior.stl) | Tampa inferior (pés silicone + orelhas) | Invertida (`Z = 3`, 0% suportes) | `177,0 × 166,0 × 3,0` | ~44,5 g |
| [06_tampa_painel.stl](../../hardware/3d/stl/06_tampa_painel.stl) | Tampa traseira + retentor NFC + áudio | Costas planas (`Y = 123`, 0% suportes) | `160,0 × 56,0 × 31,0` | ~15,8 g |
| [07_tampa_s3.stl](../../hardware/3d/stl/07_tampa_s3.stl) | Tampa superior do cabeçote S3 (venezianas) | Plana (`Z = 233`, 0% suportes) | `72,0 × 56,0 × 3,0` | ~5,1 g |
| [totem_completo_montado.stl](../../hardware/3d/stl/totem_completo_montado.stl) | Referência visual montada (**não imprimir**) | Visualização apenas | `177,0 × 166,0 × 233,1` | **~291,6 g** |

### Resumo do Laudo Computacional (`python -B hardware/3d/validar_3d.py`)

- **Topologia:** `0` arestas abertas, `0` arestas não-manifold, `1` shell conexo por peça e `0` triângulos degenerados.
- **Colisões 3D:** `0` colisões nos 21 pares de peças; base do painel coplanar em `Z = 28,000 mm`.
- **Alinhamento mecânico:** todos os furos M3 acoplados com erro `0,000 mm`; dutos Base -> Pedestal -> Mastro -> S3 e Base <-> Painel validados 100% desobstruídos por *ray-casting 3D*.
- **Restrição dimensional dos furos cegos da CYD:** profundidade útil de `5,3 mm` (furo cego `3,7 mm` + PCB `1,6 mm`), exigindo `4× M3×6 mm + arruela M3` (ou `M3×5 mm`).
- **Óptica (`OV2640 VGA 640×480 @ d = 175,0 mm`):** `FOV = 181,2 × 135,9 mm` (`3,53 px/mm`), decodificando etiquetas QR de `20 mm` (`3,36 px/mód`), `25 mm` (`4,21 px/mód`) e `30 mm` (`5,05 px/mód`), com profundidade de campo para itens de `0` a `50,3 mm` de altura.
- **Estabilidade estática (lastro `500 g` + pés de silicone):** massa total `935 g`, força de deslizamento `7,79 N` e força de tombamento no topo do painel (`Z = 84 mm`) de `5,05 N` (toque na tela `Z = 56 mm`: `14,37 N`).

---

## 4. Resumo da Sequência de Montagem

Para instruções detalhadas, esquemas de fiação e cortes 3D ampliados, consulte [GUIA_MONTAGEM_FISICA.md](GUIA_MONTAGEM_FISICA.md):

1. **Preparo de segurança (`S1` e `S3`):** remover `R4` (`200 Ω`) do `DS3231 ZS-042` e confirmar `0,00 V` no suporte da `CR2032`; soldar os 4 pinos do `PN532`, configurar DIP `1/0` (I2C) e confirmar `SDA/SCL <= 3,40 V` no `DT830B`.
2. **Painel Frontal (`02` + `06`):** inserir 4 porcas M3 cativas; fixar a CYD com `4× M3×6 mm + arruela`; acomodar `PN532` (encostado na parede de `1,2 mm`) e `DS3231`; conectar `CN1` (`S4`, `< 7 cm`), `P3`, `P1` e `SPK` (buzzer passivo Cx 1 + `100 Ω` Cx 2 ou speaker `8 Ω`); fechar `06_tampa_painel` com `4× M3×8 mm`.
3. **Mastro e Cabeçote (`04` + `03` + `07`):** inserir 8 porcas M3 no Pedestal 04; passar o chicote de 3 fios (`+5V`/`GND` trançados `22 AWG` + `UART` amarelo); soldar filtro local `S5` (`470 µF` + `100 nF` Cx 1) e driver de LEDs `S6` (`BC547` + `1 kΩ` + `2× 220 Ω`/`150 Ω` + `2× LED 5 mm`); posicionar lente `OV2640` no colar `8,4×8,4 mm`, LEDs nos túneis a 45° e fechar `07_tampa_s3` com `4× M3×8 mm`.
4. **Base, Validação e Fechamento (`01` + `05`):** inserir 4 porcas M3 na Base 01; fixar Painel e Pedestal (`8× M3×12 mm`); conectar placa de proteção `S2` (`USB-C` + `PTC 2 A` + `TVS SMBJ5.0A` + `470 µF`/`100 nF` Cx 1); executar os 4 testes obrigatórios no `DT830B`; instalar lastro isolado de `500 g`, fechar `05_tampa_inferior` (`4× M3×12 mm`) e colar os 4 pés de silicone.
