# Diagramas de Casos de Uso (UML)

Diagramas de casos de uso do DEX0199 escritos em **PlantUML**. Os arquivos `.puml` correspondem ao código-fonte e os arquivos `.svg` às renderizações vetoriais.

| # | Diagrama | Fonte |
| :--- | :--- | :--- |
| 1 | Visão geral | [01_visao_geral.puml](01_visao_geral.puml) |
| 2 | Empréstimo e devolução | [02_emprestimo.puml](02_emprestimo.puml) |
| 3 | Gestão de aula | [03_aula.puml](03_aula.puml) |
| 4 | Inventário, cadastro e ocorrências | [04_inventario_ocorrencias.puml](04_inventario_ocorrencias.puml) |
| 5 | Administração pelo painel web | [05_painel_web.puml](05_painel_web.puml) |

## Atores

- **Professor (Docente):** gerencia aulas, autoriza monitores e opera todos os fluxos do terminal.
- **Monitor:** opera o terminal com restrições (empréstimo `CASA` exige autorização de docente; empréstimo `BANCADA` sem autorização gera alerta de auditoria).
- **Administrador:** gerencia inventário, contas, escolas, ocorrências, quarentena e backups pelo painel web.
- **Estação Óptica (ESP32-S3):** ator de sistema que decodifica QR Codes localmente (Wi-Fi desligado) e transmite os frames validados por checksum ao Terminal Kiosk (CYD) via link serial UART 1-fio (`115200 bps`).
- **Terminal Kiosk (ESP32 CYD):** ator de sistema que consolida leituras NFC e QR localmente em `LittleFS` e sincroniza eventos, catálogo e heartbeat com o servidor.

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

## Atualização dos Diagramas

1. Edite o arquivo `.puml` correspondente (a extensão *PlantUML* no VS Code fornece visualização em tempo real).
2. Regenere os arquivos `.svg` utilizando o script de renderização (requer acesso à internet para o servidor público PlantUML):
   ```bash
   python docs/casos-de-uso/uml/render.py
   ```
