
from datetime import date

from django.contrib.auth import get_user_model

from django.core.exceptions import (
    ValidationError,
    PermissionDenied,
)

from django.http import Http404

from django.test import TestCase

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
    Propriedade,
    PermissaoPropriedade,
)

from .models import Animal

from .categorias import CategoriaAnimal

from .categoria_services import (
    obter_categoria_animal,
)

from .selectors import (
    animais_autorizados,
    anotar_classificacao,
    listar_animais,
    obter_animal,
    obter_resumo_animais,
)


class AnimalSelectorsTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        Usuario = get_user_model()

        cls.admin = Usuario.objects.create_user(
            username="admin_animal_selector",
            email="admin_animal_selector@example.com",
            password="Agro#Teste2026!",
        )

        cls.operador = Usuario.objects.create_user(
            username="operador_animal_selector",
            email="operador_animal_selector@example.com",
            password="Agro#Teste2026!",
        )

        cls.cliente = Cliente.objects.create(
            nome="Cliente Seletores",
        )

        cls.cliente_externo = Cliente.objects.create(
            nome="Cliente Externo",
        )

        MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.admin,
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )

        vinculo = MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.operador,
            papel=MembroCliente.Papel.OPERADOR,
            tipo_acesso=(
                MembroCliente.TipoAcesso.RESTRITO
            ),
        )

        cls.propriedade = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Bacuri",
            municipio="Alto Horizonte",
            estado="GO",
        )

        cls.restrita = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Restrita",
            municipio="Goiânia",
            estado="GO",
        )

        cls.externa = Propriedade.objects.create(
            cliente=cls.cliente_externo,
            nome="Fazenda Externa",
            municipio="Brasília",
            estado="DF",
        )

        PermissaoPropriedade.objects.create(
            membro=vinculo,
            propriedade=cls.propriedade,
        )

        cls.bezerro = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="BEZ001",
            brinco_visual="1001",
            sexo=Animal.Sexo.MACHO,
            raca="Nelore",
            data_nascimento=date(2024, 7, 1),
        )

        cls.vaca = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="VAC001",
            nome="Estrela",
            sexo=Animal.Sexo.FEMEA,
            raca="Nelore",
            data_nascimento=date(2020, 1, 1),
        )

        cls.touro = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="TOU001",
            sexo=Animal.Sexo.MACHO,
            raca="Angus",
            categoria_manual=CategoriaAnimal.TOURO,
        )

        cls.vendido = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="VEN001",
            sexo=Animal.Sexo.MACHO,
            raca="Nelore",
            situacao=Animal.Situacao.VENDIDO,
        )

        cls.animal_restrito = Animal.objects.create(
            propriedade=cls.restrita,
            identificacao="RES001",
            sexo=Animal.Sexo.FEMEA,
            raca="Nelore",
        )

        cls.animal_externo = Animal.objects.create(
            propriedade=cls.externa,
            identificacao="EXT001",
            sexo=Animal.Sexo.FEMEA,
            raca="Nelore",
        )

    def listar(
        self,
        usuario=None,
        filtros=None,
        propriedade_id=None,
    ):

        return listar_animais(
            usuario=usuario or self.admin,
            cliente_id=self.cliente.pk,
            propriedade_id=propriedade_id,
            filtros=filtros,
            data_referencia=date(2025, 1, 1),
        )

    def test_lista_ativos_por_padrao(self):

        self.assertEqual(
            self.listar().count(),
            4,
        )

    def test_lista_todas_situacoes(self):

        self.assertEqual(
            self.listar(filtros={}).count(),
            5,
        )

    def test_isolamento_clientes(self):

        self.assertNotIn(
            self.animal_externo,
            self.listar(filtros={}),
        )

    def test_operador_acesso_restrito(self):

        animais = self.listar(
            usuario=self.operador,
        )

        self.assertEqual(animais.count(), 3)

        self.assertNotIn(
            self.animal_restrito,
            animais,
        )

    def test_filtro_propriedade(self):

        animais = self.listar(
            filtros={
                "propriedade": self.restrita.pk,
            },
        )

        self.assertEqual(
            animais.count(),
            1,
        )

    def test_filtro_propriedade_nao_autorizada(self):

        with self.assertRaises(ValidationError):

            self.listar(
                usuario=self.operador,
                filtros={
                    "propriedade": self.restrita.pk,
                },
            )

    def test_contexto_nao_pode_ser_ampliado(self):

        with self.assertRaises(ValidationError):

            self.listar(
                propriedade_id=self.propriedade.pk,
                filtros={
                    "propriedade": self.restrita.pk,
                },
            )

    def test_busca_identificacao(self):

        animais = self.listar(
            filtros={"busca": "VAC001"},
        )

        self.assertEqual(
            list(animais),
            [self.vaca],
        )

    def test_busca_brinco(self):

        animais = self.listar(
            filtros={"busca": "1001"},
        )

        self.assertEqual(
            list(animais),
            [self.bezerro],
        )

    def test_busca_nome(self):

        animais = self.listar(
            filtros={"busca": "Estrela"},
        )

        self.assertEqual(
            list(animais),
            [self.vaca],
        )

    def test_filtro_sexo(self):

        animais = self.listar(
            filtros={"sexo": "F"},
        )

        self.assertEqual(
            animais.count(),
            2,
        )

    def test_filtro_raca(self):

        animais = self.listar(
            filtros={"raca": "Angus"},
        )

        self.assertEqual(
            list(animais),
            [self.touro],
        )

    def test_filtro_situacao(self):

        animais = self.listar(
            filtros={"situacao": "vendido"},
        )

        self.assertEqual(
            list(animais),
            [self.vendido],
        )

    def test_filtro_categoria_automatica(self):

        animais = self.listar(
            filtros={
                "categoria": CategoriaAnimal.BEZERRO,
            },
        )

        self.assertEqual(
            list(animais),
            [self.bezerro],
        )

    def test_filtro_categoria_manual(self):

        animais = self.listar(
            filtros={
                "categoria": CategoriaAnimal.TOURO,
            },
        )

        self.assertEqual(
            list(animais),
            [self.touro],
        )

    def test_filtro_idade_minima(self):

        animais = self.listar(
            filtros={"idade_minima": 37},
        )

        self.assertEqual(
            list(animais),
            [self.vaca],
        )

    def test_filtro_idade_maxima(self):

        animais = self.listar(
            filtros={"idade_maxima": 12},
        )

        self.assertEqual(
            list(animais),
            [self.bezerro],
        )

    def test_filtro_idade_invalida(self):

        with self.assertRaises(ValidationError):

            self.listar(
                filtros={
                    "idade_minima": 36,
                    "idade_maxima": 12,
                },
            )

    def test_classificacao_sql_igual_python(self):

        referencia = date(2025, 1, 1)

        animais = anotar_classificacao(
            Animal.objects.all(),
            data_referencia=referencia,
        )

        for animal in animais:

            with self.subTest(
                animal=animal.identificacao,
            ):

                self.assertEqual(
                    animal.idade_calculada,
                    animal.calcular_idade_meses(
                        referencia
                    ),
                )

                self.assertEqual(
                    animal.categoria_calculada,
                    obter_categoria_animal(
                        animal,
                        data_referencia=referencia,
                    ),
                )

    def test_obter_animal_autorizado(self):

        animal = obter_animal(
            usuario=self.operador,
            cliente_id=self.cliente.pk,
            animal_id=self.vaca.pk,
        )

        self.assertEqual(
            animal,
            self.vaca,
        )

    def test_obter_animal_externo(self):

        with self.assertRaises(Http404):

            obter_animal(
                usuario=self.admin,
                cliente_id=self.cliente.pk,
                animal_id=self.animal_externo.pk,
            )

    def test_obter_animal_restrito(self):

        with self.assertRaises(Http404):

            obter_animal(
                usuario=self.operador,
                cliente_id=self.cliente.pk,
                animal_id=self.animal_restrito.pk,
            )

    def test_cliente_nao_autorizado(self):

        with self.assertRaises(PermissionDenied):

            animais_autorizados(
                usuario=self.admin,
                cliente_id=self.cliente_externo.pk,
            )

    def test_resumo_rebanho(self):

        resumo = obter_resumo_animais(
            usuario=self.admin,
            cliente_id=self.cliente.pk,
        )

        self.assertEqual(resumo["total"], 5)

        self.assertEqual(resumo["ativos"], 4)

        self.assertEqual(resumo["machos"], 2)

        self.assertEqual(resumo["femeas"], 2)

        self.assertEqual(resumo["vendidos"], 1)

        self.assertEqual(
            sum(resumo["categorias"].values()),
            4,
        )

    def test_resumo_operador_restrito(self):

        resumo = obter_resumo_animais(
            usuario=self.operador,
            cliente_id=self.cliente.pk,
        )

        self.assertEqual(resumo["total"], 4)

        self.assertEqual(resumo["ativos"], 3)

    def test_propriedade_inativa_excluida(self):

        self.propriedade.ativa = False

        self.propriedade.save()

        self.assertEqual(
            self.listar(filtros={}).count(),
            1,
        )
