# Hardware, Fiação Segura, Energia e Estrutura 3D Validada (v2.0)

Este documento descreve a **versão v2.0 (enxuta, de baixo custo e validada computacionalmente)** do totem DEX0199, projetada para utilizar **exatamente as peças disponíveis no laboratório da UnB** (sem placa PCB customizada) e ser replicável nas **15 escolas públicas do DF + UnB** antes do início das aulas.

> [!TIP]
> **Novo em eletrônica ou quer o passo a passo ilustrado completo?**  
> Consulte o **[Guia Completo de Montagem Física Ilustrado (Nível Iniciante)](GUIA_MONTAGEM_FISICA.md)** — com 11 imagens técnicas e renders 3D reais, mapa de todos os pontos de solda, pinagem placa-a-placa, passagem de fios, mapa dos 28 parafusos M3 e orçamento completo.

> [!CAUTION]
> **LEIA ANTES DE ENERGIZAR QUALQUER PLACA (2 REGRAS OBRIGATÓRIAS DE SEGURANÇA):**
> 1. **Módulo RTC `DS3231 ZS-042`:** **REMOVA FISICAMENTE o resistor `R4` (200 Ω) ou o diodo `1N4148`** da plaquinha do DS3231 antes de encaixar uma pilha `CR2032` não-recarregável! Mesmo alimentado em 3,3 V, esse circuito aplica ~2,85 V contínuos sobre a pilha de lítio primária (risco de vazamento/ruptura). Confirme **`0,00 V`** nos contatos do suporte vazio com o multímetro.
> 2. **Módulo `PN532 V3 Red` alimentado em 5 V:** antes de ligar `SDA`/`SCL` na CYD, energize o PN532 sozinho em `5 V` e meça com multímetro `SDA → GND` e `SCL → GND`. Confirme **`≤ 3,4 V`** (padrão do Elechouse V3, cujo LDO interno regula 3,3 V). Se o seu lote específico de clone apresentar `> 3,5 V` nos pinos I2C, use um mini módulo regulador `AMS1117-3.3` externo (R\$ 3) para alimentar o PN532 em `3,3 V` — **nunca** alimente o PN532 pelo pino `3V3` da CYD (sobrecarrega o LDO interno da CYD).

---

## 1. Lista Completa de Materiais (BOM Enxuta — Peças Lab UnB + Essenciais)

### Eletrônica Principal (Peças já disponíveis no Lab UnB)
| Componente | Qtd | Função na v2.0 | Observação Técnica |
| :--- | :---: | :--- | :--- |
| **ESP32-2432S028R (CYD)** | 1 | Terminal Kiosk Touch 2.8" + Wi-Fi + LittleFS + Áudio + RGB | PCB `86×50 mm`, furos `78×42 mm`, `#define USE_HSPI_PORT` obrigatório |
| **ESP32-S3-CAM (OV2640)** | 1 | Estação Óptica QR (`VGA 640×480` + `quirc float32`, Wi-Fi OFF) | Compatível com Freenove WROOM-CAM (`57×28 mm`), N16R8, S3-EYE e XIAO |
| **Leitor NFC PN532 V3 (vermelho)** | 1 | Leitura de crachás de professores/monitores e tags | Chaves DIP em modo **I2C**: `SEL0 = 1 (ON)`, `SEL1 = 0 (OFF)` |
| **Módulo RTC DS3231 (ZS-042)** + pilha `CR2032` | 1 | Relógio offline de precisão (montado dentro do painel, cabo `< 4 cm`) | **Remover resistor `R4` (200 Ω) antes de colocar a `CR2032`!** |

