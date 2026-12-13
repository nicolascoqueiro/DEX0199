# Plano de Execução e Implantação — DEX0199 (15 Escolas Públicas do DF + UnB)

Este plano consolida o roteiro prático de montagem, validação e implantação do **DEX0199 v2.0** utilizando exclusivamente as placas do laboratório da UnB + itens essenciais de baixo custo, pronto para entrar em operação antes do início das aulas no Distrito Federal.

---

## 1. Riscos Críticos Já Blindados na Arquitetura v2.0

| Risco Anterior (v0.1/v1) | Como foi Eliminado na v2.0 |
| :--- | :--- |
| **Câmera HTTP aberta na rede escolar (LGPD/ECA)** | Wi-Fi da ESP32-S3 **100% desligado** em operação; SoftAP isolado `DEX-CAM-CAL` só abre segurando `BOOT` 3 s e desliga em 5 min. |
| **Split-brain de canal Wi-Fi / ESP-NOW + crosstalk multi-totem** | Substituído por **link UART 1-fio** (`S3 TX → CYD P3 IO35`, `115200 bps` com checksum XOR). Zero rádio na S3, zero interferência entre bancadas! |
| **Conflito `VSPI` na CYD + logout instantâneo `millis()`** | `#define USE_HSPI_PORT` adicionado em `User_Setup.h` e comparação segura com `millis()` fresco em `loop()`. |
| **Failover `4×AA + MP1584EN + 2×SS34` (brownout) + `CR2032` no `ZS-042`** | Substituído por **fonte USB-C `5 V / 3 A` INMETRO + PTC 2 A + TVS `SMBJ5.0A` + Cap `470 µF`** (e Mini-UPS 5 V pronto opcional); remoção obrigatória de `R4` (200 Ω) no `ZS-042`; `PN532` alimentado em `5 V` (fora do LDO da CYD). |
| **Recompilar firmware para cada escola da rede** | **1 binário universal** para a S3 e **1 binário universal** para a CYD com **Portal Cativo (`DEX0199-SETUP`)** salvando tudo em NVS + calibração de touch na tela + `partitions.csv` dual-OTA. |
| **Filas de 12–29 min por aula (sem crachá para aluno)** | **Devolução Expressa (<1,5 s sem login)** na tela inicial, remoção do `delay(1200)` no login, troca rápida de crachá, **feedback pós-aula opcional** e campo opcional `turma_beneficiario`. |
| **Desgaste de Flash LittleFS + corrupção em queda de energia** | `ETag`/`304 Not Modified` (corta >99% das escritas em idle), streaming snapshot → `/catalogo.tmp`, recovery `.tmp`, quarentena anti-*poison-pill* e UUID v4 por TRNG (`esp_fill_random`). |
| **Colisões, peças flutuando e desfoque no 3D v0.1** | Redesign **v2.0 em 7 peças planas (0% suportes, mesa `180×180 mm`, ~291 g)** com `0` colisões, `0` arestas non-manifold, furos M3 com erro `0,000 mm` e óptica `VGA @ 175 mm` lendo QRs de `20–30 mm` (`≥ 3,36 px/mód`). |

---

## 2. Roteiro de Execução até Fevereiro (5 Marcos)

```mermaid
flowchart LR
    M1["Marco 1: Impressao e Bancada (3-4 dias)"] --> M2["Marco 2: Teste de Fogo Offline+Sync (2 dias)"]
    M2 --> M3["Marco 3: Piloto 1 Escola UnB/DF (1 semana)"]
    M3 --> M4["Marco 4: Producao Lote 15 Escolas + UnB (2-3 sem)"]
    M4 --> M5["Marco 5: Rollout DF e Operacao (Fevereiro)"]
```

