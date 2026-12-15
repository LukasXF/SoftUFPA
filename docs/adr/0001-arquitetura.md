# ADR 0001 — Arquitetura Monolítica Modular em Camadas com Repositório Relacional Único e Full-Text Search Integrado

- **Status:** Aceito
- **Data:** 07/12/2026 (consolidado em 09/12/2026)
- **Equipe:** Equipe 02 — Nillson Eduard da Silva dos Santos, Roberto Gabriel Silva Menezes da Silva, Ivanildo Lobato do Nacimento, Lukas de França Aguiar
- **Sistema:** SGDO — Sistema de Gestão e Automação de Documentos Oficiais
- **Repositório:** https://github.com/LukasXF/SoftUFPA

---

## 1. Contexto

O SGDO substitui o fluxo documental baseado em papel e arquivos locais descentralizados em instituições públicas por um ambiente web padronizado para criação de documentos oficiais a partir de templates (`RF-00`, `RF-01`, `RF-03`), versionamento contínuo com histórico de alterações e comparação diferencial (`RF-04`, `RF-06`), auditoria inalterável (`RF-05`), busca indexada com filtros combinados (`RF-07`, `RF-08`), anonimização irreversível conforme LGPD (`RF-09`) e exportação normativa em PDF/A (`RF-10`).

A escolha arquitetural é guiada diretamente pelos **Requisitos Não Funcionais (RNF) definidos na Seção 4.3 do P2**, com os mesmos IDs e métricas:

| ID (P2) | Família | Requisito | Métrica (exata do P2) | Como verificar |
|---|---|---|---|---|
| **RNF-01** | Produto (Desempenho) | Busca deve responder rapidamente. | `< 2,0 segundos (percentil 95)` | Teste de carga simulada no backend. |
| **RNF-03** | Org. (Confiabilidade) | Disponibilidade alta do repositório. | `99,5% de Uptime mensal` | Ferramenta de monitoramento. |
| **RNF-04** | Externo (Preservação) | Formato de arquivo normativo. | `Aderência total à ISO 19005 (PDF/A)` | Inspeção das propriedades do arquivo gerado. |
| **RNF-05** | Org. (Portabilidade) | Navegação multiplataforma. | `Rodar sem plugins no Chrome, Edge, Firefox, Safari` | Testes E2E (End-to-End) em pipeline. |

Além desses RNFs, pesam as seguintes **restrições do projeto e do domínio**:

1. **Atomicidade obrigatória entre versionamento e auditoria:** o `UC-01` (fluxo alternativo `4a`) determina que o sistema deve impedir que uma nova versão (`RF-04`) seja salva caso o registro de log auditável (`RF-05`) falhe, evitando qualquer histórico anônimo.
2. **Tamanho da equipe e janela de entrega:** equipe de 4 estudantes em contexto de projeto integrador universitário (EC01025), com tempo limitado para operação de infraestrutura distribuída complexa.
3. **Integração institucional obrigatória:** a autenticação e o perfil de acesso dependem do sistema vizinho `AD/LDAP (Autenticação)` mantido pelo Setor de Redes (Seção 4.4 do P2), e os carimbos oficiais de data/hora dependem do `Servidor NTP Institucional`.
4. **Orçamento e ambiente on-premises:** a implantação típica em órgãos públicos ocorre em servidores virtuais institucionais gerenciados internamente, privilegiando estabilidade operacional e baixo número de componentes de infraestrutura para cumprir `99,5% de Uptime mensal` (máximo aproximado de 3,6 horas de indisponibilidade/mês).

---

## 2. Decisão

Adotamos uma arquitetura de **Monólito Modular em Camadas** combinada com o **Padrão Repositório (Repository)** e o **Padrão Cliente-Servidor Web**:

1. **Camada de Apresentação (Cliente Web SPA sem plugins):** interface servida via HTTPS compatível com Chrome, Edge, Firefox e Safari sem necessidade de extensões (`RNF-05`) e projetada para ambientação rápida (`RNF-02`: `<= 15 minutos de treinamento`).
2. **Camada de Aplicação e Domínio (Monólito Modular — 6 componentes por responsabilidade):**
   - `Autenticação e Controle de Acesso` (integra com `AD/LDAP`);
   - `Gestão de Templates e Edição` (`RF-00`, `RF-01`, `RF-03`);
   - `Controle de Versionamento e Auditoria` (`RF-04`, `RF-05`, `RF-06`; integra com `Servidor NTP Institucional`);
   - `Indexação e Busca no Acervo` (`RF-07`, `RF-08`, `RNF-01`);
   - `Anonimização e Conformidade LGPD` (`RF-09`);
   - `Exportação Normativa PDF/A` (`RF-10`, `RNF-04`).
3. **Camada de Dados (Padrão Repositório sobre Banco Relacional Único):** PostgreSQL com tabela *append-only* isolada para `LogAuditavel`, transações ACID entre `Documento`, `Versao` e `LogAuditavel`, e **Full-Text Search nativo com índices GIN** para atender `RNF-01` (`< 2,0 segundos (percentil 95)`) diretamente no banco principal.
4. **Visão Física e Disponibilidade (`RNF-03`):** duas instâncias *stateless* do monólito modular atrás de proxy reverso (Nginx com TLS e *healthcheck*), banco PostgreSQL em configuração Primário + Standby com backup diário e cache imutável em disco para arquivos PDF/A já consolidados.

---

## 3. Alternativa Rejeitada

**Arquitetura de Microsserviços com cluster dedicado de Elasticsearch para busca (`RF-07`/`RF-08`) e mensageria assíncrona (broker de eventos) para auditoria (`RF-05`) e exportação PDF/A (`RF-10`).**

