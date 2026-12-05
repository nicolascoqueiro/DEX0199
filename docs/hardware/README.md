# Hardware, Energia (Failover Regulado 5.0V) e Projeto 3D — v0.2

> **Nota:** O gabinete e os encaixes descritos abaixo correspondem ao **protótipo revisado (v0.2)** com foco em **baixo custo** e confiabilidade elétrica. Confira as dimensões reais do seu lote de placas com um paquímetro antes de imprimir a versão definitiva.

### Principais evoluções da v0.2
- **Regulador de tensão unificado em `5.00V` (OR-ing antes do Buck):** tanto a tomada (`12V` ou `9V`) quanto as `6× pilhas AA` de emergência passam pelos diodos `SS34` **antes** do conversor `Buck MP1584EN`. Isso elimina o risco de *brownout* no regulador `AMS1117-3.3` das ESP32 (que ocorria com `4×AA` caindo para `~4.2V`).
- **Suporte de caneta stylus (tipo loteria/banco):** coldre tubular (`Ø 10 mm` interno, dreno `Ø 3 mm`) + olhal reforçado (`Ø 5 mm`) na aba esquerda da base para prender a caneta da CYD com cordão espiral/corrente bolinha (`~35 cm`).
- **Melhorias mecânicas de baixo custo:** base com `52 mm` de altura (cabe `6×AA` empilhado `3×2`), baia de energia ampliada (`54 × 38 mm`), recorte frontal de dedo (`32 mm`) no berço QR, `4×` rebaixos p/ pés antiderrapantes (`Ø 14 × 1.5 mm`), `2×` alças p/ abraçadeira nylon (alívio de tensão), LED verde indicador de tomada (`5 mm`, zero firmware), fenda USB-C na caixa da ESP32-S3 e **correção do alinhamento M3 do painel (`Y = 158 mm`)**.

---

## Visualização Final e Planta Baixa 2D (4K)

![Protótipo 3D Montado v0.2](img/totem_3d_montado_v02.png)

- **Planta Baixa 2D em 4K (`3600 × 2250 px`, com cotas e esquemático elétrico):** [planta_baixa_2d.png](img/planta_baixa_2d.png) · [planta_baixa_2d.svg](img/planta_baixa_2d.svg)

---

## 1. Lista Completa de Materiais (BOM — Baixo Custo)

### Eletrônica Principal
| Componente | Função | Referência / Observação |
| :--- | :--- | :--- |
| **ESP32-2432S028 (CYD)** + caneta stylus | Terminal Touch 2.8" + Wi-Fi + ESP-NOW + LittleFS | Driver `ILI9341_2_DRIVER`, touch `XPT2046` |
| **ESP32-S3 com Câmera (OV2640)** | Leitura de QR Codes offline/online | Ex.: ESP32-S3-EYE / Freenove WROOM-CAM / N16R8 |
| **Leitor NFC PN532 V3 (vermelho)** | Leitura de crachás e tags ISO14443A | Chaves DIP em modo **I2C** (`1` e `0`) |
| **Módulo RTC DS3231 + pilha CR2032** | Relógio de precisão offline | Alimentar em **3.3V** para proteger a CR2032 |

### Sistema de Energia (Tomada + Failover Automático + Controlador de Tensão 5.0V)
| Componente | Qtd | Função / Observação |
| :--- | :---: | :--- |
| Fonte de parede **12V / 1.5A ou 2A** (ou **9V / 2A**) | 1 | Plug P4 `5.5×2.1 mm` — mais barata e dá folga de `3V+` sobre as pilhas |
| Jack **P4 fêmea** de painel (`5.5×2.1 mm`) | 1 | Entrada na tampa traseira (`Ø 12 mm`) |
| **Fusível 2A** + porta-fusível *inline* (ou PTC 2A) | 1 | Proteção barata contra curto-circuito na bancada |
| Suporte **6× pilhas AA empilhado (`3×2`)** | 1 | `~58×48×29 mm` (`9.0V` alcalina / `7.2V` NiMH) — cabe na baia `66×60×32 mm` |
| **Controlador Buck DC-DC MP1584EN** (3A) | 1 | Regula tomada **e** pilhas para **`5.00V` exatos** (protege as ESP32) |
| **Diodo Schottky SS34** (ou `1N5822`, ≥ 3A) | 2 | Comutação automática instantânea (OR-ing) e bloqueio reverso |
| **Capacitor eletrolítico `1000 µF / 16V`** | 1 | Entrada do Buck — segura a tensão na troca tomada ↔ pilhas |
| **Capacitor `470 µF / 16V` + cerâmico `100 nF`** | 1+1 | Saída `5.0V` — filtra picos de corrente do Wi-Fi e câmera |
| Chave gangorra **KCD1** (`19.5 × 13 mm`) | 1 | Isola as pilhas quando o totem estiver guardado |
| **LED verde 5 mm + resistor `1 kΩ`** (1/4W) | 1+1 | Aceso = na tomada; apagado com tela ligada = **rodando nas pilhas** |
| Mini placa perfurada `5×4 cm` + borne/pinos | 1 | Organiza diodos, capacitores, Buck e distribuição `5V/GND` |

