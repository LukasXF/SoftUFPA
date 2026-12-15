# Limitações Conhecidas e Pendências (`LIMITACOES.md`)

**SGDO** · Equipe 02 · EC01025 — Engenharia de Software (UFPA · 2026.4)

## 1. Versão entregue (software)

| ID | Limitação | Por quê / encaminhamento |
|---|---|---|
| **IMP-01** | **Exportação em PDF/A (RF-10, RNF-04) não foi implementada.** O botão *Imprimir* usa o navegador e não garante ISO 19005. | Exige biblioteca e validação específicas; não coube no prazo. |
| **IMP-02** | Login simulado: escolhe-se o usuário, sem senha e sem AD/LDAP. Na versão publicada, quem tiver o link entra como qualquer usuário. | Não há servidor institucional. Por isso só há dados fictícios. |
| **IMP-03** | Usa o relógio do servidor (fixo em horário de Brasília), não um servidor NTP. O arquivamento por prazo é verificado ao abrir o painel, e não por um agendador. | Mesmo motivo; exigiria um agendador. |
| **IMP-04** | Infraestrutura gratuita (Vercel e Supabase): sem duas instâncias, sem banco reserva e sem monitoramento (RNF-03). O Supabase gratuito pausa o projeto após cerca de 7 dias sem uso, e a primeira requisição após uma pausa é lenta. | Ver ADR 0002. |
| **IMP-05** | O índice Full-Text GIN do ADR 0001 não foi implementado: a busca usa `strpos` sobre texto normalizado, adequada a poucos documentos. | Para milhares de documentos, trocar por `tsvector` e índice GIN. |
| **IMP-06** | RNF-01, RNF-02 e RNF-03 não foram medidos; RNF-05 não foi testado nos quatro navegadores (as telas foram conferidas só em Chromium). | Testes de carga, usabilidade e E2E ficam para depois. |
| **IMP-07** | Duas pessoas editando ao mesmo tempo: a segunda cria uma nova versão sem aviso. | Falta o `bloquearEdicaoSimultanea` da máquina de estados. Nenhuma versão é perdida. |
| **IMP-08** | Na falha de auditoria, o texto digitado e não salvo é perdido. O estado *Falha de auditoria* só ocorre no salvamento; nas demais ações a operação é apenas desfeita. | Melhoria futura. |
| **IMP-09** | O log é protegido por gatilhos do banco, mas quem tiver acesso administrativo ao banco pode removê-los. | Em produção, restringir as permissões do banco. |
| **IMP-10** | A anonimização tarja CPFs e os trechos informados pelo DPO; não reconhece nomes sozinha. O texto do documento é digitado em campo simples, sem formatação. | Reconhecimento automático e editor rico ficaram fora. |
| **IMP-11** | Não há cadastro de templates nem de usuários pela tela. | Mesmo ponto do LIM-03. |
| **IMP-12** | A página `/demo` (sem link no menu) permite simular falha na auditoria e apagar todos os dados, e qualquer usuário logado pode abri-la. | Existe só para ensaiar e demonstrar o UC-01 4a; em produção não existiria. |

**Mudança de escopo:** o primeiro README previa apenas um tipo de documento e a busca por nome.
A versão entregue tem quatro templates e o ciclo de criação, além da busca.

## 2. Pendências herdadas do P2 e dos modelos (P3)

| ID | Área / Artefato | Descrição da Limitação ou Pendência | Impacto e Encaminhamento |
|---|---|---|---|
| **LIM-01** | RFs do P2 (`RF-02` ausente) | Na v0.1 do P2, a numeração dos requisitos funcionais saltou de `RF-01` para `RF-03` (Defeito 1 da inspeção cruzada). Para cumprir estritamente a regra do P3 de manter IDs fixos vindos do P2, não renumeramos `RF-03` a `RF-10`. | Todas as referências equivocadas a `RF-02` (em `UC-00` e `RF-00`) foram corrigidas nos modelos do P3 para `RF-00`, `RF-01` e `RF-03`. A lacuna do identificador `RF-02` permanece documentada. |
| **LIM-02** | Limites numéricos e regras de prazo (`RF-01`, `RF-04`, Máquina de Estados) | A inspeção cruzada apontou indefinições de fronteira (Defeitos 4 e 6): comportamento da versão após `v1.9` (`v1.10` vs. `v2.0`), critério exato de reinício anual da numeração sequencial e prazo de expiração de minutas abandonadas. | No P3, adotamos regras provisórias explícitas: incremento minor sequencial para rascunhos (`v1.9 -> v1.10`), versão major na consolidação (`v2.0`), reinício anual em `01/01 00:00` via `Servidor NTP Institucional` e arquivamento automático após `30 dias` de inatividade (`prazoInatividadeVence`). Todas dependem de validação formal com o cliente (Seção 10 do P2). |
| **LIM-03** | Cadastro e manutenção de `Template` (Defeito 8 da inspeção) | O `RF-00` exige templates ativos previamente cadastrados, mas o P2 não especifica um RF próprio de administração (CRUD) de templates ou gestão local de perfis. | A classe `Template` existe no diagrama de classes com `carregarLayout()` e `validarAtivo()`, assumindo carga administrativa prévia. Um futuro caso de uso administrativo de gestão de templates será planejado na evolução do backlog. |
| **LIM-04** | Cobertura de Diagramas de Sequência secundários (`UC-04` revogação e evento de relógio) | O P3 entrega 3 diagramas de sequência (`SD-01`, `SD-02`, `SD-03`), superando o mínimo de 2 e cobrindo `UC-00`, `UC-01`, `UC-02`, `UC-03`, `UC-05` e a consolidação de `UC-04`. A revogação isolada (`revogar`) e o arquivamento por prazo (`prazoInatividadeVence`) não possuem diagrama de sequência dedicado separado. | Ambos os eventos constam na Máquina de Estados de `Documento`, na Tabela de Eventos (com origem `pessoa` e `relógio`) e na Tabela de Ligação entre Modelos (Seção 8), atendendo ao item 4 da conferência de consistência da Seção 6. |
| **LIM-05** | Verificabilidade fina de `RNF-01`, `RNF-02` e `RNF-05` (Defeito 14 da inspeção) | A inspeção cruzada indicou ausência de carga de referência para `RNF-01` (`< 2,0 segundos (percentil 95)`) e de versões mínimas dos navegadores em `RNF-05`. Para manter fidelidade literal às métricas do P2 exigida pelo `ADR 0001`, as métricas originais foram preservadas. | Na fase de implementação e testes de desempenho/E2E, a equipe definirá formalmente a massa de teste (ex.: 100.000 documentos, 50 usuários concorrentes) e as duas últimas versões estáveis de Chrome, Edge, Firefox e Safari. |
| **LIM-06** | Validação direta com o stakeholder `Cidadão (Titular)` | Na Seção 1.4 do P2 v0.1, o stakeholder `Cidadão (Titular)` estava sem registro de "Como foi ouvido" (Defeito 15). Ele não interage diretamente com os casos de uso internos, sendo protegido indiretamente pelo `DPO / Encarregado` (`UC-03` / `RF-09`). | Permanece fora dos atores diretos de casos de uso e contexto operacional, com seus interesses de proteção de PII representados via `DPO / Encarregado` e validação pendente com ouvidoria/representação cidadã na Seção 10 do P2. |
