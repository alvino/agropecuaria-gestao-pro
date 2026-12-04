"""Testes com conexões independentes; não executar dentro de TestCase."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connections, close_old_connections
from django.test import TransactionTestCase, skipUnlessDBFeature
from . import test_models, services as svc
from .models import OcupacaoPastagem, Piquete

@skipUnlessDBFeature('has_select_for_update')
class PastagensConcorrenciaTests(TransactionTestCase):
    def setUp(self):
        test_models.PastagensModelsTests.setUpTestData.__func__(type(self))
    def disputar(self, func, a, b):
        barreira=Barrier(2,timeout=15)
        uid=self.admin.pk; cliente=self.cliente.pk; prop=self.propriedade.pk
        def executar(dados):
            close_old_connections()
            try:
                usuario=get_user_model().objects.get(pk=uid)
                barreira.wait()
                func(usuario=usuario,cliente_id=cliente,propriedade_id=prop,**dados)
                return 'ok'
            except ValidationError:
                return 'invalido'
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            f1=pool.submit(executar,a); f2=pool.submit(executar,b)
            self.assertCountEqual([f1.result(timeout=90),f2.result(timeout=90)],['ok','invalido'])
    def test_01_entradas_mesmo_lote(self):
        self.disputar(svc.registrar_entrada,dict(lote_id=self.lote.pk,pasto_id=self.pasto.pk),dict(lote_id=self.lote.pk,pasto_id=self.subdividido.pk,piquete_id=self.piquete.pk))
        self.assertEqual(OcupacaoPastagem.objects.filter(lote=self.lote,data_saida__isnull=True).count(),1)
    def test_02_piquetes_acima_area(self):
        self.disputar(svc.cadastrar_piquete,dict(pasto_id=self.subdividido.pk,nome='Novo A',area_hectares='6'),dict(pasto_id=self.subdividido.pk,nome='Novo B',area_hectares='6'))
        self.assertEqual(Piquete.objects.filter(pasto=self.subdividido,ativo=True).count(),2)
    def test_03_transferencia_repetida(self):
        o=svc.registrar_entrada(usuario=self.admin,cliente_id=self.cliente.pk,propriedade_id=self.propriedade.pk,pasto_id=self.pasto.pk,lote_id=self.lote.pk)
        destino=dict(ocupacao_id=o.pk,pasto_destino_id=self.subdividido.pk,piquete_destino_id=self.piquete.pk)
        self.disputar(svc.transferir_lote,destino,destino)
        self.assertEqual(OcupacaoPastagem.objects.filter(lote=self.lote,data_saida__isnull=True).count(),1)
        self.assertEqual(OcupacaoPastagem.objects.filter(lote=self.lote).count(),2)
