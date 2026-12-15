# Guia Completo de Montagem Física — Totem DEX0199 (v2.0)

> **Para quem é este manual?**  
> Este guia foi escrito passo a passo para que **qualquer pessoa — mesmo quem nunca pegou em um ferro de solda, multímetro ou placa eletrônica na vida** — consiga imprimir, soldar, passar os fios, parafusar, testar e colocar o **Totem DEX0199 v2.0** em operação com segurança total.
>
> - **Tempo estimado de montagem:** `2h30 a 3h30` na primeira unidade (`~45–60 min` após pegar prática).
> - **Complexidade:** Iniciante assistido — **zero placa PCB customizada**, **zero insertos metálicos aquecidos** (100% porcas M3 comuns) e **0% suportes** em 6 das 7 peças 3D.
> - **Especificação base:** 100% sincronizado com [docs/hardware/README.md](README.md), [hardware/3d/dimensoes_v2.py](../../hardware/3d/dimensoes_v2.py), [firmware-cyd/config.h](../../firmware-cyd/config.h) e [firmware-s3/config.h](../../firmware-s3/config.h).

![Visão Ilustrativa do Totem DEX0199 em Bancada](img/montagem/00_capa_totem_bancada.png)
*Ilustração conceitual do Totem DEX0199 v2.0 em uso na bancada escolar: tela touch 2.8" à esquerda, leitor NFC de crachá à direita, berço aberto para leitura de QR Code à frente e braço óptico com câmera e 2 LEDs apontados para baixo. (Para a posição exata do mastro traseiro-esquerdo e o encaixe real das 7 peças STL, veja a Figura 01 abaixo.)*

---

## Índice Rápido

