# Casos de Uso Cobertos no MVP (Offline-First)

> Todos os fluxos de bancada abaixo funcionam **100% offline** no Terminal Kiosk (`CYD` + `LittleFS` + `ESP-NOW` com a câmera `ESP32-S3`) e são sincronizados automaticamente em lotes (`POST /api/sync/lote`) assim que há Wi-Fi.
>
> - Diagramas PlantUML de casos de uso: [uml/](uml/README.md)
> - Diagramas de sequência e ciclo de estados: [../uml/](../uml/README.md)

| Caso de Uso | Onde Executar | Regra Principal |
| :--- | :--- | :--- |
| Autenticação por crachá NFC | Kiosk (CYD — `LittleFS`) | Valida localmente no cache `/catalogo.json` com TTL deslizante (`ttl_sessao_minutos`); crachás desconhecidos exibem o UID na tela para cadastro no painel. |
| Iniciar / Encerrar Aula (Experiência) | Kiosk (CYD) | Apenas `docente`/`admin`; encerramento exige decisão sobre pendências (`bancada`) e feedback obrigatório (`1` a `5`). Empréstimos `casa` não bloqueiam o encerramento. |
| Autorizar Monitor | Kiosk (CYD) | Professor aproxima o crachá do monitor para liberar empréstimos `CASA` (individuais e por quantidade) por `ttl_autorizacao_horas`. |
| Empréstimo / Devolução Individual | Kiosk + Câmera S3 (`ESP-NOW`) | Leitura NFC ou QR alterna automaticamente entre emprestar e devolver (incluindo devolução de `removido_pendente` → `removido`). Monitor sem autorização em `BANCADA` gera alerta automático na auditoria. |
| Empréstimo / Devolução por Quantidade | Kiosk + Câmera S3 (`ESP-NOW`) | Ao ler a etiqueta da caixa (`DEX-CX-JUMP`, `DEX-CX-RES`), o Kiosk abre o seletor numérico (`-5/-1/+1/+5`) e o servidor atualiza o estoque via trigger. |
| Cadastro de Usuários (Crachás) | **Somente Painel Web** | Apenas administradores cadastram/editam/desativam docentes, monitores e admins; o Kiosk recebe a lista via `GET /api/sync/snapshot`. |
| Cadastro de Itens Individuais | Kiosk + Painel Web | Itens individuais podem ser cadastrados por tipo no Kiosk (enfileirado para sync) ou diretamente no Painel Web. Tipos são gerenciados no Painel Web. |
| Registro e Resolução de Ocorrências | Kiosk + Painel Web | Kiosk registra `danificado`, `perdido`, `encontrado` ou `furto` via NFC/QR; Painel Web retorna ao estoque ou dá baixa definitiva. |
| Conferência de Inventário | Kiosk + Painel Web | Kiosk lê itens presentes (sessão local em RAM durante a leitura); ao encerrar e sincronizar, faltantes são listados no Painel Web. |
| Auditoria, Backup e Simulador QR | Painel Web | Reconhecimento de alertas (`emprestimo_sem_autorizacao`, `sync_conflito`), download consistente de `/backup.db` e envio simulado de QR para `GET /api/kiosk/leitura`. |
