# Plano de Execução e Análise de Riscos — DEX0199

Este plano transforma o MVP já implementado na branch `dev` em um sistema **estável no mundo real**, preparado para os problemas reais de um laboratório escolar (queda de Wi-Fi, queda de energia, variação de hardware, iluminação e rotina de professores/alunos).

---

## 1. O que Pode Dar Errado (e Como Blindar Antes)

### A. Comunicação entre ESP32-S3 e CYD (ESP-NOW + Wi-Fi)
> [!WARNING]
> **Risco crítico — Descasamento de canal Wi-Fi:** O rádio ESP-NOW só entrega pacotes se a S3 e a CYD estiverem no **mesmo canal**. Se a CYD conectar no Wi-Fi da escola (ex.: canal 6) e a S3 perder o Wi-Fi (caindo para o canal 1), a S3 lerá o QR Code, piscará o LED, mas a CYD não receberá nada.

* **Como resolver de forma inteligente:**
  1. Implementar um **ACK rápido via ESP-NOW** (CYD devolve 1 pacote de confirmação de 8 bytes ao receber o QR).
  2. Se a S3 não receber o ACK no canal atual, ela faz um **varrimento automático** nos canais mais comuns (`1, 6, 11` e depois `1..13` — leva menos de 150 ms) até receber o ACK e trava naquele canal.
  3. **Bônus físico:** colocar um LED verde/vermelho (ou buzzer) na S3 que só dá o "bip de sucesso" quando a CYD confirmar o recebimento.

### B. Rede Escolar (Wi-Fi, Firewall e IP)
* **O que pode dar errado:**
  * Wi-Fi escolar com **portal cativo** (tela de login web) ou **WPA2-Enterprise** impede ESP32 de conectar.
  * **Isolamento de clientes (AP Isolation)** bloqueia a comunicação entre a CYD e um PC na mesma rede.
  * O IP do PC muda por DHCP após reiniciar, quebrando o `SERVER_URL`.
  * Firewall do Windows bloqueia a porta `8000`.
* **Como resolver de forma inteligente:**
  * **Curto prazo (bancada e piloto):** testar primeiro com o **hotspot do celular** ou um roteador simples dedicado ao laboratório (IP fixo reservado por MAC).
  * **Médio prazo (produção):** subir `server/dex_server.py` em uma hospedagem simples com HTTPS (ex.: VPS, Railway ou Render) — o firmware já suporta `https://` em `SERVER_URL`. Assim o sistema independe de IP local e os professores acessam o painel web de qualquer lugar.
  * **Melhoria recomendada no firmware:** adicionar **2 redes Wi-Fi de fallback** em `config.h` (ex.: `1ª: Wi-Fi da escola`, `2ª: Hotspot do celular do professor` para forçar sincronização de emergência).

### C. Hardware, Energia e Montagem Física
* **Queda de tensão (*Brownout*):** ESP32-S3 com câmera + Wi-Fi e CYD com backlight + PN532 têm picos de 400–500 mA. Cabos USB finos ou portas USB fracas causam reinícios aleatórios na hora da leitura.
  * *Solução:* Usar **fontes 5V / 2A** dedicadas e cabos USB curtos de boa qualidade.
* **Barramento I2C (`PN532` + `DS3231` no conector `CN1`):**
  * Conferir chaves DIP do PN532 V3 em modo I2C (`1` e `0`).
  * Alimentar o módulo `DS3231` sempre em **3.3V** com pilha **CR2032 nova** (evita sobrecarga de bateria presente em módulos ZS-042 ligados em 5V).
  * Fazer **1 sincronização online inicial** antes de ir para campo para acertar o relógio interno do RTC.
* **Calibração do Touch da CYD:** Lotes diferentes da CYD podem ter eixos invertidos ou deslocados.
  * *Solução:* Validar os 4 cantos no Serial Monitor antes do piloto e ajustar `TOUCH_MIN_X/MAX_X/MIN_Y/MAX_Y` em `firmware-cyd/config.h`.
* **Queda de energia durante escrita na Flash:**
  * *Solução:* Já usamos escrita atômica (`/fila.tmp` → `/fila.jsonl`) na fila; vale aplicar o mesmo padrão (`/catalogo.tmp` → `/catalogo.json`) para proteger o catálogo local contra corrupção em quedas abruptas de energia.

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

- [ ] **ESP-NOW com ACK + troca automática de canal** (garante comunicação S3 ↔ CYD mesmo se apenas uma das placas perder o Wi-Fi).
- [ ] **Escrita atômica no `/catalogo.json`** (`/catalogo.tmp` → rename) para proteção contra queda de energia.
- [ ] **2ª rede Wi-Fi de fallback** em `config.h` (escola + hotspot de emergência).
- [ ] **Decisão de hospedagem do servidor:** escolher entre PC/Raspberry fixo no laboratório ou deploy na nuvem (`https://`).

### Fase 4 — Acabamento Físico (Mentalidade Maker)
*Objetivo: deixar o hardware à prova de uso diário por alunos.*

- [ ] Montar suporte/caixa para a **CYD + PN532 + DS3231** (deixando a área do leitor NFC marcada com um adesivo "Encoste o Crachá Aqui").
- [ ] Montar o **berço fixo da câmera ESP32-S3** na distância exata de foco validada na Fase 1 (com boa iluminação).
- [ ] Imprimir **10 a 15 etiquetas QR** (`DEX-0001`..`DEX-0015`) com código curto e proteção fosca, colar nos itens do piloto e cadastrar no painel web.

### Fase 5 — Piloto Controlado na Escola (1 Semana)
*Objetivo: validar usabilidade real com baixo risco.*

- [ ] Escolher **1 professor + 1 monitor + 1 turma** durante 1 semana usando apenas os 10–15 itens etiquetados.
- [ ] Observar 3 métricas simples:
  1. Tempo médio de empréstimo/devolução (meta: **< 10 segundos**);
  2. Taxa de sucesso na 1ª tentativa de leitura QR e NFC (meta: **> 95%**);
  3. Eventos sincronizados sem perda após quedas de Wi-Fi (meta: **100%**).
- [ ] Ao fim da semana, revisar a aba **Auditoria & Alertas** e **Feedback** no painel web, ajustar o que incomodou os usuários e então expandir para o laboratório inteiro e fazer merge da `dev` para a `main`.
