# Hardware, Energia (Failover Regulado 5.0V) e Projeto 3D — v0.3

> **Nota:** O gabinete e os encaixes descritos abaixo correspondem ao **protótipo revisado `v0.3`** após auditoria geométrica multi-agente ([docs/analise-consenso.md](../analise-consenso.md)), com **trilhas físicas de cabos (`T1`–`T7`)**, gravações 3D, foco em **baixo custo** e confiabilidade elétrica. Confira as dimensões reais do seu lote de placas com um paquímetro antes da impressão definitiva.

> [!CAUTION]
> **Segurança ao gravar firmware (USB-C / micro-USB):** **SEMPRE desconecte a fonte `12V` (Jack P4) e desligue a chave `KCD1` das pilhas** antes de plugar o cabo USB no computador (tanto na CYD quanto na ESP32-S3). Alimentar simultaneamente pelo Buck `5.00V` e pela USB do PC pode causar corrente reversa e danificar a placa ou a porta USB!

### Principais evoluções da `v0.3`
- **Trilhas físicas e guia completo de cabos:** 7 canaletas modeladas no 3D (**`T1` a `T7`**), corredor central **`8 mm`** (`PWR` em `X=86..140`, `RTC` em `X=86..130`), rasgo de saída **`12×7 mm`** na baia `6×AA`, `3×` alças *zip-tie* (`Z1`–`Z3` com folga `5.4×3.8 mm`), `5×` clips internos no painel inclinado e **gravações 3D** em relevo/baixo-relevo.
- **Revisão mecânica completa (`P6`):**
  - Baia **`6×AA`** reposicionada em **`Y = 90..154 mm`** (guia `H = 9 mm`), liberando **`18 mm` atrás** para o corpo do Jack P4 e os terminais da chave `KCD1` (mantendo `BASE_D = 175 mm` para mesa `180³`);
  - Alojamento **`S3_BOX`** ampliado para **`66 × 36 × 26 mm` ext. (`60 × 30 × 23 mm` int.)** + `LENS_OFFSET_X = 0.0` paramétrico (comporta Freenove/N16R8 e XIAO);
  - Flange do braço com **abas externas acessíveis (`Y = 24..72 mm`, M3 em `X=146/162, Y=28/68`)** fora do mastro oco;
  - Torres M3 da CYD ancoradas no fundo do rebaixo (`Y = 1.8 mm`, `h = 6.2 mm` — **usar `M3×6 mm`** para não trincar o vidro do touch!), guias `PN532` com vão **`42.5 mm`**, clip `T5` livre do corte `-35°` (`z = 7.0, d = 6.0, h = 4.5 mm`), folga `0.5 mm` no painel (`Y = 96.5`), torres da tampa recuadas (`Y = 166..172 mm`) e furos coaxiais;
  - Moldura superior sólida sob os 4 parafusos M3 do painel (`X=14/156, Y=104/158`; abertura `130×46 mm`).
- **Regulador de tensão unificado em `5.00V` (OR-ing antes do Buck):** `12V/9V` e `6×AA` passam pelos diodos `SS34` **antes** do `Buck MP1584EN`, eliminando *brownout* no `AMS1117-3.3` das ESP32.
- **Suporte de caneta stylus (tipo loteria/banco):** coldre tubular (`Ø 10 mm` int., dreno `Ø 3 mm`) + olhal (`Ø 5 mm`) na aba esquerda para cordão espiral/corrente bolinha (`~35 cm`).

---

## Visualização Conceitual, Planta 2D e Mapa de Cabos (4K)

![Render conceitual ilustrativo do totem montado (v0.2)](img/totem_3d_montado_v02.png)
*Figura 1 — Render conceitual ilustrativo (`v0.2`). Para medidas exatas e revisões da `v0.3` (`S3_BOX 66×36×26 mm`, abas M3 externas, baia `6×AA` em `Y=90..154` e trilhas `T1`–`T7`), use as pranchas técnicas 4K e os arquivos STL abaixo.*

