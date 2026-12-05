# Plano de Execução e Análise de Riscos — DEX0199

Este plano transforma o MVP já implementado na branch `dev` em um sistema **estável no mundo real**, preparado para os problemas reais de um laboratório escolar (queda de Wi-Fi, queda de energia, variação de hardware, iluminação e rotina de professores/alunos).

---

## 1. O que Pode Dar Errado (e Como Blindar Antes)

### A. Comunicação entre ESP32-S3 e CYD (ESP-NOW + Wi-Fi)
> [!WARNING]
> **Risco crítico — Descasamento de canal Wi-Fi:** O rádio ESP-NOW só entrega pacotes se a S3 e a CYD estiverem no **mesmo canal**. Se a CYD conectar no Wi-Fi da escola (ex.: canal 6) e a S3 perder o Wi-Fi (caindo para o canal 1), a S3 lerá o QR Code, piscará o LED, mas a CYD não receberá nada.

* **Como foi resolvido (implementado em `dex_espnow.h` e `firmware-s3`):**
  1. **ACK rápido via ESP-NOW:** a CYD devolve 1 pacote de confirmação (`DexAckPacket`, **13 bytes**) ao receber o QR (`magic`, `keyHash`, `seq`, `channel`).
  2. **Varredura automática de canal:** se a S3 não receber o ACK no canal atual (`120 ms` de espera inicial), e estiver sem Wi-Fi, ela varre os canais `1, 6, 11` e depois `2..13` (`70 ms` por canal — `~840 ms` no pior caso) até receber o ACK e trava naquele canal.
  3. **Feedback físico:** o LED de status na S3 pisca `2×` quando há entrega confirmada (ACK ESP-NOW ou fallback HTTP) e `4×` quando ambos falham.
  4. **Deduplicação S3 → Servidor (`apenas_log`):** quando o ESP-NOW recebe ACK, a S3 envia `"apenas_log": true` em `POST /api/camera/leitura`, mantendo o log no painel web sem reenfileirar o QR para o polling da CYD.

### B. Rede Escolar (Wi-Fi, Firewall e IP)
* **O que pode dar errado:**
  * Wi-Fi escolar com **portal cativo** (tela de login web) ou **WPA2-Enterprise** impede ESP32 de conectar.
  * **Isolamento de clientes (AP Isolation)** bloqueia a comunicação entre a CYD e um PC na mesma rede.
  * O IP do PC muda por DHCP após reiniciar, quebrando o `SERVER_URL`.
  * Firewall do Windows bloqueia a porta `8000`.
* **Como resolver de forma inteligente:**
  * **Curto prazo (bancada e piloto):** testar primeiro com o **hotspot do celular** ou um roteador simples dedicado ao laboratório (IP fixo reservado por MAC).
  * **Médio prazo (produção):** subir `server/dex_server.py` em uma hospedagem simples com HTTPS (ex.: VPS, Railway ou Render) — o firmware já suporta `https://` em `SERVER_URL`. Assim o sistema independe de IP local e os professores acessam o painel web de qualquer lugar.
  * **2 redes Wi-Fi de fallback (implementado):** `WIFI_SSID` / `WIFI_PASS` (escola) e `WIFI_SSID_2` / `WIFI_PASS_2` (hotspot do celular para sincronização de emergência) já estão disponíveis em `config.h` de ambos os firmwares.

### C. Hardware, Energia e Montagem Física
* **Queda de tensão (*Brownout*) e failover de emergência:** ESP32-S3 com câmera + Wi-Fi e CYD com backlight + PN532 têm picos de 400–500 mA. Cabos finos ou pilhas sem regulação causam reinícios aleatórios na leitura.
  * *Solução (hardware v0.3):* Arquitetura de baixo custo **`Fonte 12V/2A + 6×AA (3×2) → 2× Diodo Schottky SS34 (OR-ing) → Regulador Buck MP1584EN (5.00V)`** com fusível `2A`, capacitores `1000 µF` (entrada) + `470 µF / 100 nF` (saída) e LED verde `5 mm` indicador de tomada. Ver [docs/hardware/README.md](hardware/README.md), [docs/hardware/cabos_e_conexoes.md](hardware/cabos_e_conexoes.md) e [hardware/3d/](../hardware/3d/).
  * *Segurança:* **nunca** conectar o cabo USB-C na CYD ou na ESP32-S3 enquanto a fonte `12V` estiver ligada ou a chave `KCD1` das pilhas estiver em `ON`.