### Fixação Mecânica e Acessórios de Bancada
- `12×` Parafusos **M3 × 10 mm** (4× CYD, 4× painel frontal na base, 4× braço da câmera na base)
- `4×` Parafusos **M3 × 8 mm** (tampa traseira removível)
- `1×` **Cordão espiral / corrente bolinha / fio nylon (`~35 cm`)** + argolinha (prende a caneta stylus no olhal estilo loteria)
- `4×` **Pés antiderrapantes adesivos** (silicone/EVA `Ø 12–14 mm` — evita escorregar ao tocar na tela)
- `2×` Abraçadeiras de nylon (*enforca-gato* finas, para alívio de tensão dos cabos nas alças internas)
- Fios flexíveis **22 AWG** (energia) e cabos **Jumper/Dupont** curtos (< 15 cm) para o barramento I2C.

---

## 2. Esquema Elétrico v0.2 (Controlador de Tensão 5.0V + Failover + I2C)

### Circuito de Failover Regulado (OR-ing ANTES do Buck `MP1584EN`)

```text
  [Tomada 12V/1.5~2A] ─► [Fusível 2A] ─┬─► [R 1kΩ] ─► [LED Verde 5mm] ─► GND  (indica tomada)
                                       │
                                       └─► [Diodo SS34 (D1)] (~11.6V) ─┐
                                                                       ├─► [Cap 1000µF/16V] ─► [Buck MP1584EN]
  [6× Pilhas AA (9V)] ─► [Chave KCD1] ──► [Diodo SS34 (D2)] (~8.6V) ──┘    (ajustar 5.00V!)          │
                                                                                                      ▼
                                                        [Cap 470µF/16V + 100nF] ──┬──► CYD (5V / VIN)
                                                                                  └──► ESP32-S3 (5V / VIN)
```

**Como funciona na prática:**
1. **Com tomada `12V` (ou `9V`) ligada:** o ramo `D1` entrega `~11.6V`, bem acima dos `~8.6V` das `6×AA`. O diodo `D2` fica **totalmente bloqueado** — **zero corrente** sai das pilhas, e o **LED verde** fica aceso.
2. **Quando a energia da tomada cai:** o LED verde apaga, `D2` assume em nanossegundos, o capacitor de **`1000 µF / 16V`** sustenta a transição e o **Buck `MP1584EN`** continua entregando **`5.00V` estáveis e regulados** para ambas as ESP32 — mesmo quando as pilhas descarregam de `9.0V` até `~6.3V`!
3. **Ajuste obrigatório antes de ligar as placas:** alimente o Buck **sem conectar CYD nem ESP32-S3** e gire o trimpot do `MP1584EN` medindo com multímetro até cravar **`5.00V`** (`±0.05V`).
4. **E se eu já tiver uma fonte `5V / 2A`?** Ela ainda pode ser usada conectando **após** o Buck (via `D1` direto nos `5V`, com `6×AA → Buck ajustado em 4.7V → D2` — preferindo fonte `5.2V/2A`). Porém, o padrão **v0.2 (`12V` ou `9V` antes do Buck)** é muito mais seguro e estável contra *brownout*.

### Barramento I2C Compartilhado (`CYD CN1` → `PN532` + `DS3231`)
| Pino CYD (`CN1`) | PN532 V3 (DIP: `1`/`0`) | DS3231 | Função |
| :--- | :--- | :--- | :--- |
| `3V3` | `VCC` | `VCC` | Alimentação **3.3V** (protege a CR2032 do DS3231) |
| `GND` | `GND` | `GND` | Referência Terra |
| `IO27` | `SDA / TXD` | `SDA` | Dados I2C (`TwoWire(1)`) |
| `IO22` | `SCL / RXD` | `SCL` | Clock I2C (`TwoWire(1)`) |

