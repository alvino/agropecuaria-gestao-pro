
from datetime import date, timedelta

from django.contrib.auth import get_user_model

from django.core.exceptions import PermissionDenied

from django.test import TestCase

from django.utils import timezone

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
    Propriedade,
    PermissaoPropriedade,
)

from .models import Animal, RacaBovina

from .categorias import CategoriaAnimal

from .forms import AnimalForm, FiltroAnimaisForm


class AnimalFormTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        Usuario = get_user_model()

        cls.admin = Usuario.objects.create_user(
            username="admin_animais_form",
            email="admin_animais_form@example.com",
            password="Agro#Teste2026!",
        )

        cls.operador = Usuario.objects.create_user(
            username="operador_animais_form",
            email="operador_animais_form@example.com",
            password="Agro#Teste2026!",
        )

        cls.consulta = Usuario.objects.create_user(
            username="consulta_animais_form",
            email="consulta_animais_form@example.com",
            password="Agro#Teste2026!",
        )

        cls.cliente = Cliente.objects.create(
            nome="Cliente Animais",
        )

        cls.cliente_externo = Cliente.objects.create(
            nome="Cliente Externo",
        )

        MembroCliente.objects.create(
            usuario=cls.admin,
            cliente=cls.cliente,
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )

        cls.vinculo_operador = (
            MembroCliente.objects.create(
                usuario=cls.operador,
                cliente=cls.cliente,
                papel=MembroCliente.Papel.OPERADOR,
                tipo_acesso=(
                    MembroCliente.TipoAcesso.RESTRITO
                ),
            )
        )

        MembroCliente.objects.create(
            usuario=cls.consulta,
            cliente=cls.cliente,
            papel=MembroCliente.Papel.CONSULTA,
        )

        cls.propriedade = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Bacuri",
            municipio="Alto Horizonte",
            estado="GO",
        )

        cls.outra_propriedade = (
            Propriedade.objects.create(
                cliente=cls.cliente,
                nome="Fazenda Restrita",
                municipio="Goiânia",
                estado="GO",
            )
        )

        cls.propriedade_inativa = (
            Propriedade.objects.create(
                cliente=cls.cliente,
                nome="Fazenda Inativa",
                municipio="Goiânia",
                estado="GO",
                ativa=False,
            )
        )

        cls.propriedade_externa = (
            Propriedade.objects.create(
                cliente=cls.cliente_externo,
                nome="Fazenda Externa",
                municipio="Brasília",
                estado="DF",
            )
        )

        PermissaoPropriedade.objects.create(
            membro=cls.vinculo_operador,
            propriedade=cls.propriedade,
        )

        RacaBovina.objects.create(
            cliente=cls.cliente,
            nome="Nelore",
        )

        RacaBovina.objects.create(
            cliente=cls.cliente,
            nome="Angus",
        )

        RacaBovina.objects.create(
            cliente=cls.cliente,
            nome="Gir",
            ativa=False,
        )

        RacaBovina.objects.create(
            cliente=cls.cliente_externo,
            nome="Senepol",
        )

        cls.mae = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="MAE001",
            sexo=Animal.Sexo.FEMEA,
            raca="Nelore",
            data_nascimento=date(2017, 1, 1),
        )

        cls.pai = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="PAI001",
            sexo=Animal.Sexo.MACHO,
            raca="Nelore",
            data_nascimento=date(2016, 1, 1),
        )

        cls.mae_restrita = Animal.objects.create(
            propriedade=cls.outra_propriedade,
            identificacao="MAE002",
            sexo=Animal.Sexo.FEMEA,
            raca="Nelore",
            data_nascimento=date(2017, 1, 1),
        )

    def dados(self, **alteracoes):

        dados = {

            "propriedade": self.propriedade.pk,

            "identificacao": "000125",

            "brinco_visual": "0125",

            "brinco_eletronico": "",

            "numero_sisbov": "",

            "nome": "",

            "sexo": Animal.Sexo.FEMEA,

            "raca": "Nelore",

            "pelagem": "Branca",

            "data_nascimento": "2023-05-15",

            "categoria_manual": "",

            "origem": Animal.Origem.NASCIMENTO,

            "data_entrada": "2023-05-15",

            "mae": "",

            "pai": "",

            "observacoes": "",

        }

        dados.update(alteracoes)

        return dados

    def formulario(
        self,
        usuario=None,
        instance=None,
        propriedade_id=None,
        **alteracoes,
    ):

        return AnimalForm(
            data=self.dados(**alteracoes),
            usuario=usuario or self.admin,
            cliente_id=self.cliente.pk,
            instance=instance,
            propriedade_id=propriedade_id,
        )

    # ==========================================
    # CADASTRO
    # ==========================================

    def test_formulario_valido(self):

        form = self.formulario()

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

    def test_salvar_animal(self):

        form = self.formulario()

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        animal = form.save()

        self.assertEqual(
            animal.identificacao,
            "000125",
        )

        self.assertEqual(
            animal.propriedade,
            self.propriedade,
        )

        self.assertTrue(animal.esta_ativo)

    def test_identificacao_obrigatoria(self):

        form = self.formulario(
            identificacao="   ",
        )

        self.assertFalse(form.is_valid())

        self.assertIn(
            "identificacao",
            form.errors,
        )

    def test_identificacao_duplicada(self):

        form = self.formulario(
            identificacao=self.mae.identificacao,
        )

        self.assertFalse(form.is_valid())

    def test_preserva_zeros_esquerda(self):

        form = self.formulario(
            identificacao="000001",
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        animal = form.save()

        self.assertEqual(
            animal.identificacao,
            "000001",
        )

    def test_brinco_eletronico_invalido(self):

        form = self.formulario(
            brinco_eletronico="ABC123",
        )

        self.assertFalse(form.is_valid())

        self.assertIn(
            "brinco_eletronico",
            form.errors,
        )

    def test_sisbov_invalido(self):

        form = self.formulario(
            numero_sisbov="123",
        )

        self.assertFalse(form.is_valid())

        self.assertIn(
            "numero_sisbov",
            form.errors,
        )

    # ==========================================
    # PROPRIEDADES E PERMISSÕES
    # ==========================================

    def test_propriedade_externa_bloqueada(self):

        form = self.formulario(
            propriedade=self.propriedade_externa.pk,
        )

        self.assertFalse(form.is_valid())

        self.assertIn(
            "propriedade",
            form.errors,
        )

    def test_propriedade_inativa_bloqueada(self):

        form = self.formulario(
            propriedade=self.propriedade_inativa.pk,
        )

        self.assertFalse(form.is_valid())

    def test_operador_propriedade_autorizada(self):

        form = self.formulario(
            usuario=self.operador,
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

    def test_operador_propriedade_restrita(self):

        form = self.formulario(
            usuario=self.operador,
            propriedade=self.outra_propriedade.pk,
        )

        self.assertFalse(form.is_valid())

    def test_contexto_propriedade_selecionada(self):

        form = self.formulario(
            propriedade_id=self.propriedade.pk,
            propriedade=self.outra_propriedade.pk,
        )

        self.assertFalse(form.is_valid())

    def test_consulta_nao_pode_cadastrar(self):

        with self.assertRaises(PermissionDenied):

            self.formulario(
                usuario=self.consulta,
            )

    # ==========================================
    # RAÇAS
    # ==========================================

    def test_raca_ativa_permitida(self):

        form = self.formulario(
            raca="Angus",
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

    def test_raca_inativa_bloqueada(self):

        form = self.formulario(
            raca="Gir",
        )

        self.assertFalse(form.is_valid())

        self.assertIn(
            "raca",
            form.errors,
        )

    def test_raca_outro_cliente_bloqueada(self):

        form = self.formulario(
            raca="Senepol",
        )

        self.assertFalse(form.is_valid())

    # ==========================================
    # DATAS
    # ==========================================

    def test_nascimento_futuro(self):

        futuro = (
            timezone.localdate()
            + timedelta(days=1)
        ).isoformat()

        form = self.formulario(
            data_nascimento=futuro,
            data_entrada="",
        )

        self.assertFalse(form.is_valid())

        self.assertIn(
            "data_nascimento",
            form.errors,
        )

    def test_entrada_anterior_nascimento(self):

        form = self.formulario(
            data_entrada="2020-01-01",
        )

        self.assertFalse(form.is_valid())

        self.assertIn(
            "data_entrada",
            form.errors,
        )

    def test_nascimento_opcional(self):

        form = self.formulario(
            data_nascimento="",
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

    # ==========================================
    # CATEGORIAS
    # ==========================================

    def test_categoria_manual_valida(self):

        form = self.formulario(
            categoria_manual=CategoriaAnimal.VACA,
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

    def test_categoria_manual_invalida(self):

        form = self.formulario(
            categoria_manual=CategoriaAnimal.TOURO,
        )

        self.assertFalse(form.is_valid())

        self.assertIn(
            "categoria_manual",
            form.errors,
        )

    # ==========================================
    # GENEALOGIA
    # ==========================================

    def test_genealogia_valida(self):

        form = self.formulario(
            mae=self.mae.pk,
            pai=self.pai.pk,
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

    def test_mae_macho_bloqueada(self):

        form = self.formulario(
            mae=self.pai.pk,
        )

        self.assertFalse(form.is_valid())

    def test_pai_femea_bloqueado(self):

        form = self.formulario(
            pai=self.mae.pk,
        )

        self.assertFalse(form.is_valid())

    def test_mae_propriedade_restrita(self):

        form = self.formulario(
            usuario=self.operador,
            mae=self.mae_restrita.pk,
        )

        self.assertFalse(form.is_valid())

    # ==========================================
    # EDIÇÃO
    # ==========================================

    def test_editar_animal(self):

        form = self.formulario()

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        animal = form.save()

        form = self.formulario(
            instance=animal,
            nome="Estrela",
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        animal = form.save()

        self.assertEqual(
            animal.nome,
            "Estrela",
        )

    def test_edicao_nao_transfere_propriedade(self):

        animal = self.mae

        form = self.formulario(
            instance=animal,
            propriedade=self.outra_propriedade.pk,
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        animal = form.save()

        self.assertEqual(
            animal.propriedade_id,
            self.propriedade.pk,
        )

    def test_edicao_preserva_raca_historica(self):

        animal = Animal.objects.create(
            propriedade=self.propriedade,
            identificacao="HIST001",
            sexo=Animal.Sexo.FEMEA,
            raca="Raça Histórica",
        )

        form = self.formulario(
            instance=animal,
            raca="Raça Histórica",
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

    def test_edicao_animal_restrito(self):

        with self.assertRaises(PermissionDenied):

            self.formulario(
                usuario=self.operador,
                instance=self.mae_restrita,
            )

    def test_edicao_animal_vendido_bloqueada(self):

        animal = self.mae

        animal.situacao = Animal.Situacao.VENDIDO

        animal.save()

        with self.assertRaises(PermissionDenied):

            self.formulario(
                instance=animal,
            )

    def test_situacao_manipulada_ignorada(self):

        form = self.formulario(
            situacao=Animal.Situacao.MORTO,
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        animal = form.save()

        self.assertEqual(
            animal.situacao,
            Animal.Situacao.ATIVO,
        )

    def test_preserva_ascendente_nao_autorizado(self):

        animal = Animal.objects.create(
            propriedade=self.propriedade,
            identificacao="FILHA001",
            sexo=Animal.Sexo.FEMEA,
            raca="Nelore",
            mae=self.mae_restrita,
        )

        form = self.formulario(
            usuario=self.operador,
            instance=animal,
            mae="",
        )

        self.assertNotIn(
            "mae",
            form.fields,
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        animal = form.save()

        self.assertEqual(
            animal.mae_id,
            self.mae_restrita.pk,
        )

    # ==========================================
    # FILTROS
    # ==========================================

    def filtro(self, **dados):

        return FiltroAnimaisForm(
            data=dados,
            usuario=self.operador,
            cliente_id=self.cliente.pk,
        )

    def test_filtro_valido(self):

        form = self.filtro(
            busca="0001",
            sexo="F",
            raca="Nelore",
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

    def test_filtro_propriedade_restrita(self):

        form = self.filtro(
            propriedade=self.outra_propriedade.pk,
        )

        self.assertFalse(form.is_valid())

    def test_filtro_idade_invalida(self):

        form = self.filtro(
            idade_minima=36,
            idade_maxima=12,
        )

        self.assertFalse(form.is_valid())

        self.assertIn(
            "idade_maxima",
            form.errors,
        )

    def test_filtro_idade_negativa(self):

        form = self.filtro(
            idade_minima=-1,
        )

        self.assertFalse(form.is_valid())

    def test_filtro_categoria_valida(self):

        form = self.filtro(
            categoria=CategoriaAnimal.VACA,
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

    def test_filtro_raca_externa(self):

        form = self.filtro(
            raca="Senepol",
        )

        self.assertFalse(form.is_valid())

    def test_filtro_consulta_permitido(self):

        form = FiltroAnimaisForm(
            data={},
            usuario=self.consulta,
            cliente_id=self.cliente.pk,
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )
