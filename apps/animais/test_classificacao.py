
from datetime import date

from django.core.exceptions import ValidationError
from django.test import TestCase, SimpleTestCase

from apps.propriedades.models import (
    Cliente,
    Propriedade,
)

from .models import Animal, RacaBovina

from .categorias import (
    CategoriaAnimal,
    RACAS_BOVINAS_PADRAO,
)

from .categoria_services import (
    obter_categoria_automatica,
    obter_categoria_animal,
    obter_faixa_etaria,
)

from .raca_services import (
    criar_racas_padrao,
    listar_racas_ativas,
)


class CategoriaAutomaticaTests(SimpleTestCase):

    def test_classificacao_machos(self):

        casos = (

            (0, CategoriaAnimal.BEZERRO),
            (12, CategoriaAnimal.BEZERRO),
            (13, CategoriaAnimal.GARROTE),
            (24, CategoriaAnimal.GARROTE),
            (25, CategoriaAnimal.NOVILHO),
            (36, CategoriaAnimal.NOVILHO),
            (37, CategoriaAnimal.BOI),
            (120, CategoriaAnimal.BOI),

        )

        for idade, esperado in casos:

            with self.subTest(idade=idade):

                self.assertEqual(
                    obter_categoria_automatica(
                        sexo="M",
                        idade_meses=idade,
                    ),
                    esperado,
                )

    def test_classificacao_femeas(self):

        casos = (

            (0, CategoriaAnimal.BEZERRA),
            (12, CategoriaAnimal.BEZERRA),
            (13, CategoriaAnimal.NOVILHA),
            (24, CategoriaAnimal.NOVILHA),
            (25, CategoriaAnimal.NOVILHA),
            (36, CategoriaAnimal.NOVILHA),
            (37, CategoriaAnimal.VACA),
            (120, CategoriaAnimal.VACA),

        )

        for idade, esperado in casos:

            with self.subTest(idade=idade):

                self.assertEqual(
                    obter_categoria_automatica(
                        sexo="F",
                        idade_meses=idade,
                    ),
                    esperado,
                )

    def test_idade_desconhecida(self):

        self.assertEqual(
            obter_categoria_automatica(
                sexo="F",
                idade_meses=None,
            ),
            CategoriaAnimal.INDEFINIDA,
        )

    def test_idade_negativa(self):

        self.assertEqual(
            obter_categoria_automatica(
                sexo="M",
                idade_meses=-1,
            ),
            CategoriaAnimal.INDEFINIDA,
        )

    def test_sexo_invalido(self):

        self.assertEqual(
            obter_categoria_automatica(
                sexo="X",
                idade_meses=30,
            ),
            CategoriaAnimal.INDEFINIDA,
        )

    def test_faixas_etarias(self):

        casos = (

            (0, "0 a 12 meses"),
            (12, "0 a 12 meses"),
            (13, "13 a 24 meses"),
            (24, "13 a 24 meses"),
            (25, "25 a 36 meses"),
            (36, "25 a 36 meses"),
            (37, "Acima de 36 meses"),
            (None, "Não informada"),

        )

        for idade, esperado in casos:

            with self.subTest(idade=idade):

                self.assertEqual(
                    obter_faixa_etaria(idade),
                    esperado,
                )


class ClassificacaoAnimalTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.cliente = Cliente.objects.create(
            nome="Cliente Classificação",
        )

        cls.propriedade = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Bacuri",
            municipio="Alto Horizonte",
            estado="GO",
        )

    def novo_animal(self, **alteracoes):

        dados = {

            "propriedade": self.propriedade,

            "identificacao": "0001",

            "sexo": Animal.Sexo.MACHO,

            "raca": "Nelore",

            "data_nascimento": date(
                2022, 1, 15
            ),

        }

        dados.update(alteracoes)

        return Animal(**dados)

    def test_categoria_automatica_animal(self):

        animal = self.novo_animal()

        categoria = obter_categoria_animal(
            animal,
            data_referencia=date(2024, 1, 15),
        )

        self.assertEqual(
            categoria,
            CategoriaAnimal.GARROTE,
        )

    def test_categoria_muda_com_idade(self):

        animal = self.novo_animal()

        categoria = obter_categoria_animal(
            animal,
            data_referencia=date(2025, 2, 15),
        )

        self.assertEqual(
            categoria,
            CategoriaAnimal.BOI,
        )

    def test_categoria_manual_prioritaria(self):

        animal = self.novo_animal(
            categoria_manual=CategoriaAnimal.TOURO,
        )

        animal.full_clean()

        self.assertEqual(
            animal.categoria_atual,
            CategoriaAnimal.TOURO,
        )

        self.assertEqual(
            animal.origem_categoria,
            "manual",
        )

    def test_categoria_manual_incompativel(self):

        animal = self.novo_animal(
            categoria_manual=CategoriaAnimal.VACA,
        )

        with self.assertRaises(ValidationError) as erro:

            animal.full_clean()

        self.assertIn(
            "categoria_manual",
            erro.exception.message_dict,
        )

    def test_femea_nao_pode_ser_touro(self):

        animal = self.novo_animal(
            sexo=Animal.Sexo.FEMEA,
            categoria_manual=CategoriaAnimal.TOURO,
        )

        with self.assertRaises(ValidationError):

            animal.full_clean()

    def test_categoria_sem_data_nascimento(self):

        animal = self.novo_animal(
            data_nascimento=None,
        )

        self.assertEqual(
            animal.categoria_atual,
            CategoriaAnimal.INDEFINIDA,
        )

    def test_categoria_manual_sem_nascimento(self):

        animal = self.novo_animal(
            data_nascimento=None,
            categoria_manual=CategoriaAnimal.TOURO,
        )

        animal.full_clean()

        self.assertEqual(
            animal.categoria_atual,
            CategoriaAnimal.TOURO,
        )

    def test_descricao_categoria(self):

        animal = self.novo_animal(
            categoria_manual=CategoriaAnimal.TOURO,
        )

        self.assertEqual(
            animal.categoria_descricao,
            "Touro",
        )

    def test_origem_categoria_automatica(self):

        animal = self.novo_animal()

        self.assertEqual(
            animal.origem_categoria,
            "automatica",
        )

    def test_persistencia_categoria_manual(self):

        animal = self.novo_animal(
            categoria_manual=CategoriaAnimal.TOURO,
        )

        animal.full_clean()

        animal.save()

        animal.refresh_from_db()

        self.assertEqual(
            animal.categoria_manual,
            CategoriaAnimal.TOURO,
        )


class RacaBovinaTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.cliente = Cliente.objects.create(
            nome="Cliente Raças",
        )

        cls.outro_cliente = Cliente.objects.create(
            nome="Cliente Externo",
        )

    def test_cadastro_raca(self):

        raca = RacaBovina.objects.create(
            cliente=self.cliente,
            nome="Nelore",
        )

        self.assertTrue(raca.ativa)

        self.assertEqual(
            str(raca),
            "Nelore",
        )

    def test_raca_sem_nome(self):

        with self.assertRaises(ValidationError):

            RacaBovina.objects.create(
                cliente=self.cliente,
                nome="   ",
            )

    def test_raca_duplicada(self):

        RacaBovina.objects.create(
            cliente=self.cliente,
            nome="Nelore",
        )

        with self.assertRaises(ValidationError):

            RacaBovina.objects.create(
                cliente=self.cliente,
                nome="Nelore",
            )

    def test_mesma_raca_outro_cliente(self):

        RacaBovina.objects.create(
            cliente=self.cliente,
            nome="Nelore",
        )

        raca = RacaBovina.objects.create(
            cliente=self.outro_cliente,
            nome="Nelore",
        )

        self.assertIsNotNone(raca.pk)

    def test_inicializacao_racas_padrao(self):

        quantidade = criar_racas_padrao(
            self.cliente
        )

        self.assertEqual(
            quantidade,
            len(RACAS_BOVINAS_PADRAO),
        )

    def test_inicializacao_nao_duplica(self):

        criar_racas_padrao(self.cliente)

        quantidade = criar_racas_padrao(
            self.cliente
        )

        self.assertEqual(quantidade, 0)

    def test_inicializacao_preserva_inativa(self):

        raca = RacaBovina.objects.create(
            cliente=self.cliente,
            nome="Nelore",
            ativa=False,
        )

        criar_racas_padrao(self.cliente)

        raca.refresh_from_db()

        self.assertFalse(raca.ativa)

    def test_listagem_somente_ativas(self):

        RacaBovina.objects.create(
            cliente=self.cliente,
            nome="Nelore",
        )

        RacaBovina.objects.create(
            cliente=self.cliente,
            nome="Angus",
            ativa=False,
        )

        racas = listar_racas_ativas(
            cliente_id=self.cliente.pk,
        )

        self.assertEqual(racas.count(), 1)

        self.assertEqual(
            racas.first().nome,
            "Nelore",
        )

    def test_isolamento_entre_clientes(self):

        RacaBovina.objects.create(
            cliente=self.outro_cliente,
            nome="Senepol",
        )

        racas = listar_racas_ativas(
            cliente_id=self.cliente.pk,
        )

        self.assertFalse(racas.exists())

