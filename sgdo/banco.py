"""Camada de dados (Padrão Repositório): conexão, esquema e transação.

O mesmo código de domínio roda em dois bancos:
  * SQLite (arquivo local)      -> uso offline e testes rápidos
  * PostgreSQL (Supabase)       -> versão publicada na internet (variável DATABASE_URL)
"""
import sqlite3
import unicodedata
from contextlib import contextmanager
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

try:
    import psycopg
except ImportError:  # só é necessário para o PostgreSQL
    psycopg = None

ERROS_BANCO = (sqlite3.DatabaseError,) + ((psycopg.Error,) if psycopg else ())
BLOQUEIO_ESCRITA = 7243001  # trava de escrita única (PostgreSQL)

# ordem de remoção: quem depende de outra tabela vem primeiro
TABELAS = ("via_publica", "indice", "log_auditavel", "versao", "documento",
           "template", "servidor", "demonstracao")


class Linha(dict):
    """Linha de resultado: acessa por nome (sem diferenciar maiúsculas) ou por posição."""

    def __init__(self, nomes, valores):
        super().__init__((nome.lower(), valor) for nome, valor in zip(nomes, valores))
        self._valores = tuple(valores)

    def __getitem__(self, chave):
        if isinstance(chave, int):
            return self._valores[chave]
        return super().__getitem__(chave.lower())


def _fabrica_sqlite(cursor, valores):
    return Linha([c[0] for c in cursor.description], valores)


def _fabrica_postgres(cursor):
    if cursor.description is None:
        return lambda valores: valores
    nomes = [c.name for c in cursor.description]
    return lambda valores: Linha(nomes, valores)


class Banco:
    """Esconde as diferenças entre SQLite e PostgreSQL (o SQL usa '?' nos dois)."""

    def __init__(self, conexao, postgres):
        self.con = conexao
        self.postgres = postgres

    def execute(self, sql, params=()):
        if not self.postgres:
            return self.con.execute(sql, params)
        if params:
            return self.con.execute(sql.replace("%", "%%").replace("?", "%s"), params)
        return self.con.execute(sql)

    def executemany(self, sql, linhas):
        for linha in linhas:
            self.execute(sql, linha)

    def close(self):
        self.con.close()


def normalizar(texto):
    """'Nomeação' -> 'nomeacao' (busca sem diferenciar acento ou maiúscula)."""
    decomposto = unicodedata.normalize("NFD", texto or "")
    return "".join(c for c in decomposto if not unicodedata.combining(c)).casefold()


def _limpar_url(url):
    """A integração Supabase–Vercel acrescenta '?supa=...', que o driver não aceita."""
    partes = urlsplit(url)
    consulta = [(k, v) for k, v in parse_qsl(partes.query) if k != "supa"]
    return urlunsplit(partes._replace(query=urlencode(consulta)))


def conectar(destino):
    """destino: caminho de um arquivo SQLite ou URL postgresql://..."""
    if destino.startswith(("postgres://", "postgresql://")):
        if psycopg is None:
            raise RuntimeError("Falta o driver do PostgreSQL: pip install 'psycopg[binary]'")
        # prepare_threshold=None: o pooler do Supabase (modo transação) não aceita prepared statements
        conexao = psycopg.connect(_limpar_url(destino), autocommit=True, prepare_threshold=None,
                                  row_factory=_fabrica_postgres, connect_timeout=10)
        return Banco(conexao, True)
    conexao = sqlite3.connect(destino, timeout=10, isolation_level=None)
    conexao.row_factory = _fabrica_sqlite
    conexao.execute("PRAGMA foreign_keys = ON")
    conexao.create_function("strpos", 2, lambda texto, trecho: texto.find(trecho) + 1,
                            deterministic=True)
    return Banco(conexao, False)


@contextmanager
def transacao(db):
    """Tudo o que acontece dentro do bloco é gravado junto, ou nada é gravado."""
    db.execute("BEGIN" if db.postgres else "BEGIN IMMEDIATE")
    try:
        if db.postgres:
            db.execute("SELECT pg_advisory_xact_lock(?)", (BLOQUEIO_ESCRITA,))
        yield
    except BaseException:
        db.execute("ROLLBACK")
        raise
    else:
        db.execute("COMMIT")


