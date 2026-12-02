# Diagramas de Casos de Uso (UML)

Diagramas de casos de uso do DEX0199 em **PlantUML**. Os arquivos `.puml` são o código-fonte e os `.svg` são as imagens geradas.

| # | Diagrama | Fonte |
| :--- | :--- | :--- |
| 1 | Visão geral | [01_visao_geral.puml](01_visao_geral.puml) |
| 2 | Empréstimo e devolução | [02_emprestimo.puml](02_emprestimo.puml) |
| 3 | Gestão de aula | [03_aula.puml](03_aula.puml) |
| 4 | Inventário, cadastro e ocorrências | [04_inventario_ocorrencias.puml](04_inventario_ocorrencias.puml) |
| 5 | Administração pelo painel web | [05_painel_web.puml](05_painel_web.puml) |

## Atores

- **Professor (Docente):** gerencia aulas, autoriza monitores e opera todos os fluxos do terminal.
- **Monitor:** opera o terminal com restrições (empréstimo `CASA` exige autorização de professor; empréstimo `BANCADA` sem autorização gera alerta).
- **Administrador:** gerencia o sistema pelo painel web.
- **Estação Óptica (ESP32-S3):** ator de sistema que lê QR Codes e os envia ao servidor.
- **Terminal Kiosk (ESP32 CYD):** ator de sistema que envia heartbeat ao servidor.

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