### Itens Essenciais de Baixo Custo (Segurança, Fiação, Áudio e Estabilidade)
| Componente | Qtd | Função | Estimativa |
| :--- | :---: | :--- | :---: |
| **Fonte 5 V / 3 A certificada INMETRO** (USB-C) | 1 | Alimentação principal estável (elimina Jack P4 12 V acidental e brownout) | ~R\$ 30 |
| **Conector USB-C fêmea de painel** (com `Rd = 5,1 kΩ` em CC1/CC2) | 1 | Entrada 5 V segura na traseira da base com labirinto prensa-cabo | ~R\$ 6 |
| **Polyfuse PTC 2,0 A** + **Diodo TVS `SMBJ5.0A`** + **2× Cap `470 µF / 10–16 V` + 2× `100 nF`** | 1 kit | Proteção contra curto, sobretensão, inversão de polaridade e picos TX (em plaquinha perfurada 3×3 cm ou borne) | ~R\$ 12 |
| *(Opcional)* **Módulo Mini-UPS 5 V / 2 A pronto** (1× célula 18650 protegida) | 0–1 | Substitui o antigo circuito problemático `4×AA + MP1584EN + 2×SS34` (mantém 5,0 V reais sem brownout; se omitido, o sistema é 100% offline-first na flash e reinicia em 2 s) | ~R\$ 30 |
| **Cabos JST 1.25 mm 4-pinos (MX1.25 / PicoBlade)** | 3 | Conexões firmes nos conectores `CN1`, `P3` e `P1` da CYD (substituindo jumpers frouxos) | ~R\$ 10 |
| **Mini Alto-Falante `8 Ω / 0,5 W` (`Ø20–24 mm`) + plug JST `SPK`** | 1 | Feedback sonoro nativo via amplificador `SC8002B` (`GPIO 26`) da CYD (acessibilidade + confirmação rápida) | ~R\$ 6 |
| **2× LEDs brancos neutros `5 mm` (4000K difusos) + 2× resistores `150 Ω`** | 1 par | Iluminação oblíqua a 45° no cabeçote S3 (elimina sombra e reflexo em etiquetas) | ~R\$ 3 |
| **Fio flexível `22 AWG`** (5 V/GND) + **abraçadeiras nylon `2,5 mm`** | 1 m | Chicote interno nas trilhas do mastro e painel (par trançado para alimentação da S3) | ~R\$ 5 |
| **Parafusos `M3 × 10 mm` (20×), `M3 × 12 mm` (8×) e Porcas Sextavadas `M3` (20×)** | 1 kit | Fixação 100% em alojamentos de porcas M3 cativas (dispensa insertos de latão!) | ~R\$ 10 |
| **4× Pés de silicone antiderrapante (`Ø12 mm`) + lastro interno `~500 g`** (arruelas/porcas/barra de aço) | 1 kit | Garante força de deslizamento `7,79 N` e tombamento `> 5,0 N` na bancada escolar | ~R\$ 10 |
| **Etiquetas BOPP/Poliéster fosco** (`25×25 mm` ou `30×30 mm`) + **tags NFC anti-metal** (p/ ferramentas metálicas) | — | Durabilidade escolar (gerador de folhas de etiquetas integrado no Painel Web!) | — |

---

## 2. Mapa Completo de Fiação e Trilhas (Aproveitando Todas as Entradas da CYD e da S3)

### 2.1 Arquitetura Elétrica e de Sinais (Zero Custom PCB)

```
  [Fonte USB-C 5V/3A INMETRO]
              │
     [USB-C + Rd 5.1kΩ] ──► [Polyfuse PTC 2.0A] ──► [TVS SMBJ5.0A] ──► (Opcional: Mini-UPS 5V pronto)
                                                                                  │
                         ┌────────────────────────────── +5V_SYS ─────────────────┴──────────────────────────┐
                         │                                  │                                                │
                 [Cap 470µF+100nF]                  [Par 22AWG + Cap 470µF+100nF na S3]             [PN532 V3 Red]
                         │                                  │                                        VCC ← +5V_SYS*
                         ▼                                  ▼                                        GND ← GND
                 CYD P1 (VIN / GND)               ESP32-S3-CAM (5V / GND)
                 ├─ CN1 (3V3, IO27, IO22, GND) ──► DS3231 ZS-042 (SEM R4!) + PN532 (SDA/SCL)
                 ├─ P3  (IO35 RX2, GND)        ◄── 1 fio UART (115200 bps) ◄── ESP32-S3 TX (GPIO 1 / XIAO IO43)
                 ├─ SPK (IO26 amp SC8002B)     ──► Mini Alto-Falante 8Ω (Ø24 mm na tampa do painel)
                 ├─ Onboard RGB (IO4/16/17)    ──► Status visual automático (Verde/Vermelho/Azul/Âmbar)
                 ├─ Onboard BL  (IO21 PWM)     ──► Dimmer automático 25% em 60 s (reduz calor do AMS1117)
                 └─ Onboard BOOT (IO0)         ──► Segurar 3 s = Portal Cativo DEX0199-SETUP (NVS)
                                                   ESP32-S3:
                                                   ├─ GPIO 0 (BOOT) ──► Segurar 3 s = SoftAP Calibração 5 min
                                                   ├─ GPIO 2        ──► 2× LEDs Difusos 45° (com res. 150Ω)
                                                   └─ GPIO 48 / 21  ──► LED Status onboard por modelo
```
*\*Verifique com multímetro `SDA/SCL ≤ 3,4 V` no PN532 antes de ligar na CYD. Nunca ligue o cabo USB do PC com a fonte externa conectada (desplugue a fonte 5 V antes de gravar firmware via USB).*

