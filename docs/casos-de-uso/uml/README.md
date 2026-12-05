# Diagramas de Casos de Uso (UML)

Diagramas de casos de uso do DEX0199 em **PlantUML**. Os arquivos `.puml` são o código-fonte e os `.svg` são as imagens geradas. Para os diagramas de sequência offline-first e ciclo de estados dos itens, consulte [docs/uml/README.md](../../uml/README.md).

| # | Diagrama | Fonte |
| :--- | :--- | :--- |
| 1 | Visão geral | [01_visao_geral.puml](01_visao_geral.puml) |
| 2 | Empréstimo e devolução | [02_emprestimo.puml](02_emprestimo.puml) |
| 3 | Gestão de aula | [03_aula.puml](03_aula.puml) |
| 4 | Inventário, cadastro e ocorrências | [04_inventario_ocorrencias.puml](04_inventario_ocorrencias.puml) |
| 5 | Administração pelo painel web | [05_painel_web.puml](05_painel_web.puml) |

## Atores (Arquitetura v2.1 Offline-First)

- **Professor (Docente):** gerencia aulas, autoriza monitores e opera todos os fluxos do terminal (validados localmente na `CYD`).
- **Monitor:** opera o terminal com restrições (empréstimo `CASA` — individual ou por quantidade — exige autorização de professor; empréstimo `BANCADA` sem autorização gera alerta automático na auditoria).
- **Administrador:** gerencia usuários/crachás, tipos, inventário, ocorrências, conferências, auditoria, backup e simulador pelo painel web.
- **Estação Óptica (`ESP32-S3`):** ator de sistema que decodifica QR Codes (`quirc`) e os **envia diretamente à CYD via rádio ESP-NOW com ACK** (sem precisar de Wi-Fi). Quando conectada ao Wi-Fi, envia também `POST /api/camera/leitura` (`apenas_log: true` quando o ACK confirmou, ou `false` como fallback HTTP) e `heartbeat`.
- **Terminal Kiosk (`ESP32 CYD`):** ator de sistema que opera offline sobre `LittleFS` (`/catalogo.json`, `/fila.jsonl`, `/meta.json`), envia lotes via **`POST /api/sync/lote`**, baixa atualizações via **`GET /api/sync/snapshot`**, envia `heartbeat` e (opcionalmente) consulta `GET /api/kiosk/leitura` para o simulador web / fallback HTTP.

## Diagramas

### 1. Visão geral
![Visão geral](01_visao_geral.svg)

### 2. Empréstimo e devolução
![Empréstimo e devolução](02_emprestimo.svg)

### 3. Gestão de aula
![Gestão de aula](03_aula.svg)

### 4. Inventário, cadastro e ocorrências
![Inventário, cadastro e ocorrências](04_inventario_ocorrencias.svg)

### 5. Administração pelo painel web
![Painel web](05_painel_web.svg)

## Como atualizar

1. Edite o arquivo `.puml` desejado (extensão *PlantUML* do VS Code permite preview).
2. Gere os SVGs novamente (requer internet, usa o servidor público do PlantUML):
   ```bash
   python docs/casos-de-uso/uml/render.py
   ```
