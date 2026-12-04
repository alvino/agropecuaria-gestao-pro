from django.contrib.staticfiles import finders
from django.test import TestCase
from . import test_views


class PastagensInterfaceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_views.PastagensViewsTests.setUpTestData.__func__(cls)

    autenticar = test_views.PastagensViewsTests.autenticar
    url = test_views.PastagensViewsTests.url
    area = test_views.PastagensViewsTests.area

    def test_01_estaticos(self):
        for caminho in ('css/pastagens.css', 'js/pastagens.js'):
            self.assertTrue(finders.find(caminho))

    def test_02_painel(self):
        self.autenticar()
        r = self.client.get(self.url('painel'))
        for texto in ('painelPastagens', 'Área operacional', 'pastagens.css', 'pastagens.js', 'aria-current="page"'):
            self.assertContains(r, texto)

    def test_03_formulario(self):
        self.autenticar()
        r = self.client.get(self.url('pasto_novo'))
        for texto in ('csrfmiddlewaretoken', 'data-past-form', 'data-past-capacidade', 'Confirmar'):
            self.assertContains(r, texto)

    def test_04_dependencias(self):
        self.autenticar()
        r = self.client.get(self.url('ocupacao_novo'))
        self.assertContains(r, 'pastagens-opcoes')
        self.assertContains(r, 'pasto__propriedade_id')

    def test_05_erros(self):
        self.autenticar()
        r = self.client.post(self.url('pasto_novo'), self.area(modo='direto', area_hectares='0'))
        self.assertTrue(r.context['form'].errors)
        self.assertContains(r, 'role="alert"')

    def test_06_consulta(self):
        self.autenticar(self.consulta)
        self.assertNotContains(self.client.get(self.url('pastos')), 'Novo registro')

    def test_07_vazio(self):
        self.autenticar()
        self.assertContains(self.client.get(self.url('pastos'), {'busca':'inexistente_xyz'}), 'Nenhum registro encontrado.')

    def test_08_situacao(self):
        self.autenticar()
        r = self.client.get(self.url('pasto_situacao', self.pasto.pk))
        self.assertContains(r, 'Descanso administrativo')
        self.assertContains(r, 'não comprova prontidão agronômica')

    def test_09_filtros(self):
        self.autenticar()
        r = self.client.get(self.url('pastos'), {'situacao':'ativos'})
        self.assertContains(r, 'Filtros')
        self.assertContains(r, 'table-responsive')

    def test_10_detalhe(self):
        self.autenticar()
        self.assertContains(self.client.get(self.url('pasto_detalhe', self.pasto.pk)), 'past-card')
