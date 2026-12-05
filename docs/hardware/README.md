# Hardware, Energia (Failover para Pilhas) e Projeto 3D

> **Nota:** O gabinete e os encaixes descritos abaixo são um **protótipo de teste (v0.1)**. Confira as dimensões exatas do seu lote de placas com um paquímetro antes de imprimir a versão definitiva.

---

## 1. Lista Completa de Materiais (BOM)

### Eletrônica Principal
| Componente | Função | Referência / Observação |
| :--- | :--- | :--- |
| **ESP32-2432S028 (CYD)** | Terminal Touch 2.8" + Wi-Fi + ESP-NOW + LittleFS | Driver `ILI9341_2_DRIVER`, touch `XPT2046` |
| **ESP32-S3 com Câmera** | Leitura de QR Codes offline/online | Ex.: ESP32-S3-EYE / Freenove WROOM-CAM / N16R8 |
| **Leitor NFC PN532 V3 (vermelho)** | Leitura de crachás e tags ISO14443A | Chaves DIP em modo **I2C** (`1` e `0`) |
| **Módulo RTC DS3231 + pilha CR2032** | Relógio de precisão offline | Alimentar em **3.3V** para proteger a CR2032 |

### Sistema de Energia (Tomada + Failover Automático para Pilhas)
| Componente | Quantidade | Função |
| :--- | :--- | :--- |
| Fonte de parede **5V / 2A** (ou 5.2V/2A) | 1 | Alimentação principal da tomada |
| Jack P4 fêmea (5.5×2.1 mm) ou USB-C painel | 1 | Entrada na tampa traseira |
| Suporte para **4 pilhas AA** (ou **6 pilhas AA**) | 1 | Reserva offline (6×AA dura mais antes de cair abaixo de 4.8V) |
| Conversor **Buck DC-DC MP1584EN** | 1 | Regula a tensão das pilhas para **4.5V fixos** |
| **Diodo Schottky SS34** (ou 1N5822, ≥ 3A) | 2 | Impede corrente reversa e faz comutação automática |
| **Capacitor eletrolítico 1000 µF / 16V** | 1 | Segura a tensão na troca tomada ↔ pilhas sem reiniciar as ESP32 |
| Chave gangorra **KCD1** (`19.5 × 13 mm`) | 1 | Isola as pilhas quando o totem estiver guardado |

### Fixação Mecânica
- `12×` Parafusos **M3 × 10 mm** (4× CYD, 4× painel frontal na base, 4× braço da câmera na base)
- `4×` Parafusos **M3 × 8 mm** (tampa traseira removível)
- Fios flexíveis **22 AWG** (energia 5V/GND) e cabos **Jumper/Dupont** curtos (< 15 cm) para o barramento I2C.

---

## 2. Esquema Elétrico (Energia com Failover + Barramento I2C)

### Circuito de Failover: Pilhas Só Entram Quando Falta Tomada

```
  [Tomada 5.0V~5.2V / 2A] ──► [Diodo SS34 (D1)] ──┬──► (~4.8V) ──► [Cap 1000µF] ──┬──► CYD (5V / VIN)
                                                  │                                └──► ESP32-S3 (5V / VIN)
  [4x ou 6x Pilhas AA] ──► [Chave] ──► [Buck MP1584EN ajustado em 4.5V] ──► [Diodo SS34 (D2)] ──┘
                                                                             (~4.2V após diodo)
```

**Como funciona na prática:**
1. **Com tomada ligada:** o ramo D1 entrega ~4.8V no barramento. Como o ramo D2 das pilhas está ajustado em ~4.2V (menor que 4.8V), o diodo D2 fica **reversamente polarizado (bloqueado)** — **zero corrente** sai das pilhas.
2. **Quando a energia da tomada cai:** D2 entra em condução em nanossegundos e o capacitor de **1000 µF** impede queda brusca (*brownout*), mantendo CYD e ESP32-S3 ligadas sem reiniciar.
3. **Ajuste obrigatório antes de ligar:** com as pilhas ligadas no Buck **sem conectar as ESP32**, gire o trimpot do `MP1584EN` medindo no multímetro até cravar **4.5V**. Nunca ligue pilhas novas (6V+) direto no pino 5V!

