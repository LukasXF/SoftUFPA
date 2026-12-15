"""Camada de apresentação: monta o HTML. Todo texto do usuário passa por e()."""
from datetime import datetime
from html import escape

from . import dominio as d


def e(valor):
    return escape(str(valor), quote=True)


def data_br(iso, hora=False):
    return datetime.fromisoformat(iso).strftime("%d/%m/%Y %H:%M" if hora else "%d/%m/%Y")


def selo(status):
    return '<span class="selo s-%s">%s</span>' % (e(d.normalizar(status).replace(" ", "-")), e(status))


BRASAO = """<svg class="brasao" viewBox="0 0 48 56" aria-hidden="true">
<path d="M24 2 45 9v18c0 14-9 23-21 27C12 50 3 41 3 27V9z" fill="none" stroke="currentColor" stroke-width="2.5"/>
<path d="M13 19h22M13 27h22M13 35h14" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"/></svg>"""


def pagina(titulo, corpo, usuario=None, ativo="", aviso=None):
    mensagem = ""
    if aviso:
        mensagem = '<div class="aviso %s" role="alert">%s</div>' % (e(aviso[0]), e(aviso[1]))
    if usuario is None:
        moldura = '<main class="entrada">%s%s</main>' % (mensagem, corpo)
    else:
        def item(url, rotulo, chave):
            return '<a href="%s" class="%s">%s</a>' % (url, "ativo" if chave == ativo else "", rotulo)

        menu = item("/painel", "Painel", "painel")
        if usuario.nivelAcesso == "Redator":
            menu += item("/novo", "Novo documento", "novo")
        menu += item("/acervo", "Acervo digital", "acervo")
        moldura = """<aside>
<div class="marca">%s<div><strong>SGDO</strong><small>Documentos Oficiais</small></div></div>
<nav>%s</nav>
<div class="quem"><strong>%s</strong><small>%s</small><a href="/sair">Trocar de usuário</a></div>
</aside><main>%s%s</main>""" % (
            BRASAO, menu, e(usuario.nome), e(usuario.cargo), mensagem, corpo)
    return """<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s · SGDO</title><link rel="stylesheet" href="/estilo.css"></head><body>%s</body></html>""" % (
        e(titulo), moldura)


def entrar(servidores):
    cartoes = "".join(
        """<button name="matricula" value="%s"><span class="avatar">%s</span>
<strong>%s</strong><small>%s</small><em>%s</em></button>""" % (
            e(s["matricula"]), e(s["nome"][0]), e(s["nome"]), e(s["cargo"]), e(s["nivelAcesso"]))
        for s in servidores)
    return """<div class="marca grande">%s<div><strong>SGDO</strong>
<small>Sistema de Gestão e Automação de Documentos Oficiais</small></div></div>
<h1>Quem está acessando?</h1>
<form method="post" action="/entrar" class="perfis">%s</form>""" % (BRASAO, cartoes)


def tabela(documentos, vazio, resumo=None):
    if not documentos:
        return '<div class="vazio">%s</div>' % e(vazio)
    linhas = ""
    for doc in documentos:
        assunto, destinatario = resumo(doc) if resumo else (doc.assunto, doc.destinatario)
        linhas += """<tr><td><a href="/doc/%d">%s</a></td><td>%s<small>%s</small></td>
<td>%s</td><td>%s</td><td>%s</td></tr>""" % (
            doc.id, e(doc.numeroSequencial), e(assunto or "(ainda não salvo)"), e(destinatario),
            data_br(doc.dataCriacao), e(doc.versaoAtual or "—"), selo(doc.status))
    return """<div class="cartao rolagem"><table><thead><tr><th>Número</th><th>Assunto / Destinatário</th>
<th>Data</th><th>Versão</th><th>Status</th></tr></thead><tbody>%s</tbody></table></div>""" % linhas


def painel(usuario, documentos, contagem, resumo):
    caixas = "".join('<div class="cartao numero"><strong>%d</strong><span>%s</span></div>' % (n, e(r))
                     for r, n in contagem)
    botao = '<a class="botao" href="/novo">+ Novo documento</a>' if usuario.nivelAcesso == "Redator" else ""
    return """<header><div><h1>Olá, %s</h1><p class="nota">Documentos que você pode acompanhar.</p></div>%s</header>
<div class="numeros">%s</div>%s""" % (
        e(usuario.nome.split()[0]), botao, caixas,
        tabela(documentos, "Nenhum documento por aqui ainda.", resumo))


def novo(templates):
    cartoes = "".join(
        '<button name="template" value="%s">%s<strong>%s</strong><small>Template oficial</small></button>'
        % (e(t.codigo), BRASAO, e(t.tipoDocumental)) for t in templates)
    return """<header><div><h1>Novo documento</h1>
<p class="nota">Escolha o modelo. Número, data e emissor são preenchidos automaticamente.</p></div></header>
<form method="post" action="/novo" class="modelos">%s</form>""" % cartoes


def folha(numero, assunto, destinatario, conteudo):
    return """<article class="folha">%s<div class="orgao">ÓRGÃO PÚBLICO<br>
<small>Gestão de Documentos Oficiais</small></div>
<h2>%s</h2><p><b>Assunto:</b> %s<br><b>Destinatário:</b> %s</p><pre>%s</pre></article>""" % (
        BRASAO, e(numero.upper()), e(assunto), e(destinatario), e(conteudo))


def acao(doc, nome, rotulo, classe="secundario", extra=""):
    return '<form method="post" action="/doc/%d/%s">%s<button class="botao %s">%s</button></form>' % (
        doc.id, nome, extra, classe, rotulo)


