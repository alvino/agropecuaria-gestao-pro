from datetime import timedelta
from django.test import TestCase
from . import test_views
from .models import OcupacaoPastagem, Pasto
from .rotacao_services import obter_rotacao


class PastagensRotacaoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_views.PastagensViewsTests.setUpTestData.__func__(cls)
    ctx = test_views.PastagensViewsTests.ctx
    autenticar = test_views.PastagensViewsTests.autenticar
    url = test_views.PastagensViewsTests.url

    def registro(self, **extras):
        return OcupacaoPastagem.objects.create(**dict(dict(pasto=self.pasto,lote=self.lote,responsavel=self.admin,data_entrada=self.hoje-timedelta(days=20)),**extras))

    def linha(self):
        return next(l for l in obter_rotacao(**self.ctx())['linhas'] if l['pasto'].pk==self.pasto.pk)

    def parametro(self,dias):
        Pasto.objects.filter(pk=self.pasto.pk).update(descanso_previsto_dias=dias)

    def test_01_sem_historico(self):
        self.assertEqual(self.linha()['descanso']['situacao'],'indeterminada')
    def test_02_ocupada(self):
        self.registro(); self.assertEqual(self.linha()['descanso']['situacao'],'ocupada')
    def test_03_descanso(self):
        self.parametro(30); self.registro(data_saida=self.hoje-timedelta(days=5),responsavel_saida=self.admin)
        self.assertEqual(self.linha()['restantes'],25)
    def test_04_prazo_cumprido(self):
        self.parametro(5); self.registro(data_saida=self.hoje-timedelta(days=5),responsavel_saida=self.admin)
        self.assertEqual(self.linha()['descanso']['situacao'],'descanso_previsto_cumprido')
    def test_05_outro_lote_presente(self):
        self.parametro(30); self.registro(data_saida=self.hoje-timedelta(days=5),responsavel_saida=self.admin); self.registro(lote=self.lote2)
        self.assertEqual(self.linha()['descanso']['situacao'],'ocupada')
    def test_06_filtro(self):
        self.registro(); self.assertEqual(len(obter_rotacao(**self.ctx(),situacao='ocupada')['linhas']),1)
    def test_07_painel(self):
        self.autenticar(); self.assertContains(self.client.get(self.url('rotacao')),'painelRotacaoPastagens')
    def test_08_invalido(self):
        self.autenticar(); self.assertEqual(self.client.get(self.url('rotacao'),{'situacao':'invalida'}).status_code,400)
    def test_09_anonimo(self):
        self.assertEqual(self.client.get(self.url('rotacao')).status_code,302)
    def test_10_post(self):
        self.autenticar(); self.assertEqual(self.client.post(self.url('rotacao')).status_code,405)
    def test_11_historico_consulta(self):
        self.registro(); self.autenticar(self.consulta); r=self.client.get(self.url('pasto_historico_rotacao',self.pasto.pk)); self.assertContains(r,self.lote.nome); self.assertNotContains(r,'Registrar saída')
    def test_12_sem_gravacao(self):
        self.registro(); self.autenticar(); antes=list(OcupacaoPastagem.objects.values()); self.client.get(self.url('rotacao')); self.assertEqual(antes,list(OcupacaoPastagem.objects.values()))
