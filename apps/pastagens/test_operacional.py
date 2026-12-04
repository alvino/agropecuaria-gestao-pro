from django.core.exceptions import ValidationError
from django.test import TestCase
from . import test_views
from .models import OcupacaoPastagem
from .operacional_services import areas_operacionais, detalhar_areas
from . import services


class PastagensOperacionalTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_views.PastagensViewsTests.setUpTestData.__func__(cls)
    ctx=test_views.PastagensViewsTests.ctx
    ocupacao=test_views.PastagensViewsTests.ocupacao
    autenticar=test_views.PastagensViewsTests.autenticar
    url=test_views.PastagensViewsTests.url

    def test_01_areas_sem_duplicacao(self):
        areas=areas_operacionais(**self.ctx())
        self.assertEqual(len(areas),2)
        self.assertEqual(sum(a['area'].area_hectares for a in areas),40)
    def test_02_busca(self):
        self.assertEqual(len(areas_operacionais(**self.ctx(),busca='Piquete A')),1)
    def test_03_ocupacao(self):
        self.ocupacao(); self.autenticar()
        r=self.client.get(self.url('operacional')); self.assertContains(r,self.lote.nome)
    def test_04_painel(self):
        self.autenticar(); self.assertContains(self.client.get(self.url('operacional')),'painelOperacionalPastagens')
    def test_05_consulta(self):
        self.ocupacao(); self.autenticar(self.consulta)
        r=self.client.get(self.url('operacional')); self.assertNotContains(r,'Registrar entrada'); self.assertNotContains(r,'Registrar saída')
    def test_06_anonimo(self):
        self.assertEqual(self.client.get(self.url('operacional')).status_code,302)
    def test_07_post(self):
        self.autenticar(); self.assertEqual(self.client.post(self.url('operacional')).status_code,405)
    def test_08_busca_invalida(self):
        self.autenticar(); self.assertEqual(self.client.get(self.url('operacional'),{'busca':'x'*201}).status_code,400)
    def test_09_lote_ocupante_nao_inativa(self):
        self.ocupacao(); self.lote.ativo=False
        with self.assertRaises(ValidationError): self.lote.save()
        self.lote.refresh_from_db(); self.assertTrue(self.lote.ativo)
    def test_10_lote_desocupado_inativa(self):
        o=self.ocupacao(); services.registrar_saida(**self.ctx(),ocupacao_id=o.pk)
        self.lote.ativo=False; self.lote.save(); self.lote.refresh_from_db(); self.assertFalse(self.lote.ativo)
    def test_11_sem_gravacao(self):
        self.ocupacao(); self.autenticar(); antes=list(OcupacaoPastagem.objects.values())
        self.client.get(self.url('operacional')); self.assertEqual(antes,list(OcupacaoPastagem.objects.values()))
    def test_12_sem_pesos(self):
        linhas=detalhar_areas(**self.ctx(),areas=areas_operacionais(**self.ctx()),pode_pesos=False)
        self.assertTrue(all(l['lotacao'] is None for l in linhas))
