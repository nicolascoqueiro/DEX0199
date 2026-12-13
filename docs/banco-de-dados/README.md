# Banco de Dados (SQLite — Schema v3)

O banco de dados do DEX0199 é organizado em scripts modulares em [database/schema/](../../database/schema/), aplicados e **migrados automaticamente** (`schema_version` 1/2 → 3) pelo módulo [server/db.py](../../server/db.py) na inicialização, sempre em modo `WAL`, `PRAGMA foreign_keys = ON`, `PRAGMA synchronous = NORMAL` e `PRAGMA busy_timeout = 5000`.

## Princípios de Design v3 (Enxuto + Integridade Forte + 18 Escolas do DF)
- **Sem crachá para alunos:** operadores do terminal continuam restritos a `docente`, `monitor` e `admin`, com campo opcional `turma_beneficiario` em `emprestimo_aberto` e `registro`.
- **Sem regras que travam a aula:** o feedback pós-aula passou a ser **opcional por padrão** (`feedback_obrigatorio = '0'`), nunca impedindo o docente de encerrar a aula na troca de turma.
- **Integridade transacional e forense:** tabela `registro` protegida por triggers de imutabilidade (`BEFORE UPDATE`/`BEFORE DELETE`), reconhecimento append-only de alertas (`auditoria_reconhecimento`), quarentena explícita para conflitos de sync (`sync_quarentena`), e isolamento multi-escola por `escola_id`.
- **Tabelas mortas removidas:** `permissao`, `sync_estado` e `sync_fila` foram removidas para manter o esquema enxuto.

## Ordem de Carga (`database/schema/`)
- `01_config.sql` — configurações chave-valor e tabela `escola` (suporte às 18 escolas do DF).
- `02_dominio.sql` — `item_tipo` (com `permite_casa`, `COLLATE NOCASE` e `CHECK` contra strings vazias), `item_fisico` e `usuario`.
- `03_experiencia.sql` — `experiencia` (aulas) e `experiencia_docente`.
- `04_sessao_auth.sql` — `sessao` (com `expira_absoluta_em`), `autorizacao_sessao`, `admin_conta` (contas nominativas com hash `scrypt` e escopo por `escola_id` ou superadmin `NULL`) e `admin_sessao` (cookies `HttpOnly`).
- `05_inventario.sql` — `inventario_sessao` (conferências).
- `06_ocorrencias.sql` — `ocorrencia` (`danificado`, `perdido`, `encontrado`, `furto`, `outro`).
- `07_pesquisa_feedback.sql` — `pesquisa`, `pesquisa_opcao` e `feedback` (opcional).
- `08_registro.sql` — `registro` (log imutável com `recebido_em`, `turma_beneficiario` e tipo `'baixa_ocorrencia'` separado de `'devolucao'`).
- `09_emprestimo_aberto.sql` — `emprestimo_aberto` (impede `modalidade = 'casa'` vinculada a `experiencia_id` e inclui `turma_beneficiario`).
- `10_movimentacao_quantidade.sql` — movimentações de estoque por quantidade (incluindo `ajuste_inventario`).
- `11_auditoria_sync.sql` — `auditoria` (com `recebido_em`, `escola_id`, `admin_id`), `auditoria_reconhecimento` (append-only), `sync_evento_aplicado` (idempotência atômica) e `sync_quarentena`.
- `12_dispositivos.sql` — `dispositivo` (com `escola_id` e `api_key_hash` opcional) e `leitura` (isolada por `escola_id`).
- `20_trg_emprestimo.sql` — disponibilidade, aula aberta, `permite_casa`, contadores de aula e **imutabilidade de `registro`**.
- `21_trg_alerta_sem_autorizacao.sql` — alerta de monitor sem autorização propagando `relogio_confiavel` e `escola_id`.
- `22_trg_encerramento_experiencia.sql` — valida decisão de encerramento (feedback opcional) e bloqueia reabertura de aula `cancelada`/`encerrada`.
- `23_trg_movimentacao_quantidade.sql` — valida `controla_quantidade = 1`, `permite_casa` e atualiza saldo.
- `24_trg_ocorrencias.sql` — valida perdas abertas antes de `'encontrado'` (abatimento FIFO transacional em `servicos.py`) e impede ressuscitar itens `removido`/`removido_pendente`.
- `25_trg_sanidade_temporal.sql` — bloqueia datas futuras `> +1 dia` **sempre** (mesmo se `relogio_confiavel = 0`) e aceita janela offline confiável de até `-365 dias`.
- `30_indices.sql` e `40_views.sql` — índices compostos e views (`v_inventario_conferencia`, `v_historico`, `v_pendencias_experiencia`, `v_emprestimos_abertos`).
- `90_dados_iniciais.sql` — escola padrão, configurações (`schema_version = '3'`, `devolucao_expressa = '1'`, `feedback_obrigatorio = '0'`, `bloquear_casa_atrasado = '1'`), usuário técnico `PAINEL-WEB` e pesquisa opcional.

## Diagramas Originais de Referência
Os diagramas originais da modelagem conceitual foram preservados em [img/](img/):
- [esquema_geral_tabelas.png](img/esquema_geral_tabelas.png)
- [esquema_db.png](img/esquema_db.png)
- [diagrama_de_estados.png](img/diagrama_de_estados.png)
- [fluxo_itens.png](img/fluxo_itens.png)