- **Guia Completo de Cabos, Trilhas 3D e Conexões (`C01`–`C20`):** [cabos_e_conexoes.md](cabos_e_conexoes.md)
- **Mapa 4K de Cabos e Trilhas (`3600 × 2520 px`):** [mapa_cabos_e_trilhas_2d.png](img/mapa_cabos_e_trilhas_2d.png) · [mapa_cabos_e_trilhas_2d.svg](img/mapa_cabos_e_trilhas_2d.svg)
- **Planta Baixa 2D em 4K (`3600 × 2580 px`, com cotas e esquemático elétrico):** [planta_baixa_2d.png](img/planta_baixa_2d.png) · [planta_baixa_2d.svg](img/planta_baixa_2d.svg)

---

## 1. Lista Completa de Materiais (BOM — Baixo Custo)

### Eletrônica Principal
| Componente | Função | Referência / Observação |
| :--- | :--- | :--- |
| **ESP32-2432S028 (CYD)** + caneta stylus | Terminal Touch 2.8" + Wi-Fi + ESP-NOW + LittleFS | Driver `ILI9341_2_DRIVER`, touch `XPT2046` |
| **ESP32-S3 com Câmera (OV2640)** | Leitura de QR Codes offline/online | Ex.: Freenove WROOM-CAM / ESP32-S3-EYE / N16R8 / XIAO |
| **Leitor NFC PN532 V3 (vermelho)** | Leitura de crachás e tags ISO14443A | Chaves DIP em modo **I2C** (`1` e `0`) |
| **Módulo RTC DS3231 + pilha CR2032** | Relógio de precisão offline | Alimentar em **3.3V** para proteger a CR2032 |

### Sistema de Energia (Tomada + Failover Automático + Controlador de Tensão 5.00V)
| Componente | Qtd | Função / Observação |
| :--- | :---: | :--- |
| Fonte de parede **12V / 1.5A ou 2A** (ou **9V / 2A**) | 1 | Plug P4 `5.5×2.1 mm` — dá folga de `3V+` sobre as pilhas |
| Jack **P4 fêmea** de painel (`5.5×2.1 mm`) | 1 | Entrada na tampa traseira (`Ø 12 mm`, centro `+`) |
| **Fusível 2A** + porta-fusível *inline* (ou PTC 2A) | 1 | Proteção barata contra curto-circuito na bancada |
| Suporte **6× pilhas AA empilhado (`3×2`)** | 1 | `~58×48×29 mm` (`9.0V` alcalina / `7.2V` NiMH) — cabe na baia `66×60×32 mm` |
| **Controlador Buck DC-DC MP1584EN** (3A) | 1 | Regula tomada **e** pilhas para **`5.00V` exatos** |
| **Diodo Schottky SS34** (ou `1N5822`, ≥ 3A) | 2 | Comutação automática instantânea (OR-ing) e bloqueio reverso |
| **Capacitor eletrolítico `1000 µF / 16V`** | 1 | Entrada do Buck — segura a tensão na troca tomada ↔ pilhas |
| **Capacitor `470 µF / 16V` + cerâmico `100 nF`** | 1+1 | Saída `5.0V` — filtra picos de corrente do Wi-Fi e câmera |
| Chave gangorra **KCD1** (`19.5 × 13 mm`) | 1 | Isola as pilhas quando o totem estiver guardado |
| **LED verde 5 mm + resistor `1 kΩ`** (1/4W) | 1+1 | Aceso = na tomada; apagado com tela ligada = **rodando nas pilhas** |
| Placa perfurada **`55×40 mm` ou `60×40 mm`** + borne | 1 | Aparar para **`54 × 38 mm`** (furos M3 `48 × 32 mm`) |

