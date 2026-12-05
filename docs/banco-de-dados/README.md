# Banco de Dados (SQLite — `schema_version = 3`)

O banco de dados do DEX0199 é composto por scripts SQL modulares em [database/schema/](../../database/schema/), aplicados automaticamente por [server/db.py](../../server/db.py) na primeira execução (com suporte a `--reset` e `--sem-demo` em `server/dex_server.py`).

- **PRAGMAs ativos por conexão:** `journal_mode = WAL`, `foreign_keys = ON`, `synchronous = NORMAL`, `busy_timeout = 5000`.
- **Datas e fuso horário:** armazenadas no formato `YYYY-MM-DD HH:MM:SS` em **horário local** (`datetime('now','localtime')` / fuso do servidor, sincronizado com o RTC `DS3231` via `epoch` + `tz_offset_s`).
- **Transações:** `transacao(conn)` suporta aninhamento via `SAVEPOINT` (cada evento do lote `POST /api/sync/lote` é aplicado atomicamente junto com `sync_evento_aplicado`).

## Resumo do Esquema v3 (19 Tabelas · 11 Índices · 4 Views)

| Script | Tabelas / Objetos | Papel Principal |
| :--- | :--- | :--- |
| `01_config.sql` | `config`, `escola` | Parâmetros chave-valor (`schema_version = '3'`, `escola_id`, `ttl_sessao_minutos`, `ttl_autorizacao_horas`, `prazo_casa_dias`, `ultima_sync`) e identificação da escola. |
| `02_dominio.sql` | `item_tipo`, `item_fisico`, `usuario` | Tipos de item (individual ou por quantidade), unidades físicas (estados `disponivel`, `emprestado`, `manutencao`, `perdido`, `removido_pendente`, `removido`) e operadores (`docente`, `monitor`, `admin`). |
| `03_experiencia.sql` | `experiencia` | Aulas / experiências pedagógicas (`aberta`, `encerrada`, `cancelada`), contador `qntd_itens_abertos` e decisão de encerramento. |
| `04_sessao_auth.sql` | `autorizacao_sessao` | Autorizações temporárias de monitores concedidas por docentes/admins (TTL configurável). |
| `05_inventario.sql` | `inventario_sessao` | Sessões de conferência de inventário (`total_esperado`, `total_lido`, `status`). |
| `06_ocorrencias.sql` | `ocorrencia` | Ocorrências (`danificado`, `perdido`, `encontrado`, `furto`, `outro`) e resolução parcial/total. |
| `07_pesquisa_feedback.sql` | `pesquisa`, `pesquisa_opcao`, `feedback` | Pesquisa de humor obrigatória (`1` a `5`) vinculada ao encerramento de aula. |
| `08_registro.sql` | `registro` | Log unificado e imutável de todos os eventos (com `relogio_confiavel` `0`/`1`). |
| `09_emprestimo_aberto.sql` | `emprestimo_aberto` | Empréstimos individuais ativos (`bancada` vinculado à `experiencia`; `casa` desvinculado, com `prazo_devolucao`). |
| `10_movimentacao_quantidade.sql` | `movimentacao_quantidade` | Entradas e saídas de caixas controladas por quantidade. |
| `11_auditoria_sync.sql` | `auditoria`, `sync_evento_aplicado` | Trilha de auditoria/alertas (`alerta_central`) e controle de idempotência por `uuid` da sincronização offline. |
| `12_dispositivos.sql` | `dispositivo`, `leitura` | Heartbeats das ESP32 (`kiosk`/`camera`) e fila/log de leituras QR (`consumida`, `consumida_em`). |
| `30_indices.sql` | 11 índices | Aceleração de buscas por tags, QR, registros, empréstimos, ocorrências, auditoria e fila de leituras. |
| `40_views.sql` | 4 views | `v_inventario_conferencia`, `v_historico`, `v_pendencias_experiencia`, `v_emprestimos_abertos`. |
| `90_dados_iniciais.sql` | Seeds obrigatórios | Escola padrão, 6 chaves em `config`, usuário técnico do painel (`__PAINEL__`) e pesquisa de humor (`1`–`5`). |

