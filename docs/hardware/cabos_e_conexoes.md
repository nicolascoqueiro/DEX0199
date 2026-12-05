# Guia Completo de Cabos, Trilhas 3D e Conexões — DEX0199 (v0.3)

Este documento descreve **todos os 20 cabos (`C01` a `C20`)**, as **trilhas/canaletas físicas (`T1` a `T7`)** modeladas no gabinete 3D v0.3, as **ligações internas da placa de energia (`P01` a `P07`)**, o **enlace sem fio (`RF01`)**, a pinagem exata de cada placa e o **checklist obrigatório com multímetro** antes de ligar o totem.

![Mapa Completo de Cabos e Trilhas 2D (4K)](img/mapa_cabos_e_trilhas_2d.png)

- **Diagrama 4K (PNG):** [mapa_cabos_e_trilhas_2d.png](img/mapa_cabos_e_trilhas_2d.png) (`3600 × 2520 px`)
- **Diagrama Vetorial (SVG):** [mapa_cabos_e_trilhas_2d.svg](img/mapa_cabos_e_trilhas_2d.svg)
- **Planta Baixa 2D Geral (v0.3):** [planta_baixa_2d.png](img/planta_baixa_2d.png) · [planta_baixa_2d.svg](img/planta_baixa_2d.svg)

---

## 1. Mapa das 7 Trilhas Físicas no Modelo 3D (`T1` a `T7`)

Todas as trilhas abaixo existem fisicamente em [totem_dex0199.scad](../../hardware/3d/totem_dex0199.scad) e nos STLs da pasta [hardware/3d/stl/](../../hardware/3d/stl/), com **muretas guia** (`1.6 mm` de espessura × `5.5 mm` de altura), **3 alças de abraçadeira nylon (*zip-tie* `Z1`, `Z2`, `Z3`)** e **gravações em relevo/baixo-relevo** dos nomes no OpenSCAD:

| Trilha | Peça 3D | Coordenadas (mm) | Largura útil | Gravação 3D | Cabos que passam | Função |
| :---: | :--- | :--- | :---: | :--- | :--- | :--- |
| **`T1`** | `01_base` | `Y=154..172` (`18 mm` livres!) → `X=78..84.4` | `18.0 / 6.4 mm` | `T1/T2` | `C01`, `C02`, `C03` | Entrada `12V/9V` do Jack P4 até o Fusível `2A` e Diodo `D1` |
| **`T2`** | `01_base` | Rasgo `X=53..65, Y=152..154` → `KCD1` → `X=78..84.4` | `6.4 mm` | `T1/T2` | `C04`, `C05`, `C06` | Reserva `6×AA` (`9.0V`, baia `Y=90..154`) via `KCD1` até `D2` |
| **`T3`** | `01_base` | `X=140..157.5, Y=108..118` → `X=150.5..157.5, Y=53..108` | `7.0 mm` | `T3:S3-5V (C09/10)` | `C09`, `C10` | Leva `5.00V / GND` no piso frontal até o passa-cabo do mastro |
| **`T4`** | `03_braco` | Coluna `X=149..159, Y=43..53, Z=52..203` + braço horiz. | `10 × 10 mm` | `T4:C09/C10` | `C09`, `C10` | Sobe `5.00V / GND` pelo interior do mastro até a `ESP32-S3` |
| **`T5`** | `01_base` → `02_frontal` | `X=96..112, Y=92.5` → abertura → clip `(x=86, z=7)` | `6.0 mm` | `T5:CYD-5V` | `C07`, `C08` | Sobe `5.00V / GND` da placa de energia até `CYD P1` |
| **`T6`** | `01_base` → `02_frontal` | Lateral direita interna do painel `(x=153, z=36/58)` | `7.0 mm` | `T6` | `C11`, `C12` | Leva `12V + R 1kΩ` até o LED verde `5 mm` (indica tomada) |
| **`T7`** | `01_base` → `02_frontal` | `X=130..148, Y=151.6..160` → clips `(x=98/124, z=8)` | `8.4 mm` | `T7:I2C` | `C13`..`C20` | Barramento `I2C 3.3V` **separado** da força e **abaixo** da antena NFC |

### Pontos de Amarração (*Zip-Tie* / Alívio de Tensão)
- **`Z1` (`X=134..144, Y=152.8`):** prende o chicote `I2C` (`C17`–`C20`) na saída do `RTC DS3231` (evita soltar jumpers ao trocar a `CR2032`).
- **`Z2` (`X=148.5..158.5, Y=83`):** prende o par `5.0V / GND` (`C09`, `C10`) dentro da canaleta `T3` antes de subir ao mastro.
- **`Z3` (`X=78.5..84.0, Y=138..148`):** prende os fios de entrada `12V` (`C01`, `C03`) e pilhas (`C05`, `C06`) no corredor central `T1/T2` (evita puxões no `Jack P4` ou na `KCD1`).

---

## 2. Tabela Mestra de Todos os Cabos (`C01` a `C20`)

> **Dica prática (baixo custo):** use fita crepe ou etiqueta térmica numerada (`C01`, `C02`, ..., `C20`) nas **duas pontas** de cada fio durante a montagem. Isso facilita qualquer manutenção futura.

### Grupo A — Entrada de Energia da Tomada (`12V / 1.5–2A` ou `9V / 2A`)
| Cód. | Nome do Cabo | Cor | Bitola / Tipo | Comp. | De (Origem → Pino) | Para (Destino → Pino) | Trilha |
| :---: | :--- | :--- | :--- | :---: | :--- | :--- | :---: |
| **`C01`** | `12V_IN+` | Vermelho | `22 AWG` flexível | `13 cm` | **Jack P4 (Tampa)** → **Pino Central (`+`)** | **Fusível `F1` (`2A`)** → Entrada **`F1-IN`** | `T1` |
| **`C02`** | `12V_FUS+` | Vermelho | `22 AWG` flexível | `4 cm` | **Fusível `F1` (`2A`)** → Saída **`F1-OUT`** | **Placa Energia** → Nó **`N_12V`** (ânodo `D1` + `R1`) | `T1` |
| **`C03`** | `12V_GND` | Preto | `22 AWG` flexível | `13 cm` | **Jack P4 (Tampa)** → **Anel Externo (`−`)** | **Placa Energia** → Barramento **`GND`** | `T1` |

### Grupo B — Reserva de Emergência (`6× Pilhas AA` empilhado `3×2` — `9.0V`)
| Cód. | Nome do Cabo | Cor | Bitola / Tipo | Comp. | De (Origem → Pino) | Para (Destino → Pino) | Trilha |
| :---: | :--- | :--- | :--- | :---: | :--- | :--- | :---: |
| **`C04`** | `BAT_SW1` | Laranja | `22 AWG` flexível | `8 cm` | **Suporte `6×AA`** → Fio Vermelho (**`+9V`**) | **Chave `KCD1`** → **Terminal 1 (COM)** | `T2` |
| **`C05`** | `BAT_SW2` | Laranja | `22 AWG` flexível | `10 cm` | **Chave `KCD1`** → **Terminal 2 (NO)** | **Placa Energia** → **Ânodo `D2` (`SS34`)** | `T2` |
| **`C06`** | `BAT_GND` | Preto | `22 AWG` flexível | `13 cm` | **Suporte `6×AA`** → Fio Preto (**`−`**) | **Placa Energia** → Barramento **`GND`** | `T2` |

### Grupo C — Saída Regulada `5.00V` para as Placas ESP32
| Cód. | Nome do Cabo | Cor | Bitola / Tipo | Comp. | De (Origem → Pino) | Para (Destino → Pino) | Trilha |
| :---: | :--- | :--- | :--- | :---: | :--- | :--- | :---: |
| **`C07`** | `CYD_5V` | Vermelho | `22 AWG` flexível | `12 cm` | **Placa Energia** → **Borne `5V_OUT`** | **ESP32 CYD 2.8"** → **`P1: VIN (5V)`** | `T5` |
| **`C08`** | `CYD_GND` | Preto | `22 AWG` flexível | `12 cm` | **Placa Energia** → **Borne `GND`** | **ESP32 CYD 2.8"** → **`P1: GND`** | `T5` |
| **`C09`** | `S3_5V` | Vermelho | `22 AWG` flexível | `36 cm` | **Placa Energia** → **Borne `5V_OUT`** | **ESP32-S3-CAM** → **Pino `5V / VIN`** | `T3 → T4` |
| **`C10`** | `S3_GND` | Preto | `22 AWG` flexível | `36 cm` | **Placa Energia** → **Borne `GND`** | **ESP32-S3-CAM** → **Pino `GND`** | `T3 → T4` |

