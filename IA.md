# Declaração de Uso de Inteligência Artificial (`IA.md`)

**Projeto:** SGDO — Sistema de Gestão e Automação de Documentos Oficiais  
**Equipe nº 02** · EC01025 — Engenharia de Software (UFPA · 2026.4)

Este registro documenta de forma transparente o uso de ferramentas de IA generativa na consolidação do **P3 — Modelo de Análise e Projeto em UML**, em total consonância com a **Seção 9** do documento `P3_Equipe02_Modelos.pdf`.

| Ferramenta | Seções / Artefatos | Para quê foi utilizada | O que a equipe conferiu, ajustou ou decidiu |
|---|---|---|---|
| **Google Gemini (Antigravity)** | Seções 1 a 8 do P3, arquivos `.puml`/`.svg` em `docs/modelos/` e `docs/adr/0001-arquitetura.md` | Estruturar a consolidação dos rascunhos de aula e do P2 em modelos UML consistentes, gerar scripts PlantUML/SVG, revisar ortografia/formatação e cruzar todos os nomes contra o checklist da Seção 6 das instruções do P3. | A equipe verificou cada ID (`RF-00` a `RF-10`, `RNF-01` a `RNF-05`, `UC-00` a `UC-05`) em relação ao P2 e à inspeção cruzada recebida da Equipe 04; validou as 8 classes do domínio a partir da tabela do Estudo Dirigido de 18/11 (`Trab_Eng_soft.docx`), checou todas as multiplicidades e operações recebidas nos diagramas de sequência, confirmou as métricas exatas dos RNFs no `ADR 0001` e registrou os pontos pendentes em `LIMITACOES.md`. |
| **Google Gemini (Antigravity)** | Seção 9 do P3, `LIMITACOES.md` e `README.md` | Apoiar a redação da matriz de ligação entre modelos, do registro de limitações herdadas da inspeção cruzada e da diagramação final do PDF `P3_Equipe02_Modelos.pdf`. | A equipe conferiu se nenhuma pendência do P2 v0.1 foi ocultada, confirmou a coerência integral entre este `IA.md`, o `LIMITACOES.md` e o PDF entregue, e validou visualmente a legibilidade de cada diagrama em página A4. |

## Implementação (versão entregue)

| Ferramenta | Artefatos | Para quê foi utilizada | O que a equipe conferiu, ajustou ou decidiu |
|---|---|---|---|
| **Claude (Anthropic)** | Código em `sgdo/` e `api/`, `iniciar.py`, `iniciar.bat`, `vercel.json`, `tests/`, `README.md`, `PUBLICAR.md`, ADR 0002 e a seção 1 de `LIMITACOES.md` | Gerar o sistema, os testes e a documentação da versão entregue, a partir do P2, dos modelos do P3 e da mensagem do professor sobre a apresentação. A IA executou os 26 testes em SQLite e em PostgreSQL e percorreu as telas em um navegador automatizado. | **A preencher pela equipe** depois de executar o sistema e revisar o código. |