### Triggers de Integridade (`20_` a `25_`)
- `20_trg_emprestimo.sql` — valida disponibilidade ao emprestar, atualiza `item_fisico.estado` e `experiencia.qntd_itens_abertos`, e bloqueia transição direta para `removido` enquanto houver empréstimo aberto.
- `21_trg_alerta_sem_autorizacao.sql` — gera alerta automático `emprestimo_sem_autorizacao` em `auditoria` quando um monitor realiza `bancada` sem autorização (propagando `NEW.relogio_confiavel` para funcionar offline).
- `22_trg_encerramento_experiencia.sql` — garante integridade no encerramento da aula (decisão de pendências e feedback obrigatório).
- `23_trg_movimentacao_quantidade.sql` — valida e atualiza `item_tipo.qntd_disponivel` automaticamente.
- `24_trg_ocorrencias.sql` — valida `encontrado` e empréstimo fechado; atualiza estado sem ressuscitar item `removido`; resolve perdas individuais e, em `trg_encontro_parcial`, abate **apenas a perda aberta mais antiga** (populando `resolvida_por` e `resolucao`).
- `25_trg_sanidade_temporal.sql` — impede datas absurdas quando `relogio_confiavel = 1`.

### Dados de Demonstração (`database/seeds/demo.sql`)
Aplicados apenas na criação inicial do banco (omitidos com `--sem-demo`; recriáveis com `--reset`):
- **Usuários:** `Prof. Responsavel` (`4D:87:4E:07`, `docente`) e `Monitor Lab` (`C0:3E:35:5C`, `monitor`).
- **Itens individuais (5):** `DEX-0001` (`Arduino Uno #1`), `DEX-0002` (`Arduino Uno #2`), `DEX-0003` (`ESP32 DevKit #1`), `DEX-0004` (`Protoboard 830 pts #1`), `DEX-0005` (`Multimetro #1`).
- **Tipos por quantidade (2):** `DEX-CX-JUMP` (`200/200`) e `DEX-CX-RES` (`500/500`).

### Mudanças da Revisão `v2 → v3` (Consenso Multi-Agente)
Removidas na auditoria técnica ([docs/analise-consenso.md](../analise-consenso.md)):
- **5 tabelas aposentadas/mortas:** `permissao`, `experiencia_docente`, `sessao`, `sync_estado`, `sync_fila`.
- **Colunas mortas removidas:** `escola.sincronizado_em`, `autorizacao_sessao.sem_autorizacao`, `pesquisa.experiencia_id`, `feedback.enviado`, `movimentacao_quantidade.observacao`, `auditoria.enviado_syslog`.
- **5 índices removidos** (`idx_sessao_usuario`, `idx_auditoria_enviado`, `idx_sync_fila_pendente`, `idx_registro_experiencia`, `idx_registro_item`) e **2 chaves de `config`** (`ultima_sync_ntp`, `janela_relogio_horas`).

> [!NOTE]
> Se você já tiver um arquivo `.db` antigo (`schema_version < 3`), o servidor exibirá um aviso no boot. Recrie o banco com `python server/dex_server.py --reset` (faça backup antes via `/backup.db` se quiser preservar registros).

## Diagramas Históricos de Referência

> [!WARNING]
> **Diagramas obsoletos (preservados para histórico acadêmico):** as imagens abaixo retratam a modelagem inicial (`v1`, antes da arquitetura offline-first e do enxugamento para o `schema_version = 3` com 19 tabelas). Para a estrutura vigente, consulte os scripts em [database/schema/](../../database/schema/) e [docs/uml/README.md](../uml/README.md).

- [esquema_geral_tabelas.png](img/esquema_geral_tabelas.png)
- [esquema_db.png](img/esquema_db.png)
- [diagrama_de_estados.png](img/diagrama_de_estados.png)
- [fluxo_itens.png](img/fluxo_itens.png)