### Grupo D — LED Indicador de Energia da Tomada (`5 mm`, sem firmware)
| Cód. | Nome do Cabo | Cor | Bitola / Tipo | Comp. | De (Origem → Pino) | Para (Destino → Pino) | Trilha |
| :---: | :--- | :--- | :--- | :---: | :--- | :--- | :---: |
| **`C11`** | `LED_12V+` | Verde | `24/26 AWG` | `14 cm` | **Placa Energia** → Saída **`R1` (`1 kΩ`)** | **LED Verde `5 mm`** → **Ânodo (`+`, perna longa)** | `T6` |
| **`C12`** | `LED_GND` | Cinza/Preto | `24/26 AWG` | `14 cm` | **LED Verde `5 mm`** → **Cátodo (`−`, chanfro)** | **Placa Energia** → Barramento **`GND`** | `T6` |

### Grupo E — Barramento `I2C` Compartilhado (`3.3V` — `CYD CN1` → `PN532` + `DS3231`)
> **Como fazer a derivação `Y`:** os 4 fios saem do conector **`CN1`** (`JST 1.25 mm`) da CYD e se dividem em **Y** (solda + termo-retrátil ou mini barra de pinos 4×3) para alimentar e comunicar com o **PN532** (`0x24`) e o **RTC DS3231** (`0x68`) em paralelo. **Mantenha cada ramo com menos de `15 cm`.**

| Cód. | Nome do Cabo | Cor | Bitola / Tipo | Comp. | De (Origem → Pino) | Para (Destino → Pino) | Trilha |
| :---: | :--- | :--- | :--- | :---: | :--- | :--- | :---: |
| **`C13`** | `I2C_3V3_NFC` | Amarelo | `26 AWG` / Dupont | `10 cm` | **CYD `CN1`** → **`3V3`** (via nó `Y`) | **PN532 V3 (NFC)** → **`VCC`** | `T7` |
| **`C14`** | `I2C_GND_NFC` | Marrom | `26 AWG` / Dupont | `10 cm` | **CYD `CN1`** → **`GND`** (via nó `Y`) | **PN532 V3 (NFC)** → **`GND`** | `T7` |
| **`C15`** | `I2C_SDA_NFC` | Azul | `26 AWG` / Dupont | `10 cm` | **CYD `CN1`** → **`IO27`** (via nó `Y`) | **PN532 V3 (NFC)** → **`SDA / TXD`** | `T7` |
| **`C16`** | `I2C_SCL_NFC` | Branco | `26 AWG` / Dupont | `10 cm` | **CYD `CN1`** → **`IO22`** (via nó `Y`) | **PN532 V3 (NFC)** → **`SCL / RXD`** | `T7` |
| **`C17`** | `I2C_3V3_RTC` | Amarelo | `26 AWG` / Dupont | `13 cm` | **CYD `CN1`** → **`3V3`** (via nó `Y`) | **RTC DS3231** → **`VCC`** *(usar **3.3V**!)* | `T7` |
| **`C18`** | `I2C_GND_RTC` | Marrom | `26 AWG` / Dupont | `13 cm` | **CYD `CN1`** → **`GND`** (via nó `Y`) | **RTC DS3231** → **`GND`** | `T7` |
| **`C19`** | `I2C_SDA_RTC` | Azul | `26 AWG` / Dupont | `13 cm` | **CYD `CN1`** → **`IO27`** (via nó `Y`) | **RTC DS3231** → **`SDA`** | `T7` |
| **`C20`** | `I2C_SCL_RTC` | Branco | `26 AWG` / Dupont | `13 cm` | **CYD `CN1`** → **`IO22`** (via nó `Y`) | **RTC DS3231** → **`SCL`** | `T7` |

### Enlace Sem Fio (Sem Cabo de Dados no Mastro!)
| Cód. | Tipo | Origem | Destino | Observação |
| :---: | :--- | :--- | :--- | :--- |
| **`RF01`** | **ESP-NOW (2.4 GHz)** | `ESP32-S3-CAM` | `ESP32 CYD 2.8"` | Envia QR Codes em `~5 ms` com **ACK (`13 bytes`)** mesmo **sem Wi-Fi/roteador** (canal `1` offline + **varredura automática `1, 6, 11, 2..13`** caso não receba ACK). Por isso só sobem **2 fios (`C09` e `C10`)** pelo mastro! |

---

## 3. Ligações Internas da Placa de Energia (`54 × 38 mm` — `P01` a `P07`)