### 2.2 Tabela Exata de Conexões Pino-a-Pino

#### A. Barramento I2C (`CYD CN1` → `DS3231` + `PN532`, 50 kHz, cabo `< 7 cm`)
| Pino CYD (`CN1` JST 1.25 mm) | DS3231 (`ZS-042`, **sem `R4`!**) | PN532 V3 Red (DIP `1`/`0`) | Observação |
| :--- | :--- | :--- | :--- |
| `3V3` | `VCC` (~4 mA) | **NÃO LIGAR AQUI** | Mantém pull-ups `4,7 kΩ` do DS3231 em 3,3 V sem aquecer o `AMS1117` da CYD |
| `GND` | `GND` | `GND` | Referência comum |
| `IO27` | `SDA` | `SDA / TXD` | Dados I2C (`TwoWire(1)` com bus recovery de 9 pulsos SCL) |
| `IO22` | `SCL` | `SCL / RXD` | Clock I2C `50 kHz` (`setTimeOut(50)`) |
| *Trilho `+5V_SYS`* | — | `VCC` | Alimenta o LDO 3,3 V interno do PN532 com folga total → alcance máximo NFC |

> **Atenção ao conector `CN1` da CYD:** confirme visualmente a serigrafia (`GND / IO22 / IO27 / 3V3`) e valide `3V3` e `GND` com multímetro antes de plugar, pois a ordem dos fios em cabos JST 1.25 mm prontos varia entre fornecedores.

#### B. Link Serial 1-Fio (`ESP32-S3` → `CYD P3`, 115200 bps 8N1)
| Origem (`ESP32-S3-CAM`) | Destino (`CYD P3` JST 1.25 mm) | Função |
| :--- | :--- | :--- |
| `GPIO 1` (Freenove / N16R8 / EYE / CAM-LCD) ou `GPIO 43` (XIAO) | `IO35` (`Serial2 RX` — input-only) | Transmite `$QR,<seq>,<cod>*<XOR>\n` e `$HB,<ok>,<fr>,<T>*<XOR>\n` |
| `GND` | `GND` | Referência comum (segue junto no chicote do mastro) |

#### C. Entradas e Saídas Nativas Aproveitadas nas Duas Placas
| Placa | Pino / Conector | Recurso Utilizado | Benefício |
| :--- | :--- | :--- | :--- |
| **CYD** | `HSPI` (`IO12/13/14/15`, `DC=2`, `BL=21`) | Display TFT 2.8" (`#define USE_HSPI_PORT`) + PWM backlight | Elimina conflito `VSPI` com touch e reduz calor em idle |
| **CYD** | `VSPI` (`CLK=25, MISO=39, MOSI=32, CS=33`) | Touch XPT2046 **sem IRQ `GPIO 36`** (polling + mediana + filtro `Z`) | Elimina toques fantasma da Errata ESP32 §3.11 |
| **CYD** | `SPK` (`IO26`, amp `SC8002B`) | Mini alto-falante `8 Ω` | Bips OK / Erro / Alerta (acessibilidade + agilidade) |
| **CYD** | `IO4 / IO16 / IO17` | LED RGB onboard (ativo-LOW) | Indicação visual instantânea à distância |
| **CYD** | `IO0` (`BOOT`) | Botão físico de serviço | Segurar 3 s abre Portal Cativo `DEX0199-SETUP` |
| **S3** | `IO0` (`BOOT`) | Botão de calibração | Segurar 3 s abre SoftAP isolado `DEX-CAM-CAL` por 5 min |
| **S3** | `IO2` | 2× LEDs brancos 5 mm difusos a 45° | Iluminação uniforme anti-glare sobre o berço QR |
| **S3** | `IO48` (WS2812 Freenove/EYE) / `IO21` (XIAO) | LED status onboard | Confirma leitura QR sem depender da rede |