* **Barramento I2C (`PN532` + `DS3231` no conector `CN1`):**
  * Conferir chaves DIP do PN532 V3 em modo I2C (`1` e `0`).
  * Alimentar o módulo `DS3231` sempre em **3.3V** com pilha **CR2032 nova** (evita sobrecarga de bateria presente em módulos ZS-042 ligados em 5V).
  * Fazer **1 sincronização online inicial** antes de ir para campo para acertar o relógio interno do RTC.
* **Calibração do Touch da CYD:** Lotes diferentes da CYD podem ter eixos invertidos ou deslocados.
  * *Solução:* Validar os 4 cantos no Serial Monitor antes do piloto e ajustar `TOUCH_MIN_X/MAX_X/MIN_Y/MAX_Y` em `firmware-cyd/config.h`.
* **Queda de energia durante escrita na Flash:**
  * *Solução (implementada):* escrita atômica via arquivo temporário (`LittleFS.rename` com fallback e recuperação automática de `.tmp` no boot) para `/meta.json`, `/catalogo.json` e `/fila.jsonl`, além de descarte seguro de linhas JSON corrompidas (*poison pill*).

### D. Leitura de QR Code no Dia a Dia (Ergonomia)
* **O que pode dar errado:** Lente fora de foco, reflexo de lâmpada fluorescente em etiqueta plastificada brilhante, ou QR Code denso demais (URL longa).
* **Como resolver de forma inteligente:**
  * **Gabarito físico ("berço de leitura"):** fazer em MDF/impressão 3D no próprio Lab Maker um suporte fixo segurando a ESP32-S3 a uma distância fixa (~12–18 cm) apontada para uma base fosca onde o aluno apenas encosta o item. Elimina tremedeira e erro de foco.
  * **Códigos curtos:** manter o padrão `DEX-0001` (8 caracteres = QR versão 1, módulos grandes, leitura em < 50 ms mesmo em baixa luz).
  * **Acabamento fosco:** proteger a etiqueta impressa com fita fosca (nunca fita brilhante sob luz forte).

### E. Fator Humano (Adoção no Laboratório)
* **O que pode dar errado:** Se emprestar 1 kit levar 30 segundos, ninguém usa na correria da troca de aula.
* **Como resolver de forma inteligente:**
  * Colar um **cartão de 3 passos** ao lado do Kiosk (*1. Encoste o crachá → 2. Toque em Empréstimo → 3. Passe o item na câmera*).
  * Criar um **kit-piloto** com 10 itens etiquetados antes de cadastrar o laboratório inteiro.

---

## 2. Plano de Execução em 5 Fases

```mermaid
flowchart LR
    F1["Fase 1\nBancada Isolada\n(1-2 dias)"] --> F2["Fase 2\nIntegração Offline\n+ Sync (1-2 dias)"]
    F2 --> F3["Fase 3\nEndurecimento\n(2-3 dias)"]
    F3 --> F4["Fase 4\nGabinete & Etiquetas\n(2-3 dias)"]
    F4 --> F5["Fase 5\nPiloto na Escola\n(1 semana)"]
```

### Fase 1 — Validação Isolada na Bancada
*Objetivo: provar que cada peça funciona sozinha antes de juntar tudo.*

- [ ] **Servidor:** Rodar `python server/dex_server.py --reset`, abrir `http://localhost:8000/` (`admin`/`admin`) e confirmar os 5 itens demo e os 2 crachás cadastrados.
- [ ] **ESP32-S3:** Gravar `firmware-s3` (`PSRAM: OPI PSRAM` + `Huge APP`), abrir `http://<IP_DA_S3>/`, ajustar foco/distância usando um QR impresso com `DEX-0001` e confirmar `lidos > 0` e tempo de decode < 150 ms.
- [ ] **CYD:** Copiar `User_Setup.h` para `TFT_eSPI`, gravar `firmware-cyd` (`Huge APP`), confirmar no Serial Monitor: `LittleFS OK`, `NFC PN532 OK`, `RTC DS3231 detectado` e `ESP-NOW Receptor ativo`.
- [ ] **Touch & Crachás:** Aproximar seu crachá NFC (se aparecer "não autorizado", copiar o UID exibido na tela e cadastrar em **Usuários** no painel web).

### Fase 2 — Teste de Fogo: Offline + ESP-NOW + Sincronização
*Objetivo: simular exatamente o cenário escolar sem Wi-Fi.*