### Barramento I2C Compartilhado (`CYD CN1` → `PN532` + `DS3231`)
| Pino CYD (`CN1`) | PN532 V3 (DIP: `1`/`0`) | DS3231 | Função |
| :--- | :--- | :--- | :--- |
| `3V3` | `VCC` | `VCC` | Alimentação **3.3V** (protege a CR2032 do DS3231) |
| `GND` | `GND` | `GND` | Referência Terra |
| `IO27` | `SDA / TXD` | `SDA` | Dados I2C (`TwoWire(1)`) |
| `IO22` | `SCL / RXD` | `SCL` | Clock I2C (`TwoWire(1)`) |

Pinagem detalhada do display/touch da CYD em [firmware-cyd/README.md](../../firmware-cyd/README.md) e modelos de câmera ESP32-S3 em [firmware-s3/README.md](../../firmware-s3/README.md).

---

## 3. Projeto 3D (Protótipo de Teste v0.1)

![Desenho Técnico 3D](img/desenho_tecnico_3d.svg)

Os arquivos prontos para fatiar e editar ficam em [hardware/3d/](../../hardware/3d/):
- **Código paramétrico OpenSCAD:** [totem_dex0199.scad](../../hardware/3d/totem_dex0199.scad)
- **Gerador Python de STL + Blueprint:** [gerar_stl.py](../../hardware/3d/gerar_stl.py)
- **STLs prontos em `hardware/3d/stl/`:**

| Arquivo STL | Peça | Dimensões (X × Y × Z mm) | Observações de Impressão |
| :--- | :--- | :--- | :--- |
| [01_base_e_berco_qr.stl](../../hardware/3d/stl/01_base_e_berco_qr.stl) | Base + Berço QR + Baias internas | `170.0 × 175.0 × 49.0` | Imprimir de pé (fundo na mesa). Não precisa suportes internos se usar ponte boa ou suporte só no teto frontal. |
| [02_painel_frontal_cyd_nfc.stl](../../hardware/3d/stl/02_painel_frontal_cyd_nfc.stl) | Painel inclinado 35° (CYD + NFC) | `164.0 × 70.0 × 77.2` | Janela CYD `60×45 mm`; parede frontal NFC com **1.6 mm** de PLA puro (sem metal perto da antena). |
| [03_braco_camera_s3.stl](../../hardware/3d/stl/03_braco_camera_s3.stl) | Braço elevado ESP32-S3 | `117.0 × 36.0 × 169.0` | Posiciona a lente **145 mm** acima do berço QR (`90×90 mm`). Imprimir deitado de lado para zero/mínimo suporte. |
| [04_tampa_traseira.stl](../../hardware/3d/stl/04_tampa_traseira.stl) | Tampa traseira removível | `163.0 × 3.0 × 39.0` | Imprimir deitada. Acesso às pilhas, CR2032, jack 5V e chave KCD1. |
| [totem_completo_montado.stl](../../hardware/3d/stl/totem_completo_montado.stl) | Montagem de referência | `170.0 × 175.0 × 215.0` | Apenas visualização (não imprimir montado). |

### Parâmetros Recomendados de Impressão (Fatiador)
- **Material:** PLA ou PETG (preferir cor **escura e fosca** na base do berço QR para evitar reflexo na câmera).
- **Altura de camada:** `0.20 mm` · **Paredes:** `3` perímetros · **Preenchimento:** `20%` (Gyroid ou Grid).
- **Área mínima de mesa:** `180 × 180 × 180 mm` (cabe com folga em Ender 3 / Bambu Lab A1 Mini / Prusa).

### Checklist de Paquímetro Antes da Impressão Final
1. **Lote da CYD:** conferir se a largura/altura externa é `86 × 50 mm` e se a área útil da tela encaixa na janela `60 × 45 mm` sem pressionar a borda do touch.
2. **Distância focal da ESP32-S3:** antes de imprimir o braço definitivo, testar a câmera em `http://<IP_DA_S3>/` segurando sobre um QR `DEX-0001` entre `120 mm` e `160 mm`; se o seu módulo focar melhor em outra altura, ajuste `CAM_HEIGHT_ABOVE_PAD` / `CAM_H` em `totem_dex0199.scad` ou `gerar_stl.py` e rode `python hardware/3d/gerar_stl.py`.
3. **Suporte de pilhas:** confirmar se o seu porta-pilhas `4×AA` ou `6×AA` cabe na baia `66 × 60 × 18 mm` (para `6×AA`, ampliar `BAT_D` / `BASE_D`).