### 2.3 Orçamento Real de Corrente (v2.0 com Wi-Fi da S3 Desligado)
- **CYD** (ESP32 + TFT c/ PWM + Touch + DS3231): `~160 mA` médio (`~350 mA` pico Wi-Fi TX)
- **PN532 V3 Red** (polling a cada `150 ms` no trilho 5 V): `~35 mA` médio (`~120 mA` pulso RF)
- **ESP32-S3-CAM** (OV2640 VGA + `quirc float32` + idle throttle, **Wi-Fi OFF** + 2× LEDs 20 mA): `~155 mA` médio (`~220 mA` pico)
- **Total do Totem:** **`~350 mA` contínuos (~1,75 W) | `~650 mA` de pico** — folga >4× na fonte `5 V / 3 A` INMETRO!

---

## 3. Estrutura 3D Simplificada v2.0 (100% Validada Antes da Impressão)

![Desenho Técnico 3D v2.0](img/desenho_tecnico_3d.svg)

A estrutura v2.0 foi completamente redesenhada para eliminar **todas** as 21 falhas da v0.1, sendo **mais barata (~291 g de filamento total)**, **mais fácil de montar (porcas M3 cativas comuns, sem insertos)**, **0% suportes** e compatível com qualquer impressora de mesa **`≥ 180 × 180 mm`** (Bambu A1 Mini, Ender 3, Prusa, etc.).

### Arquivos em [hardware/3d/](../../hardware/3d/)
- **Fonte Única de Dimensões:** [dimensoes_v2.py](../../hardware/3d/dimensoes_v2.py)
- **Kernel Manifold Puro (Python stdlib):** [cad_kernel.py](../../hardware/3d/cad_kernel.py)
- **Gerador de STLs + SVG:** [gerar_stl.py](../../hardware/3d/gerar_stl.py)
- **Espelho OpenSCAD 1:1:** [totem_dex0199.scad](../../hardware/3d/totem_dex0199.scad) (18/18 parâmetros sincronizados com `0,000 mm` de divergência)
- **Auditoria Pré-Impressão:** [validar_3d.py](../../hardware/3d/validar_3d.py)

### Tabela de Impressão das 7 Peças (`hardware/3d/stl/`)

| Arquivo STL | Peça | Orientação na Mesa | Dimensões na Mesa (mm) | Massa PLA est. |
| :--- | :--- | :--- | :---: | :---: |
| [01_base_e_berco_qr.stl](../../hardware/3d/stl/01_base_e_berco_qr.stl) | Base + Berço QR aberto + Baias | **Invertida** (`Z=28`, 0% suportes) | `160,0 × 166,0 × 25,0` | ~73,1 g |
| [02_painel_frontal_cyd_nfc.stl](../../hardware/3d/stl/02_painel_frontal_cyd_nfc.stl) | Painel 35° (CYD + PN532 + DS3231) | **Face frontal 35° para baixo** (**suporte tree interno** sob berço DS3231/torres) | `160,0 × 76,8 × 44,2` | ~36,9 g |
| [03_braco_camera_s3.stl](../../hardware/3d/stl/03_braco_camera_s3.stl) | Braço traseiro-esquerdo + Cabeça S3 | **Deitado de lado** (`X=0` plano, 0% suportes) | `161,0 × 170,0 × 94,0` | ~90,6 g |
| [04_pedestal_mastro.stl](../../hardware/3d/stl/04_pedestal_mastro.stl) | Pedestal do mastro (`32 mm` c/ duto) | **Em pé** (`Z=28`, 0% suportes) | `42,0 × 42,0 × 32,0` | ~25,7 g |
| [05_tampa_inferior.stl](../../hardware/3d/stl/05_tampa_inferior.stl) | Tampa inferior (pés silicone + orelhas) | **Invertida** (`Z=3`, 0% suportes) | `177,0 × 166,0 × 3,0` | ~44,5 g |
| [06_tampa_painel.stl](../../hardware/3d/stl/06_tampa_painel.stl) | Tampa traseira fechada + retentor NFC + grade SPK | **Costas planas** (`Y=123`, 0% suportes) | `160,0 × 56,0 × 31,0` | ~15,8 g |
| [07_tampa_s3.stl](../../hardware/3d/stl/07_tampa_s3.stl) | Tampa superior do cabeçote S3 (venezianas) | **Plana** (`Z=233`, 0% suportes) | `72,0 × 56,0 × 3,0` | ~5,1 g |
| [totem_completo_montado.stl](../../hardware/3d/stl/totem_completo_montado.stl) | Referência visual montada (**não imprimir**) | Apenas visualização | `177,0 × 166,0 × 233,1` | **~291,6 g** |

