from datetime import timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.utils import timezone
from apps.propriedades.models import Cliente, Propriedade, MembroCliente
from apps.lotes.models import Lote
from .models import Forrageira, Pasto, Piquete, OcupacaoPastagem, AvaliacaoPastagem, ManejoPastagem


class PastagensModelsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_user(username='admin_pastagens_models',email='admin_pastagens_models@example.com',password='TestePastagens2026!')
        cls.cliente = Cliente.objects.create(nome='Cliente Pastagens')
        cls.externo = Cliente.objects.create(nome='Cliente Externo Pastagens')
        MembroCliente.objects.create(cliente=cls.cliente,usuario=cls.admin,papel=MembroCliente.Papel.ADMINISTRADOR)
        cls.propriedade = Propriedade.objects.create(cliente=cls.cliente,nome='Fazenda Pastagens',municipio='Alto Horizonte',estado='GO')
        cls.propriedade_externa = Propriedade.objects.create(cliente=cls.externo,nome='Fazenda Externa',municipio='Brasília',estado='DF')
        cls.lote = Lote.objects.create(propriedade=cls.propriedade,nome='Lote A')
        cls.lote2 = Lote.objects.create(propriedade=cls.propriedade,nome='Lote B')
        cls.lote_externo = Lote.objects.create(propriedade=cls.propriedade_externa,nome='Lote externo')
        cls.forrageira = Forrageira.objects.create(cliente=cls.cliente,nome='Braquiária',cultivar='Marandu')
        cls.forrageira_externa = Forrageira.objects.create(cliente=cls.externo,nome='Forrageira externa')
        cls.pasto = Pasto.objects.create(propriedade=cls.propriedade,nome='Pasto A',area_hectares=Decimal('30'),forrageira=cls.forrageira)
        cls.subdividido = Pasto.objects.create(propriedade=cls.propriedade,nome='Pasto B',area_hectares=Decimal('20'),modo='subdividido')
        cls.piquete = Piquete.objects.create(pasto=cls.subdividido,nome='Piquete A',area_hectares=Decimal('10'))
        cls.hoje = timezone.localdate()

    def ocupacao(self, **extras):
        return OcupacaoPastagem.objects.create(**dict(dict(pasto=self.pasto,lote=self.lote,responsavel=self.admin),**extras))

    def avaliacao(self, **extras):
        return AvaliacaoPastagem.objects.create(**dict(dict(pasto=self.pasto,responsavel=self.admin,condicao='boa'),**extras))

    def manejo(self, **extras):
        return ManejoPastagem.objects.create(**dict(dict(pasto=self.pasto,responsavel=self.admin,tipo='rocada',descricao='Manejo fictício'),**extras))

    def test_01_forrageira_normalizada(self):
        f=Forrageira.objects.create(cliente=self.cliente,nome='  Capim  ')
        self.assertEqual(f.nome,'Capim')

    def test_02_forrageira_duplicada(self):
        with self.assertRaises(ValidationError):
            Forrageira.objects.create(cliente=self.cliente,nome='braquiária',cultivar='Marandu')

    def test_03_forrageira_outro_cliente(self):
        self.pasto.forrageira=self.forrageira_externa
        with self.assertRaises(ValidationError): self.pasto.save()

    def test_04_pasto_area_positiva(self):
        self.pasto.area_hectares=Decimal('0')
        with self.assertRaises(ValidationError): self.pasto.save()

    def test_05_capacidade_desconhecida(self):
        self.assertIsNone(self.pasto.capacidade_ua)

    def test_06_capacidade_total(self):
        self.pasto.capacidade_ua_ha=Decimal('2.500')
        self.pasto.save()
        self.assertEqual(self.pasto.capacidade_ua,Decimal('75'))

    def test_07_pasto_duplicado(self):
        with self.assertRaises(ValidationError):
            Pasto.objects.create(propriedade=self.propriedade,nome='Pasto A',area_hectares=Decimal('1'))

    def test_08_propriedade_imutavel(self):
        self.pasto.propriedade=self.propriedade_externa
        with self.assertRaises(ValidationError): self.pasto.save()

    def test_09_piquete_direto_bloqueado(self):
        with self.assertRaises(ValidationError):
            Piquete.objects.create(pasto=self.pasto,nome='Piquete',area_hectares=Decimal('1'))

    def test_10_soma_piquetes(self):
        with self.assertRaises(ValidationError):
            Piquete.objects.create(pasto=self.subdividido,nome='Piquete B',area_hectares=Decimal('11'))

    def test_11_soma_igual_area(self):
        self.assertIsNotNone(Piquete.objects.create(pasto=self.subdividido,nome='Piquete B',area_hectares=Decimal('10')).pk)

    def test_12_reduzir_area_pasto(self):
        self.subdividido.area_hectares=Decimal('9')
        with self.assertRaises(ValidationError): self.subdividido.save()

    def test_13_piquete_imutavel(self):
        self.piquete.pasto=self.pasto
        with self.assertRaises(ValidationError): self.piquete.save()

    def test_14_ocupacao_direta(self):
        self.assertTrue(self.ocupacao().aberta)

    def test_15_ocupacao_piquete(self):
        self.assertIsNotNone(self.ocupacao(pasto=self.subdividido,piquete=self.piquete).pk)

    def test_16_pasto_subdividido_exige_piquete(self):
        with self.assertRaises(ValidationError): self.ocupacao(pasto=self.subdividido)

    def test_17_piquete_outro_pasto(self):
        with self.assertRaises(ValidationError): self.ocupacao(piquete=self.piquete)

    def test_18_lote_externo(self):
        with self.assertRaises(ValidationError): self.ocupacao(lote=self.lote_externo)

    def test_19_lote_inativo(self):
        Lote.objects.filter(pk=self.lote.pk).update(ativo=False)
        with self.assertRaises(ValidationError): self.ocupacao()

    def test_20_lote_em_duas_areas(self):
        self.ocupacao()
        with self.assertRaises(ValidationError): self.ocupacao(pasto=self.subdividido,piquete=self.piquete)

    def test_21_varios_lotes_mesma_area(self):
        self.ocupacao()
        self.assertTrue(self.ocupacao(lote=self.lote2).aberta)

    def test_22_data_futura(self):
        with self.assertRaises(ValidationError): self.ocupacao(data_entrada=self.hoje+timedelta(days=1))

    def test_23_saida_anterior(self):
        with self.assertRaises(ValidationError): self.ocupacao(data_saida=self.hoje-timedelta(days=1),responsavel_saida=self.admin)

    def test_24_saida_sem_responsavel(self):
        with self.assertRaises(ValidationError): self.ocupacao(data_saida=self.hoje)

    def test_25_transferencia_mesma_data(self):
        o=self.ocupacao(data_entrada=self.hoje-timedelta(days=2))
        o.data_saida=self.hoje
        o.responsavel_saida=self.admin
        o.save()
        self.assertEqual(o.dias_ocupacao,2)
        self.assertTrue(self.ocupacao(pasto=self.subdividido,piquete=self.piquete).aberta)

    def test_26_nao_reabrir(self):
        o=self.ocupacao(data_entrada=self.hoje-timedelta(days=1),data_saida=self.hoje,responsavel_saida=self.admin)
        o.data_saida=None
        o.responsavel_saida=None
        with self.assertRaises(ValidationError): o.save()

    def test_27_nao_inativar_ocupado(self):
        self.ocupacao()
        self.pasto.ativo=False
        with self.assertRaises(ValidationError): self.pasto.save()

    def test_28_nao_inativar_piquete_ocupado(self):
        self.ocupacao(pasto=self.subdividido,piquete=self.piquete)
        self.piquete.ativo=False
        with self.assertRaises(ValidationError): self.piquete.save()

    def test_29_avaliacao(self):
        self.assertIsNotNone(self.avaliacao(massa_seca_kg_ha=Decimal('0')).pk)

    def test_30_avaliacao_futura(self):
        with self.assertRaises(ValidationError): self.avaliacao(data_avaliacao=self.hoje+timedelta(days=1))

    def test_31_manejo(self):
        self.assertIsNotNone(self.manejo().pk)

    def test_32_manejo_futuro(self):
        with self.assertRaises(ValidationError): self.manejo(data_manejo=self.hoje+timedelta(days=1))

    def test_33_historico_protegido(self):
        self.ocupacao()
        with self.assertRaises(ProtectedError): self.pasto.delete()

    def test_34_descanso_zero(self):
        self.pasto.descanso_previsto_dias=0
        self.pasto.save()
        self.assertEqual(self.pasto.descanso_previsto_dias,0)

    def test_35_modo_ocupado(self):
        self.ocupacao()
        self.pasto.modo='subdividido'
        with self.assertRaises(ValidationError): self.pasto.save()

    def test_36_historico_inativo(self):
        o=self.ocupacao(data_entrada=self.hoje-timedelta(days=1),data_saida=self.hoje,responsavel_saida=self.admin)
        self.pasto.ativo=False
        self.pasto.save()
        o.full_clean()
        self.assertFalse(o.aberta)
