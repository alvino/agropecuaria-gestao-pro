from datetime import timedelta, datetime
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError, PermissionDenied
from django.test import TestCase
from apps.propriedades.models import MembroCliente
from . import validators as v, permissions as p, test_models
from .models import OcupacaoPastagem, AvaliacaoPastagem, ManejoPastagem


class PastagensValidatorsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_models.PastagensModelsTests.setUpTestData.__func__(cls)
        cls.consulta = get_user_model().objects.create_user(username='consulta_pastagens_valid', email='consulta_pastagens_valid@example.com')
        MembroCliente.objects.create(cliente=cls.cliente,usuario=cls.consulta,papel=MembroCliente.Papel.CONSULTA)
        cls.restrito = get_user_model().objects.create_user(username='restrito_pastagens_valid', email='restrito_pastagens_valid@example.com')
        MembroCliente.objects.create(cliente=cls.cliente,usuario=cls.restrito,papel=MembroCliente.Papel.OPERADOR,tipo_acesso=MembroCliente.TipoAcesso.RESTRITO)

    ocupacao = test_models.PastagensModelsTests.ocupacao

    def ctx(self, **extras):
        return dict(dict(usuario=self.admin, cliente_id=self.cliente.pk, propriedade_id=self.propriedade.pk, permissao='pastagens.view_pasto'), **extras)

    def entrada(self, **extras):
        return OcupacaoPastagem(**dict(dict(pasto=self.pasto,lote=self.lote,responsavel=self.admin,data_entrada=self.hoje),**extras))

    def test_01_area_valida(self):
        self.assertEqual(v.validar_area('1.125'), Decimal('1.125'))

    def test_02_area_invalida(self):
        for valor in (0,-1,True,1.2,'NaN','Infinity','1.0001','1000000000'):
            with self.subTest(valor=valor), self.assertRaises(ValidationError): v.validar_area(valor)

    def test_03_capacidade(self):
        self.assertIsNone(v.validar_capacidade(None))
        with self.assertRaises(ValidationError): v.validar_capacidade(0)

    def test_04_descanso(self):
        self.assertIsNone(v.validar_descanso(None))
        self.assertEqual(v.validar_descanso(0),0)
        for valor in (True,-1,3651,'3'):
            with self.subTest(valor=valor), self.assertRaises(ValidationError): v.validar_descanso(valor)

    def test_05_datas(self):
        self.assertEqual(v.validar_data_realizada(self.hoje),self.hoje)
        for valor in (self.hoje+timedelta(days=1),datetime.combine(self.hoje,datetime.min.time()),'2026-01-01'):
            with self.subTest(valor=valor), self.assertRaises(ValidationError): v.validar_data_realizada(valor)

    def test_06_forrageira_externa(self):
        with self.assertRaises(ValidationError): v.validar_forrageira(forrageira=self.forrageira_externa,propriedade=self.propriedade)

    def test_07_saldo_area(self):
        self.assertEqual(v.validar_subdivisao(pasto=self.subdividido,area_hectares='9'),Decimal('1'))

    def test_08_excesso_area(self):
        with self.assertRaises(ValidationError): v.validar_subdivisao(pasto=self.subdividido,area_hectares='11')

    def test_09_editar_area(self):
        self.assertEqual(v.validar_subdivisao(pasto=self.subdividido,area_hectares='20',piquete_id=self.piquete.pk),0)

    def test_10_entrada(self):
        v.validar_entrada(self.entrada())
        self.assertFalse(OcupacaoPastagem.objects.exists())

    def test_11_entrada_externa(self):
        with self.assertRaises(ValidationError): v.validar_entrada(self.entrada(lote=self.lote_externo))

    def test_12_entrada_duplicada(self):
        self.ocupacao()
        with self.assertRaises(ValidationError): v.validar_entrada(self.entrada())

    def test_13_saida(self):
        o=self.ocupacao()
        v.validar_saida(ocupacao=o,data_saida=self.hoje,responsavel=self.admin)
        o.refresh_from_db()
        self.assertIsNone(o.data_saida)

    def test_14_saida_encerrada(self):
        o=self.ocupacao(data_saida=self.hoje,responsavel_saida=self.admin)
        with self.assertRaises(ValidationError): v.validar_saida(ocupacao=o,data_saida=self.hoje,responsavel=self.admin)

    def test_15_lotacao(self):
        r=v.calcular_lotacao(area_hectares='10',capacidade_ua_ha='2',pesos=[450,900])
        self.assertEqual(r['ua_total'],3)
        self.assertEqual(r['lotacao_ua_ha'],Decimal('0.3'))
        self.assertEqual(r['utilizacao_percentual'],15)

    def test_16_lotacao_incompleta(self):
        r=v.calcular_lotacao(area_hectares='10',capacidade_ua_ha='2',pesos=[450,None])
        self.assertEqual(r['ua_conhecida'],1)
        self.assertIsNone(r['ua_total'])
        self.assertIsNone(r['acima_capacidade'])

    def test_17_excesso_mesmo_incompleto(self):
        r=v.calcular_lotacao(area_hectares='1',capacidade_ua_ha='1',pesos=[900,None])
        self.assertTrue(r['acima_capacidade'])

    def test_18_capacidade_desconhecida(self):
        r=v.calcular_lotacao(area_hectares='1',capacidade_ua_ha=None,pesos=[])
        self.assertEqual(r['ua_total'],0)
        self.assertIsNone(r['utilizacao_percentual'])

    def test_19_descanso_sem_historico(self):
        self.assertEqual(v.avaliar_descanso(pasto=self.pasto)['situacao'],'indeterminada')

    def test_20_descanso_ocupado(self):
        self.ocupacao(lote=self.lote2)
        self.ocupacao(data_entrada=self.hoje-timedelta(days=5),data_saida=self.hoje,responsavel_saida=self.admin)
        self.assertEqual(v.avaliar_descanso(pasto=self.pasto)['situacao'],'ocupada')

    def test_21_descanso_em_curso(self):
        self.pasto.descanso_previsto_dias=10
        self.pasto.save()
        self.ocupacao(data_entrada=self.hoje-timedelta(days=7),data_saida=self.hoje-timedelta(days=2),responsavel_saida=self.admin)
        r=v.avaliar_descanso(pasto=self.pasto)
        self.assertEqual(r['situacao'],'descanso')
        self.assertEqual(r['dias_descanso'],2)

    def test_22_descanso_zero(self):
        self.pasto.descanso_previsto_dias=0
        self.pasto.save()
        self.ocupacao(data_saida=self.hoje,responsavel_saida=self.admin)
        self.assertEqual(v.avaliar_descanso(pasto=self.pasto)['situacao'],'descanso_previsto_cumprido')

    def test_23_acesso_admin(self):
        p.exigir_acesso_pastagens(**self.ctx())

    def test_24_consulta_leitura(self):
        p.exigir_acesso_pastagens(**self.ctx(usuario=self.consulta))

    def test_25_consulta_escrita(self):
        with self.assertRaises(PermissionDenied): p.exigir_acesso_pastagens(**self.ctx(usuario=self.consulta,permissao='pastagens.add_pasto'))

    def test_26_propriedade_externa(self):
        with self.assertRaises(PermissionDenied): p.exigir_acesso_pastagens(**self.ctx(propriedade_id=self.propriedade_externa.pk))

    def test_27_propriedade_ativa(self):
        with self.assertRaises(PermissionDenied): p.exigir_acesso_pastagens(**self.ctx(propriedade_ativa_id=self.propriedade_externa.pk))

    def test_28_restrito(self):
        with self.assertRaises(PermissionDenied): p.exigir_acesso_pastagens(**self.ctx(usuario=self.restrito))

    def test_29_anonimo(self):
        with self.assertRaises(PermissionDenied): p.exigir_acesso_pastagens(**self.ctx(usuario=AnonymousUser()))

    def test_30_sem_exclusao(self):
        with self.assertRaises(PermissionDenied): p.exigir_acesso_pastagens(**self.ctx(permissao='pastagens.delete_pasto'))

    def test_31_registro_externo(self):
        with self.assertRaises(PermissionDenied): p.exigir_acesso_registro(usuario=self.admin,cliente_id=self.cliente.pk,registro=self.forrageira_externa,permissao='pastagens.view_forrageira')

    def test_32_avaliacao(self):
        a=AvaliacaoPastagem(pasto=self.pasto,responsavel=self.admin,condicao='boa',massa_seca_kg_ha=Decimal('0'))
        v.validar_avaliacao(a)
        self.assertIsNone(a.pk)

    def test_33_manejo(self):
        m=ManejoPastagem(pasto=self.pasto,responsavel=self.admin,tipo='rocada',descricao='Teste')
        v.validar_manejo(m)
        self.assertIsNone(m.pk)
