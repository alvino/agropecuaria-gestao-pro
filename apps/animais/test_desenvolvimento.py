
from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.pesagens.models import (
    Pesagem,
    FaixaUnidadeAnimal,
)

from apps.pesagens.peso_services import (
    obter_ultima_pesagem,
    calcular_unidade_animal,
)

from apps.pesagens.desenvolvimento_services import (
    calcular_gmd,
    calcular_variacao_peso,
    calcular_variacao_percentual,
)

from .ficha_services import obter_pesagens_ficha

from . import test_views


class AnimalDesenvolvimentoTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        test_views.AnimalViewsTests.setUpTestData.__func__(
            cls
        )

    def criar_pesagem(
        self,
        peso,
        dias_atras=0,
        **alteracoes,
    ):

        dados = {

            "animal": self.animal,

            "propriedade": self.propriedade,

            "responsavel": self.admin,

            "peso_kg": Decimal(str(peso)),

            "data": (
                timezone.localdate()
                - timedelta(days=dias_atras)
            ),

        }

        dados.update(alteracoes)

        return Pesagem.objects.create(**dados)

    def resumo(self, usuario=None, animal=None):

        return obter_pesagens_ficha(

            animal=animal or self.animal,

            usuario=usuario or self.admin,

            cliente_id=self.cliente.pk,

        )

    def definir_nascimento(self):

        self.animal.data_nascimento = (
            timezone.localdate()
            - timedelta(days=300)
        )

        self.animal.save(
            update_fields=["data_nascimento"]
        )

    # ======================================
    # PESO E UA
    # ======================================

    def test_ua_450_kg(self):

        self.assertEqual(
            calcular_unidade_animal(450),
            Decimal("1.000"),
        )

    def test_ua_225_kg(self):

        self.assertEqual(
            calcular_unidade_animal(225),
            Decimal("0.500"),
        )

    def test_ua_peso_zero(self):

        self.assertIsNone(
            calcular_unidade_animal(0)
        )

    def test_ua_peso_indisponivel(self):

        self.assertIsNone(
            calcular_unidade_animal(None)
        )

    def test_peso_real_prioritario(self):

        self.definir_nascimento()

        self.criar_pesagem(380)

        resumo = self.resumo()

        self.assertEqual(
            resumo["origem"],
            "REAL",
        )

        self.assertEqual(
            resumo["peso_kg"],
            Decimal("380.00"),
        )

    def test_peso_estimado(self):

        self.definir_nascimento()

        resumo = self.resumo()

        self.assertEqual(
            resumo["origem"],
            "ESTIMADO",
        )

        self.assertEqual(
            resumo["peso_kg"],
            Decimal("225.00"),
        )

    def test_tabela_personalizada(self):

        self.definir_nascimento()

        FaixaUnidadeAnimal.objects.create(
            cliente=self.cliente,
            idade_minima=0,
            idade_maxima=None,
            ua_macho=Decimal("0.800"),
            ua_femea=Decimal("0.700"),
        )

        self.assertEqual(
            self.resumo()["peso_kg"],
            Decimal("315.00"),
        )

    def test_peso_indisponivel(self):

        resumo = self.resumo()

        self.assertEqual(
            resumo["origem"],
            "INDISPONIVEL",
        )

        self.assertIsNone(resumo["peso_kg"])

        self.assertIsNone(resumo["ua"])

    def test_animal_baixado_sem_estimativa(self):

        animal = self.animal_vendido

        animal.data_nascimento = (
            timezone.localdate()
            - timedelta(days=300)
        )

        animal.save(
            update_fields=["data_nascimento"]
        )

        self.assertIsNone(
            self.resumo(animal=animal)["peso_kg"]
        )

    def test_ignora_peso_zero(self):

        valida = self.criar_pesagem(
            350,
            dias_atras=30,
        )

        self.criar_pesagem(0)

        self.assertEqual(
            obter_ultima_pesagem(self.animal),
            valida,
        )

        self.assertEqual(
            self.resumo()["peso_kg"],
            Decimal("350.00"),
        )

    def test_ignora_pesagem_futura(self):

        self.criar_pesagem(
            350,
            dias_atras=30,
        )

        self.criar_pesagem(
            400,
            dias_atras=-1,
        )

        self.assertEqual(
            self.resumo()["peso_kg"],
            Decimal("350.00"),
        )

    # ======================================
    # DESENVOLVIMENTO PONDERAL
    # ======================================

    def test_calcular_gmd_positivo(self):

        hoje = timezone.localdate()

        resultado = calcular_gmd(

            peso_inicial=300,

            peso_final=330,

            data_inicial=(
                hoje - timedelta(days=30)
            ),

            data_final=hoje,

        )

        self.assertEqual(
            resultado,
            Decimal("1.000"),
        )

    def test_calcular_gmd_negativo(self):

        hoje = timezone.localdate()

        resultado = calcular_gmd(

            peso_inicial=350,

            peso_final=320,

            data_inicial=(
                hoje - timedelta(days=30)
            ),

            data_final=hoje,

        )

        self.assertEqual(
            resultado,
            Decimal("-1.000"),
        )

    def test_gmd_mesma_data(self):

        hoje = timezone.localdate()

        self.assertIsNone(
            calcular_gmd(
                peso_inicial=300,
                peso_final=330,
                data_inicial=hoje,
                data_final=hoje,
            )
        )

    def test_gmd_peso_invalido(self):

        hoje = timezone.localdate()

        self.assertIsNone(
            calcular_gmd(
                peso_inicial=0,
                peso_final=330,
                data_inicial=(
                    hoje - timedelta(days=30)
                ),
                data_final=hoje,
            )
        )

    def test_variacao_peso(self):

        self.assertEqual(
            calcular_variacao_peso(300, 390),
            Decimal("90.00"),
        )

    def test_variacao_percentual(self):

        self.assertEqual(
            calcular_variacao_percentual(
                300,
                390,
            ),
            Decimal("30.00"),
        )

    def test_gmd_uma_pesagem(self):

        self.criar_pesagem(350)

        desenvolvimento = (
            self.resumo()["desenvolvimento"]
        )

        self.assertIsNone(
            desenvolvimento["gmd_acumulado"]
        )

        self.assertIsNone(
            desenvolvimento["gmd_ultimo_intervalo"]
        )

    def test_gmd_ultimo_intervalo(self):

        self.criar_pesagem(300, 60)

        self.criar_pesagem(330, 30)

        self.criar_pesagem(345)

        desenvolvimento = (
            self.resumo()["desenvolvimento"]
        )

        self.assertEqual(
            desenvolvimento["gmd_ultimo_intervalo"],
            Decimal("0.500"),
        )

    def test_gmd_acumulado(self):

        self.criar_pesagem(300, 60)

        self.criar_pesagem(330, 30)

        self.criar_pesagem(345)

        desenvolvimento = (
            self.resumo()["desenvolvimento"]
        )

        self.assertEqual(
            desenvolvimento["gmd_acumulado"],
            Decimal("0.750"),
        )

    def test_ganho_acumulado(self):

        self.criar_pesagem(300, 60)

        self.criar_pesagem(390)

        desenvolvimento = (
            self.resumo()["desenvolvimento"]
        )

        self.assertEqual(
            desenvolvimento["ganho_acumulado"],
            Decimal("90.00"),
        )

    def test_gmd_peso_estimado_indisponivel(self):

        self.definir_nascimento()

        desenvolvimento = (
            self.resumo()["desenvolvimento"]
        )

        self.assertIsNone(
            desenvolvimento["gmd_acumulado"]
        )

        self.assertEqual(
            desenvolvimento["grafico"],
            [],
        )

    def test_dias_sem_pesagem(self):

        self.criar_pesagem(350, 45)

        self.assertEqual(
            self.resumo()["dias_sem_pesagem"],
            45,
        )

    def test_grafico_ordem_cronologica(self):

        self.criar_pesagem(300, 60)

        self.criar_pesagem(330, 30)

        self.criar_pesagem(350)

        grafico = (
            self.resumo()
            ["desenvolvimento"]
            ["grafico"]
        )

        self.assertEqual(
            [item["peso"] for item in grafico],
            [300.0, 330.0, 350.0],
        )

    def test_limite_historico(self):

        for dias in range(35):

            self.criar_pesagem(
                400 - dias,
                dias_atras=dias,
            )

        desenvolvimento = (
            self.resumo()["desenvolvimento"]
        )

        self.assertEqual(
            len(desenvolvimento["historico"]),
            30,
        )

        self.assertEqual(
            len(desenvolvimento["grafico"]),
            30,
        )

        self.assertEqual(
            desenvolvimento["ganho_acumulado"],
            Decimal("34.00"),
        )

        self.assertEqual(
            desenvolvimento["historico"][-1]["gmd"],
            Decimal("1.000"),
        )

    # ======================================
    # SEGURANÇA
    # ======================================

    def test_usuario_sem_permissao(self):

        self.assertIsNone(
            self.resumo(
                usuario=self.sem_vinculo,
            )
        )

    def test_animal_externo(self):

        self.assertIsNone(
            self.resumo(
                animal=self.animal_externo,
            )
        )

    def test_animal_restrito(self):

        self.assertIsNone(
            self.resumo(
                usuario=self.operador,
                animal=self.animal_restrito,
            )
        )

    def test_pesagem_propriedade_restrita(self):

        self.criar_pesagem(
            300,
            dias_atras=30,
        )

        # Simula registro histórico em outra
        # propriedade, sem acesso do operador.

        self.criar_pesagem(
            450,
            propriedade=self.restrita,
        )

        resumo = self.resumo(
            usuario=self.operador,
        )

        self.assertEqual(
            resumo["peso_kg"],
            Decimal("300.00"),
        )

        self.assertEqual(
            resumo["total"],
            1,
        )

    # ======================================
    # INTERFACE
    # ======================================

    def test_ficha_exibe_desenvolvimento(self):

        self.criar_pesagem(300, 30)

        self.criar_pesagem(330)

        test_views.AnimalViewsTests.autenticar(
            self
        )

        resposta = self.client.get(

            reverse(
                "animais:detalhe",
                args=[self.animal.pk],
            )

        )

        self.assertContains(
            resposta,
            "Desenvolvimento ponderal",
        )

        self.assertContains(
            resposta,
            "graficoDesenvolvimento",
        )

        self.assertContains(
            resposta,
            "dadosDesenvolvimento",
        )

    def test_ficha_sem_pesagem_real(self):

        test_views.AnimalViewsTests.autenticar(
            self
        )

        resposta = self.client.get(

            reverse(
                "animais:detalhe",
                args=[self.animal.pk],
            )

        )

        self.assertContains(
            resposta,
            "Sem histórico de pesagens reais",
        )

        self.assertNotContains(
            resposta,
            'id="graficoDesenvolvimento"',
        )