- [ ] **Teste Online:** Com servidor rodando e Wi-Fi ligado, tocar em **SINCRONIZAR** na CYD → confirmar `ONLINE` e catálogo atualizado.
- [ ] **Corte de Wi-Fi:** Desligar o roteador (ou o servidor) → CYD muda para `OFFLINE`.
- [ ] **Operação 100% Offline:**
  1. Passar crachá do Professor na CYD → entrar no menu;
  2. Abrir uma **AULA**;
  3. Ir em **EMPRESTIMO → BANCADA** e passar `DEX-0001` na câmera da ESP32-S3 → confirmar que a CYD recebe via ESP-NOW em < 1 s e mostra `EMPRESTADO`;
  4. Conferir que o contador `PEND:N` no topo subiu;
  5. **Desligar e religar a CYD da tomada** → confirmar que `PEND:N` continua salvo na `LittleFS`!
- [ ] **Volta do Wi-Fi:** Religar o roteador/servidor → aguardar até 15 s (ou tocar em **SINCRONIZAR**) → confirmar `PEND:0` na CYD e conferir no Painel Web se a aula, o empréstimo e o horário do RTC apareceram exatamente na ordem certa em **Histórico**.

### Fase 3 — Endurecimento Técnico (Melhorias de Alta Alavancagem)
*Objetivo: eliminar os 3 pontos mais frágeis antes do piloto.*

- [x] **ESP-NOW com ACK + troca automática de canal** (`DexAckPacket` 13 bytes + varredura `1, 6, 11, 2..13`, implementado em `dex_espnow.h`, `firmware-cyd` e `firmware-s3`).
- [x] **Escrita atômica no `/catalogo.json`**, `/meta.json` e `/fila.jsonl` (com recuperação automática de `.tmp` no boot e proteção contra linha JSON corrompida em `local_store.h`).
- [x] **2ª rede Wi-Fi de fallback** em `config.h` (`WIFI_SSID_2` / `WIFI_PASS_2` em ambos os firmwares).
- [x] **Saneamento técnico e consenso multi-agente** (ver [docs/analise-consenso.md](analise-consenso.md): schema v3 com 19 tabelas, remoção das 18 rotas legadas `/api/kiosk/*`, `apenas_log` na câmera, correção do underflow de sessão na CYD e revisão 3D v0.3).
- [ ] **Decisão de hospedagem do servidor:** escolher entre PC/Raspberry fixo no laboratório ou deploy na nuvem (`https://`).

### Fase 4 — Acabamento Físico (Mentalidade Maker)
*Objetivo: deixar o hardware à prova de uso diário por alunos.*

- [ ] Imprimir e montar o **totem 3D modular v0.3** em [hardware/3d/](../hardware/3d/) (`01_base`, `02_frontal`, `03_braco`, `04_tampa`) seguindo [docs/hardware/README.md](hardware/README.md) e [docs/hardware/cabos_e_conexoes.md](hardware/cabos_e_conexoes.md) (já inclui berço QR `90×90 mm`, foco fixo `145 mm`, porta-caneta estilo loteria e trilhas `T1`–`T7`).
- [ ] Colar adesivo "Encoste o Crachá Aqui" na área NFC (`PN532`, parede `1.6 mm` sem metal) e fixar o cordão espiral (`~35 cm`) na caneta stylus da CYD.
- [ ] Imprimir **10 a 15 etiquetas QR** (`DEX-0001`..`DEX-0015`) com código curto e proteção fosca, colar nos itens do piloto e cadastrar no painel web.

### Fase 5 — Piloto Controlado na Escola (1 Semana)
*Objetivo: validar usabilidade real com baixo risco.*

- [ ] Escolher **1 professor + 1 monitor + 1 turma** durante 1 semana usando apenas os 10–15 itens etiquetados.
- [ ] Observar 3 métricas simples:
  1. Tempo médio de empréstimo/devolução (meta: **< 10 segundos**);
  2. Taxa de sucesso na 1ª tentativa de leitura QR e NFC (meta: **> 95%**);
  3. Eventos sincronizados sem perda após quedas de Wi-Fi (meta: **100%**).
- [ ] Ao fim da semana, revisar a aba **Auditoria & Alertas** e **Feedback** no painel web, ajustar o que incomodou os usuários e então expandir para o laboratório inteiro e fazer merge da `dev` para a `main`.