### Parâmetros Recomendados no Fatiador (PrusaSlicer / OrcaSlicer / Bambu Studio / Cura)
- **Material recomendado:** **PETG** (ou **PETG-V0 / ABS-FR** retardante a chama para implantação definitiva nas 15 escolas do DF; evite PLA comum na cabeça da câmera em salas muito quentes). Cor **preta ou cinza-escuro fosco** na base para máximo contraste do QR Code.
- **Camada:** `0,20 mm` · **Perímetros:** `3` · **Preenchimento:** `20%` Gyroid · **Suportes:** **0% nas peças 01, 03, 04, 05, 06 e 07**; habilitar **suporte tree (somente na mesa)** apenas na Peça `02_painel_frontal_cyd_nfc.stl`.

### Resumo do Laudo Computacional (`python -B hardware/3d/validar_3d.py`)
- **Topologia:** `0` arestas abertas, `0` arestas non-manifold, `1` shell conexo por peça, `0` triângulos degenerados.
- **Colisões 3D:** `0` colisões nos 21 pares de peças; base do painel perfeitamente plana em `Z = 28,000 mm`.
- **Alinhamento mecânico:** todos os **24 furos M3** acoplados com erro `0,000 mm`; dutos de cabos Base → Pedestal → Mastro → S3 e Base ↔ Painel verificados 100% desobstruídos por *ray-casting 3D*.
- **Encaixes Lab UnB:** CYD com furos `78×42 mm`, janela assimétrica `+5,3 mm` e acesso USB/SD/RST livre; PN532 com parede lisa de `1,200 mm` e *keep-out* metálico `≥ 22,55 mm` livre para crachá CR80; DS3231 interno no painel com cabo I2C de `3,23 cm`; S3 com cavidade `66×38×26 mm`, colar óptico `8,4×8,4 mm` e cone anti-vinhetamento `45°`.
- **Óptica (`OV2640 VGA 640×480 @ d = 175 mm`):** `FOV = 181 × 136 mm` (`3,53 px/mm`), lendo QRs de `20 mm` (`3,36 px/mód`), `25 mm` (`4,21 px/mód`) e `30 mm` (`5,05 px/mód`) com profundidade de campo cobrindo itens de `0` a `50,3 mm` de altura.
- **Estabilidade (com lastro `500 g` + pés de silicone):** massa total `934 g`, força de deslizamento `7,79 N` e força de tombamento no topo do painel (`Z = 84 mm`) `5,05 N` (no cabeçote S3 `Z = 233 mm`: `~1,82 N`; toque na tela `Z = 56 mm`: `14,37 N`).

---

## 4. Passo a Passo Rápido de Montagem (15 Minutos)

1. **Preparação elétrica de bancada:** remova o resistor `R4` (200 Ω) do `DS3231 ZS-042` e confirme `0,00 V` no suporte da `CR2032`; verifique `SDA/SCL ≤ 3,4 V` no `PN532` em `5 V` e coloque as chaves DIP em `1 / 0` (I2C).
2. **Painel Frontal (`02` + `06`):** insira as porcas M3 cativas; parafuse a CYD nas 4 torres (`78×42 mm`), encaixe o PN532 no bolso direito (atrás da parede de `1,2 mm`) e o DS3231 no berço interno; conecte `CN1` (`I2C < 4 cm`), `P3` (`IO35/GND`), `P1` (`5V/GND`) e `SPK` (`IO26`); encaixe o mini alto-falante na `06_tampa_painel` e feche os 4 parafusos M3 (os dedos internos da tampa travam o PN532 automaticamente).
3. **Mastro e Câmera (`04` + `03` + `07`):** passe o chicote de 3 fios (`5 V`, `GND`, `TX`) pelo duto do pedestal `04` e pela canaleta traseira do braço `03` (prenda com abraçadeiras nos entalhes); encaixe a lente OV2640 no colar `8,4×8,4 mm`, os 2 LEDs nos furos de `45°` e a placa ESP32-S3 na cavidade; feche `07_tampa_s3` e parafuse `03` sobre `04` e `04` sobre a base `01`.
4. **Base e Energia (`01` + `05`):** passe os fios do painel pela passagem `20×16 mm` até a baia inferior; conecte o chicote de 5 V protegido (USB-C + PTC 2 A + TVS `SMBJ5.0A` + Cap `470 µF` / opcional Mini-UPS); coloque o lastro (`~500 g`) na baia frontal, parafuse a `05_tampa_inferior` e cole os 4 pés de silicone nos rebaixos `Ø12 mm`.
