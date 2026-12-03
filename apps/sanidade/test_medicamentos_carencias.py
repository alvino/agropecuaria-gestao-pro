from django.test import TestCase
from django.urls import reverse
from . import test_views, services
from .models import ProdutoSanitario, AplicacaoSanitaria
from .carencias_services import obter_relatorio_carencias
from .carencias_views import _celula


class MedicamentosCarenciasTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_views.SanidadeViewsTests.setUpTestData.__func__(cls)
        cls.medicamento = ProdutoSanitario.objects.create(cliente=cls.cliente, nome='Medicamento fictício', tipo='medicamento')

    autenticar = test_views.SanidadeViewsTests.autenticar
    url = test_views.SanidadeViewsTests.url
    dados_animal = test_views.SanidadeViewsTests.dados_animal
    dados_aplicacao = test_views.SanidadeViewsTests.dados_aplicacao
    dados_coletivos = test_views.SanidadeViewsTests.dados_coletivos
    contexto = test_views.SanidadeViewsTests.contexto
    aplicar = test_views.SanidadeViewsTests.aplicar
    tratamento = test_views.SanidadeViewsTests.tratamento
    procedimento = test_views.SanidadeViewsTests.procedimento
    agenda = test_views.SanidadeViewsTests.agenda

    def ctx(self):
        return dict(usuario=self.admin, cliente_id=self.cliente.pk, propriedade_id=self.propriedade.pk)

    def test_01_lista_medicamentos(self):
        self.autenticar()
        self.aplicar()
        a = self.aplicar(produto_id=self.medicamento.pk)
        r = self.client.get(self.url('medicamentos'))
        self.assertEqual(list(r.context['pagina']), [a])

    def test_02_medicamento_individual(self):
        self.autenticar()
        r = self.client.post(self.url('medicamento_novo'), self.dados_aplicacao(produto=self.medicamento.pk))
        self.assertRedirects(r, self.url('medicamentos'))
        self.assertEqual(AplicacaoSanitaria.objects.get().produto_id, self.medicamento.pk)

    def test_03_tipo_invalido(self):
        self.autenticar()
        r = self.client.post(self.url('medicamento_novo'), self.dados_aplicacao())
        self.assertIn('produto', r.context['form'].errors)
        self.assertFalse(AplicacaoSanitaria.objects.exists())

    def test_04_coletiva(self):
        self.autenticar()
        r = self.client.post(self.url('medicamento_coletivo'), self.dados_coletivos(produto=self.medicamento.pk))
        self.assertRedirects(r, self.url('medicamentos'))
        self.assertEqual(AplicacaoSanitaria.objects.count(), 2)

    def test_05_consulta_sem_escrita(self):
        self.autenticar(self.consulta)
        self.assertEqual(self.client.get(self.url('medicamentos')).status_code, 200)
        self.assertEqual(self.client.get(self.url('medicamento_novo')).status_code, 403)

    def test_06_acompanhamento(self):
        self.autenticar()
        t = self.tratamento()
        a = self.aplicar(tratamento_id=t.pk)
        self.aplicar(partida='Outra partida')
        r = self.client.get(self.url('tratamento_acompanhamento', t.pk))
        self.assertContains(r, 'acompanhamentoTratamento')
        self.assertEqual(list(r.context['secoes'][0]['pagina']), [a])

    def test_07_carencia_apos_encerramento(self):
        t = self.tratamento()
        self.aplicar(tratamento_id=t.pk, carencia_abate_dias=10)
        services.encerrar_tratamento(**self.contexto(), tratamento_id=t.pk)
        r = obter_relatorio_carencias(**self.ctx())
        self.assertEqual(r['resumo']['restricao'], 1)

    def test_08_desconhecida_e_restricao(self):
        self.aplicar(carencia_abate_dias=10)
        self.aplicar(partida='Outra partida')
        r = obter_relatorio_carencias(**self.ctx())['resumo']
        self.assertEqual(r['restricao'], 1)
        self.assertEqual(r['com_desconhecidas'], 1)
        self.assertFalse(r['historico_completo'])

    def test_09_leite_independente(self):
        self.aplicar(carencia_abate_dias=10, carencia_leite_dias=0)
        r = obter_relatorio_carencias(**self.ctx(), finalidade='leite')['resumo']
        self.assertEqual(r['sem_restricao_registrada'], 1)
        self.assertEqual(r['restricao'], 0)

    def test_10_relatorio(self):
        self.autenticar(self.consulta)
        self.assertContains(self.client.get(self.url('carencias_relatorio')), 'resumoCarencias')

    def test_11_csv(self):
        self.autenticar(self.consulta)
        r = self.client.get(self.url('carencias_csv'))
        self.assertEqual(r.status_code, 200)
        self.assertIn('text/csv', r['Content-Type'])
        self.assertIn('no-store', r['Cache-Control'])
        self.assertIn('Não certifica liberação', r.content.decode('utf-8-sig'))
        self.assertNotIn(self.animal_externo.identificacao, r.content.decode('utf-8-sig'))

    def test_12_csv_filtro_invalido(self):
        self.autenticar()
        self.assertEqual(self.client.get(self.url('carencias_csv'), {'finalidade':'invalida'}).status_code, 400)

    def test_13_csv_formula(self):
        self.assertEqual(_celula(' =1+1'), "' =1+1")

    def test_14_csv_anonimo(self):
        self.assertEqual(self.client.get(self.url('carencias_csv')).status_code, 302)

    def test_15_post_consulta(self):
        self.autenticar()
        self.assertEqual(self.client.post(self.url('carencias_csv')).status_code, 405)
