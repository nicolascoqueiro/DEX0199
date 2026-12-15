# Casos de Uso Cobertos pelo Sistema

> Diagramas UML de casos de uso: [uml/](uml/README.md)

| Caso de Uso | Onde Executar | Regra Principal |
| :--- | :--- | :--- |
| Autenticação por crachá NFC | Kiosk (CYD) | Sessão com TTL deslizante; crachás inativos ou desconhecidos são bloqueados e registrados em auditoria. |
| Devolução Expressa | Kiosk (CYD) + Câmera S3 | Devolução direta na tela inicial (`< 1,5 s`, sem autenticação prévia) quando habilitada por configuração (`devolucao_expressa = '1'`). |
| Iniciar / Encerrar Aula (Experiência) | Kiosk (CYD) | Restrito a docente/admin; o encerramento exige decisão sobre pendências; feedback pós-aula (`1` a `5`) é opcional por padrão (`feedback_obrigatorio = '0'`). |
| Autorizar Monitor | Kiosk (CYD) | Docente aproxima o crachá do monitor para liberar empréstimos `CASA` durante `ttl_autorizacao_horas`. |
| Empréstimo / Devolução Individual | Kiosk + Câmera S3 | Leitura NFC ou QR alterna automaticamente entre retirada e devolução. Monitor sem autorização em `BANCADA` gera alerta automático em auditoria. |
| Empréstimo / Devolução por Quantidade | Kiosk + Câmera S3 | Ao ler a etiqueta da caixa, o Kiosk abre o seletor de quantidade e atualiza o saldo por meio de triggers SQLite. |
| Cadastro de Itens e Usuários | Kiosk + Painel Web | Itens individuais podem ser cadastrados diretamente no Kiosk (por tipo) ou pelo Painel Web. |
| Registro e Resolução de Ocorrências | Kiosk + Painel Web | Kiosk registra `danificado`, `perdido`, `encontrado` ou `furto`; Painel Web retorna o item ao estoque ou efetua baixa patrimonial. |
| Conferência de Inventário | Kiosk + Painel Web | Kiosk registra itens presentes; ao encerrar a sessão, faltantes são consolidados e listados no Painel Web. |
