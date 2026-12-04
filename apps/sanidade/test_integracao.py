from django.test import TestCase
from django.urls import reverse
from unittest.mock import patch
from . import test_views
from .integracao_services import obter_resumo_dashboard_sanidade, obter_integracao_sanidade_animal, obter_indicadores_sanidade


class SanidadeIntegracaoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_views.SanidadeViewsTests.setUpTestData.__func__(cls)

    autenticar = test_views.SanidadeViewsTests.autenticar
    aplicar = test_views.SanidadeViewsTests.aplicar
    contexto = test_views.SanidadeViewsTests.contexto

    def ctx(self):
        return dict(usuario=self.admin, cliente_id=self.cliente.pk, propriedade_id=self.propriedade.pk)

    def test_01_resumo(self):
        self.aplicar()
        self.assertEqual(obter_resumo_dashboard_sanidade(**self.ctx())['total_aplicacoes'],1)

    def test_02_sem_permissao(self):
        with patch('apps.sanidade.integracao_services.possui_permissao',return_value=False):
            self.assertIsNone(obter_resumo_dashboard_sanidade(**self.ctx()))
            self.assertIsNone(obter_integracao_sanidade_animal(**self.ctx(),animal_id=self.animal.pk))

    def test_03_ficha(self):
        self.aplicar(carencia_abate_dias=10)
        r=obter_integracao_sanidade_animal(**self.ctx(),animal_id=self.animal.pk)
        self.assertEqual(r['abate']['situacao'],'restricao')
        self.assertFalse(r['historico_completo'])

    def test_04_animal_externo(self):
        self.assertIsNone(obter_integracao_sanidade_animal(**self.ctx(),animal_id=self.animal_externo.pk))

    def test_05_dashboard(self):
        self.autenticar()
        self.assertContains(self.client.get(reverse('dashboard')),'id="resumoSanidadeDashboard"')

    def test_06_ficha_http(self):
        self.autenticar()
        self.assertContains(self.client.get(reverse('animais:detalhe',args=[self.animal.pk])),'id="integracaoSanidadeAnimal"')

    def test_07_menu(self):
        self.autenticar()
        r=self.client.get(reverse('sanidade:painel'))
        item=next(i for i in r.context['menu_principal'] if i['titulo']=='Sanidade Animal')
        titulos=[i['titulo'] for i in item['filhos']]
        self.assertIn('Controle de Parasitas',titulos)
        self.assertNotIn('Vermifugação',titulos)
        self.assertNotIn('Campanhas sanitárias',titulos)

    def test_08_indicadores(self):
        self.autenticar(self.consulta)
        self.assertEqual(self.client.get(reverse('sanidade:indicadores')).status_code,200)

    def test_09_historicos(self):
        self.autenticar()
        r=self.client.get(reverse('sanidade:historicos'))
        self.assertContains(r,self.animal.identificacao)
        self.assertNotContains(r,self.animal_externo.identificacao)

    def test_10_propriedade(self):
        self.autenticar()
        self.assertContains(self.client.get(reverse('propriedades:detalhe',args=[self.propriedade.pk])),'id="resumoSanidadeDashboard"')

    def test_11_periodo_invalido(self):
        self.autenticar()
        r=self.client.get(reverse('sanidade:indicadores'),{'data_inicio':'2026-12-02','data_fim':'2026-12-01'})
        self.assertEqual(r.status_code,400)

    def test_12_carencia_independe_periodo(self):
        self.aplicar(carencia_abate_dias=10)
        r=obter_indicadores_sanidade(**self.ctx(),filtros={'data_fim':'2000-01-01'})
        self.assertEqual(r['resumo']['total_aplicacoes'],0)
        self.assertEqual(r['carencias']['abate']['restricao'],1)