# ---------------------------------------------------------------- esquema
def _tabelas(chave_id):
    return [
        """CREATE TABLE IF NOT EXISTS servidor (
            matricula TEXT PRIMARY KEY, nome TEXT NOT NULL, cargo TEXT NOT NULL,
            nivelAcesso TEXT NOT NULL, ativo INTEGER NOT NULL DEFAULT 1,
            portariaDesignacao TEXT NOT NULL DEFAULT '')""",
        """CREATE TABLE IF NOT EXISTS template (
            codigo TEXT PRIMARY KEY, tipoDocumental TEXT NOT NULL, brasao TEXT NOT NULL,
            layout TEXT NOT NULL, ativo INTEGER NOT NULL DEFAULT 1, ordem INTEGER NOT NULL DEFAULT 0)""",
        """CREATE TABLE IF NOT EXISTS documento (
            id %s, template TEXT NOT NULL REFERENCES template,
            ano INTEGER NOT NULL, sequencial INTEGER NOT NULL,
            numeroSequencial TEXT NOT NULL UNIQUE, dataCriacao TEXT NOT NULL,
            assunto TEXT NOT NULL DEFAULT '', destinatario TEXT NOT NULL DEFAULT '',
            ementa TEXT NOT NULL DEFAULT '', status TEXT NOT NULL,
            versaoAtual TEXT NOT NULL DEFAULT '', ultimaAlteracao TEXT NOT NULL,
            emissor TEXT NOT NULL REFERENCES servidor,
            motivoRevogacao TEXT NOT NULL DEFAULT '',
            UNIQUE (template, ano, sequencial))""" % chave_id,
        """CREATE TABLE IF NOT EXISTS versao (
            id %s, documento INTEGER NOT NULL REFERENCES documento,
            numero TEXT NOT NULL, assunto TEXT NOT NULL, destinatario TEXT NOT NULL,
            ementa TEXT NOT NULL, conteudo TEXT NOT NULL, dataSalvamento TEXT NOT NULL,
            congelada INTEGER NOT NULL DEFAULT 0, UNIQUE (documento, numero))""" % chave_id,
        """CREATE TABLE IF NOT EXISTS log_auditavel (
            idLog %s, documento INTEGER NOT NULL REFERENCES documento,
            versao TEXT NOT NULL, idAutor TEXT NOT NULL, ipOrigem TEXT NOT NULL,
            dataHora TEXT NOT NULL, acaoExecutada TEXT NOT NULL)""" % chave_id,
        """CREATE TABLE IF NOT EXISTS via_publica (
            codigoPublicacao TEXT PRIMARY KEY,
            documento INTEGER NOT NULL UNIQUE REFERENCES documento,
            assunto TEXT NOT NULL, destinatario TEXT NOT NULL, ementa TEXT NOT NULL,
            conteudoTarjado TEXT NOT NULL, dataAnonimizacao TEXT NOT NULL,
            hashIntegridade TEXT NOT NULL)""",
        # Índice de busca do Acervo Digital (texto sem acentos e em minúsculas)
        """CREATE TABLE IF NOT EXISTS indice (
            documento INTEGER PRIMARY KEY REFERENCES documento,
            textoRestrito TEXT NOT NULL, textoPublico TEXT NOT NULL)""",
        # Chave usada só na apresentação para provocar uma falha de auditoria
        "CREATE TABLE IF NOT EXISTS demonstracao (falhaAuditoria INTEGER NOT NULL)",
    ]


MSG_LOG_ALTERAR = "o log auditável não pode ser alterado"
MSG_LOG_APAGAR = "o log auditável não pode ser apagado"
MSG_VERSAO_ALTERAR = "uma versão salva não pode ser alterada"
MSG_VERSAO_APAGAR = "uma versão salva não pode ser apagada"
MSG_FALHA = "auditoria indisponível (falha simulada)"


