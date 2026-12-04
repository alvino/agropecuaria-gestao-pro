from datetime import timedelta
from io import StringIO
from django.core.exceptions import ValidationError
from django.core.management import call_command, CommandError
from django.test import TestCase
from . import test_models
from .auditoria_services import auditar_pastagens
from .models import Pasto, Piquete, OcupacaoPastagem, AvaliacaoPastagem, ManejoPastagem
from apps.lotes.models import Lote

class PastagensAuditoriaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_models.PastagensModelsTests.setUpTestData.__func__(cls)
    ocupacao=test_models.PastagensModelsTests.ocupacao
    avaliacao=test_models.PastagensModelsTests.avaliacao
    manejo=test_models.PastagensModelsTests.manejo
    def audit(self, **kw):
        return auditar_pastagens(**dict(dict(cliente_id=self.cliente.pk),**kw))
    def tem(self, codigo):
        self.assertGreater(self.audit()['contagem'].get(codigo,0),0)
    def test_01_base(self):
        self.assertEqual(self.audit()['erros'],0)
    def test_02_capacidade_ausente_alerta(self):
        self.assertGreater(self.audit()['alertas'],0)
        self.assertEqual(self.audit()['erros'],0)
    def test_03_area_excedida(self):
        Piquete.objects.filter(pk=self.piquete.pk).update(area_hectares=21)
        self.tem('subdivisao_excedida')
    def test_04_forrageira_externa(self):
        Pasto.objects.filter(pk=self.pasto.pk).update(forrageira=self.forrageira_externa)
        self.tem('forrageira_externa')
    def test_05_piquete_direto(self):
        Pasto.objects.filter(pk=self.subdividido.pk).update(modo='direto')
        self.tem('piquete_contexto_invalido')
    def test_06_lote_inativo(self):
        self.ocupacao(); Lote.objects.filter(pk=self.lote.pk).update(ativo=False)
        self.tem('lote_inativo_ocupado')
    def test_07_area_inativa(self):
        self.ocupacao(); Pasto.objects.filter(pk=self.pasto.pk).update(ativo=False)
        self.tem('area_inativa_ocupada')
    def test_08_lote_externo(self):
        o=self.ocupacao(); OcupacaoPastagem.objects.filter(pk=o.pk).update(lote=self.lote_externo)
        self.tem('lote_propriedade_divergente')
    def test_09_piquete_divergente(self):
        o=self.ocupacao(); OcupacaoPastagem.objects.filter(pk=o.pk).update(piquete=self.piquete)
        self.tem('piquete_pasto_divergente')
    def test_10_sobreposicao(self):
        self.ocupacao(); o=self.ocupacao(lote=self.lote2)
        OcupacaoPastagem.objects.filter(pk=o.pk).update(lote=self.lote)
        self.tem('sobreposicao_lote'); self.tem('lote_aberto_duplicado')
    def test_11_varios_lotes_validos(self):
        self.ocupacao(); self.ocupacao(lote=self.lote2)
        self.assertEqual(self.audit()['erros'],0)
    def test_12_mesma_data_valida(self):
        self.ocupacao(data_entrada=self.hoje-timedelta(days=2),data_saida=self.hoje,responsavel_saida=self.admin)
        self.ocupacao(pasto=self.subdividido,piquete=self.piquete)
        self.assertEqual(self.audit()['erros'],0)
    def test_13_futuro(self):
        o=self.ocupacao(); OcupacaoPastagem.objects.filter(pk=o.pk).update(data_entrada=self.hoje+timedelta(days=1))
        self.tem('ocupacao_futura')
    def test_14_avaliacao_futura(self):
        a=self.avaliacao(); AvaliacaoPastagem.objects.filter(pk=a.pk).update(data_avaliacao=self.hoje+timedelta(days=1))
        self.tem('registro_futuro')
    def test_15_manejo_invalido(self):
        m=self.manejo(); ManejoPastagem.objects.filter(pk=m.pk).update(descricao='')
        self.tem('manejo_invalido')
    def test_16_escopo(self):
        Pasto.objects.create(propriedade=self.propriedade_externa,nome='Externo',area_hectares='10')
        self.assertEqual(self.audit()['totais']['pastos'],2)
        with self.assertRaises(ValidationError): self.audit(propriedade_id=self.propriedade_externa.pk)
    def test_17_limite(self):
        r=self.audit(limite=0); self.assertEqual(r['achados'],[]); self.assertTrue(r['amostra_truncada']); self.assertGreater(r['alertas'],0)
    def test_18_sem_gravacao(self):
        self.ocupacao(); antes=list(OcupacaoPastagem.objects.values()); self.audit(); self.assertEqual(antes,list(OcupacaoPastagem.objects.values()))
    def test_19_comando_json(self):
        import json
        out=StringIO(); call_command('auditar_pastagens',cliente_id=self.cliente.pk,json=True,estrito=True,stdout=out)
        self.assertEqual(json.loads(out.getvalue())['erros'],0)
    def test_20_comando_estrito(self):
        Piquete.objects.filter(pk=self.piquete.pk).update(area_hectares=21)
        with self.assertRaises(CommandError): call_command('auditar_pastagens',cliente_id=self.cliente.pk,estrito=True,stdout=StringIO())
