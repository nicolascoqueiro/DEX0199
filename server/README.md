# Servidor Local e Painel Web (DEX0199)

Servidor HTTP e banco SQLite local que integra o Terminal Kiosk (`ESP32 CYD`), a Estação Óptica (`ESP32-S3`) e o painel web administrativo, projetado para operação local em laboratório escolar e preparado para isolamento multi-escola na Rede Mais Ciência (DF).

**Zero dependências externas:** executa integralmente com a biblioteca padrão do **Python 3.8+**.

## Execução

```bash
# Iniciar normalmente (cria o banco na primeira execução com dados de demonstração)
python server/dex_server.py

# Recriar o banco do zero (remove dados anteriores)
python server/dex_server.py --reset

# Criar banco de produção sem dados de demonstração, carregando o catálogo do Kit GE1
python server/dex_server.py --reset --sem-demo --kit-ge1

# Especificar porta ou caminho customizado do arquivo SQLite
python server/dex_server.py --porta 8000 --db ./meu_lab.db
```

### Armazenamento do Banco `.db` e Backups Automáticos

No Windows, o banco é armazenado por padrão em `%LOCALAPPDATA%\DEX0199\dex0199.db` (fora de diretórios sincronizados como OneDrive) para prevenir corrupção por sincronização em nuvem. Em Linux/macOS, utiliza `server/dados/dex0199.db`. O servidor realiza backups rotativos diários em `backups/` (retenção padrão de 7 dias) e disponibiliza exportação sob demanda em **Baixar Backup (.db)** no painel web.

## Configuração (`server/config.json`)

Copie [config.example.json](config.example.json) para `server/config.json` ao configurar uma instância dedicada.

| Chave | Padrão | Descrição |
| :--- | :--- | :--- |
| `host` | `0.0.0.0` | Interface de escuta (`0.0.0.0` aceita conexões das placas ESP32 na rede local). |
| `porta` | `8000` | Porta HTTP (ou HTTPS quando `tls_cert`/`tls_key` estiverem definidos). |
| `api_key` | `dex0199-chave-local` | Chave enviada pelos dispositivos no cabeçalho `X-Api-Key`. |
| `admin_usuario` | `admin` | Usuário administrador inicial (armazenado com `scrypt` em `admin_conta`). |
| `admin_senha` | `admin` | Senha inicial (alterar obrigatoriamente no primeiro acesso pelo painel web). |
| `db` | `""` | Caminho opcional do SQLite (vazio utiliza o diretório padrão do sistema). |
| `tls_cert` / `tls_key` | `""` | Caminhos opcionais de certificado e chave PEM para HTTPS. |
| `backup_dir` / `backup_manter` | `""` / `7` | Diretório e quantidade de backups automáticos diários retidos. |

## Segurança e Integridade

- Autenticação do painel por sessão com cookie `HttpOnly; SameSite=Strict`, hash de senhas via `hashlib.scrypt` e proteção anti-CSRF (`X-Requested-With: DEX0199` / `Origin`).
- Cabeçalhos de segurança (`Content-Security-Policy` estrito sem scripts inline, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`) e limitação de taxa por IP.
- Tabela `registro` estritamente imutável (*append-only* via triggers), reconhecimentos *append-only* em `auditoria_reconhecimento` e quarentena de sincronização (`sync_quarentena`) sem fallback administrativo automático.
- Feedback pós-aula opcional (não bloqueia o encerramento de aula na troca de turma), devolução expressa configurável e suporte ao campo `turma_beneficiario` em empréstimos.

## Testes Automatizados

```bash
python -B -W error server/test_server.py
```

A suíte executa **16 baterias automatizadas** cobrindo autenticação por cookie/`scrypt`, proteções anti-CSRF/415/405/*rate-limit*, triggers SQLite, concorrência multithread, sincronização offline com `ETag/304` e quarentena, isolamento multi-escola, usuários itinerantes, kits (`kit_ge1.sql`), consumo pedagógico, LGPD, backup e migração automática `v2/v3 -> v4`.
