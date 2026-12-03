from django.test import TestCase
from django.urls import reverse
from django.contrib.staticfiles import finders
from . import test_views


class SanidadeInterfaceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_views.SanidadeViewsTests.setUpTestData.__func__(cls)

    autenticar = test_views.SanidadeViewsTests.autenticar
    url = test_views.SanidadeViewsTests.url
    dados_aplicacao = test_views.SanidadeViewsTests.dados_aplicacao
    dados_animal = test_views.SanidadeViewsTests.dados_animal
    aplicar = test_views.SanidadeViewsTests.aplicar
    contexto = test_views.SanidadeViewsTests.contexto

    def test_01_assets(self):
        self.assertTrue(finders.find('css/sanidade.css'))
        self.assertTrue(finders.find('js/sanidade.js'))

    def test_02_painel(self):
        self.autenticar()
        r = self.client.get(self.url('painel'))
        self.assertContains(r, 'id="painelSanidade"')
        self.assertContains(r, 'css/sanidade.css')
        self.assertContains(r, 'aria-current="page"')

    def test_03_form_csrf(self):
        self.autenticar()
        r = self.client.get(self.url('aplicacao_novo'))
        self.assertContains(r, 'csrfmiddlewaretoken')
        self.assertContains(r, 'id="formSanidade"')

    def test_04_coletiva(self):
        self.autenticar()
        r = self.client.get(self.url('vacinacoes_coletiva'))
        self.assertContains(r, 'data-san-selection')
        self.assertContains(r, 'data-san-count')
        self.assertContains(r, 'Marcar visíveis')

    def test_05_erros(self):
        self.autenticar()
        r = self.client.post(self.url('aplicacao_novo'), self.dados_aplicacao(dose='0'))
        self.assertContains(r, 'Revise os campos indicados')
        self.assertTrue(r.context['form'].errors)

    def test_06_lista_vazia(self):
        self.autenticar()
        self.assertContains(self.client.get(self.url('aplicacoes')), 'Nenhum registro encontrado.')

    def test_07_consulta_sem_botao(self):
        self.autenticar(self.consulta)
        self.assertNotContains(self.client.get(self.url('aplicacoes')), 'Novo registro')

    def test_08_carencia(self):
        self.autenticar()
        self.aplicar(carencia_abate_dias=10)
        r = self.client.get(self.url('carencias'))
        self.assertContains(r, 'Histórico não certificado')
        self.assertContains(r, 'Restrição vigente')

    def test_09_historico(self):
        self.autenticar()
        self.aplicar()
        self.assertContains(self.client.get(self.url('historico', self.animal.pk)), self.produto.nome)

    def test_10_filtro_invalido(self):
        self.autenticar()
        r = self.client.get(self.url('aplicacoes'), {'tipo':'invalido'})
        self.assertEqual(r.status_code, 400)
        self.assertTrue(r.context['form'].errors)