1. [Visão Geral do Projeto 3D (As 7 Peças)](#1-visão-geral-do-projeto-3d-as-7-peças)
2. [Curso Relâmpago para Iniciantes (Componentes, Polaridade, Solda e Multímetro)](#2-curso-relâmpago-para-iniciantes-componentes-polaridade-solda-e-multímetro)
3. [Lista Completa de Materiais, Valores Técnicos e Orçamento (R\$)](#3-lista-completa-de-materiais-valores-técnicos-e-orçamento-r)
4. [Mapa Completo de Solda: Onde Precisa Soldar vs. Onde Apenas Plugar](#4-mapa-completo-de-solda-onde-precisa-soldar-vs-onde-apenas-plugar)
5. [Guia de Corte e Cores dos Fios (Prepare Antes de Montar)](#5-guia-de-corte-e-cores-dos-fios-prepare-antes-de-montar)
6. [Etapa 1 — Preparação Obrigatória de Segurança na Bancada (DS3231 e PN532)](#6-etapa-1--preparação-obrigatória-de-segurança-na-bancada-ds3231-e-pn532)
7. [Etapa 2 — Soldagem da Placa de Proteção e Distribuição 5 V](#7-etapa-2--soldagem-da-placa-de-proteção-e-distribuição-5-v)
8. [Etapa 3 — Pinagem Exata das Placas e Montagem dos Chicotes](#8-etapa-3--pinagem-exata-das-placas-e-montagem-dos-chicotes)
9. [Etapa 4 — Montagem Física do Painel Frontal (Peças 02 e 06)](#9-etapa-4--montagem-física-do-painel-frontal-peças-02-e-06)
10. [Etapa 5 — Montagem Física do Mastro e Cabeçote da Câmera (Peças 04, 03 e 07)](#10-etapa-5--montagem-física-do-mastro-e-cabeçote-da-câmera-peças-04-03-e-07)
11. [Etapa 6 — Passagem Final dos Fios, Lastro e Fechamento da Base (Peças 01 e 05)](#11-etapa-6--passagem-final-dos-fios-lastro-e-fechamento-da-base-peças-01-e-05)
12. [Etapa 7 — Conferência de Parafusos, 4 Testes no Multímetro e Primeira Ligação](#12-etapa-7--conferência-de-parafusos-4-testes-no-multímetro-e-primeira-ligação)
13. [Solução de Problemas Comuns (Troubleshooting)](#13-solução-de-problemas-comuns-troubleshooting)

---

## 1. Visão Geral do Projeto 3D (As 7 Peças)

Antes de pegar qualquer parafuso, conheça as **7 peças impressas em 3D** que formam o gabinete do DEX0199 v2.0. Todas foram projetadas para caber em qualquer impressora com mesa **`≥ 180 × 180 mm`** (Bambu Lab A1 Mini, Creality Ender 3, Prusa Mini/MK4, etc.) e somam apenas **`~292 g` de filamento** no total.

![Visão Geral 3D e Vista Explodida das 7 Peças STL](img/montagem/01_visao_geral_totem_3d.png)

### Parâmetros de Impressão 3D (Fatiador: Bambu Studio / OrcaSlicer / PrusaSlicer / Cura)
- **Material:** **PETG** (recomendado para escolas, aguenta melhor calor; ou **PETG-V0 / ABS-FR** retardante à chama para implantação definitiva). Use cor **preta ou cinza-escuro fosco** na Peça `01` (Base/Berço QR) para dar máximo contraste na leitura das etiquetas brancas.
- **Altura de camada:** `0,20 mm` · **Perímetros (paredes):** `3` · **Preenchimento (infill):** `20% Gyroid`.
- **Suportes:** **DESLIGADOS (0%)** nas peças `01`, `03`, `04`, `05`, `06` e `07`. Ligue **Suporte em Árvore (Tree — somente na mesa)** **apenas** na Peça `02_painel_frontal_cyd_nfc.stl` (para apoiar o berço interno do relógio DS3231 e as torres).

| # | Arquivo STL em `hardware/3d/stl/` | O que vai dentro / função | Como apoiar na mesa | Tamanho na mesa (mm) | Massa PLA/PETG |
| :-: | :--- | :--- | :--- | :---: | :---: |
| **01** | [01_base_e_berco_qr.stl](../../hardware/3d/stl/01_base_e_berco_qr.stl) | Base principal, Berço QR aberto (guias em L), baia de lastro `500 g`, baia de energia 5V e prensa-cabo S | **De cabeça para baixo** (`Z=28` na mesa, 0% suportes) | `160,0 × 166,0 × 25,0` | ~73,1 g |
| **02** | [02_painel_frontal_cyd_nfc.stl](../../hardware/3d/stl/02_painel_frontal_cyd_nfc.stl) | Painel inclinado a `35°` que abriga a tela CYD 2.8", o leitor NFC PN532 e o relógio DS3231 | **Face frontal 35° para baixo** (*suporte tree interno*) | `160,0 × 76,8 × 44,2` | ~36,9 g |
| **03** | [03_braco_camera_s3.stl](../../hardware/3d/stl/03_braco_camera_s3.stl) | Coluna + braço horizontal + cabeçote óptico da câmera ESP32-S3 (`d = 175 mm`) + 2 furos LED a `45°` | **Deitado de lado** (`X=0` plano, 0% suportes) | `161,0 × 170,0 × 94,0` | ~90,6 g |
| **04** | [04_pedestal_mastro.stl](../../hardware/3d/stl/04_pedestal_mastro.stl) | Pedestal intermediário (`32 mm` de altura) com duto central `16×16 mm` e **8 rasgos de porcas M3** | **Em pé** (`Z=28` na mesa, 0% suportes) | `42,0 × 42,0 × 32,0` | ~25,7 g |
| **05** | [05_tampa_inferior.stl](../../hardware/3d/stl/05_tampa_inferior.stl) | Tampa de baixo da base com 4 rebaixos p/ pés de silicone (`Ø12 mm`) e 2 orelhas de fixação na mesa | **Invertida** (rebaixos dos pés p/ cima, 0% suportes) | `177,0 × 166,0 × 3,0` | ~44,5 g |
| **06** | [06_tampa_painel.stl](../../hardware/3d/stl/06_tampa_painel.stl) | Tampa traseira do painel com suporte do alto-falante `Ø24 mm`, 2 dedos retentores do NFC e ventilação | **Costas planas para baixo** (`Y=123`, 0% suportes) | `160,0 × 56,0 × 31,0` | ~15,8 g |
| **07** | [07_tampa_s3.stl](../../hardware/3d/stl/07_tampa_s3.stl) | Tampa superior com venezianas térmicas (`< 2 mm`, à prova de dedo) do cabeçote S3 | **Plana** (`Z=233` na mesa, 0% suportes) | `72,0 × 56,0 × 3,0` | ~5,1 g |
| — | [totem_completo_montado.stl](../../hardware/3d/stl/totem_completo_montado.stl) | *Apenas referência visual 3D (**NÃO imprimir**)* | Visualização | `177,0 × 166,0 × 233,1` | **Total: ~291,6 g** |

> **Dica de limpeza pós-impressão:** Antes de começar a montar, retire os suportes internos da Peça `02` com um alicate de bico fino e passe uma broca `3,2 mm` (ou o próprio parafuso M3 girando na mão) pelos furos passantes caso tenha ficado alguma rebarba de plástico.

---

## 2. Curso Relâmpago para Iniciantes (Componentes, Polaridade, Solda e Multímetro)

Se você nunca mexeu com eletrônica, leia esta seção com calma (leva 3 minutos) e observe a **Figura 02**. Ela evita 99% dos erros de iniciantes!

![Guia Visual para Iniciantes — Componentes, Polaridade, Solda e Multímetro](img/montagem/02_guia_iniciante_componentes_e_solda.png)

### 2.1 Glossário Descomplicado (O que significa cada sigla?)
- **`+5V` / `VIN` / `VBUS` (fio VERMELHO):** É a energia principal que vem da fonte de parede (igual carregador de celular). **Nunca** deixe encostar no fio preto (`GND`) com a fonte ligada!
- **`+3,3V` / `3V3` (fio LARANJA):** Energia mais baixa gerada internamente pela tela CYD. Os chips ESP32 funcionam internamente em `3,3 V` — se entrar `5 V` em um pino de sinal (`IO27`, `IO22`, `IO35`), o chip queima!
- **`GND` (Ground / Terra — fio PRETO):** É o negativo (`0 V`), o "caminho de volta" da eletricidade. **Todas as placas do totem precisam compartilhar o mesmo `GND`** para conseguirem conversar entre si.
- **`I2C` (`SDA` Azul e `SCL` Roxo):** Um "telefone compartilhado" de apenas 2 fios pelo qual a tela CYD conversa ao mesmo tempo com o relógio (`DS3231`) e com o leitor de crachás (`PN532`). Por ser sensível a ruído, esses fios ficam curtinhos (`< 7 cm`) dentro do painel.
- **`UART` (`TX → RX`, fio AMARELO):** Um fio único de mão única onde a câmera (`ESP32-S3`) "grita" o texto do QR Code lido (`$QR,...`) para o "ouvido" (`IO35`) da tela CYD.
- **`AWG` (Bitola do fio):** Medida da grossura do cobre dentro do fio — **quanto menor o número AWG, mais grosso é o fio!** Usamos `22 AWG` (`0,34 mm²`, mais grosso) para energia `+5V/GND` e `24–26 AWG` (`0,14–0,20 mm²`, mais fino) para sinais e áudio.
- **Polaridade (`+` e `-`):** Alguns componentes só funcionam (ou só são seguros) ligados no sentido certo! Confira a tabela rápida abaixo:

| Componente | Tem polaridade? | Como identificar os lados | O que acontece se inverter? |
| :--- | :---: | :--- | :--- |
| **Resistor `150 Ω`** (Marrom-Verde-Marrom-Dourado) | **NÃO** | Pode soldar em qualquer direção | Nada (funciona igual) |
| **Polyfuse `PTC 2,0 A`** | **NÃO** | Pode soldar em qualquer direção | Nada (funciona igual) |
| **Capacitor Cerâmico `100 nF` (código `104`)** | **NÃO** | Pastilha amarela/laranja, sem lado | Nada (funciona igual) |
| **Alto-Falante `8 Ω / 0,5 W`** | **NÃO** *(1 unidade)* | 2 fios ligam no conector `SPK` | Funciona normalmente |
| **LED Branco `5 mm`** | **SIM!** | **Perna longa = `+` (Ânodo)**; **Perna curta / lado achatado da borda = `-` (Cátodo → GND)** | Não acende (mas não queima em 3,3V/5V com resistor) |
| **Capacitor Eletrolítico `470 µF / 16 V`** | **SIM! CRÍTICO** | **Faixa branca/cinza com sinais `- - -` + perna curta = `GND (-)`**; perna longa = `+5V` | **Superaquece e pode estourar!** |
| **Diodo TVS `SMBJ5.0A`** | **SIM! CRÍTICO** | **Faixa prateada/branca no corpo = Cátodo → vai no `+5V`!** Lado sem faixa → `GND` | **Entra em curto-circuito!** (O PTC desarma e esquenta) |
| **Pilha Moeda `CR2032`** | **SIM!** | **Face lisa grande com `+` gravado fica PARA CIMA** (encostando na presilha superior) | Relógio não salva a hora |

### 2.2 Como Fazer uma Solda Segura pela Primeira Vez
1. **Regule o ferro de solda** em `320 °C a 350 °C` (ou use ferro simples de `30 W a 40 W` com ponta fina tipo lápis).
2. **Estanhe e limpe a ponta:** derreta um pinguinho de estanho na ponta quente e limpe na esponja úmida (ou esponja de latão). A ponta deve ficar prateada e brilhante.
3. **A regra dos 3 segundos (calor na peça, não no ar):** encoste a ponta do ferro tocando **ao mesmo tempo** o metal do pino e a ilha de cobre (ou os dois fios trançados) por `1 a 2 segundos`.
4. **Alimente o estanho (`60/40` de `0,8 mm` com resina/fluxo interno):** encoste o fio de estanho na junção quente (não direto no ferro). Ele vai derreter e escorrer envolvendo tudo em forma de "mini-vulcão" brilhante.
5. **Solte em ordem:** retire primeiro o fio de estanho, conte `1 segundo`, depois retire o ferro. **Não sopre nem mexa a peça por 3 segundos** enquanto solidifica (mexer cria "solda fria" fosca e quebradiça!).
6. **Sempre isole emendas de fios:** antes de soldar dois fios soltos, vista um pedaço de `2 cm` de **tubo termo-retrátil** (espaguete retrátil) em um dos fios. Depois de soldar, deslize o tubo sobre a emenda e passe rapidamente o calor lateral do ferro (ou isqueiro longe da chama) até encolher e travar.

### 2.3 Como Usar o Multímetro (Apenas 2 Posições!)
Conecte sempre a ponta **PRETA** no furo **`COM`** e a ponta **VERMELHA** no furo **`VΩmA`**:
- **Posição `20 V⎓` (ou `DCV 20`, traço reto com pontilhado embaixo):** mede tensão contínua com o circuito **LIGADO**. Encoste a ponta **preta no `GND`** e a **vermelha no pino** que quer medir. (Se aparecer sinal `-` no visor, você apenas inverteu as pontas.)
- **Posição Continuidade / Diodo (ícone de som/onda sonora `🔊` ou triângulo de diodo):** testa se dois fios estão encostados (curto-circuito) — **USE SOMENTE COM TUDO DESLIGADO DA TOMADA!** Ao encostar as duas pontas uma na outra, ele apita (`000` no visor).

---

## 3. Lista Completa de Materiais, Valores Técnicos e Orçamento (R\$)

### 3.1 Eletrônica Principal (Placas já disponíveis no Laboratório da UnB)

| Componente | Qtd | Especificação / Valores Exatos | Valor de Referência (caso compre avulso) |
| :--- | :---: | :--- | :---: |
| **Display ESP32-2432S028R (CYD 2.8")** | 1 | PCB `86 × 50 mm`, furos `78 × 42 mm`, tela `240×320` touch resistivo `XPT2046`, Flash `4 MB`, amplificador `SC8002B` onboard | ~R\$ 75,00 – R\$ 95,00 *(Lab UnB)* |
| **ESP32-S3-CAM com sensor OV2640** | 1 | Freenove `ESP32-S3-WROOM CAM` / `N16R8` (`57 × 28 mm`, **8 MB OPI PSRAM** obrigatória p/ VGA `640×480`) — também aceita `Seeed XIAO ESP32S3 Sense` | ~R\$ 70,00 – R\$ 95,00 *(Lab UnB)* |
| **Módulo Leitor NFC PN532 V3 (vermelho)** | 1 | Elechouse V3 (`42,7 × 40,4 mm`), `13,56 MHz`, chaves DIP I2C (`SEL0=1 / SEL1=0`), endereço `0x24`, regulador `3,3 V` interno | ~R\$ 30,00 – R\$ 45,00 *(Lab UnB)* |
| **Módulo RTC DS3231 (`ZS-042`) + Pilha `CR2032`** | 1 | PCB azul `38 × 22 × 14 mm`, endereço `0x68`, bateria lítio `3 V CR2032` (**remover resistor `R4 = 200 Ω` antes de pôr a pilha!**) | ~R\$ 18,00 – R\$ 25,00 *(Lab UnB)* |

### 3.2 Itens Essenciais de Compra (Energia, Proteção, Cabos, Áudio, LEDs e Mecânica)

| # | Componente | Qtd | Valores / Especificações Exatas para Comprar | Custo Unit. Estimado (1 Totem) |
| :-: | :--- | :---: | :--- | :---: |
| **1** | **Fonte USB-C `5 V / 3 A` Certificada INMETRO** | 1 | Saída `5,0 V DC`, mínimo `2,5 A` (ideal `3,0 A` — 15 W), cabo USB-C de `1,0–1,5 m`, selo INMETRO | R\$ 30,00 |
| **2** | **Conector USB-C Fêmea de Painel / Breakout** | 1 | Plaquinha USB-C fêmea 2 ou 4 pinos **COM resistores `Rd = 5,1 kΩ` em `CC1`/`CC2`** (exigido por fontes USB-C modernas!) | R\$ 6,00 |
| **3** | **Fusível Rearmável Polyfuse PTC** | 1 | **`2,0 A`** (`I_hold = 2,0 A`, `I_trip ≈ 4,0 A`, tensão `6 V` a `30 V`, radial tipo pastilha amarela) | R\$ 2,50 |
| **4** | **Diodo TVS Unidirecional** | 1 | **`SMBJ5.0A`** (ou equivalente `P6KE6.8A` axial se preferir pernas compridas p/ placa perfurada! Faixa = cátodo no `+5V`) | R\$ 2,50 |
| **5** | **Capacitores Eletrolíticos** | 2 | **`470 µF / 16 V`** (ou `10 V`, baixa impedância `105 °C`): 1× na placa de proteção + 1× na ponta da ESP32-S3 | R\$ 2,00 |
| **6** | **Capacitores Cerâmicos Multicapa/Disco** | 2 | **`100 nF` (`0,1 µF`, código `104`, `50 V`)**: 1× na placa de proteção + 1× na ponta da ESP32-S3 | R\$ 1,00 |
| **7** | **Plaquinha Perfurada Universal** | 1 | Fenolite ou fibra `3 × 3 cm` (ou recortar de uma `5 × 7 cm`), passo padrão `2,54 mm` | R\$ 3,00 |
| **8** | **Cabos JST `1.25 mm` 4-pinos (MX1.25 / PicoBlade)** | 3 | Chicotes prontos de `15–20 cm` com plugue macho branco 4 pinos (para `P1`, `CN1` e `P3` da CYD) | R\$ 10,00 |
| **9** | **Mini Alto-Falante + Plugue JST `1.25 mm` 2-pinos** | 1 | **`8 Ω` (8 Ohms), `0,5 W` a `1 W`**, diâmetro **`Ø20 mm` a `Ø24 mm`**, espessura `≤ 5 mm`, com plugue 2 pinos para conector `SPK` da CYD | R\$ 6,00 |
| **10** | **LEDs Brancos Difusos + Resistores** | 2+2 | **2× LEDs `5 mm` branco neutro (`4000K–5000K`) DIFUSOS** (leitosos, ângulo aberto) + **2× Resistores `150 Ω` `1/4 W` 5%** (Marrom-Verde-Marrom-Dourado) | R\$ 3,00 |
| **11** | **Fios Flexíveis + Abraçadeiras Nylon** | 1 kit | `1 m` fio `22 AWG` (`0,34 mm²`) Vermelho + `1 m` Preto; `1 m` fio `24–26 AWG` (Amarelo, Azul, Roxo, Laranja, Verde); 5× abraçadeiras `2,5 × 100 mm` | R\$ 6,00 |
| **12** | **Parafusos M3 + Porcas M3 + Arruelas M3** | 1 kit | **4× `M3×6 mm`** (+ 4 arruelas M3) + **8× `M3×8 mm`** + **12× `M3×12 mm`** + **4× `M3×14 mm`** + **20× Porcas Sextavadas `M3`** *(ver nota abaixo sobre kit alternativo!)* | R\$ 12,00 |
| **13** | **Pés de Silicone + Lastro `500 g`** | 1 kit | **4× pés autoadesivos de silicone `Ø12 mm`** (`h = 2–3 mm`) + **`~500 g` de lastro** (barra chata de aço, arruelas pesadas ou porcas M12/M16) | R\$ 10,00 |
| **14** | **Filamento Impressão 3D (7 peças)** | ~292 g | **PETG** (ou PLA escuro fosco na base) — ~0,3 kg por totem (1 rolo de `1 kg` imprime **3 totens completos**!) | R\$ 32,00 |
| **15** | *(Opcional)* **Módulo Mini-UPS `5 V / 2 A` + Célula `18650`** | 0–1 | Módulo pronto com proteção BMS + 1 célula `18650` protegida (mantém ligado em quedas de luz; dispensável pois a CYD é offline-first) | *(Opcional: R\$ 30,00)* |
| **16** | *(Opcional)* **2× Conectores WAGO `221-415` (5 vias)** | 0–2 | Facilita unir todos os fios `+5V` e `GND` dentro da base sem precisar fazer emenda soldada múltipla | *(Opcional: R\$ 10,00)* |

> [!NOTE]
> **Nota importante sobre o kit de parafusos M3:** O guia resumido lista um pacote simplificado de `20× M3×10 + 8× M3×12`. Ao auditar milimetricamente a profundidade dos furos cegos do modelo 3D (`hardware/3d/gerar_stl.py`), confirmamos que **os 4 furos da CYD têm apenas `3,7 mm` de profundidade** (`+ 1,6 mm` da placa = `5,3 mm` máx.). Portanto:
> - **Kit ideal (recomendado acima):** `4× M3×6 mm` (+ 4 arruelas M3), `8× M3×8 mm`, `12× M3×12 mm` e `4× M3×14 mm` (+ `16` porcas M3 usadas + `4` reservas).
> - **Se você já comprou apenas `M3×10` e `M3×12`:** na CYD, coloque **3–4 arruelas M3** (ou espaçador plástico de `4,5 mm`) sob a cabeça do `M3×10` (ou compre 4 parafusos `M3×5`/`M3×6` avulsos por R\$ 1); na Tampa `06`, use 1 arruela sob o `M3×10`. **Nunca force um parafuso que chegou no fundo do plástico!**

### 3.3 Resumo Financeiro Estimado (Orçamento Unitário e Rede DF)

| Cenário | Custo por 1 Totem | Custo p/ 18 Totens (15 Escolas DF + UnB + 2 Reservas) |
| :--- | :---: | :---: |
| **A. Usando as 4 placas já disponíveis no Lab UnB** *(itens 1 a 14, sem Mini-UPS)* | **~R\$ 126,00** | **~R\$ 2.268,00** *(com desconto de lote cai p/ ~R\$ 1.900)* |
| **B. Comprando TUDO do zero (incluindo CYD, S3-CAM, PN532 e DS3231 novos)** | **~R\$ 319,00 – R\$ 386,00** | **~R\$ 5.742,00 – R\$ 6.948,00** |
| **C. Acréscimo se incluir Mini-UPS 5V/2A + célula 18650** | `+ R$ 30,00` | `+ R$ 540,00` |

### 3.4 Ferramentas e Consumíveis de Bancada (Necessários para Montar)
- **Ferro de solda** `30–60 W` com ponta fina + suporte + esponja úmida/latão;
- **Fio de estanho `60/40`** diâmetro `0,8 mm` com fluxo interno (resina) + malha dessoldadora ou sugador de solda;
- **Multímetro digital** básico (com escala `20V DC` e `Continuidade/BIP`);
- **Chave Philips PH1** (ou **Allen `2,5 mm`** se os parafusos M3 forem cabeça cilíndrica sextavada);
- **Alicate de corte rente** (alicate de bico fino para segurar porcas e fios) + **descascador de fios** (ou tesoura/estilete com cuidado);
- **Tubo termo-retrátil** `Ø2 mm` e `Ø3 mm` (`~30 cm`), **fita isolante preta**, **fita dupla-face espumada VHB** (`3M` ou similar) e **pistola de cola quente** (opcional, para 1 gota de travamento no alto-falante e nos LEDs);
- **Óculos de proteção** (ao cortar terminais de componentes e ao remover `R4` do DS3231).

---

## 4. Mapa Completo de Solda: Onde Precisa Soldar vs. Onde Apenas Plugar

Esta é a lista **exata e definitiva** de todos os pontos onde você vai usar o ferro de solda — não existe nenhum ponto escondido!

### 🔥 ONDE PRECISA SOLDAR (6 Pontos no Total)

| Ponto | Onde fica | O que fazer com o ferro de solda | Dificuldade | Existe alternativa sem solda? |
| :-: | :--- | :--- | :---: | :--- |
| **🔥 S1** | **Módulo RTC `DS3231 ZS-042`** *(Bancada)* | **DESSOLDAR / REMOVER** o resistor SMD **`R4` (`201` = 200 Ω)** ou o diodo de vidro laranja **`D1` (`1N4148`)** | Fácil (10 s) | **SIM:** cortar/quebrar o corpo de `R4` ou `D1` com cuidado usando alicate de corte fino (e confirmar `0,00 V` no multímetro!) |
| **🔥 S2** | **Placa de Proteção 5 V (`3×3 cm`)** *(Base)* | Soldar `USB-C fêmea` (2 fios `VBUS`/`GND`), `PTC 2,0 A`, `TVS SMBJ5.0A`, `Cap 470 µF`, `Cap 100 nF` e fios de saída `+5V_SYS`/`GND` | Média | Parcial: a proteção deve ser soldada na plaquinha; a distribuição dos 3 ramos de saída pode usar **2× conectores WAGO `221-415`** |
| **🔥 S3** | **Barra de pinos / fios do `PN532 V3`** *(Painel)* | O PN532 geralmente vem com a barra de 4 pinos solta na embalagem: soldar a barra nos 4 furos **`GND / VCC / SDA / SCL`** (ou soldar os 4 fios direto nos furos — ocupa ainda menos espaço!) | Fácil | **NÃO** (fios apenas encaixados sem solda dão mau contato!) |
| **🔥 S4** | **Emendas em "Y" dos cabos JST da CYD** *(Painel e Base)* | Os cabos JST `1.25 mm` vêm com pontas soltas. Soldar e cobrir com termo-retrátil: (a) derivação em Y de `SDA` e `SCL` (`CN1 → DS3231 + PN532`); (b) emenda do fio `UART Amarelo` (`S3 TX → CYD P3 IO35`); (c) conexão de `P1` (`VIN`/`GND`) ao `+5V_SYS`/`GND` | Fácil | Parcial: se o `DS3231` e o `PN532` tiverem barra de pinos soldada, pode usar conectores Dupont fêmea na ponta dos módulos, mas **a derivação em Y e as emendas do JST precisam de solda + termo-retrátil** (ou WAGO na base) |
| **🔥 S5** | **Filtro local na ponta da `ESP32-S3`** *(Cabeçote S3)* | Soldar **`Cap 470 µF / 16 V`** + **`Cap 100 nF (104)`** em paralelo nos fios `+5V` e `GND` bem próximo à entrada da ESP32-S3 (e soldar os fios nos pinos `5V`, `GND`, `GPIO 1`, `GPIO 2` da S3 se a placa não tiver conectores Dupont travados) | Média | Parcial: os capacitores devem ser soldados; se a S3 já tiver pinos machos, os fios podem terminar em Dupont fêmea bem travado com termo-retrátil |
| **🔥 S6** | **2× LEDs Brancos `5 mm` + 2× Resistores `150 Ω`** *(Cabeçote S3)* | Soldar `1 resistor 150 Ω` na perna longa (`+`) de cada LED, unir os dois lados livres dos resistores no fio **Verde** (`GPIO 2`) e unir as duas pernas curtas (`-`) no fio **Preto** (`GND`), isolando tudo com termo-retrátil | Fácil | **NÃO** (o espaço interno do cabeçote exige ligações firmes e isoladas) |

### 🔌 ONDE NÃO PRECISA SOLDAR (100% Encaixe / Plug-and-Play)
1. **Conectar os 4 plugues JST `1.25 mm` na traseira da CYD (`P1`, `CN1`, `P3`, `SPK`)** — apenas encaixar até dar clique.
2. **Encaixar o cabo flat da câmera `OV2640` no conector FPC da `ESP32-S3`** — abrir a trava preta, inserir o flat e fechar a trava.
3. **Configurar as chaves DIP do `PN532`** — empurrar com a ponta de uma caneta (`1=ON`, `2=OFF`).
4. **Encaixar a pilha `CR2032` no `DS3231`** — somente após remover `R4` e confirmar `0,00 V`!
5. **Plugar a fonte externa `5 V / 3 A` USB-C** na traseira da base.
6. **Toda a montagem mecânica das 7 peças 3D** — 100% parafusos M3 e porcas M3 comuns encaixadas com a mão (sem ferro de solda para insertos!).

---

## 5. Guia de Corte e Cores dos Fios (Prepare Antes de Montar)

Corte e separe todos os fios abaixo **antes de começar**. Seguir este padrão de cores evita qualquer confusão na hora de ligar!

| Cor do Fio | Sinal / Função | Bitola | Comprimento p/ Cortar | De Onde → Para Onde |
| :--- | :--- | :---: | :---: | :--- |
| 🔴 **Vermelho** | `+5V_SYS` (Mastro) | `22 AWG` | **`45 cm`** *(trançar com Preto)* | Placa Proteção (Base) → Duto Pedestal → Canaleta Braço → `ESP32-S3 5V` |
| ⚫ **Preto** | `GND` (Mastro) | `22 AWG` | **`45 cm`** *(trançar com Vermelho)* | Placa Proteção (Base) → Duto Pedestal → Canaleta Braço → `ESP32-S3 GND` |
| 🟡 **Amarelo** | `UART TX → RX` (`115200 bps`) | `24–26 AWG` | **`58 cm`** *(inteiriço!)* | `ESP32-S3 GPIO 1` (ou `43` XIAO) → Canaleta → Pedestal → Base → Rasgo Painel → `CYD P3 IO35` |
| 🔴 **Vermelho** | `+5V_SYS` (CYD `P1`) | `22 AWG` | **`15 cm`** | Placa Proteção (Base) → Rasgo Painel `20×16` → `CYD P1 VIN` |
| ⚫ **Preto** | `GND` (CYD `P1` e `P3`) | `22 AWG` | **`15 cm`** | Placa Proteção (Base) → Rasgo Painel `20×16` → `CYD P1 GND` (+ derivação p/ `P3 GND`) |
| 🔴 **Vermelho** | `+5V_SYS` (`PN532 VCC`) | `24 AWG` | **`20 cm`** | Placa Proteção (Base) → Rasgo Painel `20×16` → `PN532 VCC` |
| ⚫ **Preto** | `GND` (`PN532 GND`) | `24 AWG` | **`20 cm`** | Placa Proteção (Base) → Rasgo Painel `20×16` → `PN532 GND` |
| 🟠 **Laranja** | `+3,3V` (**SÓ DS3231!**) | `24–26 AWG` | **`4 cm`** *(curto!)* | `CYD CN1 3V3` → `DS3231 VCC` (**NUNCA ligar no PN532!**) |
| 🔵 **Azul** | `I2C SDA` (`IO27`) | `24–26 AWG` | **`4 cm` + `6 cm`** *(Y `< 7 cm`)* | `CYD CN1 IO27` → `DS3231 SDA` + `PN532 SDA/TXD` |
| 🟣 **Roxo** | `I2C SCL` (`IO22`) | `24–26 AWG` | **`4 cm` + `6 cm`** *(Y `< 7 cm`)* | `CYD CN1 IO22` → `DS3231 SCL` + `PN532 SCL/RXD` |
| ⚫ **Preto** | `I2C GND` (DS3231) | `24–26 AWG` | **`4 cm`** | `CYD CN1 GND` → `DS3231 GND` |
| 🟢 **Verde** | `LED Iluminação` (`IO2`) | `24–26 AWG` | **`6 cm`** | `ESP32-S3 GPIO 2` → 2× Resistores `150 Ω` → Ânodos (`+`) dos 2 LEDs 5 mm |
| ⚫ **Preto** | `LED GND` | `24–26 AWG` | **`6 cm`** | Cátodos (`-`) dos 2 LEDs 5 mm → `ESP32-S3 GND` |
| ⚪ **Par 2 vias** | `Áudio SPK` (`IO26`) | `26 AWG` | **`10 cm`** *(já vem no speaker)* | `CYD SPK` (JST 2 vias) → Mini Alto-Falante `8 Ω` na Tampa Traseira `06` |

> **Por que trançar o Vermelho e o Preto de `45 cm` do mastro?** Pegue as duas pontas e enrole um fio no outro (como uma trança de 2 pernas, ~1 volta a cada 1,5 cm). Isso reduz ruído elétrico ao longo dos `42 cm` de subida até a câmera e deixa o chicote super organizado para passar na canaleta!

---

## 6. Etapa 1 — Preparação Obrigatória de Segurança na Bancada (DS3231 e PN532)

> [!CAUTION]
> **NÃO PULE ESTA ETAPA!** Antes de energizar qualquer placa ou encaixar a pilha moeda, execute as **2 regras obrigatórias de segurança** ilustradas na **Figura 03**.

![Preparação Obrigatória de Segurança — DS3231 e PN532](img/montagem/03_seguranca_ds3231_r4_e_pn532.png)

### Passo 1.1 — Modificar o Módulo Relógio `DS3231 (ZS-042)` (🔥 Ponto de Solda S1)
1. **Localize o circuito carregador na plaquinha azul:** olhando o lado dos chips (oposto ao suporte da pilha), procure o pequeno cilindro de vidro laranja marcado **`D1` (`1N4148`)** e o minúsculo retângulo preto logo abaixo dele marcado **`R4`** (com o número **`201`** escrito em cima, que significa `200 Ω`).
2. **Remova `R4` OU `D1` (basta remover UM dos dois — remover `R4` é mais fácil):**
   - *Com ferro de solda:* aqueça um lado de `R4` com um pouquinho de estanho e empurre lateralmente alternando entre as duas pontas até ele soltar por completo. Limpe eventuais respingos de estanho.
   - *Sem ferro de solda (alternativa):* usando óculos de proteção e um alicate de corte fino, pince o meio do corpo de `R4` (ou do diodo `D1`) e rompa-o cuidadosamente sem arranhar as trilhas vizinhas.
3. **Teste obrigatório SEM a pilha `CR2032`:**
   - Deixe o suporte da pilha **VAZIO**.
   - Encoste `3,3 V` (ou provisoriamente a saída `3V3` de uma placa ligada no USB) nos pinos `VCC` e `GND` do `DS3231`.
   - Coloque o multímetro na escala **`20 V⎓` (DC)** e encoste a ponta preta no fundo metálico do suporte da pilha e a ponta vermelha na presilha superior lateral.
   - **Resultado obrigatório:** o visor deve marcar **`0,00 V`** (aceito até `0,02 V`). Se marcar `~2,5 V` a `3,3 V`, você removeu o componente errado — **NÃO coloque a pilha!**
4. **Encaixe a pilha `CR2032`:** desligue os fios de teste e deslize a pilha `CR2032` nova com a **face lisa grande (`+`) virada PARA CIMA** (voltada para fora do suporte).

### Passo 1.2 — Configurar e Validar o Leitor NFC `PN532 V3 Red` (🔥 Ponto de Solda S3)
1. **Solde a conexão de 4 vias (se vier solta):** na borda inferior da plaquinha vermelha existe uma fileira de 4 furos marcados **`GND`, `VCC`, `SDA`, `SCL`** (ao lado da tabela de modos I2C/SPI/HSU). Solde a barra de 4 pinos que acompanha o módulo (virada para trás da placa, oposta à antena!) **OU** solde diretamente os 4 fios nos furos (mais compacto e confiável).
2. **Configure as 2 chaves brancas (DIP Switch) para Modo I2C:** com a ponta de uma caneta, deslize as chavinhas vermelha/branca exatamente assim:
   - **Chave `1` (`SEL0` / `SET0`) → `ON` (`1`, para cima)**
   - **Chave `2` (`SEL1` / `SET1`) → `OFF` (`0`, para baixo)**
   - *(Confira a tabelinha impressa em branco na própria placa vermelha: `I2C: SEL0=1, SEL1=0`.)*
3. **Teste obrigatório de nível lógico (`≤ 3,4 V`):**
   - Com o PN532 **ainda desconectado da CYD**, alimente **somente** `VCC` em `+5V` e `GND` em `GND`. (O LED vermelho `PWR` da placa vai acender.)
   - Coloque o multímetro em **`20 V⎓` (DC)**, ponta preta no `GND`, e meça a tensão no pino **`SDA`** e depois no pino **`SCL`**.
   - **Se medir `≤ 3,4 V` (normal: `3,20 V` a `3,35 V`):** ✅ **APROVADO!** Seu módulo é compatível com o padrão Elechouse V3 e pode ser ligado em `+5V_SYS` e nos pinos `IO27`/`IO22` da CYD.
   - **Se medir `> 3,5 V` (ex.: `4,8 V`):** ⛔ **PARE!** Esse lote específico de clone tem pull-ups em 5 V que danificam o ESP32. Compre um mini módulo regulador **`AMS1117-3.3`** (R\$ 3) para alimentar o `VCC` do PN532 em `3,3 V` a partir do `+5V_SYS` — **jamais** puxe `3V3` da CYD para o PN532!

---

## 7. Etapa 2 — Soldagem da Placa de Proteção e Distribuição 5 V

Esta plaquinha pequena (`3 × 3 cm`) fica escondida na baia traseira da Base (`Peça 01`). Ela é o "escudo" do totem: impede que um curto-circuito, uma fonte defeituosa ou os picos de rádio Wi-Fi/NFC reiniciem ou queimem as placas.

![Placa de Proteção e Distribuição 5 V — Esquema e Montagem em Placa Perfurada](img/montagem/04_placa_protecao_energia_5v.png)

### Passo a Passo de Soldagem (🔥 Ponto de Solda S2)
1. **Prepare a plaquinha perfurada (`3 × 3 cm`, mínimo 10×10 furos):** observe que de um lado ela é lisa (lado dos componentes) e do outro tem bolinhas de cobre (lado da solda). Todos os componentes entram pelo lado liso e são soldados por baixo!
2. **Solde o Conector USB-C Fêmea de Painel:**
   - Confirme que seu breakout USB-C possui os **2 resistores minúsculos `Rd = 5,1 kΩ`** nos pinos `CC1`/`CC2` (quase todas as plaquinhas USB-C fêmea 2-pinos/4-pinos vendidas como "USB-C 5V Power Breakout" já vêm com eles).
   - Solde um fio **Vermelho (`22 AWG`, `6 cm`)** em **`VBUS` (`+5V`)** e um fio **Preto (`22 AWG`, `6 cm`)** em **`GND`** do conector USB-C.
   - Passe o fio Vermelho no furo de entrada superior-esquerdo da plaquinha perfurada e o fio Preto na linha inferior (`TRILHO GND`).
3. **Solde o `Polyfuse PTC 2,0 A` em SÉRIE no `+5V`:**
   - Uma perna do PTC vai soldada junto ao fio `+5V` que veio do USB-C.
   - A outra perna do PTC inaugura o **`TRILHO +5V_SYS`** (uma linha horizontal de 6 a 7 furos unidos por baixo com uma trilha de estanho ou um pedaço de perna de resistor dobrada!).
4. **Solde o Diodo TVS `SMBJ5.0A` em PARALELO (`+5V_SYS` ↔ `GND`):**
   - ⚠️ **POLARIDADE CRÍTICA:** verifique a **faixa prateada/branca** marcada em uma das extremidades do diodo TVS!
   - A extremidade **COM FAIXA** vai soldada no **`TRILHO +5V_SYS`**.
   - A extremidade **SEM FAIXA** vai soldada no **`TRILHO GND`**.
   - *(Dica p/ iniciantes: o `SMBJ5.0A` é SMD pequeno — você pode dobrar duas pontinhas de fio rígido ou sobras de pernas de resistor nos terminais dele para encaixar nos furos, ou usar o equivalente com pernas longas **`P6KE6.8A`**.)*
5. **Solde os Capacitores de Filtro em PARALELO (`+5V_SYS` ↔ `GND`):**
   - **Capacitor Eletrolítico `470 µF / 16 V`:** ⚠️ **POLARIDADE CRÍTICA!** Perna longa (`+`) vai no **`TRILHO +5V_SYS`**; perna curta (lado da **faixa branca `- - -`**) vai no **`TRILHO GND`**.
   - **Capacitor Cerâmico `100 nF` (`104`):** sem polaridade — uma perna no **`+5V_SYS`** e outra no **`GND`**.
6. *(Opcional)* **Se for usar o Módulo `Mini-UPS 5 V / 2 A`:**
   - Ligue a saída logo após o `TVS SMBJ5.0A` nos bornes `IN+` e `IN-` do Mini-UPS.
   - Use `OUT+` e `OUT-` do Mini-UPS como os barramentos `+5V_SYS` e `GND` que alimentam os 3 ramos abaixo.
7. **Prepare as 3 Saídas em Estrela (ou use 2 conectores `WAGO 221-415`):**
   - Do **`TRILHO +5V_SYS`** e do **`TRILHO GND`** sairão 3 pares de fios:
     1. Par **CYD `P1`** (`22 AWG`, `15 cm`)
     2. Par **PN532 `VCC/GND`** (`24 AWG`, `20 cm`)
     3. Par **ESP32-S3 Mastro** (`22 AWG` trançado, `45 cm`)
   - 💡 **Dica de ouro para iniciantes:** em vez de soldar 6 fios grossos na plaquinha, solde apenas **1 fio vermelho (`8 cm`)** na saída `+5V_SYS` e **1 fio preto (`8 cm`)** na saída `GND`, e conecte cada um em um **conector de alavanca `WAGO 221-415` (5 vias)**! Depois basta levantar a alavanca, encaixar os fios da CYD, do PN532 e da S3 e abaixar a alavanca — zero solda apertada dentro da base e manutenção em 10 segundos!
8. **Teste a Placa de Proteção ANTES de seguir em frente:**
   - **Com a fonte DESLIGADA:** multímetro em **BIP** entre `+5V_SYS` e `GND`. Deve dar no máximo 1 bipe rapidinho (capacitor carregando) e ficar em silêncio (`OL` / `1`). Se apitar sem parar, **você inverteu o TVS ou fechou uma ponte de solda!**
   - **Ligue a fonte `5 V / 3 A` no USB-C:** multímetro em **`20 V⎓`** entre `+5V_SYS` e `GND`. Deve marcar **`4,85 V` a `5,15 V`**. Desligue a fonte e cubra o verso soldado da plaquinha com **fita isolante**!

---

## 8. Etapa 3 — Pinagem Exata das Placas e Montagem dos Chicotes

Antes de enfiar qualquer placa dentro da carcaça 3D, estude a **Figura 05** (pinagem detalhada das duas placas) e a **Figura 06** (mapa completo do totem inteiro).

![Pinagem Exata das Placas CYD 2.8" e ESP32-S3-CAM](img/montagem/05_pinagem_placas_cyd_e_s3.png)

### 8.1 Pinagem Exata da CYD (`ESP32-2432S028R`) — 4 Conectores JST `1.25 mm`

> [!WARNING]
> **CONFIRA SEMPRE A SERIGRAFIA DOS CABOS JST `1.25 mm`!** Cabos JST prontos comprados na internet costumam vir com cores aleatórias (às vezes o fio vermelho cai no `GND`!). **Nunca confie na cor de fábrica do cabo JST** — plugue o conector vazio na CYD, leia o nome impresso em branco na placa amarela ao lado de cada pino (`GND`, `IO22`, `IO27`, `3V3`, etc.) e confirme `3V3` e `GND` com o multímetro!

#### A. Conector `P1` (4 pinos JST `1.25 mm` — Alimentação Principal da CYD)
| Pino na CYD (`P1`) | Cor no Nosso Padrão | Onde Conectar | Observação |
| :--- | :---: | :--- | :--- |
| **`VIN` (`5V`)** | 🔴 Vermelho (`22 AWG`) | Trilho `+5V_SYS` (Placa Proteção) | Alimentação `5,0 V` da CYD |
| **`GND`** | ⚫ Preto (`22 AWG`) | Trilho `GND` (Placa Proteção) | Terra comum |
| `TX` (`IO1`) | — | **NÃO LIGAR** | Cortar curto e isolar ponta com termo-retrátil! |
| `RX` (`IO3`) | — | **NÃO LIGAR** | Cortar curto e isolar ponta com termo-retrátil! |

#### B. Conector `CN1` (4 pinos JST `1.25 mm` — Barramento I2C `50 kHz`, cabo `< 7 cm`)
| Pino na CYD (`CN1`) | Cor no Nosso Padrão | `DS3231` (sem `R4`!) | `PN532 V3 Red` (DIP `1`/`0`) | Regra de Ouro |
| :--- | :---: | :---: | :---: | :--- |
| **`3V3`** | 🟠 Laranja | **`VCC`** (`~4 mA`) | ⛔ **NÃO LIGAR AQUI!** | Alimenta **APENAS** o DS3231 |
| **`IO27`** | 🔵 Azul | **`SDA`** | **`SDA / TXD`** | Emenda em Y soldada (`< 7 cm` total) |
| **`IO22`** | 🟣 Roxo | **`SCL`** | **`SCL / RXD`** | Emenda em Y soldada (`< 7 cm` total) |
| **`GND`** | ⚫ Preto | **`GND`** | **`GND`** | Referência comum |
| *(Trilho `+5V_SYS`)* | 🔴 Vermelho | — | **`VCC`** *(vem da Base!)* | Garante alcance máximo NFC sem aquecer a CYD |

#### C. Conector `P3` (4 pinos JST `1.25 mm` — Recepção Serial da Câmera S3)
| Pino na CYD (`P3`) | Cor no Nosso Padrão | Origem na `ESP32-S3-CAM` | Observação |
| :--- | :---: | :--- | :--- |
| **`IO35`** (`Serial2 RX`) | 🟡 Amarelo (`24–26 AWG`) | **`GPIO 1`** *(Freenove/N16R8/EYE)* ou **`GPIO 43 (D6)`** *(XIAO)* | Único fio de dados da câmera (`115200 8N1`) |
| **`GND`** | ⚫ Preto | **`GND`** comum | Unir ao GND do chicote da base |
| `IO22` | — | **NÃO LIGAR** *(já está em `CN1`!)* | Isolar ponta com termo-retrátil! |
| `IO21` | — | **NÃO LIGAR** *(é o backlight da tela!)* | Isolar ponta com termo-retrátil! |

#### D. Conector `SPK` / `P4` (2 pinos JST `1.25 mm` — Alto-Falante)
| Pino na CYD (`SPK`) | Componente | Observação |
| :--- | :--- | :--- |
| **2 pinos (`IO26` via amp `SC8002B`)** | Mini Alto-Falante `8 Ω / 0,5 W` (`Ø24 mm`) | Plug-and-play (sem polaridade rígida; cabo de `~10 cm`) |

---

### 8.2 Pinagem Exata da Estação Óptica (`ESP32-S3-CAM`)

| Pino na `ESP32-S3` (Freenove / N16R8 / EYE) | Equivalente na `Seeed XIAO ESP32S3` | Cor no Nosso Padrão | Onde Conectar |
| :--- | :--- | :---: | :--- |
| **`5V`** | **`5V` (`VBUS`)** | 🔴 Vermelho (`22 AWG`) | Par trançado do mastro ← `+5V_SYS` (**+ Cap `470 µF` + `100 nF` locais!**) |
| **`GND`** | **`GND`** | ⚫ Preto (`22 AWG`) | Par trançado do mastro ← `GND` comum + cátodos (`-`) dos 2 LEDs |
| **`GPIO 1`** (`S3_UART_TX_PIN`) | **`GPIO 43` (pino `D6`)** | 🟡 Amarelo (`24–26 AWG`) | Desce pelo mastro e pela base → **`CYD P3 IO35`** |
| **`GPIO 2`** (`S3_LED_ILLUM_PIN`) | **`GPIO 2` (pino `D1`)** | 🟢 Verde (`24–26 AWG`) | → **2× resistores `150 Ω`** em paralelo → **ânodos (`+`) dos 2 LEDs 5 mm** |
| **`GPIO 0`** (`BOOT` onboard) | **`BOOT`** onboard | *(botão na placa)* | Segurar 3 s abre Wi-Fi temporário `DEX-CAM-CAL` (5 min) p/ foco |
| **`GPIO 48`** (`WS2812` onboard) | **`GPIO 21`** (`LED` onboard) | *(LED na placa)* | Pisca verde ao ler QR; azul rápido em calibração; vermelho se erro de câmera |

> [!TIP]
> **Dica prática sobre o brilho dos 2 LEDs brancos de 5 mm:**  
> Na ligação padrão, cada LED branco recebe um resistor de **`150 Ω`** ligado ao **`GPIO 2` (`3,3 V`)** (consumo baixíssimo, `< 10 mA` total, 100% seguro para o pino do ESP32-S3). Como LEDs brancos têm queda típica de `2,8–3,1 V`, se o seu lote específico de LED branco ficar fraco em `3,3 V` (acontece com LEDs de `Vf ≈ 3,2 V`), você tem duas saídas simples:
> 1. **Solução mais simples (0 peças extras):** solde a entrada dos 2 resistores de `150 Ω` diretamente no pino **`5V`** da ESP32-S3 (em vez de `GPIO 2`) — os LEDs ficarão sempre acesos enquanto o totem estiver ligado, puxando apenas `~13 mA` cada (`26 mA` total) com brilho uniforme ideal!
> 2. **Solução com controle por `GPIO 2` em 5 V:** use um transistor NPN baratinho (`BC547` ou `2N2222`, R\$ 0,50) com resistor de `1 kΩ` na base (`GPIO 2`) chaveando o lado negativo dos LEDs alimentados pelos `5 V` + `150 Ω`.

---

### 8.3 Diagrama Mestre de Fiação Completa (Imprima Esta Folha para Conferir na Bancada!)

![Diagrama Mestre de Fiação Completa — DEX0199 v2.0](img/montagem/06_diagrama_fiacao_completa.png)

### 8.4 Montando os Chicotes de Bancada Antes de Encaixar no 3D (🔥 Pontos S4, S5 e S6)
1. **Chicote I2C curto (`CN1 → DS3231 + PN532`, 🔥 S4):**
   - Pegue o cabo JST `1.25 mm` de `CN1`. Corte os fios deixando **`4 cm`** a partir do plugue branco.
   - Descasque `5 mm` da ponta dos 4 fios e **solde a derivação em Y**:
     - Fio **`3V3` (Laranja)**: vai **somente** para o `VCC` do `DS3231` (`4 cm`).
     - Fio **`IO27` (Azul)**: une em Y o `SDA` do `DS3231` (`4 cm`) + um fio de `6 cm` até o `SDA` do `PN532`.
     - Fio **`IO22` (Roxo)**: une em Y o `SCL` do `DS3231` (`4 cm`) + um fio de `6 cm` até o `SCL` do `PN532`.
     - Fio **`GND` (Preto)**: vai para o `GND` do `DS3231` (`4 cm`). *(O `PN532` receberá seu `GND` + `+5V_SYS` vindo da base!)*
   - Cubra todas as emendas Y com **tubo termo-retrátil**.
2. **Conjunto dos 2 LEDs + 2 Resistores `150 Ω` (🔥 S6):**
   - Dobre ligeiramente as pernas de cada LED de `5 mm` (mantendo identificada a **perna longa `+`** e a **perna curta `-`**).
   - Solde **1 resistor `150 Ω`** (Marrom-Verde-Marrom-Dourado) na **perna longa (`+`)** do LED 1, e o **outro resistor `150 Ω`** na **perna longa (`+`)** do LED 2. Corte o excesso de perna deixando ~`1 cm`.
   - Solde um fio **Verde (`6 cm`)** unindo as pontas livres dos dois resistores (vai no `GPIO 2` da S3 — ou `5V` se desejar brilho máximo).
   - Solde um fio **Preto (`6 cm`)** unindo as duas **pernas curtas (`-`)** dos LEDs (vai no `GND` da S3).
   - **Obrigatório:** cubra os resistores e pernas expostas com **tubo termo-retrátil** para que nenhum metal encoste na placa da S3!
3. **Filtro Local da ESP32-S3 (`470 µF + 100 nF`, 🔥 S5):**
   - Na extremidade superior do par trançado (`45 cm`, Vermelho `+5V` + Preto `GND`), solde em paralelo o **2º capacitor `470 µF / 16 V`** (perna longa no Vermelho, **faixa branca `-` no Preto!**) e o **2º capacitor `100 nF` (`104`)**, bem pertinho (~`2 cm`) de onde os fios entram nos pinos `5V` e `GND` da ESP32-S3. Isole as pernas com termo-retrátil!
   - *(Deixe para soldar/plugar a extremidade inferior do chicote do mastro na base APÓS passá-lo pelo tubo do mastro!)*

---

## 9. Etapa 4 — Montagem Física do Painel Frontal (Peças 02 e 06)

Agora vamos juntar a eletrônica frontal dentro do gabinete 3D! Acompanhe passo a passo pela **Figura 07**.

![Montagem do Painel Frontal — Peças 02 e 06](img/montagem/07_montagem_painel_frontal_02_06.png)

### Passo a Passo no Painel Frontal (`02_painel_frontal_cyd_nfc.stl` + `06_tampa_painel.stl`)

1. **Encaixe as 4 porcas M3 cativas ANTES de colocar qualquer placa!**
   - Olhe para o piso interno da Peça `02`: existem **4 torres quadradas** (`9×9 mm`) com um bolso quadrado no topo (`5,6×5,6 mm`).
   - Encaixe **4 porcas sextavadas M3** dentro desses 4 bolsos (empurre até ficarem rentes). *Dica: se alguma ficar soltinha, coloque 1 pedacinho minúsculo de fita crepe por cima ou 1 gotinha de supercola apenas na borda externa (nunca na rosca!).*
2. **Fixe a tela CYD (`ESP32-2432S028R`) nas 4 torres inclinadas (`78 × 42 mm`):**
   - Apoie a Peça `02` de face para baixo sobre um pano macio (para não riscar a tela).
   - **Confira o lado certo:** a borda da CYD onde ficam a porta **Micro-USB, os botões `BOOT`/`RST` e o slot `microSD`** deve ficar voltada para as **2 janelas retangulares da parede esquerda (`X = 0`)**! A janela frontal assimétrica (`+5,3 mm`) se alinhará perfeitamente com a área ativa da tela.
   - ⚠️ **CUIDADO COM OS PARAFUSOS DA CYD:** as 4 torres da CYD têm furos cegos de apenas **`3,7 mm`** de profundidade (`+ 1,6 mm` da placa = **`5,3 mm` no máximo**). Use **4× parafusos `M3 × 6 mm` com 1 arruela M3** (ou `M3 × 5 mm`). Aperte suavemente até encostar — **se você forçar um `M3×10 mm` aqui sem espaçador, vai varar a frente do painel!**
3. **Encaixe o Leitor NFC `PN532 V3 Red` no bolso direito:**
   - Deslize a placa vermelha (já com chaves DIP em `1 / 0` e fios/pinos soldados) dentro das guias plásticas do lado direito do painel, com a **face da antena espiral encostada na parede frontal lisa de `1,2 mm`**.
   - **Mantenha a zona de *keep-out* (`22,5 mm` entre a CYD e o PN532) 100% livre de metal e de fios grossos!** Não cole fita metálica nem passe cabos por cima da antena.
4. **Encaixe o Módulo Relógio `DS3231` (sem `R4`, com `CR2032`) no berço central:**
   - Deslize o módulo azul verticalmente no berço em "U" no meio do piso interno (`X = 50,5..89,5`), deixando o **suporte da pilha `CR2032` virado PARA TRÁS (`+Y`, olhando para a tampa traseira)**! Assim, daqui a 3–5 anos, basta abrir a tampa traseira para trocar a pilha sem desmontar o totem.
5. **Conecte os cabos internos da CYD e passe o chicote de descida:**
   - Plugue o cabo **`CN1`** (I2C curto já ligado ao `DS3231` e ao `PN532`).
   - Plugue o cabo **`P1`** (fios Vermelho `+5V` e Preto `GND` de `15 cm`, com `TX`/`RX` isolados).
   - Plugue o cabo **`P3`** (fio Amarelo `IO35` + Preto `GND`, com `IO22`/`IO21` isolados).
   - Passe os fios que descem para a base (**`P1 +5V/GND`**, **`PN532 +5V/GND`** e **`P3 IO35/GND`**) pelo **rasgo retangular `20 × 16 mm`** no piso inferior esquerdo do painel (bem embaixo da CYD).
6. **Instale o Mini Alto-Falante na Tampa Traseira (`06_tampa_painel.stl`) e feche o Painel:**
   - Encaixe o Mini Alto-Falante `8 Ω / Ø24 mm` dentro do anel redondo interno da Peça `06` (com a tela/membrana voltada para as frestas da grade acústica). Prenda com 2 gotinhas pequenas de cola quente na borda externa (nunca no cone!).
   - Plugue o conector de 2 pinos do alto-falante no conector **`SPK` (`P4`)** da CYD (os `10 cm` de cabo permitem abrir a tampa como uma portinha).
   - Aproxime a Tampa `06` das costas do Painel `02` verificando se nenhum fio está sendo esmagado. Note que os **2 dedos plásticos internos da Tampa `06`** encostam atrás da placa do `PN532`, travando-o automaticamente contra a parede frontal sem usar nenhum parafuso de metal!
   - Feche a Tampa `06` com **4× parafusos `M3 × 8 mm`** (autorroscantes nos 4 bosses internos; todos ficam em `X > 42 mm`, totalmente fora da frente do mastro!).

---

## 10. Etapa 5 — Montagem Física do Mastro e Cabeçote da Câmera (Peças 04, 03 e 07)

Agora vamos montar a coluna traseira-esquerda e a cabeça óptica da câmera ESP32-S3! Acompanhe na **Figura 08**.

![Montagem do Mastro, Pedestal e Cabeçote ESP32-S3](img/montagem/08_montagem_mastro_e_camera_03_04_07.png)

### Passo a Passo no Mastro e Cabeçote (`04` + `03` + `07`)

1. **Insira as 8 porcas M3 cativas no Pedestal (`04_pedestal_mastro.stl`):**
   - O pedestal quadrado (`42 × 42 × 32 mm`) possui **8 rasgos laterais**: **4 embaixo** (`Z = 33 mm`, que receberão os parafusos vindos da Base) e **4 em cima** (`Z = 52 mm`, que receberão os parafusos vindos do Braço).
   - Empurre **1 porca sextavada M3** até o fundo de cada um dos 8 rasgos (use um palito ou chave pequena para alinhar o furo da porca com o furo vertical).
2. **Passe o chicote de 3 fios (`~45 cm`) pelo Pedestal e pelo Braço (`03_braco_camera_s3.stl`):**
   - Pegue o chicote de 3 fios preparado na Etapa 3: **par trançado `22 AWG` (Vermelho `+5V` + Preto `GND`)** + **fio Amarelo `UART TX`** (`58 cm`).
   - Passe a ponta superior (a que vai na S3, ainda sem a placa conectada para facilitar!) de baixo para cima pelo **duto central `16 × 16 mm`** do Pedestal `04`.
   - Deixe `~12 cm` sobrando por baixo do pedestal (para chegar à placa de proteção dentro da base; o fio Amarelo deve sobrar `~20 cm` por baixo para alcançar o rasgo do painel!).
   - Acomode os 3 fios subindo pela **canaleta aberta `10 × 10 mm`** na lateral interna/traseira da coluna do Braço `03`, dobrando no cotovelo horizontal e atravessando o **portal `10 × 10 mm`** para dentro da cavidade do cabeçote S3 (`66 × 38 × 26 mm`).
   - Prenda os 3 fios firmemente dentro da canaleta usando **3 abraçadeiras de nylon (`2,5 mm`)** passadas pelos **3 pares de entalhes** da coluna (`Z = 95, 135 e 175 mm`). Corte as sobras das abraçadeiras rente!
3. **Instale os 2 LEDs `5 mm` a `45°` no fundo do Cabeçote S3:**
   - Dentro do cabeçote, observe os **2 furos inclinados a `45°`** (`Ø5,4 mm`), um à esquerda e outro à direita do colar central da câmera.
   - Insira os 2 LEDs brancos difusos (já soldados aos 2 resistores `150 Ω` e isolados com termo-retrátil na Etapa 3) de cima para baixo nos 2 furos até a cúpula levemente apontar para o centro do Berço QR lá embaixo. Se ficarem frouxos, prenda por cima com 1 gotinha de cola quente.
4. **Conecte a câmera `OV2640` e os fios na `ESP32-S3-CAM`:**
   - **Cabo flat da câmera `OV2640`:** levante delicadamente a travinha preta do conector branco FPC na ESP32-S3 (nunca arranque!). Insira o cabo flat laranja até o batente (contatos metálicos virados para os pinos da placa) e abaixe a travinha preta até clicar.
   - **Conecte/solde os fios na ESP32-S3** (com o filtro local `470 µF + 100 nF` já soldado na entrada `5V`/`GND`!):
     - 🔴 Vermelho (`+5V` + polo `+` do `470 µF` + `100 nF`) → pino **`5V`** da S3
     - ⚫ Preto (`GND` + faixa `-` do `470 µF` + `100 nF` + negativo dos LEDs) → pino **`GND`** da S3
     - 🟡 Amarelo (`UART TX`) → pino **`GPIO 1`** *(ou **`GPIO 43 / D6`** na XIAO)*
     - 🟢 Verde (resistores `150 Ω` dos 2 LEDs) → pino **`GPIO 2`** *(ou **`5V`** se preferir brilho máximo constante)*
5. **Acomode a lente `OV2640` e a placa `ESP32-S3` dentro do cabeçote:**
   - Encaixe o quadradinho preto da lente **`OV2640`** (`8 × 8 mm`) de cima para baixo dentro do **colar óptico quadrado (`8,4 × 8,4 mm`)** no centro do piso da cavidade, com a **lente apontando para baixo** através do cone `45°`! Ele apoia no degrau interno de `1 mm` sem cair.
   - Acomode a placa `ESP32-S3` deitada sobre o espaço interno (`66 × 38 × 26 mm`) com a **porta USB-C e o botão `BOOT` voltados para a janela aberta na parede direita (`+X`)**! Verifique se você consegue encaixar um cabo USB-C e apertar `BOOT` com um palito ou dedo pela janela lateral.
   - Acomode os capacitores locais `470 µF` e `100 nF` no cantinho esquerdo livre da cavidade (sem pressionar o cabo flat da câmera!).
6. **Feche a Tampa Superior (`07_tampa_s3.stl`) e fixe o Braço no Pedestal:**
   - Alinhe as 4 abas da Tampa `07` sobre as 4 abas externas do Cabeçote `03` e aperte **4× parafusos `M3 × 8 mm`** (autorroscantes, sem porca).
   - Alinhe o flange inferior do Braço `03` (`42 × 42 mm`) sobre o topo do Pedestal `04` (com a canaleta de fios contínua com o duto central) e parafuse **por cima** usando **4× parafusos `M3 × 14 mm`** (ou `M3 × 12 mm`), rosqueando nas 4 porcas M3 superiores do Pedestal!

---

## 11. Etapa 6 — Passagem Final dos Fios, Lastro e Fechamento da Base (Peças 01 e 05)

Chegamos à união final dos 3 blocos na Base! Acompanhe na **Figura 09** (que mostra tanto a Base virada de cabeça para baixo quanto o trajeto translúcido de todos os fios no totem completo).

![Base, Lastro, Prensa-Cabo e Roteamento Completo dos Fios](img/montagem/09_passagem_fios_e_base_01_05.png)

### Passo a Passo na Base (`01_base_e_berco_qr.stl` + `05_tampa_inferior.stl`)

1. **Insira as 4 porcas M3 cativas nas 4 torres de canto da Base (`01`):**
   - Vire a Peça `01` de cabeça para baixo. Nos 4 cantos internos existem 4 torres com rasgos horizontais de porca (`Z = 9 mm`).
   - Deslize **4 porcas sextavadas M3** até o fundo desses 4 rasgos (são elas que prenderão a Tampa Inferior `05` no final).
2. **Parafuse o Mastro (`03 + 04`) sobre a Base (`01`):**
   - Passe os 3 fios que saem por baixo do Pedestal `04` através do **duto traseiro-esquerdo `16 × 16 mm`** do teto da Base `01`.
   - Apoie o Pedestal `04` no canto traseiro-esquerdo sobre a Base `01` (alinhando os 4 furos M3).
   - Por dentro da Base (de baixo para cima), aperte **4× parafusos `M3 × 12 mm`** atravessando o teto da Base até engatar nas 4 porcas inferiores do Pedestal `04`.
3. **Parafuse o Painel Frontal (`02 + 06`) sobre a Base (`01`):**
   - Passe os fios que descem pelo rasgo do Painel `02` através do **rasgo `20 × 16 mm`** no teto da Base `01`.
   - Apoie o Painel `02` sobre a Base `01` (fica com exato `1,0 mm` de folga livre na frente do Pedestal!).
   - Por dentro da Base (de baixo para cima), aperte **4× parafusos `M3 × 12 mm`** nos 4 furos do painel até engatar nas 4 porcas cativas do piso do Painel `02`.
4. **Faça todas as ligações finais dentro da Baia Traseira (`102 × 78 × 22 mm`):**
   - **Link Serial 1-Fio (🟡 Amarelo):** solde o fio **Amarelo** que desceu do mastro (`S3 GPIO 1`) ao fio **Amarelo** que desceu do conector `P3 (IO35)` da CYD e isole com tubo termo-retrátil! *(Se você cortou 1 único fio de `58 cm` inteiriço, basta emendar direto na ponta do cabo JST `P3 IO35`!)*
   - **Trilho `+5V_SYS` (🔴 Vermelho):** conecte na saída `+5V_SYS` da Placa de Proteção (ou no conector WAGO Vermelho) os **3 fios Vermelhos**: (1) `CYD P1 VIN`, (2) `PN532 VCC`, (3) `ESP32-S3 5V`.
   - **Trilho `GND` (⚫ Preto):** conecte na saída `GND` da Placa de Proteção (ou no conector WAGO Preto) os **3 fios Pretos**: (1) `CYD P1/P3 GND`, (2) `PN532 GND`, (3) `ESP32-S3 GND`.
   - **Fixe a Placa de Proteção 5 V** (com o verso isolado com fita isolante!) no teto interno da Baia Traseira usando **fita dupla-face espumada VHB**. *(Se usar Mini-UPS opcional, fixe-o ao lado na mesma baia `102×78×22 mm`.)*
5. **Passe o cabo de entrada USB-C pelo Labirinto Prensa-Cabo em "S":**
   - Passe o cabo da fonte `5 V / 3 A` (ou o rabicho do conector USB-C fêmea de painel) pelo **recorte traseiro (`12 × 8 mm`)** da Base `01`.
   - Enrole o cabo em formato de **"S"** contornando os **3 postes quadrados** logo atrás do recorte! Esse labirinto trava mecanicamente o fio: se um estudante tropeçar ou puxar o cabo na escola, a força trava no plástico e **nunca arranca a solda**!
6. **Instale o Lastro de `~500 g` na Baia Frontal (`132 × 54 × 22 mm`, sob o Berço QR):**
   - ⚠️ **REGRA DE SEGURANÇA:** envolva completamente as arruelas, porcas pesadas ou barra de aço (`~500 g` no total) com **2 camadas de fita isolante ou manta de EVA**!
   - Acomode o pacote bem justo na baia frontal (e prenda com dupla-face ou cola quente para não chacoalhar). A divisória plástica interna mantém o lastro separado da eletrônica da baia traseira.
7. **Feche a Tampa Inferior (`05_tampa_inferior.stl`) e cole os pés de silicone:**
   - Faça uma conferência visual geral: nenhum fio esmagado, nenhuma solda desencapada!
   - Coloque a Tampa `05` (com os **4 rebaixos redondos dos pés virados PARA FORA/BAIXO** e as 2 orelhas alinhadas nas laterais) e aperte **4× parafusos `M3 × 12 mm`**.
   - Cole os **4 pés de silicone antiderrapante (`Ø12 mm`)** dentro dos 4 rebaixos circulares.
   - *(Opcional para laboratórios escolares)* Use os **2 furos `Ø4,5 mm` nas orelhas laterais** da Tampa `05` com 2 parafusos para madeira/M4 para fixar o totem permanentemente na bancada!

---

## 12. Etapa 7 — Conferência de Parafusos, 4 Testes no Multímetro e Primeira Ligação

Antes de colocar a fonte na tomada pela primeira vez, faça a revisão final pela **Figura 10**!

![Mapa de Parafusos M3 e Checklist de 4 Testes Obrigatórios](img/montagem/10_mapa_parafusos_e_checklist_testes.png)

### 12.1 Tabela-Resumo dos 28 Parafusos M3 e 16 Porcas M3 (Auditoria Final)

| # | Junta / Peça | Qtd Parafusos | Tamanho Exato | Porcas M3 Cativas | Sentido de Aperto |
| :-: | :--- | :---: | :---: | :---: | :--- |
| **1** | **CYD → Painel `02`** *(4 torres internas)* | 4 | **`M3 × 6 mm`** *(+ 1 arruela M3!)* | 0 *(furo cego `3,7 mm`)* | Por trás da CYD (**NÃO usar `M3×10` sem espaçador!**) |
| **2** | **Tampa Traseira `06` → Painel `02`** | 4 | **`M3 × 8 mm`** | 0 *(furo cego `5,8 mm`)* | Por trás da tampa (todos em `X > 42 mm`) |
| **3** | **Tampa S3 `07` → Cabeçote `03`** | 4 | **`M3 × 8 mm`** | 0 *(abas `6 mm`)* | De cima para baixo nas 4 abas |
| **4** | **Base `01` ↔ Painel `02`** | 4 | **`M3 × 12 mm`** | **4** *(no piso do Painel `02`)* | De baixo para cima (por dentro da Base) |
| **5** | **Base `01` ↔ Pedestal `04`** | 4 | **`M3 × 12 mm`** | **4** *(rasgos inf. Pedestal `04`)* | De baixo para cima (por dentro da Base) |
| **6** | **Braço `03` ↔ Pedestal `04`** | 4 | **`M3 × 14 mm`** *(ou `M3×12`)* | **4** *(rasgos sup. Pedestal `04`)* | De cima para baixo (pelo flange do Braço) |
| **7** | **Tampa Inferior `05` ↔ Base `01`** | 4 | **`M3 × 12 mm`** | **4** *(cantos internos Base `01`)* | De baixo para cima (pela tampa inferior) |
| — | **TOTAL NO TOTEM** | **28 parafusos M3** | — | **16 porcas M3** | *(+ 2 parafusos Ø4 mm opcionais nas orelhas da bancada)* |

### 12.2 Checklist dos 4 Testes Obrigatórios Antes de Ligar na Tomada
- [ ] **TESTE 1 — Curto-Circuito (DESLIGADO):** Multímetro na escala **BIP** entre `+5V_SYS` e `GND`. Pode dar 1 bip de meio segundo (capacitores carregando) e ficar mudo. **Se apitar contínuo, NÃO ligue na tomada — procure solda encostada ou TVS/capacitor invertido!**
- [ ] **TESTE 2 — `DS3231` Seguro (`0,00 V`):** Confirmado que `R4` (ou `D1`) foi removido e mediu `0,00 V` no suporte vazio antes de encaixar a `CR2032`.
- [ ] **TESTE 3 — Tensão da Fonte (`4,85–5,15 V`):** Medido na saída da placa de proteção em `20 V⎓` com a fonte `5 V / 3 A` INMETRO ligada.
- [ ] **TESTE 4 — `PN532` I2C Seguro (`≤ 3,4 V`):** Chaves DIP em `SEL0=1 (ON)` / `SEL1=0 (OFF)` e medido `SDA → GND` e `SCL → GND ≤ 3,4 V` em 5 V.

### 12.3 Gravação de Firmware, Primeira Ligação e Calibração (5 Minutos)

> [!CAUTION]
> **REGRA DE GRAVAÇÃO USB:** **SEMPRE DESPLUGUE A FONTE EXTERNA `5 V` DA TOMADA** antes de conectar o cabo USB do computador na CYD ou na ESP32-S3! Nunca alimente as placas simultaneamente pela fonte externa e pelo PC.

1. **Gravar a `ESP32-S3-CAM`** (detalhes completos em [firmware-s3/README.md](../../firmware-s3/README.md)):
   - Conecte o cabo USB-C do PC pela **janela lateral direita** do cabeçote S3 (fonte externa desligada!).
   - Na Arduino IDE: placa **`ESP32S3 Dev Module`**, **`PSRAM: OPI PSRAM`** (obrigatório para VGA `640×480`!), `USB CDC On Boot: Enabled`, biblioteca `ArduinoJson v7`. Grave [firmware-s3/firmware-s3.ino](../../firmware-s3/firmware-s3.ino).
   - Desconecte o cabo do PC. *(Não precisa configurar nenhuma senha ou Wi-Fi na S3!)*
2. **Gravar a `CYD 2.8"`** (detalhes completos em [firmware-cyd/README.md](../../firmware-cyd/README.md)):
   - Copie [firmware-cyd/User_Setup.h](../../firmware-cyd/User_Setup.h) para a pasta da biblioteca `TFT_eSPI` (garante `#define USE_HSPI_PORT`; se sua placa for `CYD2USB` com tela `ST7789`, descomente o bloco `ST7789_DRIVER`).
   - Conecte o cabo Micro-USB do PC pela **janela lateral esquerda** do painel (fonte externa desligada!).
   - Na Arduino IDE: placa **`ESP32 Dev Module`**, `Partition Scheme: Custom` (usa [partitions.csv](../../firmware-cyd/partitions.csv)) e grave [firmware-cyd/firmware-cyd.ino](../../firmware-cyd/firmware-cyd.ino).
   - Desconecte o cabo do PC.
3. **Ligue a Fonte `5 V / 3 A` na tomada!**
   - A CYD emitirá **1 bipe curto** pelo alto-falante, o LED RGB piscará e a tela inicial **DEX0199** aparecerá mostrando no rodapé o status dos módulos: **`CAM S3: OK`**, **`NFC: OK`** e **`RTC: OK`**.
   - Os 2 LEDs brancos difusos iluminarão suavemente o Berço QR lá embaixo.
4. **Calibre o Foco da Lente `OV2640` (1 única vez):**
   - Coloque uma etiqueta QR de `25 × 25 mm` no centro das guias em L do Berço QR.
   - Com um palito pela janela direita do cabeçote S3, **segure o botão `BOOT` da ESP32-S3 por 3 segundos** (o LED de status da S3 pisca rápido em azul).
   - Conecte seu celular no Wi-Fi **`DEX-CAM-CAL`** (senha **`dexcal0199`**) e abra **`http://192.168.4.1/`**.
   - Gire delicadamente o anel rosqueado da lente `OV2640` por baixo (com pinça de ponta fina se vier colado com um pingo de cola de fábrica) até o QR Code ficar super nítido e o preview confirmar a leitura instantânea!
   - Toque em **Concluir e Desligar Wi-Fi** (a S3 volta para Wi-Fi 100% desligado).
5. **Calibre o Touch e Configure o Wi-Fi da Escola (Sem Cabo USB!):**
   - Toque em **`CFG`** na tela da CYD (ou segure o botão **`BOOT`** na janela lateral esquerda da CYD por 3 segundos).
   - Execute primeiro **Calibrar Touch (4 cantos)**.
   - Depois abra o **Portal Cativo `DEX0199-SETUP`** (senha **`dex0199setup`**, acesse **`http://192.168.4.1/`** pelo celular) e preencha Wi-Fi, `SERVER_URL`, `API_KEY`, `DEVICE_ID` e `escola_id`. Pronto — o totem já está 100% operacional!

---

## 13. Solução de Problemas Comuns (Troubleshooting)

| Sintoma Observado | Causa Mais Provável | Como Resolver Rapidamente |
| :--- | :--- | :--- |
| **Nada liga / fonte desarma / PTC esquenta** | Curto-circuito entre `+5V` e `GND`, ou **Diodo TVS `SMBJ5.0A` soldado invertido** | Desligue imediatamente da tomada! Meça continuidade (`BIP`) entre `+5V_SYS` e `GND`. Confirme que a **faixa do TVS está no `+5V`** e a **faixa branca do `470 µF` está no `GND`**. |
| **Tela CYD acende toda branca ou com cores invertidas** | `User_Setup.h` não copiado para a biblioteca `TFT_eSPI`, ou placa é `CYD2USB` (`ST7789`) | Substitua `Documents\Arduino\libraries\TFT_eSPI\User_Setup.h` pelo [User_Setup.h](../../firmware-cyd/User_Setup.h) do projeto. Se for `CYD2USB`, descomente `ST7789_DRIVER` + `TFT_INVERSION_ON`. |
| **Toque na tela clica no lugar errado ou espelhado** | Touch ainda sem calibração salva na NVS | Segure o botão **`BOOT`** da CYD por 3 s (pela janela esquerda) e rode **Calibrar Touch (4 pontos)**. |
| **Rodapé mostra `NFC: OFF` ou não lê crachá** | 1) Chaves DIP do `PN532` erradas; 2) `SDA`/`SCL` trocados; 3) Fio do `CN1` na ordem errada; 4) Metal perto da antena | Confirme DIP **`SEL0=1 (ON)` / `SEL1=0 (OFF)`**; confira no `CN1` com multímetro se `IO27 → SDA` e `IO22 → SCL` (sem inverter!); confirme `+5V` no `VCC` do `PN532`. |
| **Rodapé mostra `RTC: OFF` ou hora reseta ao desligar** | `SDA`/`SCL` invertidos, falta de `3V3` no `DS3231`, ou pilha `CR2032` invertida/fraca | Confirme `3,3 V` entre `VCC` e `GND` do `DS3231` (fio Laranja de `CN1`), e pilha `CR2032` com face lisa `+` virada para cima (`> 2,9 V`). |
| **Rodapé mostra `CAM S3: OFF` (sem leitura de QR)** | 1) Fio Amarelo ligado no pino errado da S3 (`GPIO 1` vs `GPIO 43` na XIAO); 2) Fio Amarelo fora do `IO35` no conector `P3`; 3) Falta de `GND` comum | Verifique se a S3 está ligada (`5 V` medidos na placa S3). Confirme continuidade do fio Amarelo entre `S3 GPIO 1` (ou `43`) e `CYD P3 IO35`, e `GND` comum entre S3 e CYD. |
| **Câmera ligada (`CAM S3: OK`), mas não decodifica QR** | Lente `OV2640` fora de foco de fábrica ou PSRAM desabilitada na gravação | Segure `BOOT` da S3 por 3 s → `DEX-CAM-CAL` → `http://192.168.4.1/` e ajuste o foco girando a lente até a imagem ficar nítida. Confirme **`PSRAM: OPI PSRAM`** ao gravar! |
| **LEDs brancos do cabeçote S3 não acendem ou ficam fracos** | 1) LED soldado invertido (`+` e `-`); 2) Lote de LED branco exige `Vf ≥ 3,2 V` | Confira se a **perna longa (`+`)** está ligada ao resistor de `150 Ω` e a **perna curta (`-`)** ao `GND`. Se acenderem muito fracos em `GPIO 2` (`3,3 V`), ligue o lado positivo dos resistores de `150 Ω` direto no pino **`5V`** da S3. |
| **Sem bipe sonoro ao tocar na tela / ler crachá** | Plugue `SPK` solto ou encaixado no conector errado | Confirme que o mini alto-falante `8 Ω` está plugado no conector de **2 pinos `SPK`/`P4`** na lateral da CYD. |
| **CYD reinicia sozinha ao conectar Wi-Fi ou ler NFC** | Fonte fraca (`< 2 A`), cabo USB muito fino ou falta dos capacitores `470 µF` | Use fonte certificada **`5 V / 3 A`**, fios **`22 AWG`** na energia e confirme os capacitores **`470 µF / 16 V`** na placa de proteção e na ponta da S3. |