### Fixação Mecânica e Acessórios de Bancada
- **`8×` Parafusos `M3 × 6 mm`** (`4×` **CYD** — *não usar `M3×10`, sob risco de trincar o touchscreen!* — + `4×` placa de energia)
- **`8×` Parafusos `M3 × 10 mm`** (`4×` painel frontal na base + `4×` braço da câmera nas abas externas)
- **`8×` Porcas `M3`** (`4×` painel frontal + `4×` braço da câmera)
- **`4×` Parafusos `M3 × 8 mm`** (tampa traseira removível)
- **`1×` Cordão espiral / corrente bolinha / fio nylon (`~35 cm`)** + argolinha (prende a caneta stylus no olhal estilo loteria)
- **`4×` Pés antiderrapantes adesivos** (silicone/EVA `Ø 12–14 mm`)
- **`3×` Abraçadeiras de nylon** (*zip-tie* finas `2.5–3.6 mm`, para os pontos `Z1`, `Z2`, `Z3`)
- Fios flexíveis **`22 AWG`** (energia) e **`24/26 AWG` / Dupont** curtos (`< 15 cm`) para LED e barramento I2C.

---

## 2. Esquema Elétrico v0.3 (Controlador de Tensão 5.00V + Failover + I2C)

```text
  [Tomada 12V/1.5~2A] ─► [Fusível 2A] ─┬─► [R 1kΩ] ─► [LED Verde 5mm] ─► GND  (indica tomada)
                                       │
                                       └─► [Diodo SS34 (D1)] (~11.6V) ─┐
                                                                       ├─► [Cap 1000µF/16V] ─► [Buck MP1584EN]
  [6× Pilhas AA (9V)] ─► [Chave KCD1] ──► [Diodo SS34 (D2)] (~8.6V) ──┘    (ajustar 5.00V!)          │
                                                                                                      ▼
                                                        [Cap 470µF/16V + 100nF] ──┬──► CYD (P1: VIN 5V)
                                                                                  └──► ESP32-S3 (5V / VIN)
```

**Como funciona na prática:**
1. **Com tomada `12V` (ou `9V`) ligada:** `D1` entrega `~11.6V`, bloqueando totalmente `D2` (`~8.6V`) — **zero consumo das pilhas** e **LED verde aceso**.
2. **Queda de energia:** LED verde apaga, `D2` assume em nanossegundos, `1000 µF / 16V` sustenta a troca e o **`MP1584EN`** mantém **`5.00V` estáveis** enquanto as pilhas vão de `9.0V` até `~6.3V`.
3. **Ajuste obrigatório antes de ligar as placas:** alimente o Buck **sem CYD nem ESP32-S3** e ajuste o trimpot até **`5.00V ± 0.05V`** no multímetro.
4. **Compatibilidade com fonte `5V / 2A`:** se já possuir fonte `5.2V/2A`, ligue `D1` após o Buck (com `6×AA → Buck 4.7V → D2`). O padrão **`v0.3` (`12V/9V` antes do Buck)** é muito mais seguro contra *brownout*.

### Barramento I2C Compartilhado (`CYD CN1` → `PN532` + `DS3231`)
| Pino CYD (`CN1`) | PN532 V3 (DIP: `1`/`0`) | DS3231 | Função |
| :--- | :--- | :--- | :--- |
| `3V3` | `VCC` | `VCC` (**3.3V!**) | Alimentação **3.3V** (protege a `CR2032` do DS3231) |
| `GND` | `GND` | `GND` | Referência Terra |
| `IO27` | `SDA / TXD` | `SDA` | Dados I2C (`TwoWire(1)`) |
| `IO22` | `SCL / RXD` | `SCL` | Clock I2C (`TwoWire(1)`) |

---

## 3. Projeto 3D (Protótipo v0.3)

