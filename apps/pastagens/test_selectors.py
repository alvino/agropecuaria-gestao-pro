from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
from django.test import TestCase
from apps.animais.models import Animal
from apps.lotes.models import MovimentacaoLote
from apps.pesagens.models import Pesagem
from . import selectors as s, test_services
from .models import Forrageira, Pasto, Piquete, OcupacaoPastagem, AvaliacaoPastagem, ManejoPastagem


class PastagensSelectorsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_services.PastagensServicesTests.setUpTestData.__func__(cls)
        cls.pasto_externo=Pasto.objects.create(propriedade=cls.propriedade_externa,nome='Externo',area_hectares=Decimal('10'))
        cls.animal=Animal.objects.create(propriedade=cls.propriedade,identificacao='PAS001',sexo='F',raca='Nelore')

    def ctx(self, **extras):
        return dict(dict(usuario=self.admin,cliente_id=self.cliente.pk),**extras)

    def entrada(self, **extras):
        return OcupacaoPastagem.objects.create(**dict(dict(pasto=self.pasto,lote=self.lote,responsavel=self.admin,data_entrada=self.hoje),**extras))

    def ocupar_com_animal(self):
        self.entrada()
        MovimentacaoLote.objects.create(animal=self.animal,lote=self.lote,responsavel=self.admin,data_entrada=self.hoje)

    def test_01_forrageiras(self):
        self.assertEqual(list(s.listar_forrageiras(**self.ctx())),[self.forrageira])

    def test_02_forrageira_externa(self):
        with self.assertRaises(Http404): s.obter_forrageira(**self.ctx(),forrageira_id=self.forrageira_externa.pk)

    def test_03_forrageira_busca(self):
        self.assertEqual(s.listar_forrageiras(**self.ctx(),filtros={'busca':'Marandu'}).count(),1)

    def test_04_forrageira_inativa(self):
        Forrageira.objects.filter(pk=self.forrageira.pk).update(ativo=False)
        self.assertFalse(s.listar_forrageiras(**self.ctx()).exists())
        self.assertEqual(s.listar_forrageiras(**self.ctx(),filtros={'situacao':'inativos'}).count(),1)

    def test_05_pastos(self):
        self.assertEqual(s.listar_pastos(**self.ctx()).count(),2)

    def test_06_pasto_externo(self):
        with self.assertRaises(Http404): s.obter_pasto(**self.ctx(),pasto_id=self.pasto_externo.pk)

    def test_07_propriedade_externa(self):
        self.assertFalse(s.listar_pastos(**self.ctx(propriedade_id=self.propriedade_externa.pk)).exists())

    def test_08_modo(self):
        self.assertEqual(list(s.listar_pastos(**self.ctx(),filtros={'modo':'subdividido'})),[self.subdividido])

    def test_09_piquetes(self):
        self.assertEqual(list(s.listar_piquetes(**self.ctx(),filtros={'pasto':self.subdividido.pk})),[self.piquete])

    def test_10_piquete_outro_pasto(self):
        with self.assertRaises(ValidationError): s.obter_descanso_area(**self.ctx(),pasto_id=self.pasto.pk,piquete_id=self.piquete.pk)

    def test_11_ocupacao_aberta(self):
        o=self.entrada()
        self.assertEqual(list(s.listar_ocupacoes(**self.ctx(),filtros={'situacao':'abertas'})),[o])

    def test_12_ocupacao_encerrada(self):
        o=self.entrada(data_entrada=self.hoje-timedelta(days=1),data_saida=self.hoje,responsavel_saida=self.admin)
        self.assertEqual(list(s.listar_ocupacoes(**self.ctx(),filtros={'situacao':'encerradas'})),[o])

    def test_13_periodo_inclusivo(self):
        self.entrada()
        self.assertEqual(s.listar_ocupacoes(**self.ctx(),filtros={'data_inicio':self.hoje,'data_fim':self.hoje}).count(),1)

    def test_14_periodo_invertido(self):
        with self.assertRaises(ValidationError): s.listar_ocupacoes(**self.ctx(),filtros={'data_inicio':self.hoje,'data_fim':self.hoje-timedelta(days=1)})

    def test_15_filtro_invalido(self):
        with self.assertRaises(ValidationError): s.listar_pastos(**self.ctx(),filtros={'inexistente':True})

    def test_16_lotes_disponiveis(self):
        self.entrada()
        self.assertEqual(list(s.listar_lotes_disponiveis(**self.ctx())),[self.lote2])

    def test_17_animais_presentes(self):
        self.ocupar_com_animal()
        self.assertEqual(list(s.listar_animais_presentes(**self.ctx(),pasto_id=self.pasto.pk)),[self.animal])

    def test_18_animais_inativos(self):
        self.ocupar_com_animal()
        Animal.objects.filter(pk=self.animal.pk).update(situacao='vendido')
        self.assertFalse(s.listar_animais_presentes(**self.ctx(),pasto_id=self.pasto.pk).exists())

    def test_19_lotacao_vazia(self):
        r=s.obter_lotacao_area(**self.ctx(),pasto_id=self.pasto.pk)
        self.assertEqual(r['ua_total'],Decimal('0'))

    def test_20_lotacao_real(self):
        self.ocupar_com_animal()
        Pesagem.objects.create(animal=self.animal,propriedade=self.propriedade,data=self.hoje,peso_kg=Decimal('450'),responsavel=self.admin)
        r=s.obter_lotacao_area(**self.ctx(),pasto_id=self.pasto.pk)
        self.assertEqual(r['ua_total'],Decimal('1'))
        self.assertEqual(r['origens']['real'],1)

    def test_21_peso_indisponivel(self):
        self.ocupar_com_animal()
        with patch('apps.pastagens.selectors.estimar_peso_por_idade',return_value=None):
            self.assertIsNone(s.obter_lotacao_area(**self.ctx(),pasto_id=self.pasto.pk)['ua_total'])

    def test_22_peso_externo_nao_utilizado(self):
        self.ocupar_com_animal()
        Pesagem.objects.create(animal=self.animal,propriedade=self.propriedade_externa,data=self.hoje,peso_kg=Decimal('450'),responsavel=self.admin)
        with patch('apps.pastagens.selectors.estimar_peso_por_idade',return_value=None):
            self.assertIsNone(s.obter_lotacao_area(**self.ctx(),pasto_id=self.pasto.pk)['ua_total'])

    def test_23_descanso_ocupado(self):
        self.entrada()
        self.assertEqual(s.obter_descanso_area(**self.ctx(),pasto_id=self.pasto.pk)['situacao'],'ocupada')

    def test_24_descanso_sem_historico(self):
        self.assertEqual(s.obter_descanso_area(**self.ctx(),pasto_id=self.pasto.pk)['situacao'],'indeterminada')

    def test_25_avaliacoes(self):
        a=AvaliacaoPastagem.objects.create(pasto=self.pasto,responsavel=self.admin,condicao='boa')
        self.assertEqual(list(s.listar_avaliacoes(**self.ctx(),filtros={'condicao':'boa'})),[a])

    def test_26_manejos(self):
        m=ManejoPastagem.objects.create(pasto=self.pasto,responsavel=self.admin,tipo='rocada',descricao='Teste')
        self.assertEqual(list(s.listar_manejos(**self.ctx(),filtros={'tipo':'rocada'})),[m])

    def test_27_resumo_sem_dupla_area(self):
        r=s.obter_resumo_pastagens(**self.ctx())
        self.assertEqual(r['area_pastos'],Decimal('50'))
        self.assertEqual(r['area_operacional'],Decimal('40'))

    def test_28_consulta(self):
        self.assertEqual(s.listar_pastos(**self.ctx(usuario=self.consulta)).count(),2)

    def test_29_restrito(self):
        self.assertFalse(s.listar_pastos(**self.ctx(usuario=self.restrito)).exists())

    def test_30_anonimo(self):
        with self.assertRaises(PermissionDenied): s.listar_pastos(**self.ctx(usuario=AnonymousUser()))

    def test_31_sem_permissao_pesagens(self):
        with patch('apps.pastagens.selectors.possui_permissao',return_value=False):
            with self.assertRaises(PermissionDenied): s.obter_lotacao_area(**self.ctx(),pasto_id=self.pasto.pk)

    def test_32_sem_gravacao(self):
        o=self.entrada()
        antes=o.atualizado_em
        s.obter_resumo_pastagens(**self.ctx())
        o.refresh_from_db()
        self.assertEqual(o.atualizado_em,antes)
        self.assertEqual(OcupacaoPastagem.objects.count(),1)