def editor(doc, valores, erros):
    def campo(nome, rotulo, obrigatorio=False):
        return '<label class="%s">%s%s<input name="%s" value="%s" maxlength="200"></label>' % (
            "erro" if nome in erros else "", rotulo, " *" if obrigatorio else "", nome,
            e(valores[nome]))

    return """<form method="post" action="/doc/%d/salvar" class="cartao editor">
%s%s%s<label>Texto do documento<textarea name="conteudo" rows="16">%s</textarea></label>
<button class="botao">Salvar versão</button></form>""" % (
        doc.id, campo("assunto", "Assunto", True), campo("destinatario", "Destinatário", True),
        campo("ementa", "Ementa (resumo pesquisável)"), e(valores["conteudo"]))


def historico(doc, versoes, registros):
    linhas = "".join("<li><b>%s</b> %s<small>%s · %s · IP %s</small></li>" % (
        e(r["versao"]), e(r["acaoExecutada"]), e(r["autor"]), data_br(r["dataHora"], True),
        e(r["ipOrigem"])) for r in reversed(registros))
    comparar = ""
    if len(versoes) >= 2:
        def opcoes(marcada):
            return "".join('<option value="%d" %s>%s</option>' % (
                v.id, "selected" if v.id == marcada else "", e(v.numero)) for v in versoes)

        comparar = """<form method="get" action="/doc/%d/diff" class="comparar">
<select name="a" aria-label="Versão antiga">%s</select><span>→</span>
<select name="b" aria-label="Versão nova">%s</select>
<button class="botao secundario">Comparar</button></form>""" % (
            doc.id, opcoes(versoes[-2].id), opcoes(versoes[-1].id))
    return """<section class="cartao"><h3>Versões e auditoria</h3>%s
<ul class="linha-tempo">%s</ul></section>""" % (comparar, linhas or "<li>Nada salvo ainda.</li>")


def diff(doc, a, b, linhas):
    classes = {"+": "mais", "-": "menos", " ": ""}
    corpo = "".join('<div class="%s"><i>%s</i>%s</div>' % (classes[s], e(s), e(t) or "&nbsp;")
                    for s, t in linhas)
    return """<header><div><h1>Comparação %s → %s</h1><p class="nota">%s</p></div>
<a class="botao secundario" href="/doc/%d">Voltar</a></header>
<div class="cartao diff">%s</div>""" % (e(a.numero), e(b.numero), e(doc.numeroSequencial), doc.id, corpo)


def acervo(filtros, templates, resultados, total, pagina_atual, paginas, resumo, erro, url_pagina):
    def opcoes(itens, marcado):
        return "".join('<option value="%s" %s>%s</option>' % (
            e(v), "selected" if v == marcado else "", e(r)) for v, r in itens)

    tipos = [("", "Todos os tipos")] + [(t.codigo, t.tipoDocumental) for t in templates]
    status = [("", "Qualquer status"), ("Ativo", "Ativo"), ("Revogado", "Revogado")]
    navegacao = ""
    if paginas > 1:
        navegacao = '<nav class="paginas">%s</nav>' % "".join(
            '<a href="%s" class="%s">%d</a>' % (e(url_pagina(n)), "ativo" if n == pagina_atual else "", n)
            for n in range(1, paginas + 1))
    vazio = erro or "Nenhum documento encontrado. Tente remover algum filtro."
    contador = "" if erro else '<p class="nota">%d documento(s) no resultado.</p>' % total
    return """<header><div><h1>Acervo digital</h1>
<p class="nota">Busque por nome, assunto, número ou qualquer trecho. Só documentos consolidados aparecem.</p></div></header>
<form method="get" action="/acervo" class="cartao busca">
<input name="q" value="%s" placeholder="Ex.: Carlos Henrique" aria-label="Termo de busca" autofocus>
<select name="tipo" aria-label="Tipo">%s</select><select name="status" aria-label="Status">%s</select>
<label>De <input type="date" name="dini" value="%s"></label>
<label>Até <input type="date" name="dfim" value="%s"></label>
<button class="botao">Buscar</button></form>%s%s%s""" % (
        e(filtros["q"]), opcoes(tipos, filtros["tipo"]), opcoes(status, filtros["status"]),
        e(filtros["dini"]), e(filtros["dfim"]), contador,
        tabela(resultados, vazio, resumo), navegacao)


def demo(falha):
    """Página de apoio à apresentação: não tem link em nenhuma tela."""
    return """<header><div><h1>Apoio à apresentação</h1>
<p class="nota">Esta página não aparece no menu.</p></div></header>
<div class="cartao"><h3>Falha na gravação da auditoria (UC-01, fluxo 4a)</h3>
<p class="nota">Situação atual: <strong>%s</strong>. Com a falha ligada, salvar uma minuta é bloqueado e nada é gravado.</p>
<form method="post" action="/demo/falha"><button class="botao %s">%s</button></form></div>
<div class="cartao"><h3>Voltar aos documentos de exemplo</h3>
<p class="nota">Apaga tudo o que foi criado e restaura os documentos iniciais.</p>
<form method="post" action="/demo/reiniciar" onsubmit="return confirm('Apagar tudo e voltar aos documentos de exemplo?')">
<button class="botao perigo">Restaurar exemplos</button></form></div>""" % (
        "FALHA LIGADA" if falha else "funcionando normalmente",
        "perigo" if not falha else "", "Ligar a falha" if not falha else "Desligar a falha")
