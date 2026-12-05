# Servidor Central e Painel Web (`DEX0199` — v2.1.0)

Servidor HTTP multithread (`ThreadingHTTPServer`) + banco SQLite (`schema_version = 3`, 19 tabelas) que integra o Terminal Kiosk (`ESP32 CYD`), a Estação Óptica (`ESP32-S3`) e o painel web de administração.

**Sem dependências externas:** roda com qualquer instalação padrão do **Python 3.8+**, tanto em rede local escolar (`http://`) quanto em hospedagem na nuvem atrás de proxy reverso `https://` (ex.: VPS, Railway, Render).

## Como Executar

```bash
# Iniciar normalmente (cria o banco na primeira execução com dados de demonstração)
python server/dex_server.py

# Recriar o banco do zero (apaga dados anteriores e recarrega demo.sql)
python server/dex_server.py --reset

# Criar banco limpo sem dados de demonstração
python server/dex_server.py --reset --sem-demo

# Especificar host, porta ou caminho do arquivo SQLite
python server/dex_server.py --host 0.0.0.0 --porta 8000 --db ./meu_lab.db
```

### Onde o arquivo `.db` é salvo?
- **Windows:** `%LOCALAPPDATA%\DEX0199\dex0199.db` *(fora do OneDrive, evitando corrupção do SQLite WAL)*.
- **Linux / macOS:** `server/dados/dex0199.db`.
- **Backup consistente:** clique em **Baixar Backup (.db)** no painel web (`GET /backup.db`, usa SQLite Backup API).

## Configuração (`server/config.json` e variáveis `DEX_*`)

Qualquer chave abaixo pode ser sobrescrita por variável de ambiente `DEX_<CHAVE>` (ideal para deploy em nuvem/container):

| Chave (`config.json`) | Variável de Ambiente | Padrão | Descrição |
| :--- | :--- | :--- | :--- |
| `host` | `DEX_HOST` | `0.0.0.0` | Interface de rede (`0.0.0.0` aceita conexões das ESP32). |
| `porta` | `DEX_PORTA` | `8000` | Porta HTTP (`Handler.timeout = 15 s`). |
| `api_key` | `DEX_API_KEY` | `dex0199-chave-local` | Chave exigida no cabeçalho `X-Api-Key` *(não aceita `?key=` nem chave vazia)*. |
| `admin_usuario` | `DEX_ADMIN_USUARIO` | `admin` | Usuário do painel web (HTTP Basic). |
| `admin_senha` | `DEX_ADMIN_SENHA` | `admin` | Senha do painel web *(trocar em produção!)*. |
| `db` | `DEX_DB` | `""` | Caminho opcional do SQLite (vazio = local padrão). |

## Testes Automatizados

```bash
python server/test_server.py
```

Executa **8 testes de integração** contra um servidor real em porta efêmera com banco SQLite temporário (independente de proxy HTTP do sistema), cobrindo:
1. `GET /api/ping`, Basic Auth, rejeição de `?key=`, `404` nas 18 rotas legadas `/api/kiosk/*` e schema `v3` (19 tabelas);
2. `POST /api/camera/leitura` (debounce `2 s`, `GET /api/kiosk/leitura` e `apenas_log: true`);
3. Fluxo completo de aula + `bancada` + `casa` (não bloqueia encerramento da aula) + feedback obrigatório via `POST /api/sync/lote`;
4. Monitor sem autorização em `casa` (conflito) e `bancada` com `relogio_confiavel = 0` (trigger `21_` + alerta), além de rejeição de `usuario_tag` vazia/desconhecida como `sync_conflito`;
5. Estoque por quantidade (`DEX-CX-JUMP`), cadastro NFC, ocorrência + resolução e conferência de inventário;
6. Remoção durante empréstimo (`removido_pendente`), bloqueio de 2ª remoção (`409`), devolução finalizando `removido` e `trg_encontro_parcial` (abate apenas a perda aberta mais antiga);
7. Arquivos estáticos (`/`, `/static/style.css`, `/static/app.js`) e `/backup.db` (cabeçalho SQLite válido);
8. `GET /api/sync/snapshot`, ordenação cronológica fora de ordem, tolerância a item não-dict, idempotência por UUID e classificação do dispositivo como `kiosk`.

