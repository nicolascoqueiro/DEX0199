# Guia Técnico de Montagem Física — Totem DEX0199 v2.0

Manual completo de fabricação, preparação elétrica, soldagem, cabeamento, integração mecânica no gabinete 3D, validação com multímetro e comissionamento inicial do totem **DEX0199 v2.0**, estruturado para utilização integrada dos recursos disponíveis nas **3 caixas do Kit Básico de Robótica GE1 de uma escola** em conjunto com as 4 placas embarcadas do projeto e insumos complementares de baixo custo.

![Vistas Isométricas do Totem DEX0199 v2.0 Montado (STL Real)](img/montagem/01_totem_montado_isometrico.png)
*Prancha 01 — Vistas isométricas frontal-esquerda e traseira-direita geradas diretamente das malhas STL reais (`hardware/3d/stl/`), com dimensões externas (177,0 x 166,0 x 233,1 mm) e identificação das interfaces externas.*

---

## Sumário

1. [Escopo Técnico e Política de Uso dos Recursos da Escola (Kit GE1)](#1-escopo-técnico-e-política-de-uso-dos-recursos-da-escola-kit-ge1)
2. [Lista Completa de Materiais (BOM), Ferramentas e Custos](#2-lista-completa-de-materiais-bom-ferramentas-e-custos)
3. [Referência Estrutural 3D: Vista Explodida, Cortes Técnicos e Impressão FDM](#3-referência-estrutural-3d-vista-explodida-cortes-técnicos-e-impressão-fdm)
4. [Fundamentos Técnicos de Bancada: Componentes, Polaridade, Solda e DT830B](#4-fundamentos-técnicos-de-bancada-componentes-polaridade-solda-e-dt830b)
5. [Mapa Consolidado dos Pontos de Solda (S1 a S6) versus Encaixe Mecânico](#5-mapa-consolidado-dos-pontos-de-solda-s1-a-s6-versus-encaixe-mecânico)
6. [Etapa 1 — Preparo Obrigatório de Segurança das Placas (DS3231 e PN532)](#6-etapa-1--preparo-obrigatório-de-segurança-das-placas-ds3231-e-pn532)
7. [Etapa 2 — Pinagem Completa das Placas (CYD 2.8" e ESP32-S3-CAM)](#7-etapa-2--pinagem-completa-das-placas-cyd-28-e-esp32-s3-cam)
8. [Etapa 3 — Preparação e Corte do Chicote Elétrico (Cores, Bitolas e Comprimentos)](#8-etapa-3--preparação-e-corte-do-chicote-elétrico-cores-bitolas-e-comprimentos)
9. [Etapa 4 — Montagem Elétrica por Subsistema (Energia, I2C/Áudio e UART/LEDs)](#9-etapa-4--montagem-elétrica-por-subsistema-energia-i2cáudio-e-uartleds)
10. [Etapa 5 — Diagrama Mestre de Interconexão das 3 Zonas do Gabinete](#10-etapa-5--diagrama-mestre-de-interconexão-das-3-zonas-do-gabinete)
11. [Etapa 6 — Montagem Mecânica no Gabinete 3D e Mapa dos 28 Parafusos M3](#11-etapa-6--montagem-mecânica-no-gabinete-3d-e-mapa-dos-28-parafusos-m3)
12. [Etapa 7 — Validação Elétrica Pré-Energização no Multímetro DT830B](#12-etapa-7--validação-elétrica-pré-energização-no-multímetro-dt830b)
13. [Etapa 8 — Gravação de Firmware, Calibração Óptica e Provisionamento](#13-etapa-8--gravação-de-firmware-calibração-óptica-e-provisionamento)
14. [Diagnóstico Técnico de Falhas Comuns](#14-diagnóstico-técnico-de-falhas-comuns)

---

## 1. Escopo Técnico e Política de Uso dos Recursos da Escola (Kit GE1)

O desenvolvimento físico do protótipo e da unidade operacional do **DEX0199 v2.0** parte dos recursos reais existentes em **uma única unidade escolar** (3 caixas do **Kit Básico de Robótica GE1**, catalogado em [database/seeds/kit_ge1.sql](../../database/seeds/kit_ge1.sql)), evitando aquisições redundantes e preservando estritamente os requisitos de confiabilidade elétrica, segurança térmica e conformidade com a LGPD.

### 1.1 Componentes e Instrumentos Aproveitados do Kit GE1 (Custo Adicional R\$ 0,00)

| Origem no Kit GE1 | Código no Catálogo | Item Existente na Escola | Qtd Usada | Aplicação no Totem DEX0199 v2.0 |
| :--- | :--- | :--- | :---: | :--- |
| **Caixa 1 — Eletrônica Básica** | `ge1-cap-470u` | Capacitor eletrolítico `470 µF / 25 V` (15 un.) | **2** | 1× na placa de proteção 5 V (Base) + 1× no filtro local da ESP32-S3 (Cabeçote). |
| **Caixa 1 — Eletrônica Básica** | `ge1-cap-100n` | Capacitor cerâmico disco `100 nF (104) / 50 V` (15 un.) | **2** | 1× na placa de proteção 5 V (Base) + 1× em paralelo ao `470 µF` na ESP32-S3. |
| **Caixa 1 — Eletrônica Básica** | `ge1-led-br` | LED branco `5 mm` alto brilho (50 un.) | **2** | Iluminação oblíqua a 45° no cabeçote óptico (cúpula levemente lixada para difusão). |
| **Caixa 1 — Eletrônica Básica** | `ge1-bc547` | Transistor NPN `BC547` TO-92 (15 un.) | **1** | Estágio driver *low-side* em `5 V` comandado por `S3 GPIO 2` (substitui ligação direta fraca em `3,3 V`). |
| **Caixa 1 — Eletrônica Básica** | `ge1-r-220` | Resistor `220 Ω 0,25 W` (50 un.) | **2** | Limitadores de corrente dos 2 LEDs em `5 V` (`9,1 mA/LED`; alternativa: `150 Ω` da Caixa 2 para `13,3 mA/LED`). |
| **Caixa 1 — Eletrônica Básica** | `ge1-buzzer-pass` | Buzzer passivo `5 V` (2 un.) | **1** | Saída de áudio primária em `CYD SPK / GPIO 26` em série com `100 Ω` da Caixa 2 (substitui alto-falante externo). |
| **Caixa 2 — Sortimento de Resistores (1%)** | `tipo-resistores` | Sortimento resistores `0,25 W 1%` — 30 valores (300 un.) | **2–4** | `1× 1 kΩ` (base do `BC547`), `1× 100 Ω` (série do buzzer passivo) e opcional `2× 150 Ω` (LEDs com maior fluxo luminoso). |
| **Caixa 3 — Ferramentas e Bancada** | `tipo-multimetro` | Multímetro digital `DT830B` com bipe (1 un.) | **1** | Execução obrigatória dos 4 testes pré-energização, conferência de resistores e validação de `R4` e `PN532`. |
| **Caixa 3 — Ferramentas e Bancada** | `ge1-alicate-esd` / `ge1-pinca-curva` | Alicate de corte ESD, jogo de alicates (`ge1-jogo-alicates`) e pinças ESD (`ge1-pinca-curva`, `ge1-pinca-reta`) | **1 conj.** | Corte de terminais, remoção mecânica alternativa de `R4`, posicionamento de porcas M3 e acabamento de fios. |
| **Caixa 3 — Ferramentas e Bancada** | `ge1-proto-400` / `tipo-protoboard` / `tipo-jumpers` | Protoboards `400/830` pts e cabos jumper (120 un.) | **Bancada** | Exclusivos para ensaios isolados de bancada (ex.: teste `≤ 3,40 V` do PN532). **Não instalar jumpers frouxos dentro do gabinete definitivo.** |
| **Caixa 3 — Ferramentas e Bancada** | `ge1-velcro` | Abraçadeira de velcro (30 un.) | **3** | Fixação alternativa ou complementar do chicote na canaleta traseira do mastro (Peça 03). |
| **Caixas 1, 2 e 3** | `ge1-nfc-ntag` | Etiquetas NFC NTAG `13,56 MHz` (4 un.) | **1–4** | Validação funcional imediata do leitor `PN532` após a gravação do firmware da CYD. |

### 1.2 Análise de Engenharia: Itens do Kit GE1 Contraindicados para a Alimentação Principal

Embora o Kit GE1 contenha reguladores e baterias para práticas didáticas breves, os seguintes itens **não devem ser utilizados** na fonte principal de `5 V` do totem:

- **Regulador linear `L7805CV` (Caixa 1):** exige tensão mínima de entrada de `7,0 V` (*dropout* de `2,0 V`). Sob pico de consumo do totem (`650 mA`), dissiparia aproximadamente `2,0 W` de calor (com fonte `9 V`), exigindo dissipador metálico incompatível com a baia plástica de `22 mm` de altura da Base 01.
- **Bateria `9 V` (6F22) e suporte `4×AA` NiMH (Caixa 3):** baterias `9 V` possuem alta resistência interna e colapsam rapidamente sob `350 mA` contínuos; conjuntos `4×AA` recarregáveis operam em `4,8 V` nominais e caem abaixo de `4,4 V` durante a descarga, causando reinicializações (*brownout*) no ESP32 e na câmera OV2640.
- **Buzzer ativo `5 V` (Caixa 1, `ge1-buzzer-ativo`):** possui oscilador interno de frequência fixa e não reproduz corretamente os sinais tonais diferenciados (`ledcWriteTone`) emitidos pelo firmware da CYD. Utilize exclusivamente o **buzzer passivo** (`ge1-buzzer-pass`).
- **Cabos jumper Dupont (Caixa 3) na fiação permanente:** conectores fêmea simples afrouxam com vibração escolar e produzem resistência de contato variável no barramento `5 V` e no `I2C`. Utilize-os apenas na protoboard de teste; no totem definitivo, empregue **conectores JST 1.25 mm** e **emendas soldadas com tubo termo-retrátil**.

---

## 2. Lista Completa de Materiais (BOM), Ferramentas e Custos

### 2.1 Grupo A — Placas Embarcadas do Projeto (4 Módulos)

| # | Componente | Especificação Exata | Qtd | Função no Sistema |
| :---: | :--- | :--- | :---: | :--- |
| A1 | **ESP32-2432S028R (CYD 2.8")** | PCB `86 × 50 mm`, furos `78 × 42 mm`, display resistivo 2.8", conectores JST `P1`, `CN1`, `P3` e `SPK` | 1 | Terminal Kiosk: interface gráfica touch, Wi-Fi de sincronização, LittleFS offline, áudio e controle de status. |
| A2 | **ESP32-S3-CAM (OV2640)** | Freenove WROOM-CAM / N16R8 / S3-EYE (`57 × 28 mm`, OPI PSRAM) ou Seeed XIAO ESP32S3 Sense | 1 | Estação óptica dedicada: captura `VGA 640×480`, decodificação `quirc (float32)` e transmissão UART 1-fio (`Wi-Fi OFF`). |
| A3 | **Leitor NFC PN532 V3 Red** | PCB `42,7 × 40,4 mm`, chaves DIP de seleção de modo (`SEL0=1`, `SEL1=0` para I2C `0x24`) | 1 | Leitura de crachás NFC de docentes/monitores e etiquetas de patrimônio em `13,56 MHz`. |
| A4 | **Módulo RTC DS3231 (ZS-042)** | PCB `38 × 22 mm`, interface I2C (`0x68`), suporte para pilha `CR2032` | 1 | Manutenção de data e hora reais durante operação desconectada. **Requer remoção física do resistor `R4` (`200 Ω`).** |

### 2.2 Grupo B — Insumos Externos Complementares (Aquisição Mínima por Unidade)

Os valores abaixo consideram o aproveitamento integral dos itens da Tabela 1.1 do Kit GE1 da escola (capacitores `470 µF` e `100 nF`, LEDs `5 mm`, `BC547`, resistores `220 Ω`/`150 Ω`/`1 kΩ`/`100 Ω`, buzzer passivo e multímetro `DT830B`).

| # | Item | Especificação Técnica | Qtd | Custo Unit. Est. | Subtotal |
| :---: | :--- | :--- | :---: | :---: | :---: |
| B1 | **Fonte USB-C 5 V / 3 A** | Certificada INMETRO, saída regulada `5,0 V / 3,0 A` + cabo USB-C robusto | 1 | R\$ 30,00 | R\$ 30,00 |
| B2 | **Conector USB-C fêmea de painel** | Placa breakout com resistores `Rd = 5,1 kΩ` em `CC1`/`CC2` (4 ou 6 terminais) | 1 | R\$ 6,00 | R\$ 6,00 |
| B3 | **Kit de proteção 5 V** | `1× Polyfuse PTC 2,0 A` (radial `6–16 V`), `1× TVS SMBJ5.0A` unidirecional, `1× placa perfurada 3 × 3 cm` (passo `2,54 mm`) | 1 | R\$ 8,00 | R\$ 8,00 |
| B4 | **Pilha primária de lítio CR2032** | `3,0 V` não recarregável (instalar no `DS3231` somente após remover `R4`) | 1 | R\$ 4,00 | R\$ 4,00 |
| B5 | **Cabos JST 1.25 mm (MX1.25)** | `3×` cabos de 4 vias (`P1`, `CN1`, `P3`) + `1×` cabo de 2 vias (`SPK`) | 4 | R\$ 3,00 | R\$ 12,00 |
| B6 | **Fios flexíveis e isolamento** | `1 m` fio `22 AWG` vermelho, `1 m` preto (`22 AWG`), `1 m` amarelo (`24–26 AWG`), `1 m` laranja/azul/roxo/verde (`26 AWG`) + tubo termo-retrátil `Ø2–3 mm` + fita isolante + dupla-face VHB | 1 kit | R\$ 12,00 | R\$ 12,00 |
| B7 | **Fixadores mecânicos M3** | `4× M3×6 mm` + `4× arruela M3`, `8× M3×8 mm`, `12× M3×12 mm`, `4× M3×14 mm` + `16× porca sextavada M3` (total: 28 parafusos + 16 porcas) | 1 kit | R\$ 12,00 | R\$ 12,00 |
| B8 | **Estabilidade e lastro** | `4×` pés autoadesivos de silicone `Ø12 mm` + lastro metálico `~500 g` (porcas grandes, arruelas ou barra de aço isolada em fita/EVA) | 1 kit | R\$ 10,00 | R\$ 10,00 |
| B9 | **Filamento para impressão 3D** | `~292 g` de **PETG** (recomendado pela estabilidade térmica) ou PLA escuro fosco na Base 01 | 292 g | R\$ 85/kg | R\$ 25,00 |
| — | **Total de insumos externos (configuração padrão com Kit GE1)** | — | — | — | **~R\$ 119,00** |

**Itens opcionais de melhoria (não obrigatórios para o funcionamento completo):**

| Opção | Componente | Aplicação | Estimativa |
| :--- | :--- | :--- | :---: |
| **Opcional 1** | Mini Alto-Falante `8 Ω / 0,5 W` (`Ø24 mm`) | Substitui o buzzer passivo da Caixa 1 encaixando diretamente no anel `Ø24,6 mm` da Tampa 06 (mesmo conector `SPK`, sem resistor em série). | ~R\$ 6,00 |
| **Opcional 2** | `2×` Conectores de emenda rápida `WAGO 221-415` (5 vias) | Substitui a soldagem direta dos 6 fios de saída na placa de proteção `5 V`, tornando a manutenção modular. | ~R\$ 8,00 |
| **Opcional 3** | Módulo Mini-UPS `5 V / 2 A` pronto (célula 18650 protegida) | Instalado na Baia Traseira (Peça 01) entre o TVS e os 3 ramos de saída; mantém operação contínua em quedas breves de energia. | ~R\$ 30,00 |
| **Opcional 4** | Regulador `AMS1117-3.3` externo (módulo pronto) | Necessário exclusivamente se o lote do módulo `PN532` falhar no teste de tensão I2C (`> 3,50 V` em `SDA`/`SCL`). | ~R\$ 4,00 |

### 2.3 Ferramentas de Bancada Necessárias

| Ferramenta | Disponibilidade | Finalidade na Montagem |
| :--- | :--- | :--- |
| Multímetro digital `DT830B` | **Incluso no Kit GE1 (Caixa 3)** | Testes de continuidade, conferência de resistores, validação `0,00 V` no DS3231, `≤ 3,40 V` no PN532 e `4,85–5,15 V` no trilho principal. |
| Alicate de corte ESD, alicate de bico e pinças ESD | **Incluso no Kit GE1 (Caixa 3)** | Corte rente de terminais, remoção de `R4`, encaixe de porcas M3 cativas e manuseio de peças pequenas. |
| Protoboard `400/830` pts + jumpers | **Incluso no Kit GE1 (Caixa 3)** | Testes elétricos isolados antes da integração no gabinete 3D. |
| Ferro de solda (`30–60 W`, `~330 °C`), estanho `60/40` c/ núcleo de fluxo e esponja metálica | Laboratório / aquisição local | Execução dos 6 pontos de solda (`S1` a `S6`). |
| Chave Phillips ou Allen compatível com cabeça dos parafusos M3 | Laboratório / aquisição local | Aperto controlado dos 28 parafusos M3. |
| Cabo Micro-USB (dados) e cabo USB-C (dados) | Laboratório / aquisição local | Gravação inicial de firmware na CYD (Micro-USB) e na ESP32-S3 (USB-C). |
| Lixa fina (grão `400` ou `600`) | Laboratório / aquisição local | Fosqueamento leve da cúpula dos 2 LEDs brancos da Caixa 1 para iluminação homogênea sem reflexo especular. |

---

## 3. Referência Estrutural 3D: Vista Explodida, Cortes Técnicos e Impressão FDM

O gabinete 3D v2.0 é composto por **7 peças estruturais** validadas computacionalmente por `python -B hardware/3d/validar_3d.py` (`0` colisões nos 21 pares, `0` arestas não-manifold e `0,000 mm` de erro de alinhamento nos furos M3). Todas cabem em mesas de impressão a partir de `180 × 180 mm` e empregam **porcas sextavadas M3 cativas** (dispensando insertos térmicos de latão).

![Vista Explodida das 7 Peças 3D e Tabela de Fatiamento FDM](img/montagem/02_vista_explodida_7_pecas.png)
*Prancha 02 — Vista explodida real das 7 peças (`01` a `07`) e parâmetros de orientação, suportes e massa estimada para fatiamento FDM.*

### 3.1 Parâmetros Obrigatórios de Fatiamento

- **Material:** **PETG** (ou PETG-V0 / ABS-FR) preferencial no cabeçote S3 devido à estabilidade térmica em ambientes escolares quentes. Recomenda-se **cor escura fosca** (preto ou grafite) na `01_base_e_berco_qr.stl` para maximizar o contraste da etiqueta QR branca.
- **Perfil de impressão:** altura de camada `0,20 mm`, `3` perímetros, preenchimento `20%` Gyroid, bico `0,4 mm`.
- **Suportes:** **desabilitados (0%)** nas peças `01`, `03`, `04`, `05`, `06` e `07`. Habilitar **suporte em árvore (*tree support*, somente tocando a mesa)** exclusivamente na peça `02_painel_frontal_cyd_nfc.stl` (impressa com a face frontal inclinada a 35° apoiada sobre a mesa).
- **Atenção:** o arquivo `totem_completo_montado.stl` destina-se apenas à visualização de conjunto e não deve ser impresso.

### 3.2 Cortes Técnicos Reais das Malhas STL (A-A, B-B e C-C)

Antes de iniciar a montagem elétrica e mecânica, inspecione os 3 cortes geométricos abaixo (gerados por fatiamento direto dos arquivos STL) para compreender com precisão as folgas internas, o roteamento dos dutos e as restrições de profundidade dos fixadores.

![Corte A-A Longitudinal Real do Totem — Óptica e Dutos](img/montagem/03_corte_AA_longitudinal_totem.png)
*Prancha 03 — Corte A-A longitudinal em dois planos reais: Seção A1 (`X = 58,0 mm`, eixo óptico de 175,0 mm, berço DS3231, alojamento de áudio e baias da base) e Seção A2 (`X = 17,0 mm`, percurso contínuo da fiação pelo duto 16×16 mm, canaleta 10×10 mm e portal da S3).*

![Corte B-B Horizontal do Painel Frontal — Keep-Out NFC e Furo Cego CYD](img/montagem/04_corte_BB_painel_e_keepout.png)
*Prancha 04 — Corte B-B horizontal (`Z <= 60,0 mm`) mostrando a distância livre de metal de 22,55 mm ao redor do PN532, a parede NFC lisa de 1,200 mm e o detalhamento ampliado da torre cega da CYD (profundidade útil total = 5,3 mm).*

![Corte C-C Seção Óptica do Cabeçote ESP32-S3](img/montagem/05_corte_CC_cabecote_optico_s3.png)
*Prancha 05 — Corte C-C frontal (`Y >= 33,0 mm`) do cabeçote óptico: colar OV2640 (`8,4 × 8,4 mm`), cone anti-vinhetamento a 45° (`Ø10 -> Ø18 mm`), túneis de LED a 45° e tabela de validação óptica VGA (`640×480` a `d = 175,0 mm`).*

---

## 4. Fundamentos Técnicos de Bancada: Componentes, Polaridade, Solda e DT830B

Esta seção serve como referência direta para operadores sem experiência prévia em eletrônica embarcada. Antes de aplicar calor com o ferro de solda ou energizar qualquer circuito, valide cada componente e a leitura do instrumento conforme a Prancha 06.

![Identificação de Componentes do Kit GE1, Polaridade, Solda e DT830B](img/montagem/06_componentes_kit_ge1_e_polaridade.png)
*Prancha 06 — Identificação visual de resistores (Caixas 1 e 2), pinagem TO-92 do transistor BC547, polaridades críticas (LED, capacitor 470 µF, 100 nF e TVS SMBJ5.0A), critérios de aceitação de junta soldada e operação do multímetro DT830B (Caixa 3).*

### 4.1 Glossário Técnico Objetivo

| Termo | Definição Operacional na Montagem |
| :--- | :--- |
| **`+5V_SYS`** | Barramento principal de `5,0 V` após o fusível rearmável (`PTC 2,0 A`) e o supressor (`TVS SMBJ5.0A`). Alimenta a CYD (`P1`), o PN532 (`VCC`), a ESP32-S3 (`5V`) e o circuito dos LEDs. |
| **`GND` (0 V)** | Referência comum de potencial zero. Todos os módulos do totem devem compartilhar o mesmo `GND` para que os sinais digitais `I2C` e `UART` sejam interpretados corretamente. |
| **`I2C` (`SDA` / `SCL`)** | Barramento serial síncrono de 2 fios (`50 kHz` no DEX0199) usado pela CYD (`CN1`) para conversar com o relógio `DS3231` (`0x68`) e o leitor NFC `PN532` (`0x24`). |
| **`UART` (`TX` -> `RX`)** | Link serial assíncrono de 1 fio (`115200 bps 8N1`) que envia leituras QR e telemetria da ESP32-S3 (`GPIO 1`, ou `GPIO 43` na XIAO) para a CYD (`P3 / GPIO 35`). |
| **Bitola `AWG`** | Padrão inverso de espessura de condutor: quanto menor o número, mais grosso o fio. Use **`22 AWG`** para força (`+5V_SYS` e `GND`) e **`24–26 AWG`** para sinais (`UART`, `I2C`, áudio). |
| **Polaridade** | Componentes polarizados (`470 µF`, `TVS SMBJ5.0A`, `LED`, `BC547`, `CR2032`) possuem sentido elétrico obrigatório. Invertê-los causa curto-circuito ou dano permanente. |

### 4.2 Conferência Obrigatória de Polaridade e Pinagem

1. **Capacitor Eletrolítico `470 µF / 25 V` (Caixa 1):** o terminal mais longo é o positivo (`+`, conectar em `+5V_SYS`); o terminal mais curto, alinhado com a faixa clara marcada com `- - -`, é o negativo (`-`, conectar em `GND`).
2. **Diodo Supressor `TVS SMBJ5.0A`:** atenção à regra inversa em relação ao capacitor — a extremidade com a **faixa clara/prateada (cátodo)** deve ser conectada ao **`+5V_SYS`** e a extremidade sem faixa ao **`GND`**. Se montado invertido, conduz diretamente e fecha curto no barramento `5 V`.
3. **Capacitor Cerâmico `100 nF` (marcado `104`, Caixa 1) e Resistores (`220 Ω`, `150 Ω`, `1 kΩ`, `100 Ω`):** componentes sem polaridade. Antes de soldar resistores da Caixa 2 (corpo azul, 5 faixas, tolerância 1%), confirme sempre o valor real na escala `2000 Ω` do `DT830B`.
4. **Transistor NPN `BC547` (Caixa 1):** segurando o encapsulamento `TO-92` com a **face plana (inscrição `BC547`) voltada para o operador** e os terminais apontados para baixo, a sequência da esquerda para a direita é: **Pino 1 = Coletor (`C`)**, **Pino 2 = Base (`B`)**, **Pino 3 = Emissor (`E`)**.
5. **LED Branco `5 mm` (Caixa 1):** terminal longo = **Ânodo (`+`)**; terminal curto (lado com chanfro plano na base da cápsula) = **Cátodo (`-`)**. Antes da montagem no cabeçote, passe levemente a lixa fina (`400–600`) na cúpula transparente até deixá-la fosca uniforme, eliminando pontos quentes de reflexo sobre etiquetas laminadas.

### 4.3 Critério de Qualidade de Soldagem e Uso Seguro do DT830B

- **Procedimento de junta:** mantenha a ponta do ferro limpa e estanhada (`~330 °C`). Encoste a ponta simultaneamente no terminal e na ilha de cobre por `1,5` a `2 s`, aplique o estanho sobre a junção (não diretamente sobre a ponta seca) até formar um **filete côncavo e brilhante**, retire o fio de estanho e depois o ferro, aguardando `2 s` sem movimentar o componente.
- **Reprovação imediata:** refaça qualquer junta esférica/fosca (*solda fria*) e remova qualquer ponte de estanho entre ilhas adjacentes usando malha dessoldadora ou sugador antes de avançar.
- **Operação do `DT830B` (Caixa 3):** mantenha a ponta preta fixa em `COM` e a ponta vermelha em `VΩmA`. Utilize `DCV 20` para todas as leituras de tensão contínua (`0` a `20 V`). **Nunca** utilize as escalas de continuidade (`diodo/bipe`) ou resistência (`Ω`) com a fonte `5 V` ou cabo USB conectados.

---

## 5. Mapa Consolidado dos Pontos de Solda (S1 a S6) versus Encaixe Mecânico

Todo o projeto requer exatamente **6 intervenções de soldagem (`S1` a `S6`)**. Todas as demais interfaces nas placas principais utilizam encaixes mecânicos (`JST 1.25 mm`, `USB-C`, cabeçalhos e chaves DIP).

| Código | Local / Módulo | Operação Exata com Ferro de Solda | Alternativa Sem Solda? | Referência Visual |
| :---: | :--- | :--- | :--- | :---: |
| **`S1`** | **RTC DS3231 (`ZS-042`)** | Dessoldar e remover fisicamente o resistor SMD **`R4`** (marcado `201`) ou o diodo `D1` (`1N4148`) para neutralizar a carga da `CR2032`. | Sim: romper fisicamente `R4` com alicate de corte ESD (Caixa 3), seguido de teste `0,00 V` no `DT830B`. | Prancha 07 |
| **`S2`** | **Placa de Proteção 5 V (`3 × 3 cm`)** | Soldar `PTC 2,0 A` em série no `+5V`, `TVS SMBJ5.0A` (faixa p/ `+5V`), `470 µF/25V` (Cx 1) e `100 nF` (Cx 1) em paralelo, mais os condutores de entrada USB-C e saída dos 3 ramos. | Parcial: usar `2×` conectores `WAGO 221-415` para distribuir os 3 ramos de saída a partir da placa de proteção. | Prancha 10 |
| **`S3`** | **Leitor NFC `PN532 V3 Red`** | Soldar a barra de 4 pinos (`GND`, `VCC`, `SDA`, `SCL`) virada para o verso da placa ou soldar os 4 fios diretamente nos furos metalizados. | Não. A placa PN532 é fornecida sem os pinos soldados; encaixar sem solda gera falhas intermitentes no I2C. | Prancha 08 |
| **`S4`** | **Emenda em Y do Barramento I2C** | Derivar `SDA` (azul) e `SCL` (roxo) do chicote `CYD CN1` para conectar em paralelo `DS3231` e `PN532`, isolando com tubo termo-retrátil (`< 7 cm` total). | Não recomendado no interior do painel (manter o barramento I2C compacto e imune a vibração). | Prancha 11 |
| **`S5`** | **Filtro Local da `ESP32-S3-CAM`** | Soldar `470 µF/25V` (Cx 1) + `100 nF` (Cx 1) em paralelo junto aos terminais `5V` e `GND` da placa S3 (ou nos fios `22 AWG` imediatamente antes do encaixe). | Não. O desacoplamento local absorve os picos de corrente da câmera OV2640 ao final dos `45 cm` de mastro. | Prancha 12 |
| **`S6`** | **Driver de Iluminação `BC547` + LEDs 45°** | Montar `Q1 BC547` (Cx 1), resistor `1 kΩ` (Cx 2) na base, `2× 220 Ω` (Cx 1) ou `150 Ω` (Cx 2) nos ânodos dos 2 LEDs brancos (Cx 1) e isolar terminais com termo-retrátil. (Inclui solda do resistor `100 Ω` em série no fio do buzzer passivo se usada a Opção A de áudio.) | Não. Emendas frouxas no cabeçote comprometem a iluminação e podem gerar curto na placa S3. | Prancha 12 / Prancha 11 |

---

## 6. Etapa 1 — Preparo Obrigatório de Segurança das Placas (DS3231 e PN532)

Execute integralmente os dois procedimentos abaixo **em bancada isolada**, antes de conectar qualquer placa à CYD ou à fonte definitiva.

### 6.1 Preparo 1 — Remoção de `R4` no RTC DS3231 (`ZS-042`) [`PONTO DE SOLDA S1`]

![Preparo de Segurança 1 — Remoção de R4 no DS3231 ZS-042](img/montagem/07_preparo_seguranca_ds3231_r4.png)
*Prancha 07 — Identificação do resistor R4 (marcado `201`) e do diodo D1 no módulo DS3231 ZS-042, validação obrigatória de `0,00 V` no suporte vazio via DT830B e inserção correta da pilha CR2032.*

1. **Verifique que a pilha `CR2032` não está inserida** no verso do módulo `DS3231 ZS-042`.
2. Localize, na face dos componentes (ao lado do chip `DS3231`), o resistor SMD **`R4`** marcado **`201`** (`200 Ω`) em série com o diodo cilíndrico alaranjado **`D1`** (`1N4148`).
3. **Remova fisicamente `R4`** aquecendo ambas as extremidades com o ferro de solda e deslizando o componente com a pinça ESD (ou rompa cuidadosamente o corpo de `R4` com o alicate de corte ESD da Caixa 3, garantindo ausência de resíduos condutivos entre os pads).
4. **Validação obrigatória no `DT830B`:** alimente provisoriamente o módulo com `3,3 V` em `VCC` e `0 V` em `GND` (sem a pilha no suporte). Ajuste o `DT830B` para `DCV 20`, encoste a ponta preta na base metálica central (`-`) e a ponta vermelha na presilha superior (`+`) do suporte da pilha.
   - **Aprovado:** leitura exata de **`0,00 V`**.
   - **Reprovado:** qualquer leitura `> 0,10 V` indica que o circuito de carga permanece ativo. Não insira a pilha `CR2032` até interromper fisicamente `R4` ou `D1`.
5. Desligue a alimentação de teste, confirme que a pilha `CR2032` mede `>= 2,95 V` no `DT830B` e encaixe-a com a **face lisa (`+`) voltada para cima**.

### 6.2 Preparo 2 — Configuração I2C e Teste de Nível Lógico do `PN532 V3 Red` [`PONTO DE SOLDA S3`]

![Preparo de Segurança 2 — Configuração DIP I2C e Validação do PN532 V3 Red](img/montagem/08_preparo_seguranca_pn532_dip.png)
*Prancha 08 — Soldagem do barramento I2C de 4 pinos (`S3`), ajuste das chaves DIP (`CH1=1/ON`, `CH2=0/OFF`) e validação obrigatória de tensão lógica I2C (`<= 3,40 V`) com o módulo isolado.*

1. **Solda `S3`:** solde a barra de 4 pinos (`GND`, `VCC`, `SDA`, `SCL`) na fileira inferior do `PN532 V3 Red` com os pinos projetados para o **verso da placa** (mantendo a face frontal da antena totalmente plana para encostar na parede de `1,2 mm` da Peça 02) — ou solde os 4 fios flexíveis diretamente nos furos.
2. **Seleção das chaves DIP para modo I2C (`0x24`):**
   - **Chave 1 (`SEL0` / `SET0`):** posição **`1` (`ON`)**.
   - **Chave 2 (`SEL1` / `SET1`):** posição **`0` (`OFF`)**.
3. **Validação obrigatória de nível lógico no `DT830B` (na protoboard da Caixa 3, com a CYD desconectada):**
   - Aplique `+5,0 V` em `VCC` e `0 V` em `GND` do `PN532` (o LED `PWR` vermelho acende).
   - Com o `DT830B` em `DCV 20` e a ponta preta no `GND`, meça **`SDA -> GND`** e depois **`SCL -> GND`**.
   - **Aprovado (`<= 3,40 V`, típico `3,25 V` a `3,34 V`):** regulador `3,3 V` interno confirmado. O módulo pode ser alimentado diretamente em `+5V_SYS` e conectado em `CYD IO27`/`IO22`.
   - **Bloqueado (`> 3,50 V`, típico `4,70 V` a `5,00 V`):** lote clone com *pull-up* direto em `5 V`, incompatível com as portas `3,3 V` do ESP32. Não conecte diretamente à CYD; interponha um módulo regulador externo `AMS1117-3.3` (`5 V -> 3,3 V`) exclusivamente para o `VCC` do `PN532`.
4. **Restrição absoluta:** nunca alimente o `PN532` pelo pino `3V3` do conector `CN1` da CYD. Os pulsos de RF de `13,56 MHz` atingem `120 mA` e sobrecarregam o regulador `AMS1117` interno da placa CYD.

---

## 7. Etapa 2 — Pinagem Completa das Placas (CYD 2.8" e ESP32-S3-CAM)

Identifique fisicamente cada conector na traseira da CYD e a serigrafia dos GPIOs na placa ESP32-S3-CAM antes de crimpar ou soldar os chicotes.

![Pinagem Completa da CYD 2.8" e da ESP32-S3-CAM](img/montagem/09_pinagem_detalhada_cyd_e_s3.png)
*Prancha 09 — Mapeamento físico de todos os conectores JST 1.25 mm na traseira da CYD (`P1`, `CN1`, `P3`, `SPK`) e correspondência de GPIOs por modelo de placa ESP32-S3 (`firmware-s3/camera_pins.h`).*

### 7.1 Mapa de Conectores da CYD (`ESP32-2432S028R`)

| Conector | Tipo | Pinos Utilizados | Destino no Totem | Restrição Operacional |
| :--- | :--- | :--- | :--- | :--- |
| **`P1`** | JST `1.25 mm` (4 vias) | **`VIN (+5V)`**, **`GND`** | Trilho `+5V_SYS` e `GND` da placa de proteção | Isolar individualmente os 2 fios não utilizados (`TX`, `RX`). **Proibido ligar USB do PC com fonte `5 V` energizada.** |
| **`CN1`** | JST `1.25 mm` (4 vias) | **`3V3`**, **`IO27 (SDA)`**, **`IO22 (SCL)`**, **`GND`** | `DS3231` (todos) + `PN532` (`SDA`, `SCL`, `GND`) | Confirmar ordem pela serigrafia da PCB com `DT830B` (cores dos cabos JST prontos variam por lote). Pino `3V3` alimenta **somente** o `DS3231`. |
| **`P3`** | JST `1.25 mm` (4 vias) | **`IO35 (RX2)`**, **`GND`** | `ESP32-S3 TX` (fio amarelo) + `GND` comum | Isolar os 2 fios não utilizados (`IO22`, `IO21`). `IO35` é entrada dedicada (*input-only*). |
| **`SPK` (`P4`)** | JST `1.25 mm` (2 vias) | Saída BTL `SC8002B` (`GPIO 26`) | Opção A: Buzzer passivo (Cx 1) + `100 Ω` (Cx 2); Opção B: Speaker `8 Ω` (`Ø24 mm`) | Manter `~10 cm` de cabo para abertura da Tampa 06 sem tracionar o conector. |

### 7.2 Mapa de Pinos da `ESP32-S3-CAM` (Conforme `firmware-s3/camera_pins.h`)

| Modelo da Placa (`config.h`) | Alimentação | Saída UART TX (`-> CYD IO35`) | Comando Iluminação (`-> 1 kΩ -> BC547`) | LED Status Onboard | Botão Calibração |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **`CAMERA_MODEL_ESP32S3_EYE`** (padrão: Freenove WROOM-CAM / N16R8 / EYE) | `5V` e `GND` | **`GPIO 1`** | **`GPIO 2`** | `GPIO 48` (WS2812) | `GPIO 0` (`BOOT`) |
| **`CAMERA_MODEL_XIAO_ESP32S3`** (Seeed XIAO Sense) | `5V` e `GND` | **`GPIO 43` (`D6`)** | **`GPIO 2` (`D1`)** | `GPIO 21` | `GPIO 0` (`BOOT`) |
| **`CAMERA_MODEL_ESP32S3_CAM_LCD`** | `5V` e `GND` | **`GPIO 1`** | **`GPIO 2`** | — | `GPIO 0` (`BOOT`) |

---

## 8. Etapa 3 — Preparação e Corte do Chicote Elétrico (Cores, Bitolas e Comprimentos)

Corte, decape (`4 mm` nas pontas) e estanhe previamente todos os condutores seguindo o padrão de cores da tabela abaixo. A padronização elimina erros de polaridade durante a integração nas 3 zonas do gabinete.

| Trecho do Chicote | Cor Padrão | Bitola | Comprimento | Origem | Destino | Observação Mecânica |
| :--- | :--- | :---: | :---: | :--- | :--- | :--- |
| Entrada `USB-C -> Proteção` | Vermelho / Preto | `22 AWG` | `2 × 6 cm` | Breakout USB-C (`VBUS`/`GND`) | Placa de Proteção (`S2`) | Permanece integralmente na Baia Traseira (Peça 01). |
| Ramo 1 (`Proteção -> CYD P1`) | Vermelho / Preto | `22 AWG` | `2 × 15 cm` | Placa de Proteção (`+5V_SYS`/`GND`) | `CYD P1` (`VIN`/`GND`) | Sobe pelo rasgo `20 × 16 mm` (Base <-> Painel). |
| Ramo 2 (`Proteção -> PN532`) | Vermelho / Preto | `24 AWG` | `2 × 20 cm` | Placa de Proteção (`+5V_SYS`/`GND`) | `PN532` (`VCC`/`GND`) | Sobe pelo rasgo `20 × 16 mm` e contorna a borda inferior (fora da zona keep-out). |
| Ramo 3 (`Proteção -> S3 Mastro`) | Vermelho / Preto | `22 AWG` | `2 × 45 cm` | Placa de Proteção (`+5V_SYS`/`GND`) | `ESP32-S3` (`5V`/`GND`) | **Trançar o par vermelho/preto** ao longo de todo o mastro (reduz indutância e ruído). |
| Link Serial `UART 1-Fio` | **Amarelo** | `24–26 AWG` | `58 cm` | `ESP32-S3 TX` (`GPIO 1` / `43`) | `CYD P3` (`IO35`) | Desce pelo mastro (`45 cm`), atravessa a base e sobe pelo rasgo `20 × 16 mm` até `P3`. |
| Barramento `I2C` (`3V3`, `SDA`, `SCL`, `GND`) | Laranja / Azul / Roxo / Preto | `26 AWG` | `4 × 6 cm` (+ ramo `4 cm` p/ DS3231) | `CYD CN1` | `DS3231` (`< 4 cm`) + `PN532` (`< 7 cm`) | Emenda Y (`S4`) apenas em `SDA` e `SCL`; `3V3` laranja vai **somente** ao `DS3231`. |
| Saída de Áudio (`SPK`) | Verde / Preto | `26 AWG` | `2 × 10 cm` | `CYD SPK` (JST 2 vias) | Buzzer Passivo (+ `100 Ω`) ou Speaker `8 Ω` | Folga obrigatória de `10 cm` para abertura da Tampa 06. |
| Driver de Iluminação (`S6`) | Vermelho / Verde / Preto | `26 AWG` | `~6 cm` por ramo | `S3 5V`, `GPIO 2`, `GND` | `BC547` + `2× 220 Ω` + `2× LED 5 mm` | Permanece integralmente no interior da cavidade do cabeçote (Peça 03). |

---

## 9. Etapa 4 — Montagem Elétrica por Subsistema (Energia, I2C/Áudio e UART/LEDs)

Monte e valide eletricamente cada um dos **3 subsistemas** separadamente antes de fechá-los no gabinete 3D.

### 9.1 Subsistema 1 — Alimentação 5 V, Proteção e Distribuição em Estrela [`PONTO DE SOLDA S2`]

![Subsistema 1 — Esquema Elétrico e Layout da Placa de Proteção 5 V](img/montagem/10_circuito_alimentacao_protecao_5v.png)
*Prancha 10 — Esquema elétrico da entrada USB-C até os 3 ramos em estrela (`+5V_SYS`), justificativa de engenharia sobre os itens do Kit GE1 e layout em escala real na placa perfurada `3 × 3 cm`.*

1. Posicione os componentes no lado sem cobre da placa perfurada `3 × 3 cm` conforme a **Prancha 10 (quadro B)**:
   - **`PTC 2,0 A`:** em série entre o fio `+5 V` do conector USB-C e o trilho `+5V_SYS`.
   - **`TVS SMBJ5.0A`:** entre `+5V_SYS` e `GND`, com a **faixa clara/prateada conectada ao trilho `+5V_SYS`**.
   - **Capacitor `470 µF / 25 V` (Caixa 1):** em paralelo entre `+5V_SYS` (perna longa `+`) e `GND` (faixa clara `- - -`).
   - **Capacitor `100 nF (104) / 50 V` (Caixa 1):** em paralelo entre `+5V_SYS` e `GND` (sem polaridade).
2. No verso cobreado, forme os trilhos contínuos de `+5V_SYS` e `GND` dobrando os terminais excedentes antes de soldar, mantendo distância mínima de `5 mm` (2 fileiras vazias) entre as duas barras.
3. Solde a entrada do breakout `USB-C` (`Rd = 5,1 kΩ` em `CC1`/`CC2`) e os **3 ramos de saída em estrela** (`CYD`, `PN532`, `ESP32-S3`) — ou saia com um par `22 AWG` para `2× WAGO 221-415`.
4. Após validar o funcionamento nos testes da Etapa 7, isole integralmente o verso da placa perfurada com fita isolante ou folha de EVA antes de fixá-la na Baia Traseira da Base 01.

### 9.2 Subsistema 2 — Barramento I2C Curto (`< 7 cm`) e Saída de Áudio [`PONTO DE SOLDA S4`]

![Subsistema 2 — Barramento I2C Interno e Opções de Áudio CYD SPK](img/montagem/11_fiacao_sub_i2c_e_audio.png)
*Prancha 11 — Interligação pino-a-pino do barramento I2C (`50 kHz`) em Y no interior do Painel Frontal (`S4`) e opções de áudio compatíveis com `ledcWriteTone` (`GPIO 26`).*

1. **Verifique o chicote `CN1` da CYD com o `DT830B`** contra a serigrafia gravada na PCB (`GND`, `IO22`, `IO27`, `3V3`).
2. **Execute a emenda em Y (`S4`):**
   - **Laranja (`3V3` da CYD):** conecte **exclusivamente** ao pino `VCC` do `DS3231` (`~4 mA`).
   - **Azul (`IO27 / SDA`):** solde em Y ligando `CN1` simultaneamente ao `SDA` do `DS3231` e ao `SDA/TXD` do `PN532`. Isole com tubo termo-retrátil.
   - **Roxo (`IO22 / SCL`):** solde em Y ligando `CN1` simultaneamente ao `SCL` do `DS3231` e ao `SCL/RXD` do `PN532`. Isole com tubo termo-retrátil.
   - **Preto (`GND`):** conecte `CN1 GND` ao `DS3231 GND`. O `PN532` recebe `VCC` (`+5V_SYS`) e `GND` diretamente pelo par `24 AWG` proveniente da Base.
3. **Montagem da Saída de Áudio (`CYD SPK / GPIO 26`):**
   - **Opção A — Kit GE1 da Escola (custo R\$ 0,00):** solde um resistor **`100 Ω`** (Caixa 2) em série com um dos fios do conector JST 2 vias (`SPK`) até o **Buzzer Passivo `5 V`** (Caixa 1, `ge1-buzzer-pass`), isolando as juntas com termo-retrátil.
   - **Opção B — Alternativa externa:** conecte diretamente o **Mini Alto-Falante `8 Ω / 0,5 W` (`Ø24 mm`)** ao conector `SPK` (não requer resistor em série).

### 9.3 Subsistema 3 — Link UART 1-Fio, Filtro Local S3 e Driver de LEDs `BC547` [`S5` e `S6`]

![Subsistema 3 — Link Serial UART 1-Fio e Driver de Iluminação BC547 em 5 V](img/montagem/12_fiacao_sub_uart_e_leds_bc547.png)
*Prancha 12 — Chicote do mastro de 3 fios (`+5V`, `GND` trançados + `UART` amarelo), filtro de desacoplamento local `S5` e circuito driver de iluminação 45° em `5 V` utilizando 100% componentes do Kit GE1 (`S6`).*

1. **Filtro Local da ESP32-S3 (`S5`):** solde em paralelo um capacitor **`470 µF / 25 V`** (Caixa 1, positivo `+` no fio vermelho `+5V`, faixa `-` no fio preto `GND`) e um capacitor **`100 nF / 50 V`** (Caixa 1) o mais próximo possível dos pinos `5V` e `GND` da placa `ESP32-S3-CAM`. Isole completamente os terminais expostos.
2. **Link Serial UART 1-Fio:** conecte o fio **amarelo** (`58 cm`) no pino `TX` da S3 (`GPIO 1` para Freenove/N16R8/EYE/CAM-LCD ou `GPIO 43/D6` para Seeed XIAO). A extremidade inferior será conectada ao pino **`IO35`** do conector `P3` da CYD após a passagem pelo mastro e pela base.
3. **Driver de Iluminação `45°` em `5 V` (`S6`, 100% Kit GE1):**
   - Lixe levemente as cúpulas dos **2 LEDs brancos `5 mm`** (Caixa 1) com lixa `400–600` até ficarem uniformemente foscas.
   - Solde `1× resistor 220 Ω` (Caixa 1 — corrente `9,1 mA/LED`, `18,2 mA` totais) ou `1× 150 Ω` (Caixa 2 — `13,3 mA/LED`, `26,6 mA` totais) no **ânodo (perna longa `+`)** de cada LED e conecte a outra ponta dos dois resistores ao pino **`5V`** (`+5V_SYS`) da ESP32-S3.
   - Una os **cátodos (pernas curtas `-`)** dos dois LEDs e solde-os ao **Pino 1 — Coletor (`C`)** do transistor **`BC547`** (Caixa 1).
   - Solde um resistor **`1 kΩ`** (Caixa 2) entre o **`GPIO 2`** da ESP32-S3 e o **Pino 2 — Base (`B`)** do `BC547` (drenando apenas `2,6 mA` do GPIO).
   - Solde o **Pino 3 — Emissor (`E`)** do `BC547` ao **`GND`** da ESP32-S3.
   - Envolva cada ramo e o encapsulamento do transistor em tubo termo-retrátil para impedir qualquer contato com a blindagem metálica da ESP32-S3.

---

## 10. Etapa 5 — Diagrama Mestre de Interconexão das 3 Zonas do Gabinete

Utilize o mapa consolidado abaixo para auditar integralmente todas as conexões entre a **Zona 1 (Base)**, a **Zona 2 (Painel Frontal)** e a **Zona 3 (Cabeçote Óptico)** antes da montagem mecânica final.

![Diagrama Mestre de Interconexão das 3 Zonas do Totem DEX0199](img/montagem/13_arquitetura_fiacao_mestre.png)
*Prancha 13 — Arquitetura completa de interconexão das 3 zonas físicas do gabinete 3D, com código padronizado de cores, bitolas AWG e marcação de pontos `[SOLDA S1..S6]`, `[ENCAIXE]` e itens `(Cx 1/2/3)` do Kit GE1.*

---

## 11. Etapa 6 — Montagem Mecânica no Gabinete 3D e Mapa dos 28 Parafusos M3

Execute a montagem mecânica na ordem exata dos 3 subconjuntos abaixo. A inserção prévia das **16 porcas M3 cativas** antes da fixação das placas evita retrabalho.

### 11.1 Subconjunto 1 — Painel Frontal e Tampa Traseira (Peças `02` e `06`)

![Montagem Mecânica 3D — Painel Frontal e Tampa Traseira (Peças 02 e 06)](img/montagem/14_montagem_3d_painel_02_06.png)
*Prancha 14 — Sequência de montagem interna da Peça 02 (4 porcas M3, CYD com M3×6 + arruela, PN532, DS3231 e descida dos fios pelo rasgo `20 × 16 mm`) e fechamento da Tampa Traseira 06.*

1. **Insira as 4 porcas M3 cativas** nos 4 bolsos hexagonais das torres de piso da Peça 02 (auxilie com a pinça ESD da Caixa 3; um ponto mínimo de cola instantânea na borda externa evita deslocamento durante o aperto pela Base).
2. **Fixe a placa CYD 2.8"** sobre as 4 torres frontais (`78 × 42 mm`), com a porta Micro-USB e o slot microSD voltados para as janelas da **lateral esquerda (`-X`)**.
   - **Restrição geométrica crítica (ver Prancha 04):** utilize **`4× parafusos M3 × 6 mm` com `1 arruela M3` sob cada cabeça** (ou `M3 × 5 mm` sem arruela). A profundidade útil total (PCB `1,6 mm` + furo cego `3,7 mm`) é de **`5,3 mm`**. Parafusos `M3 × 10 mm` sem espaçador atingirão o fundo e perfurarão a face frontal do painel.
3. **Acomode o `PN532 V3 Red`** no bolso direito, com a face da antena totalmente encostada na parede frontal lisa de `1,2 mm`. Mantenha a zona *keep-out* de `22,55 mm` entre a CYD e o PN532 totalmente livre de fios e peças metálicas.
4. **Encaixe o `DS3231` (com `R4` removido e `CR2032` instalada)** no berço vertical central, com o suporte da pilha voltado para trás (`+Y`, facilitando a troca futura ao abrir a Tampa 06).
5. **Plugue os conectores JST (`CN1`, `P1`, `P3`, `SPK`)** na CYD e passe o chicote de saída (`+5V_SYS` e `GND` da CYD, `+5V_SYS` e `GND` do PN532 e fio amarelo `UART IO35`) para baixo pelo **rasgo de cabos `20 × 16 mm`**.
6. **Monte o áudio na Tampa 06:** encaixe o **Buzzer Passivo `5 V` (Cx 1)** centralizado com um anel de EVA no alojamento `Ø24,6 mm` (ou encaixe diretamente o mini alto-falante `8 Ω / Ø24 mm`). Feche a Peça 06 sobre a Peça 02 com **`4× parafusos M3 × 8 mm`** (autorroscantes, sem porcas). Os dois dedos poliméricos da tampa travam automaticamente o `PN532` contra a parede frontal.

### 11.2 Subconjunto 2 — Pedestal, Braço e Cabeçote ESP32-S3 (Peças `04`, `03` e `07`)

![Montagem Mecânica 3D — Pedestal, Braço e Cabeçote ESP32-S3 (Peças 04, 03 e 07)](img/montagem/15_montagem_3d_mastro_e_cabecote_04_03_07.png)
*Prancha 15 — Inserção das 8 porcas M3 cativas no Pedestal 04, roteamento e amarração do chicote de 3 fios na canaleta do Braço 03 e acomodação óptica/elétrica no cabeçote S3 + Tampa 07.*

1. **Insira 8 porcas M3 cativas no Pedestal 04:** 4 nos rasgos laterais inferiores (`Z = 33 mm`, receberão os parafusos vindos da Base 01) e 4 nos rasgos superiores (`Z = 52 mm`, receberão os parafusos do Braço 03).
2. **Passe o chicote do mastro (par trançado vermelho/preto `22 AWG` + fio amarelo `UART`)** subindo pelo duto central `16 × 16 mm` do Pedestal 04, entrando pela canaleta traseira `10 × 10 mm` do Braço 03 e atravessando o portal `10 × 10 mm` até a cavidade do cabeçote.
3. **Fixe o chicote nos 3 entalhes do mastro** (`Z = 95`, `135` e `175 mm`) usando abraçadeiras de nylon `2,5 mm` ou tiras de velcro da Caixa 3 do Kit GE1.
4. **Acomode a eletrônica óptica no Cabeçote 03:**
   - Encaixe o corpo da lente **`OV2640`** no **colar óptico `8,4 × 8,4 mm`**, apontada verticalmente para baixo sobre o cone de 45°, sem formar vincos agudos no cabo flat laranja.
   - Insira os **2 LEDs brancos `5 mm`** (cúpulas lixadas) nos dois túneis inclinados a 45° (`Ø5,4 mm`), mantendo as cúpulas rentes à saída inferior.
   - Acomode a placa **`ESP32-S3-CAM`** na cavidade (`66 × 38 × 26 mm`) com a porta **USB-C** e o botão **`BOOT`** alinhados com a janela lateral direita (`+X`). Acomode o filtro local `S5` e o circuito `BC547` (`S6`), totalmente isolados em termo-retrátil, no espaço livre ao lado da placa.
5. **Feche a Tampa Superior 07** (venezianas `1,8 mm`) sobre as 4 abas do cabeçote usando **`4× parafusos M3 × 8 mm`** (sem porcas).
6. **Una o Braço 03 ao Pedestal 04** apertando **`4× parafusos M3 × 14 mm`** (ou `M3 × 12 mm`) de cima para baixo através da flange `42 × 42 × 5 mm` até as 4 porcas superiores do Pedestal 04.

### 11.3 Subconjunto 3 — Base, Lastro, Integração Final e Mapa dos 28 Parafusos M3 (Peças `01` e `05`)

![Base 01, Lastro, Mapa dos 28 Parafusos M3 e Checklist de 4 Testes no DT830B](img/montagem/16_montagem_3d_base_fios_e_parafusos_01_05.png)
*Prancha 16 — Interior da Base 01 invertida (baia frontal de lastro, baia traseira de proteção 5 V, labirinto prensa-cabo em S e 4 porcas cativas), auditoria dos 28 parafusos M3 / 16 porcas M3 e os 4 testes obrigatórios no DT830B.*

1. **Insira 4 porcas M3 cativas** nas 4 torres de canto da Base 01 (que receberão a Tampa Inferior 05).
2. **Fixe o Subconjunto do Painel (`02`+`06`) à Base 01:** passe os chicotes pelo rasgo `20 × 16 mm`, assente o painel sobre o topo plano (`Z = 28,0 mm`) e aperte **`4× parafusos M3 × 12 mm`** por dentro da Base 01 até as 4 porcas cativas do Painel 02.
3. **Fixe o Subconjunto do Mastro (`04`+`03`+`07`) à Base 01:** passe o chicote de 3 fios pelo duto traseiro-esquerdo `16 × 16 mm` e aperte **`4× parafusos M3 × 12 mm`** por dentro da Base 01 até as 4 porcas inferiores do Pedestal 04.
4. **Conclua a fiação na Baia Traseira:**
   - Conecte os 3 ramos de energia (`CYD`, `PN532`, `S3`) à placa de proteção `5 V` (`S2`) e fixe-a com fita dupla-face VHB (verso totalmente isolado).
   - Emende (ou conecte) o **fio amarelo `UART`** vindo do duto do mastro ao fio amarelo `IO35` descendo do rasgo do painel (caso não tenha passado um condutor contínuo de `58 cm`), isolando com termo-retrátil.
   - Passe o cabo da fonte `USB-C` pelo recorte traseiro `12 × 8 mm` e serpenteie-o integralmente pelo **labirinto prensa-cabo em S** para alívio mecânico de tração.
5. **Execute os 4 testes obrigatórios da Etapa 7 ANTES de fechar a Tampa Inferior 05.**
6. **Instale o lastro e feche a Base:** envolva completamente o lastro metálico (`~500 g`) em fita isolante ou espuma EVA para eliminar folgas sonoras e risco de contato elétrico, aloje-o na **Baia Frontal** (sob o berço QR), feche a **Tampa Inferior 05** com **`4× parafusos M3 × 12 mm`** e cole os **4 pés de silicone (`Ø12 mm`)** nos rebaixos inferiores. Em bancadas de alto tráfego, utilize as **2 orelhas laterais (`Ø4,5 mm`)** da Peça 05 para ancoragem fixa.

### 11.4 Auditoria Consolidada de Fixadores (28 Parafusos M3 + 16 Porcas M3)

| Junta Estrutural | Qtd | Parafuso M3 Exato | Porcas M3 Cativas | Observação Dimensional (CAD v2.0) |
| :--- | :---: | :--- | :---: | :--- |
| **CYD -> Painel 02** | 4 | **`M3 × 6 mm` + arruela M3** | 0 | Furo cego `3,7 mm` + PCB `1,6 mm` = `5,3 mm` máx. |
| **Tampa 06 -> Painel 02** | 4 | **`M3 × 8 mm`** | 0 | Autorroscante no polímero; todos em `X > 42 mm` (manutenção sem remover mastro). |
| **Tampa 07 -> Cabeçote 03** | 4 | **`M3 × 8 mm`** | 0 | 4 abas externas (espessura `6 mm`). |
| **Base 01 <-> Painel 02** | 4 | **`M3 × 12 mm`** | 4 | Aperto por dentro da Base 01; porcas nas torres do piso da Peça 02. |
| **Base 01 <-> Pedestal 04** | 4 | **`M3 × 12 mm`** | 4 | Aperto por dentro da Base 01; porcas nos rasgos inferiores (`Z = 33 mm`). |
| **Braço 03 <-> Pedestal 04** | 4 | **`M3 × 14 mm`** (ou `12 mm`) | 4 | Aperto de cima para baixo pela flange; porcas nos rasgos superiores (`Z = 52 mm`). |
| **Tampa 05 <-> Base 01** | 4 | **`M3 × 12 mm`** | 4 | 4 torres de canto internas da Base 01. |
| **Total Geral** | **28** | **4 medidas padronizadas** | **16** | **0 insertos térmicos de latão necessários.** |

---

## 12. Etapa 7 — Validação Elétrica Pré-Energização no Multímetro DT830B

Nenhuma placa pode ser energizada definitivamente antes de aprovar os **4 testes abaixo** com o multímetro **`DT830B` (Caixa 3 do Kit GE1)**.

| # | Teste | Estado da Fonte | Escala DT830B | Pontos de Medição | Critério de Aprovação | Ação em Caso de Reprovação |
| :---: | :--- | :--- | :---: | :--- | :--- | :--- |
| **1** | **Ausência de curto no barramento `5 V`** | **DESLIGADA** (cabo USB-C desconectado) | Continuidade / Diodo (Bipe) | Ponta vermelha em `+5V_SYS`, ponta preta em `GND` | Pode emitir bipe breve (< `0,5 s`, carga dos capacitores `470 µF`) e silenciar; visor mostra resistência crescente ou `1`. | Bipe contínuo indica curto: verifique imediatamente polaridade do `TVS SMBJ5.0A` (faixa p/ `+5V`), capacitores `470 µF` (faixa p/ `GND`) e pontes de solda em `S2`/`S5`. |
| **2** | **Neutralização do `DS3231` (`R4`)** | `3,3 V` apenas no `DS3231`, suporte **vazio** | `DCV 20` | Vermelha na presilha (`+`), preta na base central (`-`) | **`0,00 V`** exatos. | Não insira a `CR2032`; confirme a remoção completa de `R4` (`201`) ou `D1`. |
| **3** | **Tensão regulada `+5V_SYS`** | Fonte `5 V / 3 A` **LIGADA**; `CYD` e `S3` **desplugadas** | `DCV 20` | Vermelha no trilho `+5V_SYS`, preta em `GND` | **`4,85 V` a `5,15 V`** (valor estável). | Se `0,00 V`: conferir breakout USB-C (`Rd = 5,1 kΩ`) e `PTC`. Se `< 4,80 V` ou `> 5,25 V`: substituir a fonte. |
| **4** | **Nível lógico `I2C` do `PN532`** | `PN532` isolado em `5 V`, DIP `1/0`; `CYD` **desplugada** | `DCV 20` | `SDA -> GND` e `SCL -> GND` | **`<= 3,40 V`** em ambos os pinos. | Se `> 3,50 V`: não conectar à CYD; alimentar `PN532` via regulador `AMS1117-3.3` externo. |

Após aprovar integralmente os 4 testes, desligue a fonte `5 V`, conecte os chicotes definitivos de `CYD`, `PN532` e `ESP32-S3`, inspecione visualmente se não há condutores comprimidos e realize a primeira energização.

---

## 13. Etapa 8 — Gravação de Firmware, Calibração Óptica e Provisionamento

> **Regra de Segurança de Gravação:** nunca conecte o cabo USB do computador à CYD ou à ESP32-S3 enquanto a fonte principal `5 V / 3 A` do totem estiver ligada na tomada. Desconecte a fonte da tomada antes de gravar qualquer placa.

### 13.1 Gravação da Estação Óptica (`firmware-s3/`)

1. Conecte o cabo **USB-C de dados** na janela lateral direita (`+X`) do cabeçote S3 (fonte do totem desconectada).
2. Abra [firmware-s3/firmware-s3.ino](../../firmware-s3/firmware-s3.ino) na Arduino IDE e verifique o modelo da placa em [firmware-s3/config.h](../../firmware-s3/config.h) (padrão: `CAMERA_MODEL_ESP32S3_EYE`).
3. Configure **Board: `ESP32S3 Dev Module`** e **`PSRAM: OPI PSRAM`** (obrigatório para captura `VGA 640×480` com `quirc float32`) e grave o firmware. Consulte os detalhes completos em [firmware-s3/README.md](../../firmware-s3/README.md).
4. **Calibração do foco óptico:** energize o totem pela fonte `5 V / 3 A`, posicione uma etiqueta QR de **`25 × 25 mm`** sobre o berço da Base 01, mantenha o botão **`BOOT` (`GPIO 0`)** da ESP32-S3 pressionado por `3 s` pela janela direita para abrir a rede temporária **`DEX-CAM-CAL`** (senha `dexcal0199`), acesse `http://192.168.4.1/`, gire suavemente o anel frontal da lente `OV2640` até máxima nitidez e reinicie a placa (o Wi-Fi da S3 retorna permanentemente ao modo `OFF`).

### 13.2 Gravação e Provisionamento do Terminal Kiosk (`firmware-cyd/`)

1. Copie [firmware-cyd/User_Setup.h](../../firmware-cyd/User_Setup.h) (que contém `#define USE_HSPI_PORT` obrigatório) para o diretório da biblioteca `TFT_eSPI`.
2. Instale as bibliotecas `TFT_eSPI`, `XPT2046_Touchscreen`, `Adafruit PN532`, `Adafruit BusIO`, `RTClib` e `ArduinoJson` (v7+), selecione a tabela de partições [firmware-cyd/partitions.csv](../../firmware-cyd/partitions.csv) e grave [firmware-cyd/firmware-cyd.ino](../../firmware-cyd/firmware-cyd.ino) via porta **Micro-USB** na lateral esquerda (`-X`) da CYD (com a fonte `5 V` desligada). Consulte [firmware-cyd/README.md](../../firmware-cyd/README.md).
3. Desconecte o cabo Micro-USB e ligue a fonte `5 V / 3 A` do totem.
4. **Critério de aprovação na energização:** o totem deve emitir `1` bipe curto de inicialização, exibir a interface DEX0199 estável na tela `2.8"` e reportar **`S3:OK`**, **`NFC:OK`** e **`RTC HH:MM`** (horário válido) na barra de status inferior.
5. **Provisionamento via Portal Cativo:** mantenha pressionado o botão físico **`BOOT` (`GPIO 0`)** da CYD por `3 s` para abrir o menu de manutenção, conectar-se à rede **`DEX0199-SETUP`**, configurar Wi-Fi escolar, `SERVER_URL`, `API_KEY`, `DEVICE_ID` e `escola_id`, e concluir a calibração de 4 pontos do touchscreen.
6. **Validação com etiqueta da escola:** aproxime uma das 4 etiquetas **NFC NTAG (`13,56 MHz`) das Caixas 1–3 do Kit GE1** da zona NFC lisa à direita do painel e confirme a detecção imediata.

---

## 14. Diagnóstico Técnico de Falhas Comuns

| Sintoma Observado | Causa Provável | Ação Corretiva Objetiva |
| :--- | :--- | :--- |
| **Tela branca ou sem imagem na CYD** | `User_Setup.h` não copiado para a biblioteca `TFT_eSPI` ou driver `ST7789` (placa `CYD2USB`). | Substituir `User_Setup.h` pelo arquivo em `firmware-cyd/User_Setup.h` (com `USE_HSPI_PORT`); se placa `CYD2USB`, descomentar `ST7789_DRIVER`. |
| **Barra de status indica `NFC:ERRO`** | Chaves DIP do `PN532` fora de `1/0`, `SDA`/`SCL` invertidos ou alimentação ligada em `3V3` da CYD. | Confirmar DIP `CH1=1 (ON)` e `CH2=0 (OFF)`; validar `VCC = +5V_SYS` e continuidade de `IO27 -> SDA` e `IO22 -> SCL` com `DT830B`. |
| **Barra de status indica `RTC:--:--` ou relógio zera ao desligar** | `SDA`/`SCL` invertidos, `CR2032` descarregada (`< 2,90 V`) ou inserida invertida. | Confirmar polaridade `+` para cima na `CR2032`, tensão `>= 2,95 V` no `DT830B` e integridade do cabo I2C (`< 4 cm`). |
| **Barra de status indica `S3:OFF` ou `S3:CAM!`** | Fio amarelo `UART` solto, conectado fora de `IO35` (`P3`), pino `TX` errado para o modelo da S3 ou cabo flat da OV2640 mal encaixado. | Validar continuidade entre `S3 GPIO 1` (ou `GPIO 43` na XIAO) e `CYD P3 IO35`, `GND` comum e encaixe da trava preta do conector FPC da câmera. |
| **Câmera S3 reinicia ciclicamente (*brownout*)** | Falta do filtro local `S5` (`470 µF` + `100 nF`), fio muito fino no mastro ou fonte fraca. | Verificar solda do filtro `S5` junto aos pinos `5V`/`GND` da S3, uso de fio `22 AWG` trançado e leitura `4,85–5,15 V` na ponta superior do mastro. |
| **QR Code não lê ou lê apenas de perto** | Lente `OV2640` fora de foco, PSRAM desabilitada na compilação ou reflexo especular na etiqueta. | Recompilar com `PSRAM: OPI PSRAM`, recalibrar foco via `DEX-CAM-CAL` em `d = 175 mm`, confirmar cúpula lixada dos LEDs 45° e usar etiqueta em papel fosco. |
| **LEDs do cabeçote não acendem** | Inversão dos terminais do `BC547` (`C`/`B`/`E`), LED invertido ou resistor de base ausente/aberto. | Conferir pinagem `TO-92` na Prancha 06 (`1=C, 2=B, 3=E` olhando a face plana), polaridade dos LEDs e `3,3 V` em `GPIO 2` durante captura. |
| **Sem áudio ou som contínuo de tom único** | Instalado o buzzer **ativo** da Caixa 1 em vez do buzzer **passivo**, ou plugue `SPK` desconectado. | Substituir pelo **Buzzer Passivo `5 V`** (`ge1-buzzer-pass`) com `100 Ω` em série (ou instalar Mini Alto-Falante `8 Ω`). |
| **Buzzer/speaker gera ruído ou CYD aquece** | Backlight fixo em 100% ou curto parcial no `SPK`. | Confirmar firmware v3.0 (dimmer PWM `GPIO 21` reduz brilho para 25% em `60 s`) e resistor `100 Ω` em série na Opção A. |
