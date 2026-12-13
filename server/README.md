# Servidor Local e Painel Web (DEX0199)

Servidor HTTP + banco SQLite local que integra o Terminal Kiosk (`ESP32 CYD`), a Estação Óptica (`ESP32-S3`) e o painel web de administração, preparado para implantação multi-escola na Rede Mais Ciência (15 escolas públicas do DF + UnB).

**Sem dependências externas:** roda com qualquer instalação padrão do **Python 3.8+**.

## Como Executar

```bash
# Iniciar normalmente (cria o banco na primeira execução com dados de demonstração)
python server/dex_server.py

# Recriar o banco do zero (apaga dados anteriores)
python server/dex_server.py --reset

# Criar banco limpo sem dados de demonstração (opcional: --kit-ge1 carrega catálogo do Kit Básico GE1)
python server/dex_server.py --reset --sem-demo --kit-ge1

# Especificar porta ou caminho do arquivo SQLite
python server/dex_server.py --porta 8000 --db ./meu_lab.db
```

### Onde o arquivo `.db` e os backups ficam salvos?
No Windows, por padrão o banco é salvo em `%LOCALAPPDATA%\DEX0199\dex0199.db` — fora da pasta do OneDrive — para evitar corrupção por sincronização em nuvem. Em Linux/macOS, fica em `server/dados/dex0199.db`. O servidor realiza backups automáticos diários em `backups/` (com rotação dos últimos 7 dias) e também permite download imediato via **Baixar Backup (.db)** no painel web.

## Configuração (`server/config.json`)

Copie `server/config.example.json` para `server/config.json` ao implantar em uma escola.

| Chave | Padrão | Descrição |
| :--- | :--- | :--- |
| `host` | `0.0.0.0` | Interface de rede (`0.0.0.0` aceita conexões das ESP32 na rede local). |
| `porta` | `8000` | Porta HTTP (ou HTTPS se `tls_cert`/`tls_key` forem configurados). |
| `api_key` | `dex0199-chave-local` | Chave enviada pelas ESP32 no cabeçalho `X-Api-Key`. |
| `admin_usuario` | `admin` | Usuário administrador inicial (armazenado com `scrypt` em `admin_conta`). |
| `admin_senha` | `admin` | Senha inicial (troque imediatamente pelo painel web!). |
| `db` | `""` | Caminho opcional do SQLite (vazio = local padrão). |
| `tls_cert` / `tls_key` | `""` | Caminhos opcionais de certificado/chave PEM para HTTPS. |
| `backup_dir` / `backup_manter` | `""` / `7` | Pasta e quantidade de backups automáticos diários retidos. |

## Segurança & Integridade
- Autenticação do painel por sessão com cookie `HttpOnly; SameSite=Strict` + senhas com `hashlib.scrypt` + proteção anti-CSRF (`X-Requested-With: DEX0199` / `Origin`).
- Cabeçalhos de segurança (`Content-Security-Policy` estrito sem scripts inline, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`) e rate limiting por IP.
- `registro` estritamente imutável (append-only via triggers), reconhecimentos append-only em `auditoria_reconhecimento` e quarentena de sync (`sync_quarentena`) sem fallback para admin.
- Feedback pós-aula opcional (não trava a aula na troca de turma), devolução expressa opcional e suporte a `turma_beneficiario` em empréstimos (sem crachá próprio para alunos).

## Testes Automatizados

```bash
python -B server/test_server.py
```

A suíte valida autenticação por cookie/scrypt, proteção anti-CSRF/415/405/rate-limit, triggers SQLite, concorrência multi-thread, sync offline com ETag/304 e quarentena, multi-escola (15 escolas do DF + UnB), usuários itinerantes, kits, consumo, LGPD, backup e migração automática v2/v3 → v4.
