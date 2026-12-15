"""Aplicação web (WSGI): recebe os pedidos do navegador e chama o domínio.

WSGI é o padrão que a Vercel (e qualquer servidor Python) entende: uma função
aplicacao(ambiente, start_response). Localmente usamos o servidor do wsgiref.
"""
import os
import re
import sys
import threading
import traceback
from http.client import responses
from http.cookies import SimpleCookie
from socketserver import ThreadingMixIn
from urllib.parse import parse_qs, urlencode, urlsplit
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

from . import dominio as d
from . import telas
from .banco import conectar, reiniciar, transacao
from .dados import popular
from .estilo import CSS
from .inicio import preparar

POR_PAGINA = 8


class Cabecalhos:
    """Leitura dos cabeçalhos HTTP a partir do ambiente WSGI."""

    def __init__(self, ambiente):
        self.ambiente = ambiente

    def get(self, nome, padrao=None):
        chave = nome.upper().replace("-", "_")
        if chave not in ("CONTENT_LENGTH", "CONTENT_TYPE"):
            chave = "HTTP_" + chave
        return self.ambiente.get(chave, padrao)


class Pedido:
    def __init__(self, ambiente, destino):
        self.ambiente = ambiente
        self.destino = destino
        self.headers = Cabecalhos(ambiente)
        self.client_address = (self.ip_do_cliente(),)
        self.consulta = {}
        self.form = {}
        self.resposta = None  # (código, cabeçalhos, corpo)

    def ip_do_cliente(self):
        # Na Vercel o IP real vem em X-Forwarded-For; localmente não se confia nesse cabeçalho.
        if os.environ.get("VERCEL"):
            encaminhado = self.headers.get("X-Forwarded-For")
            if encaminhado:
                return encaminhado.split(",")[0].strip()[:45]
        return self.ambiente.get("REMOTE_ADDR", "-")

    # ---------- entrada e saída ----------
    def responder(self, corpo, codigo=200, tipo="text/html; charset=utf-8", extras=(),
                  cache="no-store"):
        dados = corpo.encode("utf-8")
        cabecalhos = [("Content-Type", tipo), ("Content-Length", str(len(dados))),
                      ("Cache-Control", cache)] + list(extras)
        self.resposta = (codigo, cabecalhos, dados)

    def redirecionar(self, url, tipo=None, mensagem=None, cookie=None):
        if mensagem:
            url += ("&" if "?" in url else "?") + urlencode({"tipo": tipo, "msg": mensagem})
        extras = [("Location", url)]
        if cookie is not None:
            seguro = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
            extras.append(("Set-Cookie", "sgdo=%s; Path=/; HttpOnly; SameSite=Strict%s" % (cookie, seguro)))
        self.responder("", 303, extras=extras)

    def usuario(self, db):
        cookie = SimpleCookie(self.headers.get("Cookie", ""))
        try:
            return d.Servidor.autenticar(db, cookie["sgdo"].value)
        except (KeyError, d.ErroPermissao):
            return None

    def mostrar(self, db, titulo, corpo, usuario, ativo="", aviso=None, codigo=200):
        if aviso is None and "msg" in self.consulta:
            aviso = (self.consulta.get("tipo", "ok"), self.consulta["msg"])
        self.responder(telas.pagina(titulo, corpo, usuario, ativo, aviso), codigo)

    # ---------- rotas ----------
    def atender(self):
        metodo = self.ambiente.get("REQUEST_METHOD", "GET")
        if metodo not in ("GET", "POST"):
            return self.responder("Método não permitido.", 405, "text/plain; charset=utf-8")
        url = urlsplit(self.ambiente.get("PATH_INFO") or "/")
        self.consulta = {k: v[0] for k, v in
                         parse_qs(self.ambiente.get("QUERY_STRING", "")).items()}
        if metodo == "POST":
            origem = self.headers.get("Origin")
            hosts = {self.headers.get("Host"), self.headers.get("X-Forwarded-Host")}
            if origem and urlsplit(origem).netloc not in hosts:
                return self.responder("Origem não permitida.", 403, "text/plain; charset=utf-8")
            try:
                tamanho = min(int(self.headers.get("Content-Length") or 0), 200_000)
            except ValueError:
                return self.responder("Pedido inválido.", 400, "text/plain; charset=utf-8")
            corpo = self.ambiente["wsgi.input"].read(tamanho).decode("utf-8", "replace")
            self.form = {k: v[0] for k, v in parse_qs(corpo, keep_blank_values=True).items()}
        if url.path == "/estilo.css":
            return self.responder(CSS, tipo="text/css; charset=utf-8", cache="public, max-age=300")

        db = conectar(self.destino)
        try:
            self.rotear(db, metodo, url.path)
        except d.ErroSGDO as erro:
            usuario = self.usuario(db)
            self.mostrar(db, "Atenção", '<a class="botao secundario" href="/painel">Voltar ao painel</a>',
                         usuario, aviso=("erro", str(erro)), codigo=400)
        finally:
            db.close()

    def rotear(self, db, metodo, caminho):
        if (metodo, caminho) == ("POST", "/entrar"):
            usuario = d.Servidor.autenticar(db, self.form.get("matricula", ""))
            return self.redirecionar("/painel", cookie=usuario.matricula)
        if caminho == "/sair":
            return self.redirecionar("/", cookie="; Max-Age=0")
        usuario = self.usuario(db)
        if usuario is None:
            if caminho != "/":
                return self.redirecionar("/")
            servidores = db.execute("SELECT * FROM servidor ORDER BY matricula").fetchall()
            return self.responder(telas.pagina("Entrar", telas.entrar(servidores)))

        if caminho in ("/", "/painel"):
            return self.painel(db, usuario)
        if caminho == "/novo":
            if metodo == "POST":
                template = d.Template.buscar(db, self.form.get("template", ""))
                doc = usuario.instanciarTemplate(db, template)
                return self.redirecionar("/doc/%d" % doc.id, "ok",
                                         "Minuta criada: %s." % doc.numeroSequencial)
            d._exigir_perfil(usuario, "Redator")
            return self.mostrar(db, "Novo documento", telas.novo(d.Template.listarAtivos(db)),
                                usuario, "novo")
        if caminho == "/acervo":
            return self.acervo(db, usuario)
        if (metodo, caminho) == ("GET", "/demo"):  # sem link em nenhuma tela
            falha = db.execute("SELECT falhaAuditoria FROM demonstracao").fetchone()[0]
            return self.mostrar(db, "Apoio", telas.demo(bool(falha)), usuario)
        if (metodo, caminho) == ("POST", "/demo/reiniciar"):
            reiniciar(db)
            popular(db)
            return self.redirecionar("/painel", "ok", "Dados de exemplo restaurados.")
        if (metodo, caminho) == ("POST", "/demo/falha"):
            with transacao(db):
                db.execute("UPDATE demonstracao SET falhaAuditoria = 1 - falhaAuditoria")
            return self.redirecionar("/demo")

        rota = re.fullmatch(r"/doc/(\d{1,9})(?:/(\w+))?", caminho)
        if rota:
            doc = d.Documento.buscar(db, int(rota.group(1)))
            operacao = rota.group(2)
            if metodo == "GET" and operacao is None:
                return self.documento(db, usuario, doc)
            if metodo == "GET" and operacao == "diff":
                return self.diff(db, usuario, doc)
            if metodo == "POST":
                return self.operar(db, usuario, doc, operacao)
        self.mostrar(db, "Não encontrada", "<h1>Página não encontrada</h1>", usuario, codigo=404)

    def resumo_para(self, db, usuario):
        """Quem não vê o original recebe Assunto/Destinatário tarjados."""
        def resumo(doc):
            via = d.ViaPublica.buscar(db, doc.id)
            if via and not d.podeVerOriginal(db, usuario, doc):
                return via.assunto, via.destinatario
            return doc.assunto, doc.destinatario
        return resumo

    def painel(self, db, usuario):
        d.verificarPrazos(db)
        todos = [d.Documento(l) for l in db.execute("SELECT * FROM documento ORDER BY id DESC")]
        visiveis = [x for x in todos
                    if x.status in d.NO_ACERVO or d.podeVerOriginal(db, usuario, x)]
        contagem = [(rotulo, sum(x.status in estados for x in visiveis)) for rotulo, estados in (
            ("Em rascunho", (d.RASCUNHO, d.FALHA)), ("Em revisão", (d.REVISAO,)),
            ("Consolidados", (d.CONSOLIDADO,)), ("Publicados", (d.PUBLICADO,)))]
        self.mostrar(db, "Painel",
                     telas.painel(usuario, visiveis, contagem, self.resumo_para(db, usuario)),
                     usuario, "painel")

    def acervo(self, db, usuario):
        filtros = {k: self.consulta.get(k, "") for k in ("q", "tipo", "status", "dini", "dfim")}
        erro, resultados = None, []
        try:
            resultados = d.AcervoDigital.aplicarFiltros(
                d.AcervoDigital.pesquisarPorTermo(db, filtros["q"], usuario),
                filtros["dini"], filtros["dfim"], filtros["tipo"], filtros["status"])
        except d.ErroValidacao as problema:
            erro = str(problema)
        total = len(resultados)
        paginas = max(1, -(-total // POR_PAGINA))
        try:
            atual = min(max(int(self.consulta.get("p", 1)), 1), paginas)
        except ValueError:
            atual = 1
        corpo = telas.acervo(
            filtros, d.Template.listarAtivos(db),
            resultados[(atual - 1) * POR_PAGINA:atual * POR_PAGINA], total, atual, paginas,
            self.resumo_para(db, usuario), erro,
            lambda n: "/acervo?" + urlencode(dict(filtros, p=n)))
        self.mostrar(db, "Acervo digital", corpo, usuario, "acervo",
                     ("erro", erro) if erro else None)

    def documento(self, db, usuario, doc, valores=None, erros=(), aviso=None):
        original = d.podeVerOriginal(db, usuario, doc)
        via = d.ViaPublica.buscar(db, doc.id)
        if not original and not (via and doc.status in d.NO_ACERVO):
            raise d.ErroPermissao("Você não tem acesso a esta minuta.")
        versao = d.Versao.ultima(db, doc.id)
        nivel = usuario.nivelAcesso
        dono = doc.emissor == usuario.matricula

        if valores is None and doc.podeEditar(usuario):
            valores = {
                "assunto": versao.assunto if versao else "",
                "destinatario": versao.destinatario if versao else "",
                "ementa": versao.ementa if versao else "",
                "conteudo": versao.conteudo if versao else doc.autopreencherMetadados(db)}

        if doc.podeEditar(usuario):
            principal = telas.editor(doc, valores, erros)
        elif not original:
            principal = telas.folha(doc.numeroSequencial, via.assunto, via.destinatario,
                                    via.conteudoTarjado)
        elif versao:
            principal = telas.folha(doc.numeroSequencial, versao.assunto, versao.destinatario,
                                    versao.conteudo)
        else:
            principal = '<div class="vazio">Minuta ainda sem versão salva.</div>'

        botoes = ""
        if nivel == "Gestor" and doc.status == d.RASCUNHO and versao:
            botoes += telas.acao(doc, "revisao", "Iniciar revisão", "")
        if nivel == "Gestor" and doc.status == d.REVISAO:
            botoes += telas.acao(doc, "consolidar", "Consolidar no acervo", "")
            botoes += telas.acao(doc, "retomar", "Devolver para rascunho")
        if doc.status == d.FALHA and (nivel == "Gestor" or dono):
            botoes += telas.acao(doc, "retomar", "Retomar rascunho", "")
        if doc.status in (d.RASCUNHO, d.REVISAO, d.FALHA) and (nivel == "Gestor" or (nivel == "Redator" and dono)):
            botoes += telas.acao(doc, "cancelar", "Cancelar minuta", "perigo")

        painel_extra = ""
        if nivel == "DPO" and doc.status == d.CONSOLIDADO:
            painel_extra += """<section class="cartao"><h3>Anonimização (LGPD)</h3>
<p class="nota">CPFs são tarjados automaticamente. Liste outros trechos, um por linha.</p>%s</section>""" % telas.acao(
                doc, "anonimizar", "Tarjar e publicar", "",
                '<textarea name="trechos" rows="3" aria-label="Trechos a tarjar">%s</textarea>'
                % telas.e(doc.destinatario))
        if nivel == "Gestor" and doc.status in (d.CONSOLIDADO, d.PUBLICADO):
            painel_extra += '<section class="cartao"><h3>Revogar</h3>%s</section>' % telas.acao(
                doc, "revogar", "Revogar documento", "perigo",
                '<input name="motivo" placeholder="Motivo da revogação" aria-label="Motivo" required>')
        if via and original:
            painel_extra += """<section class="cartao"><h3>Via pública %s</h3><p class="nota">SHA-256: %s…</p>
<details><summary>Ver como o público vê</summary>%s</details></section>""" % (
                telas.e(via.codigoPublicacao), telas.e(via.hashIntegridade[:16]),
                telas.folha(doc.numeroSequencial, via.assunto, via.destinatario, via.conteudoTarjado))
        if original:
            painel_extra += telas.historico(doc, d.Versao.listar(db, doc.id),
                                            d.LogAuditavel.consultarHistorico(db, doc.id))
        if doc.status in d.NO_ACERVO:
            botoes += '<a class="botao secundario" href="javascript:window.print()">Imprimir</a>'

        revogado = ""
        if doc.status == d.REVOGADO:
            revogado = '<div class="aviso erro">Documento revogado. Motivo: %s</div>' % telas.e(doc.motivoRevogacao)
        corpo = """<header><div><h1>%s</h1><p class="nota">%s · criado em %s · versão %s</p></div>
<div class="acoes">%s</div></header>%s<div class="colunas"><div>%s</div><div>%s</div></div>""" % (
            telas.e(doc.numeroSequencial), telas.selo(doc.status), telas.data_br(doc.dataCriacao),
            telas.e(doc.versaoAtual or "ainda não salva"), botoes, revogado, principal, painel_extra)
        self.mostrar(db, doc.numeroSequencial, corpo, usuario, aviso=aviso,
                     codigo=400 if aviso else 200)

    def diff(self, db, usuario, doc):
        if not d.podeVerOriginal(db, usuario, doc):
            raise d.ErroPermissao("O histórico deste documento é restrito.")
        versoes = {str(v.id): v for v in d.Versao.listar(db, doc.id)}
        try:
            a, b = versoes[self.consulta["a"]], versoes[self.consulta["b"]]
        except KeyError:
            raise d.ErroValidacao("Escolha duas versões deste documento.")
        self.mostrar(db, "Comparação", telas.diff(doc, a, b, a.compararDiff(b)), usuario)

    def operar(self, db, usuario, doc, operacao):
        ip = self.client_address[0]
        destino = "/doc/%d" % doc.id
        try:
            if operacao == "salvar":
                valores = {k: self.form.get(k, "") for k in
                           ("assunto", "destinatario", "ementa", "conteudo")}
                try:
                    numero = doc.salvarMinuta(db, usuario, ip, **valores)
                except d.ErroValidacao as erro:
                    return self.documento(db, usuario, doc, valores, erro.campos, ("erro", str(erro)))
                return self.redirecionar(destino, "ok", "Versão %s salva e registrada no log." % numero)
            if operacao == "revisao":
                doc.iniciarRevisao(db, usuario, ip)
                mensagem = "Revisão iniciada."
            elif operacao == "consolidar":
                doc.consolidar(db, usuario, ip)
                mensagem = "Documento consolidado e indexado no acervo."
            elif operacao == "retomar":
                doc.retomarRascunho(db, usuario, ip)
                mensagem = "O documento voltou para rascunho."
            elif operacao == "cancelar":
                doc.cancelar(db, usuario, ip)
                mensagem = "Minuta cancelada."
            elif operacao == "revogar":
                doc.revogar(db, usuario, ip, self.form.get("motivo", ""))
                mensagem = "Documento revogado."
            elif operacao == "anonimizar":
                if not isinstance(usuario, d.Dpo):
                    raise d.ErroPermissao("Só o DPO pode anonimizar.")
                usuario.anonimizarDocumento(db, doc, self.form.get("trechos", "").splitlines(), ip)
                mensagem = "Via pública gerada. O original continua restrito."
            else:
                raise d.ErroValidacao("Operação desconhecida.")
        except d.ErroAuditoria:
            doc.recarregar(db)
            return self.redirecionar(destino, "erro",
                                     "BLOQUEADO: o log de auditoria falhou, então nada foi gravado.")
        except d.ErroSGDO as erro:
            return self.redirecionar(destino, "erro", str(erro))
        self.redirecionar(destino, "ok", mensagem)


def pagina_erro(titulo, detalhe):
    detalhe = re.sub(r"(?i)password=\S+", "password=***", detalhe)
    return ("<!doctype html><html lang='pt-BR'><meta charset='utf-8'><title>SGDO</title>"
            "<body style='font:16px system-ui;max-width:640px;margin:60px auto;padding:0 20px'>"
            "<h1>%s</h1><pre style='white-space:pre-wrap;background:#f4f5f7;padding:12px'>%s</pre></body>"
            % (telas.e(titulo), telas.e(detalhe)))


def criar_aplicacao(destino):
    """Devolve a aplicação WSGI. 'destino' é a URL do PostgreSQL ou o caminho do arquivo SQLite."""
    estado = {"pronto": False}
    trava = threading.Lock()

    def aplicacao(ambiente, start_response):
        try:
            if (ambiente.get("PATH_INFO") or "/") == "/saude":  # verificação de funcionamento, sem banco
                corpo = b"ok"
                start_response("200 OK", [("Content-Type", "text/plain"), ("Content-Length", "2")])
                return [corpo]
            if not destino:
                raise RuntimeError("Falta configurar a variável de ambiente DATABASE_URL "
                                   "com o endereço do banco (Supabase). [caminho: %s]"
                                   % ambiente.get("PATH_INFO"))
            if not estado["pronto"]:
                with trava:
                    if not estado["pronto"]:
                        preparar(destino)
                        estado["pronto"] = True
            pedido = Pedido(ambiente, destino)
            pedido.atender()
            codigo, cabecalhos, corpo = pedido.resposta
        except Exception as erro:
            if destino:
                traceback.print_exc(file=sys.stderr)
            linhas = str(erro).splitlines()
            corpo = pagina_erro("Não foi possível usar o banco de dados",
                                "%s: %s" % (type(erro).__name__, linhas[0][:300] if linhas else "")
                                ).encode("utf-8")
            codigo = 500
            cabecalhos = [("Content-Type", "text/html; charset=utf-8"),
                          ("Content-Length", str(len(corpo)))]
        start_response("%d %s" % (codigo, responses.get(codigo, "")), cabecalhos)
        return [corpo]

    return aplicacao


class _Servidor(ThreadingMixIn, WSGIServer):
    daemon_threads = True


class _Silencioso(WSGIRequestHandler):
    def log_message(self, *args):
        pass


def criar_servidor(destino, porta=8000):
    """Servidor local (127.0.0.1) para uso no próprio computador e nos testes."""
    return make_server("127.0.0.1", porta, criar_aplicacao(destino),
                       server_class=_Servidor, handler_class=_Silencioso)
