"""Classes de domínio do SGDO.

Os nomes das classes e operações são os mesmos do diagrama de classes do P3
(docs/modelos/06-diagrama-classes.puml), por isso seguem o estilo camelCase.
"""
import difflib
import hashlib
import re
from datetime import datetime, timedelta, timezone

from .banco import normalizar, transacao

RASCUNHO = "Em rascunho"
REVISAO = "Em revisão"
FALHA = "Falha de auditoria"
CONSOLIDADO = "Consolidado"
PUBLICADO = "Publicado"
REVOGADO = "Revogado"
CANCELADO = "Cancelado"
ARQUIVADO = "Arquivado por prazo"

EDITAVEIS = (RASCUNHO, REVISAO)
NO_ACERVO = (CONSOLIDADO, PUBLICADO, REVOGADO)
PRAZO_INATIVIDADE = timedelta(days=30)
TARJA = "█████"
PADRAO_CPF = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")


class ErroSGDO(Exception):
    """Erro de regra de negócio, com mensagem pronta para o usuário."""


class ErroValidacao(ErroSGDO):
    def __init__(self, mensagem, campos=()):
        super().__init__(mensagem)
        self.campos = tuple(campos)


class ErroPermissao(ErroSGDO):
    pass


class ErroEstado(ErroSGDO):
    pass


class ErroAuditoria(ErroSGDO):
    pass


FUSO = timezone(timedelta(hours=-3))  # horário de Brasília (o servidor da Vercel usa UTC)


def agora():
    return datetime.now(FUSO).replace(microsecond=0, tzinfo=None)


def _exigir_perfil(servidor, *perfis):
    if servidor.nivelAcesso not in perfis:
        raise ErroPermissao("Seu perfil (%s) não pode fazer esta ação." % servidor.nivelAcesso)


class Template:
    def __init__(self, linha):
        self.codigo = linha["codigo"]
        self.tipoDocumental = linha["tipoDocumental"]
        self.brasao = linha["brasao"]
        self.layout = linha["layout"]
        self.ativo = bool(linha["ativo"])

    @classmethod
    def buscar(cls, db, codigo):
        linha = db.execute("SELECT * FROM template WHERE codigo = ?", (codigo,)).fetchone()
        if linha is None:
            raise ErroValidacao("Template não encontrado.")
        return cls(linha)

    @classmethod
    def listarAtivos(cls, db):
        return [cls(l) for l in db.execute("SELECT * FROM template WHERE ativo = 1 ORDER BY ordem")]

    def carregarLayout(self):
        return self.layout

    def validarAtivo(self):
        return self.ativo


class Servidor:
    def __init__(self, linha):
        self.matricula = linha["matricula"]
        self.nome = linha["nome"]
        self.cargo = linha["cargo"]
        self.nivelAcesso = linha["nivelAcesso"]
        self.ativo = bool(linha["ativo"])

    @staticmethod
    def autenticar(db, credencial):
        """Simula o AD/LDAP: a credencial é apenas a matrícula."""
        linha = db.execute(
            "SELECT * FROM servidor WHERE matricula = ? AND ativo = 1", (credencial,)).fetchone()
        if linha is None:
            raise ErroPermissao("Servidor não encontrado ou inativo.")
        return (Dpo if linha["nivelAcesso"] == "DPO" else Servidor)(linha)

    def instanciarTemplate(self, db, template, quando=None):
        """RF-00 e RF-01: cria a minuta já com número, data e emissor preenchidos."""
        _exigir_perfil(self, "Redator")
        if not template.validarAtivo():
            raise ErroValidacao("Este template está inativo.")
        quando = quando or agora()
        with transacao(db):
            sequencial = db.execute(
                "SELECT COALESCE(MAX(sequencial), 0) + 1 FROM documento WHERE template = ? AND ano = ?",
                (template.codigo, quando.year)).fetchone()[0]
            numero = "%s Nº %03d/%d" % (template.tipoDocumental, sequencial, quando.year)
            novo_id = db.execute(
                "INSERT INTO documento (template, ano, sequencial, numeroSequencial, dataCriacao,"
                " status, ultimaAlteracao, emissor) VALUES (?, ?, ?, ?, ?, ?, ?, ?) RETURNING id",
                (template.codigo, quando.year, sequencial, numero, quando.date().isoformat(),
                 RASCUNHO, quando.isoformat(), self.matricula)).fetchone()[0]
        return Documento.buscar(db, novo_id)