Arquivos prontos em [hardware/3d/](../../hardware/3d/):
- **OpenSCAD paramétrico (com gravações de texto e trilhas):** [totem_dex0199.scad](../../hardware/3d/totem_dex0199.scad)
- **Gerador Python de STL (stdlib, sem dependências):** [gerar_stl.py](../../hardware/3d/gerar_stl.py)
- **STLs binários prontos em `hardware/3d/stl/`:**

| Arquivo STL | Peça | Dimensões (X × Y × Z mm) | Triângulos | Observações de Impressão |
| :--- | :--- | :---: | :---: | :--- |
| [01_base_e_berco_qr.stl](../../hardware/3d/stl/01_base_e_berco_qr.stl) | Base + Berço QR + Caneta + Trilhas | `170.0 × 175.0 × 64.0` | `1104` | Base `52 mm` + colarinho `12 mm` + `6×AA` em `Y=90..154` (`18 mm` atrás) + passa-cabo `10×10` + `Z1–Z3`. Fundo na mesa. |
| [02_painel_frontal_cyd_nfc.stl](../../hardware/3d/stl/02_painel_frontal_cyd_nfc.stl) | Painel inclinado 35° + Clips `T5/T6/T7` | `164.0 × 69.5 × 65.3` | `394` | Recortado em `Z ≥ 55`; janela CYD `60×45`; NFC `1.6 mm` (vão `42.5`); LED `Ø5.2`; **usar `M3×6` na CYD**. |
| [03_braco_camera_s3.stl](../../hardware/3d/stl/03_braco_camera_s3.stl) | Braço elevado ESP32-S3 + Trilha `T4` | `127.0 × 48.0 × 171.0` | `276` | Caixa `66×36×26` (`60×30×23` int.); abas M3 externas `Y=24..72`; foco `145 mm`; fenda USB-C `12×8`. Imprimir deitado. |
| [04_tampa_traseira.stl](../../hardware/3d/stl/04_tampa_traseira.stl) | Tampa traseira removível | `163.0 × 3.0 × 45.0` | `168` | Jack P4 `Ø12`, chave `KCD1` `19.5×13.0`, `5×` ventilação `4×24 mm` e furos M3 coaxiais (`4.5/158.5`, `4.5/40.5`). |
| [totem_completo_montado.stl](../../hardware/3d/stl/totem_completo_montado.stl) | Montagem de referência | `170.0 × 175.0 × 223.0` | `1942` | Apenas visualização (não imprimir montado). |

### Parâmetros Recomendados de Impressão (Fatiador)
- **Material:** PLA ou PETG (**cor escura e fosca** na base do berço QR para evitar reflexo na câmera).
- **Altura de camada:** `0.20 mm` · **Paredes:** `3` perímetros · **Preenchimento:** `20%` (Gyroid ou Grid).
- **Área mínima de mesa:** `180 × 180 × 180 mm` (cabe em Ender 3 / Bambu Lab A1 Mini / Prusa).

### Checklist de Paquímetro Antes da Impressão Final
1. **Lote da CYD:** conferir se o PCB cabe em `88 × 52 mm` (`M3: 80 × 44 mm`) e se o display alinha com `60 × 45 mm`. Usar **`4× M3×6 mm`**.
2. **Distância focal e lente da ESP32-S3:** testar em `http://<IP_DA_S3>/` sobre um QR `DEX-0001` entre `120` e `160 mm`; ajustar `CAM_HEIGHT_ABOVE_PAD` e `LENS_OFFSET_X` em `totem_dex0199.scad` se necessário.
3. **Porta-pilhas `6×AA`:** confirmar formato **empilhado `3×2` (`~58 × 48 × 29 mm`)** (também aceita `4×AA`).
4. **Caneta stylus:** conferir diâmetro `≤ 9 mm` (coldre `Ø 10 mm`) e prender o cordão espiral (`~35 cm`) no olhal `Ø 5 mm` (`X=15, Y=60`).
5. **Multímetro obrigatório:** cravar **`5.00V ± 0.05V`** no `MP1584EN` antes de conectar as placas!