def _ddl_sqlite():
    return _tabelas("INTEGER PRIMARY KEY") + [
        # RF-05: o log é inalterável (garantido pelo próprio banco)
        "CREATE TRIGGER IF NOT EXISTS log_sem_update BEFORE UPDATE ON log_auditavel "
        "BEGIN SELECT RAISE(ABORT, '%s'); END" % MSG_LOG_ALTERAR,
        "CREATE TRIGGER IF NOT EXISTS log_sem_delete BEFORE DELETE ON log_auditavel "
        "BEGIN SELECT RAISE(ABORT, '%s'); END" % MSG_LOG_APAGAR,
        # RF-04: o texto de uma versão salva nunca muda (só a marca 'congelada')
        "CREATE TRIGGER IF NOT EXISTS versao_imutavel BEFORE UPDATE OF numero, assunto, "
        "destinatario, ementa, conteudo, dataSalvamento ON versao "
        "BEGIN SELECT RAISE(ABORT, '%s'); END" % MSG_VERSAO_ALTERAR,
        "CREATE TRIGGER IF NOT EXISTS versao_sem_delete BEFORE DELETE ON versao "
        "BEGIN SELECT RAISE(ABORT, '%s'); END" % MSG_VERSAO_APAGAR,
        "CREATE TRIGGER IF NOT EXISTS falha_simulada BEFORE INSERT ON log_auditavel "
        "WHEN (SELECT falhaAuditoria FROM demonstracao) = 1 "
        "BEGIN SELECT RAISE(ABORT, '%s'); END" % MSG_FALHA,
    ]


def _ddl_postgres():
    comandos = _tabelas("INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY")
    comandos += [
        """CREATE OR REPLACE FUNCTION sgdo_bloquear() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION '%', TG_ARGV[0]; END $$""",
        """CREATE OR REPLACE FUNCTION sgdo_falha_simulada() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF (SELECT falhaauditoria FROM demonstracao LIMIT 1) = 1 THEN
    RAISE EXCEPTION '%s';
  END IF;
  RETURN NEW;
END $$""" % MSG_FALHA,
    ]
    gatilhos = [
        ("log_sem_update", "BEFORE UPDATE ON log_auditavel", "sgdo_bloquear('%s')" % MSG_LOG_ALTERAR),
        ("log_sem_delete", "BEFORE DELETE ON log_auditavel", "sgdo_bloquear('%s')" % MSG_LOG_APAGAR),
        ("versao_imutavel", "BEFORE UPDATE OF numero, assunto, destinatario, ementa, conteudo, "
         "dataSalvamento ON versao", "sgdo_bloquear('%s')" % MSG_VERSAO_ALTERAR),
        ("versao_sem_delete", "BEFORE DELETE ON versao", "sgdo_bloquear('%s')" % MSG_VERSAO_APAGAR),
        ("falha_simulada", "BEFORE INSERT ON log_auditavel", "sgdo_falha_simulada()"),
    ]
    for nome, quando, funcao in gatilhos:
        tabela = quando.split(" ON ")[1]
        comandos.append("DROP TRIGGER IF EXISTS %s ON %s" % (nome, tabela))
        comandos.append("CREATE TRIGGER %s %s FOR EACH ROW EXECUTE FUNCTION %s" % (nome, quando, funcao))
    return comandos


def _esquema_existe(db):
    if db.postgres:
        return db.execute("SELECT to_regclass('log_auditavel') IS NOT NULL").fetchone()[0]
    return db.execute("SELECT COUNT(*) FROM sqlite_master WHERE name = 'log_auditavel'").fetchone()[0] > 0


def criar_esquema(db):
    """Cria as tabelas na primeira vez; nas seguintes não faz nada."""
    if _esquema_existe(db):
        return
    with transacao(db):
        if _esquema_existe(db):  # outra instância criou enquanto esperávamos a trava
            return
        for comando in (_ddl_postgres() if db.postgres else _ddl_sqlite()):
            db.execute(comando)
        db.execute("INSERT INTO demonstracao (falhaAuditoria) VALUES (0)")


def reiniciar(db):
    """Apaga todas as tabelas e recria o esquema vazio (modo demonstração)."""
    with transacao(db):
        for tabela in TABELAS:
            db.execute("DROP TABLE IF EXISTS %s%s" % (tabela, " CASCADE" if db.postgres else ""))
    criar_esquema(db)