## Rotas da API (v2.1)

> [!NOTE]
> As **18 rotas legadas `v1` `/api/kiosk/*`** (modo online-only com `X-Sessao`) foram aposentadas no consenso multi-agente ([docs/analise-consenso.md](../docs/analise-consenso.md)). Toda operação do terminal é sincronizada em lote via `/api/sync/lote`.

### Pública (sem autenticação)
- `GET /api/ping` — status do servidor (`versao`, `hora`, `epoch`, `tz_offset_s`).

### Dispositivos & Sincronização Offline (`X-Api-Key` + `X-Dispositivo`)
- `POST /api/dispositivos/heartbeat` — registra dispositivo (`kiosk` ou `camera`, timeout online `60 s`) e telemetria (`info`, incluindo `pendentes`).
- `GET /api/sync/snapshot` — retorna catálogo compacto (`usuarios`, `tipos`, `itens`, `aulas`, `autorizacoes`, `ttl_sessao_min`, `ttl_aut_h`, `prazo_casa_dias`, `epoch`, `tz_offset_s`).
- `POST /api/sync/lote` — recebe `{dispositivo, eventos:[...]}`, ordena cronologicamente, executa cada evento + `sync_evento_aplicado` atomicamente (`SAVEPOINT`) e audita conflitos (`sync_conflito`). Operações aceitas: `aula_iniciar`, `aula_autorizar`, `aula_encerrar`, `cadastrar`, `movimentar`, `ocorrencia`, `conferencia_iniciar`, `conferencia_ler`, `conferencia_encerrar`.
- `POST /api/camera/leitura` — registra QR lido pela `ESP32-S3`. Aceita `"apenas_log": true` (grava `consumida=1` só para o painel quando o ACK `ESP-NOW` já foi confirmado) ou `false` (fallback HTTP).
- `GET /api/kiosk/leitura` — consome a leitura QR pendente mais recente (janela `15 s`), usada pelo simulador web e fallback HTTP.

### Painel Web Administrativo (HTTP Basic Auth — 25 rotas + estáticos/backup)
- **Estáticos & Backup:** `GET /`, `GET /static/*`, `GET /backup.db`
- **Resumo:** `GET /api/admin/resumo`
- **Usuários:** `GET /api/admin/usuarios`, `POST /api/admin/usuarios`, `PUT /api/admin/usuarios/{id}`
- **Tipos & Estoque:** `GET /api/admin/tipos`, `POST /api/admin/tipos`, `PUT /api/admin/tipos/{id}`
- **Itens Físicos:** `GET /api/admin/itens` (`estado`, `tipo_id`, `busca`), `POST /api/admin/itens`, `PUT /api/admin/itens/{id}`, `DELETE /api/admin/itens/{id}`, `POST /api/admin/itens/{id}/devolver`
- **Empréstimos:** `GET /api/admin/emprestimos`
- **Aulas:** `GET /api/admin/aulas`, `POST /api/admin/aulas/{id}/cancelar`
- **Ocorrências:** `GET /api/admin/ocorrencias` (`abertas=1`), `POST /api/admin/ocorrencias/{id}/resolver`
- **Histórico:** `GET /api/admin/historico` (`limite`, `tipo`, `busca`)
- **Conferências:** `GET /api/admin/conferencias`, `GET /api/admin/conferencias/{id}/faltantes`
- **Auditoria & Alertas:** `GET /api/admin/auditoria` (`alertas=1`), `POST /api/admin/auditoria/{id}/reconhecer`
- **Configuração & Simulador:** `GET /api/admin/config`, `PUT /api/admin/config`, `POST /api/admin/leitura`