Pinagem detalhada do display/touch da CYD em [firmware-cyd/README.md](../../firmware-cyd/README.md) e modelos de câmera ESP32-S3 em [firmware-s3/README.md](../../firmware-s3/README.md).

---

## 3. Projeto 3D (Protótipo v0.2)

Os arquivos prontos para fatiar e editar ficam em [hardware/3d/](../../hardware/3d/):
- **Código paramétrico OpenSCAD:** [totem_dex0199.scad](../../hardware/3d/totem_dex0199.scad)
- **Gerador Python de STL + resumo SVG:** [gerar_stl.py](../../hardware/3d/gerar_stl.py)
- **STLs prontos em `hardware/3d/stl/`:**

| Arquivo STL | Peça | Dimensões (X × Y × Z mm) | Observações de Impressão |
| :--- | :--- | :--- | :--- |
| [01_base_e_berco_qr.stl](../../hardware/3d/stl/01_base_e_berco_qr.stl) | Base + Berço QR + Porta-caneta + Baias | `170.0 × 175.0 × 64.0` | Base `52 mm` + colarinho caneta/olhal `12 mm`. Fundo na mesa. |
| [02_painel_frontal_cyd_nfc.stl](../../hardware/3d/stl/02_painel_frontal_cyd_nfc.stl) | Painel inclinado 35° (CYD + NFC + LED) | `164.0 × 70.0 × 77.2` | Janela CYD `60×45 mm`; parede NFC **1.6 mm** PLA puro; furo LED `Ø5.2 mm`. |
| [03_braco_camera_s3.stl](../../hardware/3d/stl/03_braco_camera_s3.stl) | Braço elevado ESP32-S3 | `117.0 × 36.0 × 169.0` | Lente **145 mm** acima do berço QR; fenda USB-C `12×8 mm`. Imprimir deitado. |
| [04_tampa_traseira.stl](../../hardware/3d/stl/04_tampa_traseira.stl) | Tampa traseira removível | `163.0 × 3.0 × 45.0` | Acesso a `6×AA`, `CR2032`, jack P4, chave `KCD1` e ventilação. |
| [totem_completo_montado.stl](../../hardware/3d/stl/totem_completo_montado.stl) | Montagem de referência | `170.0 × 175.0 × 221.0` | Apenas visualização (não imprimir montado). |

### Parâmetros Recomendados de Impressão (Fatiador)
- **Material:** PLA ou PETG (**cor escura e fosca** na base do berço QR para evitar reflexo na câmera).
- **Altura de camada:** `0.20 mm` · **Paredes:** `3` perímetros · **Preenchimento:** `20%` (Gyroid ou Grid).
- **Área mínima de mesa:** `180 × 180 × 180 mm` (cabe em Ender 3 / Bambu Lab A1 Mini / Prusa).

### Checklist de Paquímetro Antes da Impressão Final
1. **Lote da CYD:** conferir se o PCB mede `~86 × 50 mm` e se a área útil do display encaixa em `60 × 45 mm` sem apertar a borda do touch.
2. **Distância focal da ESP32-S3:** testar a câmera em `http://<IP_DA_S3>/` sobre um QR `DEX-0001` entre `120 mm` e `160 mm`; ajuste `CAM_HEIGHT_ABOVE_PAD` se necessário.
3. **Porta-pilhas `6×AA`:** confirmar se o modelo escolhido é o **empilhado `3×2` (`~58 × 48 × 29 mm`)** (ou `4×AA`). Para `6×AA` lado a lado (`~92 × 58 × 16 mm`), ampliar `BAT_W` e deslocar a placa de energia.
4. **Caneta stylus da CYD:** conferir se o diâmetro é `≤ 9 mm` (cabe com folga no coldre `Ø 10 mm`). Prender o cordão espiral (`~35 cm`) no olhal `Ø 5 mm` em `X = 15, Y = 60 mm`.
5. **Multímetro obrigatório:** ajustar o `MP1584EN` para **`5.00V` exatos** antes de conectar as ESP32!