### Por que alguém defenderia essa alternativa
- Permite escalar horizontalmente e de forma independente o serviço de busca textual e o serviço de conversão para PDF/A.
- O Elasticsearch oferece recursos avançados de busca aproximada, sinônimos, relevância distribuída e *sharding* horizontal para acervos na casa de dezenas de milhões de documentos (inclusive mencionado como opção negociável na `US-03` do P1).
- Isola falhas de processo entre módulos distintos, evitando que um erro no módulo de exportação derrube o módulo de edição.

### Por que foi rejeitada neste contexto
1. **Quebra da atomicidade simples entre `RF-04` e `RF-05`:** separar versionamento e auditoria em serviços com fila assíncrona introduz consistência eventual e exige transações distribuídas (Saga/2PC) para garantir a regra do `UC-01` fluxo `4a` (impedir salvamento se o log falhar).
2. **Maior risco ao `RNF-03` (`99,5% de Uptime mensal`) com equipe enxuta:** manter orquestrador, *broker* de mensagens, sincronizador CDC/indexador e cluster Elasticsearch multiplica os pontos de falha e o esforço de monitoramento para 4 integrantes.
3. **Desnecessário para o `RNF-01` (`< 2,0 segundos (percentil 95)`) na escala alvo:** para o acervo típico de um órgão público setorial (dezenas a centenas de milhares de documentos textuais), índices GIN nativos do PostgreSQL respondem em centenas de milissegundos, com margem confortável abaixo de 2,0 segundos e sem defasagem de sincronização entre banco e índice.

---

## 4. Consequências

### Ganhos
- **Transação ACID nativa entre versão e log:** `salvarMinuta()` grava `Versao` e `LogAuditavel` na mesma transação; qualquer erro na auditoria executa *rollback* automático e transita o `Documento` para `Falha de auditoria`, eliminando risco de histórico anônimo.
- **Atendimento previsível a `RNF-01` e `RNF-03`:** ausência de saltos de rede internos entre serviços reduz latência na busca (`< 2,0 segundos (percentil 95)`) e simplifica a alta disponibilidade (`99,5% de Uptime mensal`).
- **Produtividade e testabilidade para a equipe:** um único repositório de build, testes integrados diretos e pipeline E2E simplificado para os quatro navegadores do `RNF-05`.
- **Fronteiras preparadas para evolução:** a modularidade interna por responsabilidade permite extrair futuramente o módulo `Exportação Normativa PDF/A` ou `Indexação e Busca no Acervo` em um novo ADR caso a escala cresça.

### Perdas (Trade-offs assumidos)
- **Ausência de escalabilidade granular por componente:** picos de uso no módulo `Exportação Normativa PDF/A` (`RF-10`) ou consultas complexas (`RF-07`/`RF-08`) compartilham CPU e memória do mesmo processo que o módulo de edição (`RF-00`/`RF-04`), exigindo escalar instâncias inteiras do monólito ou impor limite de concorrência local.
- **Limitação de busca semântica avançada em escala massiva:** o Full-Text Search nativo do PostgreSQL possui menos recursos de análise linguística distribuída e *sharding* horizontal que o Elasticsearch; se o acervo ultrapassar milhões de documentos extensos, será obrigatória migração futura do motor de busca (novo ADR).
- **Implantação acoplada e disciplina arquitetural:** alterações em qualquer módulo exigem empacotamento e *rolling deploy* da aplicação inteira, além de revisão rigorosa em *pull requests* para evitar que um módulo acesse tabelas internas de outro sem passar por sua interface.

---

## 5. Cenário de Ataque (Equipe Vizinha) e Resposta da Equipe

### Cenário de ataque recebido
> *"Se 50 auditores solicitarem simultaneamente a exportação em PDF/A (`RF-10`) de pareceres extensos de 200 páginas enquanto servidores redatores editam minutas (`RF-04`) e outros pesquisam o acervo (`RF-07`), a conversão intensiva de PDF/A vai saturar a CPU do monólito modular, fazer o tempo de busca estourar o limite do `RNF-01` (`< 2,0 segundos (percentil 95)`) e derrubar a disponibilidade abaixo dos `99,5%` do `RNF-03`. Por que não adotar microsserviços desde o início?"*

### Resposta da Equipe 02
O cenário é pertinente e atacou exatamente a principal perda assumida nesta decisão. Em vez de pagar desde o dia 1 o custo operacional de uma arquitetura distribuída completa, adotamos **três mitigações concretas dentro do desenho atual**:

1. **Cache imutável do PDF/A na consolidação:** como o `RF-10` só exporta documentos consolidados/publicados (que são imutáveis após congelamento do `RF-04`), o arquivo PDF/A conforme ISO 19005 (`RNF-04`) é gerado uma única vez (na consolidação ou no primeiro download) e armazenado em volume dedicado. Os 50 downloads simultâneos servem bytes já prontos diretamente do armazenamento via proxy reverso, sem reconversão de CPU.
2. **Isolamento de recursos e fila interna limitada para conversão:** quando a conversão inicial ocorre, o componente `Exportação Normativa PDF/A` roda em *worker* dedicado com limite rígido de concorrência e cota de CPU (*cgroups*) na máquina de aplicação, impedindo que tarefas de renderização bloqueiem as *threads* de edição e de consulta indexada (`RNF-01`).
3. **Gatilho mensurável para evolução (sem otimização prematura):** as duas instâncias ativas atrás do balanceador preservam o `RNF-03` (`99,5% de Uptime mensal`), e o monitoramento de telemetria define um limiar claro: se o p95 da busca exceder `1,5 s` sob carga real de exportação, a equipe extrairá exclusivamente o componente `Exportação Normativa PDF/A` para um serviço independente mediante um futuro **ADR 0002**, preservando o núcleo transacional ACID intacto.
