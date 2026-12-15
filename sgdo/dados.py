"""Dados de demonstração. Pessoas, CPFs e a instituição são FICTÍCIOS."""
from datetime import datetime

from .banco import transacao
from .dominio import Servidor, Template

SERVIDORES = [
    ("1001", "Lukas de França Aguiar", "Assistente Administrativo", "Redator", ""),
    ("2001", "Nillson Eduard da Silva dos Santos", "Chefe do Setor de Pessoal", "Gestor", ""),
    ("3001", "Roberto Gabriel Silva Menezes da Silva", "Auditor Interno", "Auditor", ""),
    ("4001", "Ivanildo Lobato do Nacimento", "Encarregado de Dados (DPO)", "DPO", "Portaria 012/2026"),
]

_RODAPE = "\n\nBelém, {DATA}.\n\n{EMISSOR}\n{CARGO}"

TEMPLATES = [
    ("OFI", "Ofício",
     "Senhor(a),\n\nCumprimentando-o(a) cordialmente, encaminhamos [descreva o assunto].\n\n"
     "Atenciosamente," + _RODAPE),
    ("POR", "Portaria",
     "O DIRETOR-GERAL, no uso de suas atribuições, resolve:\n\n"
     "Art. 1º  [ato] o(a) servidor(a) [nome completo], CPF [000.000.000-00], [detalhes].\n\n"
     "Art. 2º  Esta portaria entra em vigor na data de sua publicação." + _RODAPE),
    ("MEM", "Memorando",
     "De: {EMISSOR} ({CARGO})\n\nSolicito [descreva o pedido] até [prazo].\n\n"
     "Atenciosamente," + _RODAPE),
    ("PAR", "Parecer",
     "I - RELATÓRIO\n[Descreva o caso.]\n\nII - ANÁLISE\n[Fundamentação.]\n\n"
     "III - CONCLUSÃO\n[Parecer favorável ou desfavorável.]" + _RODAPE),
]

# (data, template, assunto, destinatário, ementa, corpo, até onde o fluxo avançou)
EXEMPLOS = [
    ("2026-09-14", "POR", "Nomeação para cargo em comissão", "Carlos Henrique Souza",
     "Nomeia servidor para a Coordenação de Arquivo.",
     "O DIRETOR-GERAL, no uso de suas atribuições, resolve:\n\n"
     "Art. 1º  Nomear o servidor Carlos Henrique Souza, CPF 000.111.222-33, para o cargo de "
     "Coordenador de Arquivo.\n\nArt. 2º  Esta portaria entra em vigor na data de sua publicação.",
     "consolidado"),
    ("2026-10-02", "POR", "Concessão de férias", "Juliana Martins Rocha",
     "Concede 30 dias de férias a servidora.",
     "O DIRETOR-GERAL, no uso de suas atribuições, resolve:\n\n"
     "Art. 1º  Conceder à servidora Juliana Martins Rocha, CPF 000.444.555-66, 30 dias de férias "
     "a partir de 05/01/2027.\n\nArt. 2º  Esta portaria entra em vigor na data de sua publicação.",
     "consolidado"),
    ("2026-10-21", "OFI", "Solicitação de equipamentos", "Coordenação de Tecnologia",
     "Pede dois computadores para o Setor de Pessoal.",
     "Senhor Coordenador,\n\nSolicitamos dois computadores para o Setor de Pessoal.\n\nAtenciosamente,",
     "consolidado"),
    ("2026-11-30", "PAR", "Pedido de progressão funcional", "Setor de Pessoal",
     "Parecer sobre progressão de Carlos Henrique Souza.",
     "I - RELATÓRIO\nO servidor Carlos Henrique Souza solicita progressão.\n\n"
     "II - ANÁLISE\nOs requisitos de tempo foram cumpridos.\n\nIII - CONCLUSÃO\nParecer favorável.",
     "revisao"),
    ("2026-12-10", "MEM", "Atualização cadastral", "Todos os setores",
     "Prazo para atualização de dados.",
     "Solicito a atualização dos dados cadastrais até 18/12/2026.\n\nAtenciosamente,",
     "rascunho"),
    # parada há mais de 30 dias: será arquivada pelo relógio ao iniciar o sistema
    ("2026-10-05", "OFI", "Convite para reunião", "Coordenação de Ensino",
     "Minuta abandonada, usada para mostrar o arquivamento por prazo.",
     "Senhor Coordenador,\n\nConvidamos para a reunião de planejamento.\n\nAtenciosamente,",
     "rascunho"),
]


def popular(db):
    """Preenche um banco vazio usando as mesmas operações que a tela usa."""
    if db.execute("SELECT COUNT(*) FROM servidor").fetchone()[0]:
        return
    with transacao(db):
        if db.execute("SELECT COUNT(*) FROM servidor").fetchone()[0]:
            return  # outra instância já preencheu enquanto esperávamos a trava
        db.executemany(
            "INSERT INTO servidor (matricula, nome, cargo, nivelAcesso, ativo, portariaDesignacao)"
            " VALUES (?, ?, ?, ?, 1, ?)", SERVIDORES)
        db.executemany(
            "INSERT INTO template (codigo, tipoDocumental, brasao, layout, ativo, ordem)"
            " VALUES (?, ?, 'brasao-exemplo', ?, 1, ?)",
            [(codigo, tipo, layout, ordem) for ordem, (codigo, tipo, layout) in enumerate(TEMPLATES)])
    redator = Servidor.autenticar(db, "1001")
    gestor = Servidor.autenticar(db, "2001")
    for data, codigo, assunto, destinatario, ementa, corpo, etapa in EXEMPLOS:
        quando = datetime.fromisoformat(data + "T10:00:00")
        doc = redator.instanciarTemplate(db, Template.buscar(db, codigo), quando)
        rodape = "\n\nBelém, %s.\n\n%s\n%s" % (quando.strftime("%d/%m/%Y"), redator.nome, redator.cargo)
        doc.salvarMinuta(db, redator, "127.0.0.1", assunto, destinatario, ementa, corpo + rodape, quando)
        if etapa in ("revisao", "consolidado"):
            doc.iniciarRevisao(db, gestor, "127.0.0.1", quando)
        if etapa == "consolidado":
            doc.consolidar(db, gestor, "127.0.0.1", quando)
