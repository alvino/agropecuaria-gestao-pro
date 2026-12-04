from decimal import Decimal
from unittest.mock import patch
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import AnonymousUser
from . import test_views
from .integracao_services import obter_resumo_dashboard_pastagens, obter_localizacao_lote, obter_indicadores
from .models import OcupacaoPastagem

class PastagensIntegracaoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_views.PastagensViewsTests.setUpTestData.__func__(cls)
    ctx=test_views.PastagensViewsTests.ctx
    autenticar=test_views.PastagensViewsTests.autenticar
    ocupacao=test_views.PastagensViewsTests.ocupacao
    url=test_views.PastagensViewsTests.url
    def test_01_resumo(self):
        self.assertEqual(obter_resumo_dashboard_pastagens(**self.ctx())['area_operacional'],Decimal('40'))
    def test_02_anonimo(self):
        self.assertIsNone(obter_resumo_dashboard_pastagens(**self.ctx(usuario=AnonymousUser())))
    def test_03_externo(self):
        self.assertIsNone(obter_resumo_dashboard_pastagens(**self.ctx(propriedade_id=self.propriedade_externa.pk)))
    def test_04_lote_ocupado(self):
        o=self.ocupacao(); self.assertEqual(obter_localizacao_lote(**self.ctx(),lote_id=self.lote.pk)['ocupacao'].pk,o.pk)
    def test_05_lote_sem_ocupacao(self):
        self.assertEqual(obter_localizacao_lote(**self.ctx(),lote_id=self.lote.pk)['situacao'],'sem_ocupacao')
    def test_06_indicadores(self):
        self.ocupacao(); linhas=obter_indicadores(**self.ctx());self.assertEqual(linhas[0]['ocupadas'],1)
    def test_07_capacidade_desconhecida(self):
        self.assertIsNone(obter_indicadores(**self.ctx())[0]['capacidade'])
    def test_08_consulta(self):
        self.autenticar(self.consulta);self.assertContains(self.client.get(self.url('indicadores')),'indicadoresPastagens')
    def test_09_exportacao(self):
        self.autenticar();r=self.client.get(self.url('indicadores_csv'));self.assertEqual(r.status_code,200);self.assertIn('text/csv',r['Content-Type'])
    def test_10_post(self):
        self.autenticar();self.assertEqual(self.client.post(self.url('indicadores')).status_code,405)
    def test_11_dashboard(self):
        self.autenticar();self.assertContains(self.client.get(reverse('dashboard')),'resumoPastagensDashboard')
    def test_12_lote(self):
        self.ocupacao();self.autenticar();self.assertContains(self.client.get(reverse('lotes:detalhe',args=[self.lote.pk])),'localizacaoPastagem')
    def test_13_menu(self):
        self.autenticar();self.assertContains(self.client.get(self.url('painel')),'menuPastagens')
    def test_14_sem_gravacao(self):
        self.ocupacao();antes=list(OcupacaoPastagem.objects.values());obter_indicadores(**self.ctx());self.assertEqual(antes,list(OcupacaoPastagem.objects.values()))
