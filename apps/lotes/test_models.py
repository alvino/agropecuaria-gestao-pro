
from django.contrib.auth import get_user_model

from django.core.exceptions import ValidationError

from django.db.models.deletion import ProtectedError

from django.test import TestCase

from django.utils import timezone

from apps.propriedades.models import (
    Cliente,
    Propriedade,
)

from apps.animais.models import Animal

from .models import (
    Lote,
    MovimentacaoLote,
)


class LoteModelTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        Usuario = get_user_model()

        cls.usuario = Usuario.objects.create_user(

            username="teste_lotes",

            email="teste_lotes@example.com",

            password="Agro#Teste2026!",

        )

        cls.cliente = Cliente.objects.create(

            nome="Cliente Teste Lotes",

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

                nome="Fazenda Santa Maria",

                municipio="Goiânia",

                estado="GO",

            )
        )

        cls.animal = Animal.objects.create(

            propriedade=cls.propriedade,

            identificacao="LOT000001",

            sexo=Animal.Sexo.FEMEA,

            raca="Nelore",

        )

        cls.lote = Lote.objects.create(

            propriedade=cls.propriedade,

            nome="Lote Recria",

            codigo="LT001",

            finalidade=Lote.Finalidade.RECRIA,

            capacidade_animais=100,

        )

    def criar_lote(self, **alteracoes):

        dados = {

            "propriedade": self.propriedade,

            "nome": "Novo Lote",

            "codigo": "LT002",

            "finalidade": Lote.Finalidade.ENGORDA,

            "capacidade_animais": 50,

        }

        dados.update(alteracoes)

        return Lote.objects.create(**dados)

    def criar_vinculo(self, **alteracoes):

        dados = {

            "animal": self.animal,

            "lote": self.lote,

            "data_entrada": (
                timezone.localdate()
            ),

            "responsavel": self.usuario,

        }

        dados.update(alteracoes)

        return MovimentacaoLote.objects.create(
            **dados
        )

    # ======================================
    # CADASTRO
    # ======================================

    def test_01_criar_lote(self):

        lote = self.criar_lote()

        self.assertIsNotNone(lote.pk)

        self.assertEqual(
            lote.nome,
            "Novo Lote",
        )

    def test_02_lote_ativo_por_padrao(self):

        lote = self.criar_lote()

        self.assertTrue(lote.ativo)

        self.assertTrue(lote.esta_ativo)

    def test_03_nome_obrigatorio(self):

        with self.assertRaises(ValidationError):

            self.criar_lote(nome="")

    def test_04_nome_apenas_espacos(self):

        with self.assertRaises(ValidationError):

            self.criar_lote(nome="   ")

    def test_05_normaliza_nome(self):

        lote = self.criar_lote(
            nome="  Lote Engorda  ",
        )

        self.assertEqual(
            lote.nome,
            "Lote Engorda",
        )

    def test_06_normaliza_codigo(self):

        lote = self.criar_lote(
            codigo="  LT003  ",
        )

        self.assertEqual(
            lote.codigo,
            "LT003",
        )

    def test_07_codigo_opcional(self):

        lote = self.criar_lote(codigo="")

        self.assertEqual(lote.codigo, "")

    # ======================================
    # DUPLICIDADES
    # ======================================

    def test_08_nome_duplicado(self):

        with self.assertRaises(ValidationError):

            self.criar_lote(
                nome=self.lote.nome,
            )

    def test_09_nome_duplicado_maiusculas(self):

        with self.assertRaises(ValidationError):

            self.criar_lote(
                nome=self.lote.nome.upper(),
            )

    def test_10_nome_duplicado_com_espacos(self):

        with self.assertRaises(ValidationError):

            self.criar_lote(

                nome=f" {self.lote.nome} ",

            )

    def test_11_mesmo_nome_outra_propriedade(self):

        lote = self.criar_lote(

            nome=self.lote.nome,

            propriedade=self.outra_propriedade,

        )

        self.assertIsNotNone(lote.pk)

    def test_12_editar_sem_alterar_nome(self):

        self.lote.observacoes = (
            "Observação atualizada"
        )

        self.lote.save()

        self.lote.refresh_from_db()

        self.assertEqual(

            self.lote.observacoes,

            "Observação atualizada",

        )

    # ======================================
    # CAPACIDADE
    # ======================================

    def test_13_capacidade_positiva(self):

        lote = self.criar_lote(
            capacidade_animais=200,
        )

        self.assertEqual(
            lote.capacidade_animais,
            200,
        )

        self.assertTrue(
            lote.possui_capacidade_definida
        )

    def test_14_capacidade_zero(self):

        with self.assertRaises(ValidationError):

            self.criar_lote(
                capacidade_animais=0,
            )

    def test_15_capacidade_negativa(self):

        with self.assertRaises(ValidationError):

            self.criar_lote(
                capacidade_animais=-10,
            )

    def test_16_capacidade_nao_informada(self):

        lote = self.criar_lote(
            capacidade_animais=None,
        )

        self.assertIsNone(
            lote.capacidade_animais
        )

        self.assertFalse(
            lote.possui_capacidade_definida
        )

    # ======================================
    # PROPRIEDADES
    # ======================================

    def test_17_propriedade_inativa(self):

        Propriedade.objects.filter(

            pk=self.propriedade.pk,

        ).update(ativa=False)

        with self.assertRaises(ValidationError):

            self.criar_lote()

    def test_18_cliente_inativo(self):

        Cliente.objects.filter(

            pk=self.cliente.pk,

        ).update(ativo=False)

        with self.assertRaises(ValidationError):

            self.criar_lote()

    def test_19_impede_alterar_propriedade(self):

        self.lote.propriedade = (
            self.outra_propriedade
        )

        with self.assertRaises(ValidationError):

            self.lote.save()

        self.lote.refresh_from_db()

        self.assertEqual(

            self.lote.propriedade_id,

            self.propriedade.pk,

        )

    # ======================================
    # SITUAÇÃO
    # ======================================

    def test_20_inativar_lote_vazio(self):

        self.lote.ativo = False

        self.lote.save()

        self.lote.refresh_from_db()

        self.assertFalse(self.lote.ativo)

        self.assertEqual(

            self.lote.situacao_descricao,

            "Inativo",

        )

    def test_21_impede_inativar_lote_ocupado(self):

        self.criar_vinculo()

        self.lote.ativo = False

        with self.assertRaises(ValidationError):

            self.lote.save()

        self.lote.refresh_from_db()

        self.assertTrue(self.lote.ativo)

    def test_22_inativar_com_historico_encerrado(self):

        self.criar_vinculo(

            data_saida=timezone.localdate(),

        )

        self.lote.ativo = False

        self.lote.save()

        self.lote.refresh_from_db()

        self.assertFalse(self.lote.ativo)

        self.assertEqual(

            self.lote.movimentacoes.count(),

            1,

        )

    def test_23_reativar_lote(self):

        self.lote.ativo = False

        self.lote.save()

        self.lote.ativo = True

        self.lote.save()

        self.lote.refresh_from_db()

        self.assertTrue(self.lote.ativo)

    # ======================================
    # FINALIDADE
    # ======================================

    def test_24_finalidade_invalida(self):

        with self.assertRaises(ValidationError):

            self.criar_lote(
                finalidade="inexistente",
            )

    # ======================================
    # PROPRIEDADES AUXILIARES
    # ======================================

    def test_25_identificacao_completa(self):

        self.assertEqual(

            self.lote.identificacao_completa,

            "LT001 - Lote Recria",

        )

    def test_26_identificacao_sem_codigo(self):

        lote = self.criar_lote(
            codigo="",
        )

        self.assertEqual(

            lote.identificacao_completa,

            lote.nome,

        )

    def test_27_representacao_textual(self):

        self.assertEqual(

            str(self.lote),

            "Lote Recria - Fazenda Bacuri",

        )

    # ======================================
    # INTEGRIDADE REFERENCIAL
    # ======================================

    def test_28_proteger_lote_com_historico(self):

        self.criar_vinculo(

            data_saida=timezone.localdate(),

        )

        with self.assertRaises(ProtectedError):

            self.lote.delete()

    def test_29_proteger_propriedade_com_lote(self):

        lote = self.criar_lote(

            propriedade=self.outra_propriedade,

        )

        with self.assertRaises(ProtectedError):

            lote.propriedade.delete()

    def test_30_nome_reservado_lote_inativo(self):

        self.lote.ativo = False

        self.lote.save()

        with self.assertRaises(ValidationError):

            self.criar_lote(

                nome=self.lote.nome,

            )