class Dpo(Servidor):
    """Todo DPO é um Servidor, mas só ele pode anonimizar (RF-09)."""

    def anonimizarDocumento(self, db, doc, trechos, ip, quando=None):
        if doc.status != CONSOLIDADO:
            raise ErroEstado("Só documentos consolidados podem ser anonimizados.")
        quando = quando or agora()
        versao = Versao.ultima(db, doc.id)
        via = ViaPublica.aplicarTarjaIrreversivel(doc, versao, trechos)
        with transacao(db):
            db.execute(
                "INSERT INTO via_publica VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                ("VP-%d-%04d" % (quando.year, doc.id), doc.id, via["assunto"], via["destinatario"],
                 via["ementa"], via["conteudo"], quando.isoformat(), via["hash"]))
            doc.publicar(db, self, ip, quando)
        return ViaPublica.buscar(db, doc.id)


class Versao:
    def __init__(self, linha):
        for campo in ("id", "documento", "numero", "assunto", "destinatario", "ementa",
                      "conteudo", "dataSalvamento"):
            setattr(self, campo, linha[campo])
        self.congelada = bool(linha["congelada"])

    @classmethod
    def listar(cls, db, documento_id):
        return [cls(l) for l in db.execute(
            "SELECT * FROM versao WHERE documento = ? ORDER BY id", (documento_id,))]

    @classmethod
    def ultima(cls, db, documento_id):
        versoes = cls.listar(db, documento_id)
        return versoes[-1] if versoes else None

    @staticmethod
    def proximoNumero(atual, tipo):
        """RF-04: rascunho soma 0.1 (v1.9 -> v1.10); consolidação vira v2.0."""
        if not atual:
            return "v1.0"
        maior, menor = map(int, atual[1:].split("."))
        if tipo == "consolidacao":
            return "v%d.0" % (maior + 1)
        return "v%d.%d" % (maior, menor + 1)

    @classmethod
    def gerarIncremento(cls, db, doc, tipo, assunto, destinatario, ementa, conteudo, quando):
        numero = cls.proximoNumero(doc.versaoAtual, tipo)
        cls.congelar(db, doc.id)  # a edição anterior fica congelada
        db.execute(
            "INSERT INTO versao (documento, numero, assunto, destinatario, ementa, conteudo,"
            " dataSalvamento) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (doc.id, numero, assunto, destinatario, ementa, conteudo, quando.isoformat()))
        return numero

    @staticmethod
    def congelar(db, documento_id):
        db.execute("UPDATE versao SET congelada = 1 WHERE documento = ?", (documento_id,))

    def textoCompleto(self):
        return "Assunto: %s\nDestinatário: %s\nEmenta: %s\n\n%s" % (
            self.assunto, self.destinatario, self.ementa, self.conteudo)

    def compararDiff(self, outra):
        """RF-06: lista de (sinal, linha): '+' adição, '-' exclusão, ' ' igual."""
        return [(l[0], l[2:]) for l in difflib.ndiff(
            self.textoCompleto().splitlines(), outra.textoCompleto().splitlines())
            if l[0] != "?"]


class LogAuditavel:
    @staticmethod
    def registrarLog(db, documento_id, versao, idAutor, ip, acao, quando):
        """RF-05. Deve ser chamado dentro da mesma transação da mudança."""
        try:
            db.execute(
                "INSERT INTO log_auditavel (documento, versao, idAutor, ipOrigem, dataHora,"
                " acaoExecutada) VALUES (?, ?, ?, ?, ?, ?)",
                (documento_id, versao, idAutor, ip, quando.isoformat(), acao))
        except Exception as erro:
            raise ErroAuditoria("Falha ao gravar o log de auditoria: %s." % erro) from erro

    @staticmethod
    def consultarHistorico(db, documento_id):
        return db.execute(
            "SELECT l.*, COALESCE(s.nome, 'Relógio do sistema') AS autor FROM log_auditavel l"
            " LEFT JOIN servidor s ON s.matricula = l.idAutor"
            " WHERE documento = ? ORDER BY idLog", (documento_id,)).fetchall()


class Documento:
    CAMPOS = ("id", "template", "numeroSequencial", "dataCriacao", "assunto", "destinatario",
              "ementa", "status", "versaoAtual", "ultimaAlteracao", "emissor", "motivoRevogacao")

    def __init__(self, linha):
        for campo in self.CAMPOS:
            setattr(self, campo, linha[campo])

    @classmethod
    def buscar(cls, db, documento_id):
        linha = db.execute("SELECT * FROM documento WHERE id = ?", (documento_id,)).fetchone()
        if linha is None:
            raise ErroValidacao("Documento não encontrado.")
        return cls(linha)

    def recarregar(self, db):
        self.__dict__.update(Documento.buscar(db, self.id).__dict__)

    def autopreencherMetadados(self, db):
        """RF-01: troca as marcações do layout pelos valores reais."""
        template = Template.buscar(db, self.template)
        emissor = db.execute("SELECT * FROM servidor WHERE matricula = ?", (self.emissor,)).fetchone()
        data = datetime.fromisoformat(self.dataCriacao).strftime("%d/%m/%Y")
        texto = template.carregarLayout()
        for marca, valor in (("{DATA}", data), ("{NUMERO}", self.numeroSequencial),
                             ("{EMISSOR}", emissor["nome"]), ("{CARGO}", emissor["cargo"])):
            texto = texto.replace(marca, valor)
        return texto

    @staticmethod
    def validarCamposObrigatorios(assunto, destinatario):
        """RF-03, tabela de decisão T-01 do P2."""
        sem_assunto, sem_destinatario = not assunto.strip(), not destinatario.strip()
        if sem_assunto and sem_destinatario:
            raise ErroValidacao("Assunto e Destinatário são obrigatórios.",
                                ("assunto", "destinatario"))
        if sem_assunto:
            raise ErroValidacao("Assunto é obrigatório.", ("assunto",))
        if sem_destinatario:
            raise ErroValidacao("Destinatário é obrigatório.", ("destinatario",))

    def podeEditar(self, servidor):
        if self.status not in EDITAVEIS:
            return False
        return servidor.nivelAcesso == "Gestor" or (
            servidor.nivelAcesso == "Redator" and servidor.matricula == self.emissor)

    def salvarMinuta(self, db, autor, ip, assunto, destinatario, ementa, conteudo, quando=None):
        """RF-03 valida, RF-04 versiona e RF-05 registra, tudo na mesma transação."""
        self.recarregar(db)
        if self.status not in EDITAVEIS:
            raise ErroEstado("Um documento '%s' não pode ser editado." % self.status)
        if not self.podeEditar(autor):
            raise ErroPermissao("Você não pode editar este documento.")
        assunto, destinatario, ementa = assunto.strip(), destinatario.strip(), ementa.strip()
        conteudo = conteudo.replace("\r\n", "\n").strip()
        self.validarCamposObrigatorios(assunto, destinatario)

        anterior = Versao.ultima(db, self.id)
        if anterior and (anterior.assunto, anterior.destinatario, anterior.ementa,
                         anterior.conteudo) == (assunto, destinatario, ementa, conteudo):
            raise ErroValidacao("Nada foi alterado desde a %s." % anterior.numero)

        quando = quando or agora()
        try:
            with transacao(db):
                numero = Versao.gerarIncremento(
                    db, self, "rascunho", assunto, destinatario, ementa, conteudo, quando)
                db.execute(
                    "UPDATE documento SET assunto = ?, destinatario = ?, ementa = ?,"
                    " versaoAtual = ?, ultimaAlteracao = ? WHERE id = ?",
                    (assunto, destinatario, ementa, numero, quando.isoformat(), self.id))
                LogAuditavel.registrarLog(
                    db, self.id, numero, autor.matricula, ip, "salvamento", quando)
        except ErroAuditoria:
            self.marcarFalhaAuditoria(db)  # UC-01, fluxo alternativo 4a
            raise
        self.recarregar(db)
        return numero

    def marcarFalhaAuditoria(self, db):
        db.execute("UPDATE documento SET status = ? WHERE id = ?", (FALHA, self.id))
        self.status = FALHA

    def _mudarEstado(self, db, novo, origens, autor, ip, acao, quando=None):
        """Uma transição da máquina de estados, sempre registrada no log."""
        self.recarregar(db)
        if self.status not in origens:
            raise ErroEstado("Ação não permitida para um documento '%s'." % self.status)
        quando = quando or agora()
        db.execute("UPDATE documento SET status = ?, ultimaAlteracao = ? WHERE id = ?",
                   (novo, quando.isoformat(), self.id))
        LogAuditavel.registrarLog(db, self.id, self.versaoAtual, autor, ip, acao, quando)
        self.status = novo

    def iniciarRevisao(self, db, gestor, ip, quando=None):
        _exigir_perfil(gestor, "Gestor")
        self.recarregar(db)
        if not self.versaoAtual:
            raise ErroEstado("Salve a minuta antes de iniciar a revisão.")
        with transacao(db):
            self._mudarEstado(db, REVISAO, (RASCUNHO,), gestor.matricula, ip,
                              "início de revisão", quando)

    def retomarRascunho(self, db, autor, ip, quando=None):
        _exigir_perfil(autor, "Gestor", "Redator")
        with transacao(db):
            self._mudarEstado(db, RASCUNHO, (REVISAO, FALHA), autor.matricula, ip,
                              "retorno para rascunho", quando)

    def consolidar(self, db, gestor, ip, quando=None):
        _exigir_perfil(gestor, "Gestor")
        self.recarregar(db)
        if self.status != REVISAO:
            raise ErroEstado("Só um documento em revisão pode ser consolidado.")
        quando = quando or agora()
        ultima = Versao.ultima(db, self.id)
        with transacao(db):
            numero = Versao.gerarIncremento(
                db, self, "consolidacao", ultima.assunto, ultima.destinatario,
                ultima.ementa, ultima.conteudo, quando)
            Versao.congelar(db, self.id)
            db.execute("UPDATE documento SET versaoAtual = ? WHERE id = ?", (numero, self.id))
            self._mudarEstado(db, CONSOLIDADO, (REVISAO,), gestor.matricula, ip,
                              "consolidação", quando)
            AcervoDigital.indexarDocumento(db, self.id)

    def publicar(self, db, dpo, ip, quando):
        """Chamado por Dpo.anonimizarDocumento, dentro da transação dele."""
        _exigir_perfil(dpo, "DPO")
        self._mudarEstado(db, PUBLICADO, (CONSOLIDADO,), dpo.matricula, ip,
                          "anonimização e publicação", quando)
        AcervoDigital.indexarDocumento(db, self.id)

    def revogar(self, db, gestor, ip, motivo, quando=None):
        _exigir_perfil(gestor, "Gestor")
        if not motivo.strip():
            raise ErroValidacao("Informe o motivo da revogação.", ("motivo",))
        with transacao(db):
            self._mudarEstado(db, REVOGADO, (CONSOLIDADO, PUBLICADO), gestor.matricula, ip,
                              "revogação: " + motivo.strip(), quando)
            db.execute("UPDATE documento SET motivoRevogacao = ? WHERE id = ?",
                       (motivo.strip(), self.id))
        self.recarregar(db)

    def cancelar(self, db, autor, ip, quando=None):
        _exigir_perfil(autor, "Gestor", "Redator")
        if autor.nivelAcesso == "Redator" and autor.matricula != self.emissor:
            raise ErroPermissao("Só o autor ou o gestor podem cancelar a minuta.")
        with transacao(db):
            self._mudarEstado(db, CANCELADO, (RASCUNHO, REVISAO, FALHA), autor.matricula, ip,
                              "cancelamento", quando)

    def arquivarPorPrazo(self, db, quando=None):
        """Evento de relógio: mais de 30 dias sem alteração (exatos 30 não arquiva)."""
        quando = quando or agora()
        self.recarregar(db)
        parado = quando - datetime.fromisoformat(self.ultimaAlteracao)
        if self.status not in EDITAVEIS or parado <= PRAZO_INATIVIDADE:
            return False
        with transacao(db):
            self._mudarEstado(db, ARQUIVADO, EDITAVEIS, "relogio", "-",
                              "arquivamento por prazo", quando)
        return True


class ViaPublica:
    def __init__(self, linha):
        for campo in ("codigoPublicacao", "documento", "assunto", "destinatario", "ementa",
                      "conteudoTarjado", "dataAnonimizacao", "hashIntegridade"):
            setattr(self, campo, linha[campo])

    @classmethod
    def buscar(cls, db, documento_id):
        linha = db.execute("SELECT * FROM via_publica WHERE documento = ?", (documento_id,)).fetchone()
        return cls(linha) if linha else None

    @staticmethod
    def aplicarTarjaIrreversivel(doc, versao, trechos):
        """RF-09: troca CPFs e os trechos escolhidos por tarja, só na cópia pública."""
        trechos = sorted({t.strip() for t in trechos if len(t.strip()) >= 3}, key=len, reverse=True)
        total = 0

        def tarjar(texto):
            nonlocal total
            texto, n = PADRAO_CPF.subn(TARJA, texto)
            total += n
            for trecho in trechos:
                texto, n = re.subn(re.escape(trecho), TARJA, texto, flags=re.IGNORECASE)
                total += n
            return texto

        via = {campo: tarjar(getattr(versao, campo))
               for campo in ("assunto", "destinatario", "ementa", "conteudo")}
        if total == 0:
            raise ErroValidacao("Nenhum dado pessoal foi encontrado. Informe o trecho a tarjar.",
                                ("trechos",))
        via["hash"] = hashlib.sha256("\n".join(via.values()).encode("utf-8")).hexdigest()
        return via


class AcervoDigital:
    nomeAcervo = "Acervo Digital SGDO"

    @staticmethod
    def indexarDocumento(db, documento_id):
        doc = Documento.buscar(db, documento_id)
        v = Versao.ultima(db, documento_id)
        restrito = "\n".join((doc.numeroSequencial, v.assunto, v.destinatario, v.ementa, v.conteudo))
        via = ViaPublica.buscar(db, documento_id)
        publico = restrito if via is None else "\n".join(
            (doc.numeroSequencial, via.assunto, via.destinatario, via.ementa, via.conteudoTarjado))
        db.execute(
            "INSERT INTO indice (documento, textoRestrito, textoPublico) VALUES (?, ?, ?)"
            " ON CONFLICT (documento) DO UPDATE SET textoRestrito = excluded.textoRestrito,"
            " textoPublico = excluded.textoPublico",
            (documento_id, normalizar(restrito), normalizar(publico)))

    @staticmethod
    def pesquisarPorTermo(db, termo, usuario):
        """RF-07. Quem não é Gestor nem DPO pesquisa só o texto público."""
        coluna = "textoRestrito" if usuario.nivelAcesso in ("Gestor", "DPO") else "textoPublico"
        sql = "SELECT d.* FROM documento d JOIN indice i ON i.documento = d.id"
        parametros = ()
        palavras = normalizar(termo.strip()).split()  # cada palavra digitada precisa aparecer
        if palavras:
            sql += " WHERE " + " AND ".join("strpos(i.%s, ?) > 0" % coluna for _ in palavras)
            parametros = tuple(palavras)
        linhas = db.execute(sql + " ORDER BY d.dataCriacao DESC, d.id DESC", parametros)
        return [Documento(l) for l in linhas.fetchall()]

    @staticmethod
    def aplicarFiltros(documentos, dIni="", dFim="", tipo="", st=""):
        """RF-08: período, tipo documental e status (Ativo ou Revogado)."""
        if dIni and dFim and dIni > dFim:
            raise ErroValidacao("Período inválido: a data inicial é depois da final.",
                                ("dini", "dfim"))
        ativos = (CONSOLIDADO, PUBLICADO)
        return [d for d in documentos
                if (not dIni or d.dataCriacao >= dIni)
                and (not dFim or d.dataCriacao <= dFim)
                and (not tipo or d.template == tipo)
                and (st != "Ativo" or d.status in ativos)
                and (st != "Revogado" or d.status == REVOGADO)]


def podeVerOriginal(db, usuario, doc):
    """Minutas e originais anonimizados são restritos."""
    if usuario.nivelAcesso in ("Gestor", "DPO") or usuario.matricula == doc.emissor:
        return True
    return doc.status in NO_ACERVO and ViaPublica.buscar(db, doc.id) is None


def verificarPrazos(db, quando=None):
    """Evento de relógio: arquiva as minutas paradas há mais de 30 dias."""
    for linha in db.execute("SELECT * FROM documento WHERE status IN (?, ?)", EDITAVEIS).fetchall():
        Documento(linha).arquivarPorPrazo(db, quando)