Montar os componentes em uma **placa perfurada (`55 × 40 mm` ou `60 × 40 mm` aparada para `54 × 38 mm`)** presa nos 4 suportes M3 (`48 × 32 mm`, em `X=86..140, Y=100..138`) com **`4× M3×6 mm`**:

| Trilha PCB | De | Para | Polaridade / Atenção |
| :---: | :--- | :--- | :--- |
| **`P01`** | Entrada `C02 (12V_FUS+)` → Nó **`N_12V`** | `R1 (1 kΩ)` + Ânodo de **`D1 (SS34)`** | Lado **sem faixa** do diodo `SS34` é o ânodo (`+`) |
| **`P02`** | Entrada `C05 (BAT_SW2)` | Ânodo de **`D2 (SS34)`** | Lado **sem faixa** do diodo `SS34` |
| **`P03`** | **Cátodo `D1`** + **Cátodo `D2`** (faixa branca!) | Nó comum **`N_OR`** | **Ambos os cátodos (faixas) apontam para `N_OR`!** |
| **`P04`** | Nó **`N_OR`** | `C1 (1000 µF / 16V)` pino **`+`** + **`MP1584EN IN+`** | Faixa com `−` no capacitor vai para `GND` |
| **`P05`** | **`MP1584EN OUT+` (`5.00V`)** | `C2 (470 µF / 16V)` pino **`+`** + `C3 (100 nF)` | Ajustar trimpot para **`5.00V` exatos!** |
| **`P06`** | Saída filtrada **`5.00V`** | **Borne `5V_OUT`** (saídas `C07` e `C09`) | Usar fio/trilha estanhada grossa (`≥ 1.5 mm`) |
| **`P07`** | **Barramento `GND` comum (`0V`)** | `C03`, `C06`, `C12`, `C1−`, `MP1584EN IN−/OUT−`, `C2−`, `C3`, `C08`, `C10` | **Todos os terras devem ser unidos!** |

---

## 4. Detalhes Importantes de Cada Conector / Placa

1. **ESP32-2432S028 (`CYD 2.8"`):**
   - **Atenção à serigrafia!** A ordem física dos pinos nos conectores `JST 1.25 mm` (`P1` e `CN1`) pode variar conforme o lote/fabricante. **Sempre confira o texto impresso atrás da placa** antes de plugar:
     - **`P1` (Energia `5V`):** usar **`VIN` (`5V`)** (`C07`) e **`GND`** (`C08`). Deixar `RX` e `TX` livres.
     - **`CN1` (`I2C`):** usar **`3V3`**, **`GND`**, **`IO27` (`SDA`)** e **`IO22` (`SCL`)** (`TwoWire(1)`).
   - O display TFT e o touch `XPT2046` já são ligados **internamente na PCB** da CYD (não exigem cabos externos).
2. **Leitor NFC `PN532 V3` (placa vermelha):**
   - **Chaves DIP obrigatórias para I2C:** **`CH1 = ON (1)`** e **`CH2 = OFF (0)`**.
   - Endereço I2C fixo: **`0x24`**.
   - **Não passar fios nem parafusos metálicos** diretamente na frente da bobina/antena; passe o chicote `T7` pelos **clips inferiores (`z = 8 mm`)**.
3. **Módulo RTC `DS3231` (`ZS-042`):**
   - Alimentar em **`3.3V`** (`C17`) — **nunca em `5V`** se estiver usando pilha `CR2032` comum (não recarregável), para evitar sobrecarga/estufamento da pilha.
   - Endereço I2C fixo: **`0x68`** (opcional: se desconectado, o firmware inicia normalmente).
4. **Jack `P4` fêmea (`5.5 × 2.1 mm`):**
   - Padrão de fonte `12V`: **Centro Positivo (`+` = `C01`)**, **Externo Negativo (`−` = `C03`)**. Confirme com o multímetro na escala de continuidade antes de soldar!
5. **LED Verde `5 mm`:**
   - **Perna longa = Ânodo (`+` = `C11`)** · **Perna curta / borda chanfrada = Cátodo (`−` = `C12`)**.
   - Com fonte `12V` e `R1 = 1 kΩ`: corrente `≈ (12 − 2.1) / 1000 ≈ 9.9 mA` (brilho ótimo e resistor frio `~0.1W`). Se usar fonte `9V`: `≈ 6.9 mA` (também funciona perfeitamente!).