### Marco 1 — Validação do Protótipo #1 na Bancada da UnB (3–4 dias)
- [ ] **Software:** Rodar `python -B -W error server/test_server.py` (confirmar 16/16 OK) e `python -B hardware/3d/validar_3d.py` (confirmar 100% PASS).
- [ ] **Eletrônica Segura:** Remover o resistor **`R4` (200 Ω)** do módulo `DS3231 ZS-042` (medir `0,00 V` no suporte da CR2032); validar no multímetro `SDA/SCL ≤ 3,4 V` no `PN532` em `5 V` com DIP `1/0`; conferir pinagem `CN1`/`P3`/`P1` da CYD.
- [ ] **Impressão 3D v2.0:** Imprimir as 7 peças em `hardware/3d/stl/` (PETG ou PLA escuro fosco na base, `0,20 mm`, 3 perímetros, 20% infill, **0% suportes** exceto suporte tree interno na Peça 02 — ~291 g total) e montar com parafusos/porcas M3 comuns + lastro `500 g` + pés de silicone.
- [ ] **Gravação & Calibração:**
  1. Gravar `firmware-s3` (PSRAM `OPI PSRAM`); segurar `BOOT` 3 s → conectar no Wi-Fi `DEX-CAM-CAL` → `http://192.168.4.1/` → focar lente em um QR `25×25 mm` no berço → reiniciar (Wi-Fi desliga).
  2. Gravar `firmware-cyd` (com `User_Setup.h` contendo `USE_HSPI_PORT` e `partitions.csv`); abrir **`CFG`** na tela → calibrar os 4 cantos do touch e configurar Wi-Fi/`SERVER_URL`/`API_KEY`/`escola_id` pelo Portal Cativo `DEX0199-SETUP`.

### Marco 2 — Teste de Fogo Offline + Confiabilidade (2 dias)
- [ ] Confirmar no Painel Web (`http://localhost:8000/`, trocar a senha padrão `admin` no 1º acesso!) que a CYD está **online** e reportando **`Câmera S3: OK`**, **`NFC: OK`** e **`RTC: OK`**.
- [ ] Desligar o Wi-Fi → testar: login de professor → abrir aula → emprestar 3 itens (QR `25 mm` + NFC + caixa por quantidade) → **cortar a energia da tomada e religar** → confirmar `PEND:N` preservado → testar **Devolução Expressa** na tela inicial → encerrar aula pulando feedback.
- [ ] Religar o Wi-Fi → confirmar drenagem automática de `PEND:0`, `304 Not Modified` nos snapshots seguintes e histórico exato no painel.

### Marco 3 — Piloto Controlado em 1 Laboratório (1 semana)
- [ ] Imprimir 15–20 etiquetas QR **`25×25 mm` ou `30×30 mm`** direto pelo botão **Etiquetas QR** do Painel Web em papel **BOPP/Poliéster fosco** (ou laminado fosco) + tags NFC anti-metal para ferramentas metálicas.
- [ ] Acompanhar 3 métricas reais: tempo médio de retirada/devolução (**meta < 5 s** na Devolução Expressa), taxa de leitura QR na 1ª tentativa (**meta > 95%**), e zero perda de eventos em quedas de Wi-Fi/energia.

### Marco 4 — Linha de Montagem Enxuta para as 15 Escolas Públicas do DF + UnB (2–3 semanas)
- [ ] Conferir as **15 escolas + UnB** (já pré-cadastradas pelo Schema v4) e criar contas de coordenadores na aba **Escolas/Admins** do servidor central (ou implantar 1 Mini PC/Raspberry Pi Linux com `systemd` + backup 3-2-1 automático por escola, conforme disponibilidade de rede HTTPS).
- [ ] Padronizar checklist de bancada por unidade (QA/QC em 10 min/totem): remoção `R4` do `ZS-042`, conferência `SDA/SCL ≤ 3,4 V`, gravação do binário único S3 + binário único CYD, teste de foco `DEX-CAM-CAL`, teste de bip `GPIO26` e teste de sync na escola destino via Portal Cativo.
- [ ] Preparar **2 unidades sobressalentes (~10%)** para troca rápida (*swap*) sem parar nenhum laboratório durante o semestre.

### Marco 5 — Entrega nas Escolas e Rotina Operacional (Fevereiro)
- [ ] Fixar cada totem na bancada (pés de silicone + ancoragem opcional pelas 2 orelhas laterais da `05_tampa_inferior`) em altura ergonômica acessível (`0,80–0,95 m`).
- [ ] Colar cartão visual de 3 passos ao lado do totem (*1. Devolução rápida: passe o item direto na câmera | 2. Retirada: encoste crachá do Professor/Monitor → Empréstimo → passe o item*).
- [ ] Entregar crachás NFC apenas a docentes e monitores autorizados; orientar revisão semanal da aba **Quarentena Sync** e **Alertas**.
