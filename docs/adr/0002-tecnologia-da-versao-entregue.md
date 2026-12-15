# ADR 0002 — Python, PostgreSQL (Supabase) e Vercel na versão entregue

- **Status:** Proposto (a equipe deve revisar e aceitar)
- **Data:** 15/12/2026
- **Complementa:** ADR 0001 (não o substitui)

## Contexto

O ADR 0001 define um monólito modular em camadas, com repositório relacional único em PostgreSQL,
duas instâncias e Nginx em servidores institucionais. Para a apresentação final (16/12/2026) havia
pouco tempo e nenhum código, e a equipe não dispõe desses servidores. Era preciso um sistema
acessível por link e, como reserva, capaz de rodar no computador de quem apresenta, sem internet.

## Decisão

Manter a arquitetura do ADR 0001 (monólito único, camadas, repositório relacional, transação única
entre `Versao` e `LogAuditavel`) e implementá-la assim:

- **Python** com uma aplicação WSGI, sem framework.
- **PostgreSQL no Supabase** como banco da versão publicada, o mesmo SGBD do ADR 0001.
- **Vercel** para publicar a aplicação a partir do repositório no GitHub.
- **SQLite** como segundo destino do mesmo código, para uso offline e testes rápidos.

A camada de dados esconde as diferenças entre os dois bancos. O domínio é o mesmo, e os 26 testes
rodam nos dois.

## Alternativa rejeitada

Framework web com interface SPA, como no plano original. Está mais perto de um sistema de produção,
mas exigiria mais código e mais configuração no prazo disponível, aumentando o risco de a
demonstração não funcionar.

## Consequências

**Ganhos:** link público; mesmo SGBD do ADR 0001; a transação ACID entre `Versao` e `LogAuditavel`
(UC-01, 4a) e a imutabilidade do log são garantidas pelo próprio banco; versão local de reserva.

**Perdas:**
- A Vercel executa a aplicação em instâncias efêmeras: a primeira requisição depois de um tempo parado
  é mais lenta e cada requisição abre uma conexão (usa-se o pooler do Supabase).
- No plano gratuito, o Supabase pausa o projeto após cerca de 7 dias sem uso.
- Não há alta disponibilidade própria (RNF-03), nem o índice Full-Text GIN previsto para o RNF-01:
  a busca usa `strpos` sobre texto normalizado, adequada a poucos documentos.
- Estamos presos a serviços de terceiros, o que o ADR 0001 evitava ao escolher infraestrutura on-premises.
