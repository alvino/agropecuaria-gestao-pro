from .test_views import BaseLoteViewTests
from .models import Lote


class LoteInterfaceTests(BaseLoteViewTests):
    def setUp(self):
        self.autenticar()

    def test_01_padrao_visual_lista(self):
        resposta = self.client.get(self.url("lista"))
        self.assertContains(resposta, "pagina-modulo modulo-lotes")
        self.assertContains(resposta, "css/lotes.css")
        self.assertContains(resposta, "js/lotes.js")
        self.assertContains(resposta, "Filtros de pesquisa")

    def test_02_indicadores_lista(self):
        resposta = self.client.get(self.url("lista"))
        for texto in ("Total de lotes", "Lotes ativos", "Animais vinculados", "Vagas disponíveis"):
            self.assertContains(resposta, texto)

    def test_03_contexto_propriedade(self):
        self.autenticar(propriedade=self.propriedade)
        resposta = self.client.get(self.url("lista"))
        self.assertContains(resposta, self.propriedade.nome)
        self.assertNotContains(resposta, self.lote_restrito.nome)

    def test_04_filtro_com_erro(self):
        resposta = self.client.get(self.url("lista"), {"finalidade": "invalida"})
        self.assertContains(resposta, "lote-form-erro")

    def test_05_lista_vazia(self):
        resposta = self.client.get(self.url("lista"), {"busca": "nao-existe-123"})
        self.assertContains(resposta, "Nenhum lote encontrado.")

    def test_06_cadastro(self):
        resposta = self.client.get(self.url("novo"))
        self.assertContains(resposta, "Identificação do lote")
        self.assertContains(resposta, "Classificação e capacidade")
        self.assertContains(resposta, "csrfmiddlewaretoken")

    def test_07_edicao(self):
        resposta = self.client.get(self.url("editar", self.lote_a))
        self.assertContains(resposta, "A propriedade de um lote existente não pode ser alterada.")

    def test_08_erro_cadastro(self):
        resposta = self.client.post(self.url("novo"), self.dados_lote(nome=""))
        self.assertContains(resposta, "Verifique os dados informados.")
        self.assertContains(resposta, "lote-form-erro")

    def test_09_detalhe_ocupacao(self):
        resposta = self.client.get(self.url("detalhe", self.lote_a))
        self.assertContains(resposta, 'role="progressbar"')
        self.assertContains(resposta, "VIEW002")

    def test_10_sem_capacidade(self):
        resposta = self.client.get(self.url("detalhe", self.lote_restrito))
        self.assertContains(resposta, "Capacidade não definida")

    def test_11_modal_inativacao(self):
        resposta = self.client.get(self.url("detalhe", self.lote_b))
        self.assertContains(resposta, 'id="modalSituacaoLote"')
        self.assertContains(resposta, self.url("inativar", self.lote_b))

    def test_12_lote_ocupado_sem_modal(self):
        resposta = self.client.get(self.url("detalhe", self.lote_a))
        self.assertNotContains(resposta, 'id="modalSituacaoLote"')
        self.assertContains(resposta, "Encerre os vínculos antes de inativar.")

    def test_13_modal_reativacao(self):
        resposta = self.client.get(self.url("detalhe", self.lote_inativo))
        self.assertContains(resposta, self.url("reativar", self.lote_inativo))

    def test_14_consulta_sem_acoes(self):
        self.autenticar(self.consulta)
        resposta = self.client.get(self.url("detalhe", self.lote_a))
        for rota in ("editar", "entrada", "retirada", "transferencia", "inativar"):
            self.assertNotContains(resposta, self.url(rota, self.lote_a))
        self.assertContains(resposta, self.url("historico", self.lote_a))

    def test_15_entrada(self):
        resposta = self.client.get(self.url("entrada", self.lote_a))
        self.assertContains(resposta, "Dados da movimentação")
        self.assertContains(resposta, 'name="animal"')

    def test_16_retirada(self):
        resposta = self.client.get(self.url("retirada", self.lote_a))
        self.assertContains(resposta, "Retirar animal do lote")

    def test_17_transferencia(self):
        resposta = self.client.get(self.url("transferencia", self.lote_a))
        self.assertContains(resposta, 'name="lote_destino"')

    def test_18_historico(self):
        resposta = self.client.get(self.url("historico", self.lote_a))
        self.assertContains(resposta, "Responsável pela entrada")
        self.assertContains(resposta, "VIEW002")

    def test_19_historico_vazio(self):
        resposta = self.client.get(self.url("historico", self.lote_a), {"situacao": "encerrado"})
        self.assertContains(resposta, "Nenhuma movimentação encontrada.")

    def test_20_paginacao_preserva_filtro(self):
        for numero in range(21):
            Lote.objects.create(propriedade=self.propriedade, nome=f"Paginacao {numero:02d}")
        resposta = self.client.get(self.url("lista"), {"busca": "Paginacao"})
        self.assertContains(resposta, "busca=Paginacao")
        self.assertContains(resposta, "page=2")
        self.assertEqual(resposta.context["pagina"].paginator.count, 21)
