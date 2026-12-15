# SGDO — Sistema de Gestão e Automação de Documentos Oficiais

**EC01025 — Engenharia de Software** (UFPA · 2026.4 · Prof. Victor Ferreira) · **Equipe 02**

- Nillson Eduard da Silva dos Santos (`202306840034`)
- Roberto Gabriel Silva Menezes da Silva (`202306840042`)
- Ivanildo Lobato do Nacimento (`201906840017`)
- Lukas de França Aguiar (`201706840083`)

## O problema

Documentos oficiais feitos à mão e guardados em papel ou arquivos espalhados: achar um documento
de uma pessoa leva vários minutos, e não se sabe quem alterou o quê.

**Usuários:** assistentes administrativos e profissionais de RH (redatores), gestores de setor,
auditores e o encarregado de dados (DPO).

**Como o sistema ajuda:** cria documentos a partir de modelos, guarda cada versão com registro de
autoria e encontra o documento pelo nome ou por qualquer trecho.

## Como executar

**Versão publicada (Supabase + Vercel):** siga o passo a passo em [`PUBLICAR.md`](PUBLICAR.md).
Endereço usado na apresentação: <https://sgdo-ufpa.vercel.app> (sai do ar depois dela).

**No seu computador (reserva, funciona sem internet):** precisa apenas do **Python 3** (testado na 3.13).
Não há nada para instalar.

- **Windows:** dois cliques em `iniciar.bat` (recomeça sempre com os dados de exemplo).
- **Qualquer sistema:** `python iniciar.py` e abrir <http://127.0.0.1:8000>.
  Use `python iniciar.py --reiniciar` para voltar aos dados de exemplo.

**Testes:** `python -m unittest -v` (usa SQLite). Para testar no PostgreSQL, ver o topo de `tests/test_sgdo.py`.

## Usuários de demonstração

O login é simulado: escolha o perfil na primeira tela.

| Usuário | Perfil |
|---|---|
| Lukas de França Aguiar | Redator |
| Nillson Eduard da Silva dos Santos | Gestor |
| Roberto Gabriel Silva Menezes da Silva | Auditor |
| Ivanildo Lobato do Nacimento | DPO |

## Fluxo único (roteiro da demonstração)

1. Entrar como **Lukas (Redator)** e criar uma **Portaria**: número, data e emissor já vêm preenchidos.
2. Tentar salvar sem Destinatário: o sistema bloqueia (tabela T-01).
3. Preencher e salvar (**v1.0**); alterar uma cláusula, salvar (**v1.1**) e **comparar** as versões.
4. Abrir `/demo` (página de apoio, sem link no menu), **Ligar a falha** e tentar salvar: nada é gravado (UC-01, 4a).
   Desligar a falha e **Retomar rascunho**.
5. Entrar como **Nillson (Gestor)**: **Iniciar revisão** e **Consolidar** (v2.0, sem edição).
6. Entrar como **Ivanildo (DPO)**: **Tarjar e publicar** os dados pessoais.
7. Entrar como **Roberto (Auditor)**: buscar no **Acervo** por um nome (ex.: `Carlos Henrique`).
   No documento publicado, ele vê apenas a via tarjada.

Para repetir a demonstração: `/demo` → **Restaurar exemplos**.

## Organização do código

| Arquivo | Camada | Conteúdo |
|---|---|---|
| `sgdo/telas.py`, `sgdo/estilo.py` | Apresentação | Páginas HTML e estilo |
| `sgdo/web.py`, `index.py` | Apresentação | Rotas (aplicação WSGI) e entrada da Vercel |
| `sgdo/dominio.py` | Domínio | Classes do diagrama de classes do P3 |
| `sgdo/banco.py` | Dados | Conexão (SQLite ou PostgreSQL), esquema, gatilhos e transação |
| `sgdo/dados.py` | Dados | Exemplos fictícios |
| `tests/test_sgdo.py` | Testes | 29 testes automatizados (rodam nos dois bancos) |

## Do requisito ao teste

| Requisito | Diagrama | Código (`sgdo/dominio.py`) | Teste |
|---|---|---|---|
| RF-00, RF-01 | SD-01 | `instanciarTemplate`, `autopreencherMetadados` | `test_rf00_rf01_…` |
| RF-03 (T-01) | SD-01 | `validarCamposObrigatorios` | `test_rf03_t01_campos_obrigatorios` |
| RF-04, RF-05, UC-01 4a | SD-02 | `salvarMinuta` | `test_uc01_4a_sem_log_a_versao_nao_e_salva` |
| RF-06 | SD-02 | `compararDiff` | `test_rf06_diff_…` |
| RF-07, RF-08 | SD-03 | `pesquisarPorTermo`, `aplicarFiltros` | `test_rf07_…`, `test_rf08_…` |
| RF-09 | SD-03 | `anonimizarDocumento`, `aplicarTarjaIrreversivel` | `test_rf09_…` |

## Documentação

- [`P3_Equipe02_Modelos.pdf`](P3_Equipe02_Modelos.pdf) e [`docs/modelos/`](docs/modelos/)
- [`docs/adr/0001-arquitetura.md`](docs/adr/0001-arquitetura.md): arquitetura planejada
- [`docs/adr/0002-tecnologia-da-versao-entregue.md`](docs/adr/0002-tecnologia-da-versao-entregue.md): o que foi de fato construído
- [`PUBLICAR.md`](PUBLICAR.md): como publicar no Supabase e na Vercel
- [`LIMITACOES.md`](LIMITACOES.md) · [`IA.md`](IA.md)
