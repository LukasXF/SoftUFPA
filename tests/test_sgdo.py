"""Testes do SGDO. Rodar:  python -m unittest -v

Por padrão usam um SQLite temporário. Para testar no PostgreSQL, aponte
TESTE_DATABASE_URL para um banco VAZIO DE TESTE (as tabelas dele são apagadas!).
"""
import os
import importlib.util
import tempfile
import threading
import unittest
from datetime import datetime, timedelta
from http.cookiejar import CookieJar
from wsgiref.util import setup_testing_defaults
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, build_opener

from sgdo import dominio as d
from sgdo.banco import ERROS_BANCO, conectar, reiniciar
from sgdo.dados import popular
from sgdo.web import criar_servidor

IP = "127.0.0.1"
DESTINO_PG = os.environ.get("TESTE_DATABASE_URL")
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAMPOS = dict(assunto="Nomeação", destinatario="Fulano de Tal",
              ementa="Nomeia servidor.", conteudo="Art. 1º Nomear Fulano de Tal, CPF 000.999.888-77.")


class Base(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.destino = DESTINO_PG or os.path.join(self.pasta.name, "teste.db")
        self.db = conectar(self.destino)
        reiniciar(self.db)  # esquema novo e vazio
        popular(self.db)
        self.redator = d.Servidor.autenticar(self.db, "1001")
        self.gestor = d.Servidor.autenticar(self.db, "2001")
        self.auditor = d.Servidor.autenticar(self.db, "3001")
        self.dpo = d.Servidor.autenticar(self.db, "4001")

    def tearDown(self):
        self.db.close()
        self.pasta.cleanup()

    def nova(self, quando=None):
        return self.redator.instanciarTemplate(self.db, d.Template.buscar(self.db, "POR"), quando)

    def salvar(self, doc, autor=None, **mudancas):
        return doc.salvarMinuta(self.db, autor or self.redator, IP, **dict(CAMPOS, **mudancas))

    def consolidada(self):
        doc = self.nova()
        self.salvar(doc)
        doc.iniciarRevisao(self.db, self.gestor, IP)
        doc.consolidar(self.db, self.gestor, IP)
        return doc

    def falha_auditoria(self, ligada):
        self.db.execute("UPDATE demonstracao SET falhaAuditoria = ?", (int(ligada),))

    def total(self, tabela, doc):
        return self.db.execute("SELECT COUNT(*) FROM %s WHERE documento = ?" % tabela, (doc.id,)).fetchone()[0]


class CriacaoEValidacao(Base):
    def test_rf00_rf01_template_preenche_numero_data_e_emissor(self):
        doc = self.nova(datetime(2027, 1, 4, 9, 0))
        self.assertEqual(doc.numeroSequencial, "Portaria Nº 001/2027")
        self.assertEqual(doc.status, d.RASCUNHO)
        texto = doc.autopreencherMetadados(self.db)
        self.assertIn("04/01/2027", texto)
        self.assertIn(self.redator.nome, texto)

    def test_rf01_numeracao_reinicia_a_cada_ano(self):
        self.assertEqual(self.nova(datetime(2026, 12, 31)).numeroSequencial, "Portaria Nº 003/2026")
        self.assertEqual(self.nova(datetime(2027, 1, 1)).numeroSequencial, "Portaria Nº 001/2027")

    def test_rf03_t01_campos_obrigatorios(self):
        casos = [("", "x", "Assunto é obrigatório."),
                 ("x", "   ", "Destinatário é obrigatório."),
                 ("", "", "Assunto e Destinatário são obrigatórios.")]
        doc = self.nova()
        for assunto, destinatario, mensagem in casos:
            with self.subTest(assunto=assunto, destinatario=destinatario):
                with self.assertRaises(d.ErroValidacao) as erro:
                    self.salvar(doc, assunto=assunto, destinatario=destinatario)
                self.assertEqual(str(erro.exception), mensagem)
        self.assertEqual(self.total("versao", doc), 0)
        self.assertEqual(self.total("log_auditavel", doc), 0)


class VersaoEAuditoria(Base):
    def test_rf04_cada_salvamento_gera_versao(self):
        doc = self.nova()
        self.assertEqual(self.salvar(doc), "v1.0")
        self.assertEqual(self.salvar(doc, assunto="Nomeação (retificada)"), "v1.1")

    def test_rf04_depois_da_v1_9_vem_a_v1_10(self):
        self.assertEqual(d.Versao.proximoNumero("v1.9", "rascunho"), "v1.10")
        self.assertEqual(d.Versao.proximoNumero("v1.10", "consolidacao"), "v2.0")

    def test_rf04_salvar_sem_mudar_nada_nao_cria_versao(self):
        doc = self.nova()
        self.salvar(doc)
        with self.assertRaises(d.ErroValidacao):
            self.salvar(doc)
        self.assertEqual(self.total("versao", doc), 1)

    def test_rf05_log_grava_autor_ip_e_hora(self):
        doc = self.nova()
        self.salvar(doc)
        registro = d.LogAuditavel.consultarHistorico(self.db, doc.id)[0]
        self.assertEqual((registro["idAutor"], registro["ipOrigem"], registro["versao"]),
                         ("1001", IP, "v1.0"))
        self.assertTrue(registro["dataHora"])

    def test_rf05_log_e_versao_sao_inalteraveis(self):
        doc = self.nova()
        self.salvar(doc)
        for comando in ("UPDATE log_auditavel SET idAutor = 'x'", "DELETE FROM log_auditavel",
                        "UPDATE versao SET conteudo = 'x'", "DELETE FROM versao"):
            with self.subTest(comando=comando), self.assertRaises(ERROS_BANCO):
                self.db.execute(comando)

    def test_uc01_4a_sem_log_a_versao_nao_e_salva(self):
        doc = self.nova()
        self.salvar(doc)
        self.falha_auditoria(True)
        with self.assertRaises(d.ErroAuditoria):
            self.salvar(doc, assunto="Mudança que não pode entrar")
        doc.recarregar(self.db)
        self.assertEqual((doc.status, doc.versaoAtual, doc.assunto), (d.FALHA, "v1.0", "Nomeação"))
        self.assertEqual(self.total("versao", doc), 1)

        self.falha_auditoria(False)
        doc.retomarRascunho(self.db, self.redator, IP)
        self.assertEqual(self.salvar(doc, assunto="Agora entra"), "v1.1")

    def test_rf06_diff_mostra_adicoes_e_exclusoes(self):
        doc = self.nova()
        self.salvar(doc, conteudo="Art. 1º Texto antigo.")
        self.salvar(doc, conteudo="Art. 1º Texto novo.")
        antiga, nova = d.Versao.listar(self.db, doc.id)
        linhas = antiga.compararDiff(nova)
        self.assertIn(("-", "Art. 1º Texto antigo."), linhas)
        self.assertIn(("+", "Art. 1º Texto novo."), linhas)


class CicloDeVida(Base):
    def test_consolidar_gera_v2_e_congela(self):
        doc = self.consolidada()
        self.assertEqual((doc.status, doc.versaoAtual), (d.CONSOLIDADO, "v2.0"))
        self.assertTrue(all(v.congelada for v in d.Versao.listar(self.db, doc.id)))
        with self.assertRaises(d.ErroEstado):
            self.salvar(doc, assunto="tarde demais")

    def test_redator_nao_consolida(self):
        doc = self.nova()
        self.salvar(doc)
        with self.assertRaises(d.ErroPermissao):
            doc.consolidar(self.db, self.redator, IP)

    def test_revogar_exige_motivo(self):
        doc = self.consolidada()
        with self.assertRaises(d.ErroValidacao):
            doc.revogar(self.db, self.gestor, IP, "  ")
        doc.revogar(self.db, self.gestor, IP, "Substituída por nova portaria")
        self.assertEqual(doc.status, d.REVOGADO)

    def test_cancelado_e_estado_final(self):
        doc = self.nova()
        doc.cancelar(self.db, self.redator, IP)
        with self.assertRaises(d.ErroEstado):
            self.salvar(doc)

    def test_prazo_arquiva_somente_depois_de_30_dias(self):
        inicio = datetime(2026, 10, 1, 8, 0)
        doc = self.nova(inicio)
        self.assertFalse(doc.arquivarPorPrazo(self.db, inicio + timedelta(days=30)))
        self.assertTrue(doc.arquivarPorPrazo(self.db, inicio + timedelta(days=30, seconds=1)))
        self.assertEqual(doc.status, d.ARQUIVADO)


class AcervoELgpd(Base):
    def buscar(self, termo, usuario=None, **filtros):
        acervo = d.AcervoDigital
        achados = acervo.aplicarFiltros(acervo.pesquisarPorTermo(self.db, termo, usuario or self.auditor), **filtros)
        return [x.id for x in achados]

    def test_rf07_busca_ignora_acento_e_maiuscula(self):
        doc = self.consolidada()
        self.assertIn(doc.id, self.buscar("NOMEACAO"))
        self.assertIn(doc.id, self.buscar("fulano de tal"))

    def test_rf07_busca_com_varias_palavras_em_qualquer_ordem(self):
        doc = self.consolidada()
        self.assertIn(doc.id, self.buscar("tal nomeacao"))          # fora de ordem
        self.assertIn(doc.id, self.buscar("  Fulano   TAL "))       # espaços extras
        self.assertNotIn(doc.id, self.buscar("fulano inexistente"))  # todas precisam aparecer

    def test_rf07_minuta_nao_aparece_no_acervo(self):
        doc = self.nova()
        self.salvar(doc)
        self.assertNotIn(doc.id, self.buscar("Fulano"))

    def test_rf08_filtros_e_periodo_invalido(self):
        doc = self.consolidada()
        self.assertIn(doc.id, self.buscar("", tipo="POR", st="Ativo"))
        self.assertNotIn(doc.id, self.buscar("", tipo="OFI"))
        self.assertNotIn(doc.id, self.buscar("", st="Revogado"))
        with self.assertRaises(d.ErroValidacao):
            self.buscar("", dIni="2026-12-31", dFim="2026-01-01")

    def test_rf09_tarja_na_via_publica_preserva_o_original(self):
        doc = self.consolidada()
        via = self.dpo.anonimizarDocumento(self.db, doc, ["Fulano de Tal"], IP)
        publico = via.destinatario + via.conteudoTarjado
        self.assertNotIn("Fulano", publico)
        self.assertNotIn("000.999.888-77", publico)
        self.assertIn("Fulano de Tal", d.Versao.ultima(self.db, doc.id).conteudo)
        self.assertEqual(doc.status, d.PUBLICADO)
        # o auditor não acha mais pelo dado tarjado, nem vê o original
        self.assertNotIn(doc.id, self.buscar("Fulano"))
        self.assertIn(doc.id, self.buscar("Fulano", self.gestor))
        self.assertFalse(d.podeVerOriginal(self.db, self.auditor, doc))


class FluxoPelaWeb(Base):
    """De ponta a ponta, como o navegador faz."""

    def setUp(self):
        super().setUp()
        self.servidor = criar_servidor(self.destino, 0)
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()
        self.base = "http://127.0.0.1:%d" % self.servidor.server_address[1]

    def tearDown(self):
        self.servidor.shutdown()
        self.servidor.server_close()
        super().tearDown()

    def navegador(self, matricula):
        abrir = build_opener(HTTPCookieProcessor(CookieJar())).open

        def pedir(caminho, **form):
            dados = urlencode(form).encode() if form else None
            try:
                resposta = abrir(self.base + caminho, dados)
            except HTTPError as erro:
                resposta = erro
            with resposta:
                return resposta.geturl()[len(self.base):], resposta.read().decode()

        pedir("/entrar", matricula=matricula)
        return pedir

    def test_criar_salvar_consolidar_e_encontrar(self):
        redator, gestor, auditor = (self.navegador(m) for m in ("1001", "2001", "3001"))
        url, _ = redator("/novo", template="POR")
        caminho = url.split("?")[0]
        _, pagina = redator(caminho + "/salvar", **dict(CAMPOS, destinatario=""))
        self.assertIn("Destinatário é obrigatório.", pagina)
        _, pagina = redator(caminho + "/salvar", **CAMPOS)
        self.assertIn("Versão v1.0 salva", pagina)
        gestor(caminho + "/revisao", x="")
        _, pagina = gestor(caminho + "/consolidar", x="")
        self.assertIn("consolidado", pagina)
        _, pagina = auditor("/acervo?q=fulano")
        self.assertIn(caminho, pagina)

    def test_texto_digitado_nao_vira_html(self):
        redator = self.navegador("1001")
        url, _ = redator("/novo", template="OFI")
        _, pagina = redator(url.split("?")[0] + "/salvar", **dict(CAMPOS, assunto="<script>x</script>"))
        self.assertNotIn("<script>", pagina)

    def test_restaurar_exemplos_volta_ao_estado_inicial(self):
        redator = self.navegador("1001")
        redator("/novo", template="POR")
        self.assertEqual(self.total_documentos(), 7)
        _, pagina = redator("/demo/reiniciar", x="")
        self.assertIn("Dados de exemplo restaurados", pagina)
        self.assertEqual(self.total_documentos(), 6)

    def total_documentos(self):
        return self.db.execute("SELECT COUNT(*) FROM documento").fetchone()[0]

    def test_telas_nao_mostram_controles_de_demonstracao(self):
        redator = self.navegador("1001")
        for caminho in ("/painel", "/acervo"):
            _, pagina = redator(caminho)
            for texto in ("Simular", "Restaurar", "demonstra", "protótipo", "simulado"):
                self.assertNotIn(texto, pagina)
        self.assertNotIn("simulado", build_opener().open(self.base + "/").read().decode())

    def test_pagina_escondida_liga_a_falha_de_auditoria(self):
        redator = self.navegador("1001")
        _, pagina = redator("/demo")
        self.assertIn("funcionando normalmente", pagina)
        _, pagina = redator("/demo/falha", x="")
        self.assertIn("FALHA LIGADA", pagina)
        url, _ = redator("/novo", template="OFI")
        _, pagina = redator(url.split("?")[0] + "/salvar", **CAMPOS)
        self.assertIn("BLOQUEADO", pagina)

    def test_usuarios_sao_os_integrantes_da_equipe(self):
        _, pagina = self.navegador("1001")("/painel")
        self.assertIn("Lukas de França Aguiar", pagina)
        entrada = build_opener().open(self.base + "/").read().decode()
        for nome in ("Nillson Eduard", "Roberto Gabriel", "Ivanildo Lobato"):
            self.assertIn(nome, entrada)


class EntradaDaVercel(Base):
    def test_index_expoe_uma_aplicacao_wsgi_que_responde(self):
        os.environ["DATABASE_URL"] = self.destino
        try:
            spec = importlib.util.spec_from_file_location("api_index", os.path.join(RAIZ, "index.py"))
            modulo = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(modulo)
        finally:
            del os.environ["DATABASE_URL"]
        ambiente = {}
        setup_testing_defaults(ambiente)
        ambiente["PATH_INFO"] = "/"
        resposta = {}
        corpo = b"".join(modulo.app(ambiente, lambda status, cab: resposta.update(status=status)))
        self.assertTrue(resposta["status"].startswith("200"))
        self.assertIn("Quem está acessando?", corpo.decode())

    def test_sem_banco_configurado_mostra_orientacao(self):
        from sgdo.web import criar_aplicacao
        ambiente = {}
        setup_testing_defaults(ambiente)
        resposta = {}
        corpo = b"".join(criar_aplicacao(None)(ambiente, lambda status, cab: resposta.update(status=status)))
        self.assertTrue(resposta["status"].startswith("500"))
        self.assertIn("DATABASE_URL", corpo.decode())

    def test_url_da_integracao_supabase_perde_o_parametro_supa(self):
        from sgdo.banco import _limpar_url
        url = "postgres://u:p@aws-0.pooler.supabase.com:6543/postgres?sslmode=require&supa=base-pooler.x"
        self.assertEqual(_limpar_url(url), "postgres://u:p@aws-0.pooler.supabase.com:6543/postgres?sslmode=require")


if __name__ == "__main__":
    unittest.main()