---

## 5. Ordem Recomendada de Montagem e Teste com Multímetro

> [!CAUTION]
> **Segurança ao gravar firmware (USB-C / micro-USB):** **SEMPRE desconecte a fonte `12V` (Jack P4) e desligue a chave `KCD1` das pilhas** antes de plugar o cabo USB no computador (tanto na CYD quanto na ESP32-S3). Alimentar simultaneamente `5V` pelo Buck `MP1584EN` e pelo USB do PC pode gerar corrente reversa e danificar a porta USB ou o regulador!

1. **Montar e testar a Placa de Energia FORA do gabinete** (sem ligar CYD nem ESP32-S3!):
   - [ ] Conferir **continuidade de `GND`** entre todos os pontos (`P07`).
   - [ ] Conferir polaridade de **`D1`**, **`D2`**, **`C1`** e **`C2`**.
   - [ ] Testar que **não há curto** entre `5V_OUT` e `GND` (resistência > `1 kΩ`).
   - [ ] Ligar a fonte `12V` no Jack P4 → o **LED verde (`C11`/`C12`) deve acender**.
   - [ ] Medir `5V_OUT` com multímetro e girar o trimpot do **`MP1584EN`** até cravar **`5.00V ± 0.05V`**.
   - [ ] Colocar as `6×AA` (`9.0V`), ligar a chave **`KCD1`** e **desligar a tomada**: o LED verde deve **apagar** e `5V_OUT` deve **continuar em `5.00V` estáveis!**
2. **Desligar tomada e chave `KCD1`**, fixar a placa de energia na base (`4× M3×6 mm`), encaixar o `RTC DS3231` e o porta-pilhas `6×AA` (`Y=90..154`, deixando `18 mm` livres atrás para o corpo do Jack P4 e os terminais da `KCD1`).
3. **Passar os cabos pelas trilhas físicas:**
   - [ ] `C01`–`C03` na **`T1`** e `C04`–`C06` na **`T2`** (saindo pelo rasgo `12×7 mm` da baia `6×AA`) → prender com abraçadeira em **`Z3`**.
   - [ ] `C09`–`C10` (`36 cm`) na **`T3`** → prender em **`Z2`** → subir pela **`T4`** (mastro da Peça 03) até a `ESP32-S3-CAM` (`S3_BOX 66×36×26 mm`).
   - [ ] `C17`–`C20` na **`T7`** (saída do `RTC`) → prender em **`Z1`**.
4. **Montar o painel inclinado (`Peça 02`):**
   - [ ] Fixar a **CYD** com **`4× M3×6 mm`** *(⚠️ não usar `M3×10`, sob risco de pressionar/trincar o vidro do touchscreen!)*, encaixar **PN532** (`DIP 1/0`) nas guias (`vão 42.5 mm`) e o **LED verde** no furo `Ø 5.2 mm`.
   - [ ] Passar `C07`/`C08` no clip **`T5`** (`z=7 mm`), `C13`–`C16` nos clips **`T7`** (`z=8 mm`, abaixo da antena) e `C11`/`C12` nos clips **`T6`** (lateral direita).
   - [ ] Parafusar o painel na base (`4× M3×10` + `4× porcas M3` em `X=14/156, Y=104/158`), o braço da câmera nas abas externas (`4× M3×10` + `4× porcas M3` em `X=146/162, Y=28/68`) e a tampa traseira (`4× M3×8`).
5. **Teste final:** ligar tomada → confirmar tela CYD ligada + LED verde aceso + leitura NFC + leitura QR `DEX-0001` via ESP-NOW → desligar tomada com `KCD1` ligada → confirmar que **o totem continua funcionando sem reiniciar!**

---

## 6. Etiquetas Prontas para Copiar/Imprimir nos Fios

```text
[C01 12V_IN+]   [C02 12V_FUS+]  [C03 12V_GND]   [C04 BAT_SW1]   [C05 BAT_SW2]
[C06 BAT_GND]   [C07 CYD_5V]    [C08 CYD_GND]   [C09 S3_5V]     [C10 S3_GND]
[C11 LED_12V+]  [C12 LED_GND]   [C13 3V3_NFC]   [C14 GND_NFC]   [C15 SDA_NFC]
[C16 SCL_NFC]   [C17 3V3_RTC]   [C18 GND_RTC]   [C19 SDA_RTC]   [C20 SCL_RTC]
```
