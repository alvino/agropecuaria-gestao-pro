
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from django.core.exceptions import ValidationError

from apps.animais.models import Animal

from apps.pesagens.peso_services import (
    calcular_idade_meses,
    calcular_unidade_animal,
    obter_peso_estimado,
    obter_peso_atual,
)

from apps.relatorios.services import (
    desempenho,
    media,
)

from apps.relatorios.services_p2 import taxa
from apps.relatorios.services_p3 import dividir
from apps.financeiro.complemento_final import repartir


D = Decimal


class Calculos194Tests(SimpleTestCase):

    # IDADE

    def test_01_idade_meses(self):
        self.assertEqual(
            calcular_idade_meses(
                date(2024, 1, 15),
                date(2026, 1, 15),
            ),
            24,
        )

    def test_02_mes_incompleto(self):
        self.assertEqual(
            calcular_idade_meses(
                date(2024, 1, 15),
                date(2026, 1, 14),
            ),
            23,
        )

    def test_03_idade_desconhecida(self):
        self.assertIsNone(
            calcular_idade_meses(None)
        )

    def test_04_nascimento_futuro(self):
        self.assertIsNone(
            calcular_idade_meses(
                date(2027, 1, 1),
                date(2026, 12, 9),
            )
        )

    def test_05_idade_modelo_animal(self):
        animal = Animal(
            data_nascimento=date(2024, 1, 15)
        )

        self.assertEqual(
            animal.calcular_idade_meses(
                date(2026, 1, 15)
            ),
            24,
        )

    # UNIDADE ANIMAL

    def test_06_ua_padrao(self):
        self.assertEqual(
            calcular_unidade_animal(D("450")),
            D("1.000"),
        )

    def test_07_ua_fracionada(self):
        self.assertEqual(
            calcular_unidade_animal(D("360")),
            D("0.800"),
        )

    def test_08_ua_peso_zero(self):
        self.assertIsNone(
            calcular_unidade_animal(D("0"))
        )

    def test_09_ua_peso_negativo(self):
        self.assertIsNone(
            calcular_unidade_animal(D("-100"))
        )

    def test_10_ua_sem_peso(self):
        self.assertIsNone(
            calcular_unidade_animal(None)
        )

    # PESO ESTIMADO

    def test_11_peso_estimado_femea(self):

        animal = SimpleNamespace(
            sexo="F",
            data_nascimento=date(2024, 1, 1),
            propriedade=SimpleNamespace(
                cliente_id=1
            ),
        )

        with patch(
            "apps.pesagens.peso_services."
            "obter_faixa_unidade_animal",
            return_value=None,
        ):
            peso = obter_peso_estimado(
                animal,
                date(2026, 7, 1),
            )

        self.assertEqual(peso, D("382.50"))

    def test_12_peso_estimado_macho(self):

        animal = SimpleNamespace(
            sexo="M",
            data_nascimento=date(2024, 1, 1),
            propriedade=SimpleNamespace(
                cliente_id=1
            ),
        )

        with patch(
            "apps.pesagens.peso_services."
            "obter_faixa_unidade_animal",
            return_value=None,
        ):
            peso = obter_peso_estimado(
                animal,
                date(2026, 7, 1),
            )

        self.assertEqual(peso, D("450.00"))

    def test_13_peso_personalizado(self):

        animal = SimpleNamespace(
            sexo="F",
            data_nascimento=date(2024, 1, 1),
            propriedade=SimpleNamespace(
                cliente_id=1
            ),
        )

        faixa = SimpleNamespace(
            ua_macho=D("1.10"),
            ua_femea=D("0.90"),
        )

        with patch(
            "apps.pesagens.peso_services."
            "obter_faixa_unidade_animal",
            return_value=faixa,
        ):
            peso = obter_peso_estimado(
                animal,
                date(2026, 7, 1),
            )

        self.assertEqual(peso, D("405.00"))

    def test_14_prioridade_peso_real(self):

        pesagem = SimpleNamespace(
            peso_kg=D("360"),
            data=date(2026, 1, 1),
        )

        with patch(
            "apps.pesagens.peso_services."
            "obter_ultima_pesagem",
            return_value=pesagem,
        ):
            resultado = obter_peso_atual(
                SimpleNamespace(),
                date(2026, 1, 1),
            )

        self.assertEqual(
            resultado["peso_kg"],
            D("360"),
        )

        self.assertEqual(
            resultado["origem"],
            "REAL",
        )

        self.assertEqual(
            resultado["ua"],
            D("0.800"),
        )

    # GANHO DE PESO E GMD

    def test_15_gmd_positivo(self):

        pesos = [
            SimpleNamespace(
                data=date(2026, 1, 1),
                peso_kg=D("250"),
            ),
            SimpleNamespace(
                data=date(2026, 4, 1),
                peso_kg=D("340"),
            ),
        ]

        peso, ganho, gmd = desempenho(pesos)

        self.assertEqual(peso, D("340"))
        self.assertEqual(ganho, D("90"))
        self.assertEqual(gmd, D("1"))

    def test_16_gmd_negativo(self):

        pesos = [
            SimpleNamespace(
                data=date(2026, 1, 1),
                peso_kg=D("300"),
            ),
            SimpleNamespace(
                data=date(2026, 1, 11),
                peso_kg=D("290"),
            ),
        ]

        self.assertEqual(
            desempenho(pesos)[2],
            D("-1"),
        )

    def test_17_pesagem_unica(self):

        pesos = [
            SimpleNamespace(
                peso_kg=D("300")
            )
        ]

        self.assertEqual(
            desempenho(pesos),
            (D("300"), None, None),
        )

    def test_18_sem_pesagens(self):
        self.assertEqual(
            desempenho([]),
            (None, None, None),
        )

    def test_19_media_pesos(self):
        self.assertEqual(
            media([
                D("250"),
                D("300"),
                D("350"),
            ]),
            D("300"),
        )

    # REPRODUCAO / IATF

    def test_20_taxa_prenhez(self):
        self.assertEqual(
            taxa(60, 30),
            D("66.67"),
        )

    def test_21_prenhez_total(self):
        self.assertEqual(
            taxa(100, 0),
            D("100.00"),
        )

    def test_22_sem_prenhez(self):
        self.assertEqual(
            taxa(0, 100),
            D("0.00"),
        )

    def test_23_sem_diagnosticos(self):
        self.assertIsNone(taxa(0, 0))

    # SUPLEMENTACAO E DIVISOES

    def test_24_consumo_suplemento(self):
        self.assertEqual(
            dividir(
                D("1500"),
                100 * 30,
                "0.000",
            ),
            D("0.500"),
        )

    def test_25_custo_unitario(self):
        self.assertEqual(
            dividir(
                D("350"),
                D("150"),
                "0.000001",
            ),
            D("2.333333"),
        )

    def test_26_divisao_por_zero(self):
        self.assertIsNone(
            dividir(D("100"), 0)
        )

    # RATEIO FINANCEIRO

    def test_27_rateio_centavos(self):

        resultado = repartir(
            D("100.00"),
            {
                1: D("100.00"),
                2: D("100.00"),
                3: D("100.00"),
            },
        )

        self.assertEqual(
            resultado,
            {
                1: D("33.34"),
                2: D("33.33"),
                3: D("33.33"),
            },
        )

        self.assertEqual(
            sum(resultado.values()),
            D("100.00"),
        )

    def test_28_rateio_proporcional(self):

        resultado = repartir(
            D("100.00"),
            {
                1: D("600.00"),
                2: D("400.00"),
            },
        )

        self.assertEqual(
            resultado,
            {
                1: D("60.00"),
                2: D("40.00"),
            },
        )

    def test_29_rateio_acima_do_saldo(self):

        with self.assertRaises(ValidationError):
            repartir(
                D("200.00"),
                {1: D("100.00")},
            )

    def test_30_rateio_negativo(self):

        with self.assertRaises(ValidationError):
            repartir(
                D("-100.00"),
                {1: D("200.00")},
            )

