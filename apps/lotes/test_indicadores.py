
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.utils import timezone

from apps.animais.models import Animal

from apps.animais.categorias import (
    CategoriaAnimal,
)

from apps.pesagens.models import (
    Pesagem,
    FaixaUnidadeAnimal,
)

from apps.usuarios.permissions import (
    possui_permissao,
)

from .test_views import BaseLoteViewTests

from .services import (
    adicionar_animal_lote,
    retirar_animal_lote,
    transferir_animal_lote,
)

from .indicadores_services import (
    obter_indicadores_zootecnicos_lote,
    pode_visualizar_indicadores_lote,
)


class LoteIndicadoresTests(BaseLoteViewTests):

    # ======================================
    # FUNÇÕES AUXILIARES
    # ======================================

    def indicadores(self, **alteracoes):

        dados = {

            "usuario": self.admin,

            "cliente_id": self.cliente.pk,

            "lote_id": self.lote_a.pk,

        }

        dados.update(alteracoes)

        return (
            obter_indicadores_zootecnicos_lote(
                **dados
            )
        )

    def pesar(
        self,
        peso,
        dias=0,
        animal=None,
        propriedade=None,
    ):

        animal = (
            animal or self.animal_vinculado
        )

        return Pesagem.objects.create(

            animal=animal,

            propriedade=(
                propriedade or self.propriedade
            ),

            peso_kg=Decimal(str(peso)),

            data=(
                timezone.localdate()
                - timedelta(days=dias)
            ),

            responsavel=self.admin,

        )

    def vincular_segundo_animal(self):

        return adicionar_animal_lote(

            animal_id=self.animal.pk,

            lote_id=self.lote_a.pk,

            responsavel=self.admin,

        )

    def definir_nascimento(
        self,
        animal=None,
        dias=500,
    ):

        animal = (
            animal or self.animal_vinculado
        )

        animal.data_nascimento = (

            timezone.localdate()

            - timedelta(days=dias)

        )

        animal.save()

    # ======================================
    # QUANTIDADE DE ANIMAIS
    # ======================================

    def test_01_total_animais_lote(self):

        dados = self.indicadores()

        self.assertEqual(
            dados["total_animais"],
            1,
        )

    def test_02_lote_vazio(self):

        dados = self.indicadores(
            lote_id=self.lote_b.pk,
        )

        self.assertEqual(
            dados["total_animais"],
            0,
        )

        self.assertIsNone(
            dados["peso_medio"]
        )

    def test_03_exclui_animal_sem_vinculo(self):

        self.pesar(
            900,
            animal=self.animal,
        )

        dados = self.indicadores()

        self.assertEqual(
            dados["total_animais"],
            1,
        )

        self.assertEqual(
            dados["peso_total"],
            Decimal("0.00"),
        )

    def test_04_exclui_vinculo_encerrado(self):

        retirar_animal_lote(
            animal_id=self.animal_vinculado.pk,
            responsavel=self.admin,
        )

        dados = self.indicadores()

        self.assertEqual(
            dados["total_animais"],
            0,
        )

    def test_05_exclui_animal_inativo(self):

        Animal.objects.filter(
            pk=self.animal_vinculado.pk,
        ).update(
            situacao=Animal.Situacao.VENDIDO,
        )

        dados = self.indicadores()

        self.assertEqual(
            dados["total_animais"],
            0,
        )

    # ======================================
    # PESO REAL E ESTIMADO
    # ======================================

    def test_06_ultima_pesagem_real(self):

        self.pesar(250, dias=30)
        self.pesar(300)

        dados = self.indicadores()

        self.assertEqual(
            dados["peso_total"],
            Decimal("300.00"),
        )

        self.assertEqual(
            dados["animais_peso_real"],
            1,
        )

    def test_07_prioridade_peso_real(self):

        self.definir_nascimento()

        self.pesar(320)

        dados = self.indicadores()

        self.assertEqual(
            dados["peso_total"],
            Decimal("320.00"),
        )

        self.assertEqual(
            dados["animais_peso_estimado"],
            0,
        )

    def test_08_peso_estimado_padrao(self):

        self.definir_nascimento(
            dias=500,
        )

        dados = self.indicadores()

        self.assertEqual(
            dados["animais_peso_estimado"],
            1,
        )

        self.assertEqual(
            dados["peso_total"],
            Decimal("337.50"),
        )

    def test_09_estimativa_personalizada(self):

        self.definir_nascimento()

        FaixaUnidadeAnimal.objects.create(

            cliente=self.cliente,

            idade_minima=13,

            idade_maxima=24,

            ua_macho=Decimal("0.800"),

            ua_femea=Decimal("0.700"),

        )

        dados = self.indicadores()

        self.assertEqual(
            dados["peso_total"],
            Decimal("360.00"),
        )

    def test_10_animal_sem_peso(self):

        dados = self.indicadores()

        self.assertEqual(
            dados["animais_sem_peso"],
            1,
        )

        self.assertIsNone(
            dados["peso_medio"]
        )

    def test_11_ignora_pesagem_futura(self):

        self.pesar(300)

        self.pesar(
            999,
            dias=-1,
        )

        dados = self.indicadores()

        self.assertEqual(
            dados["peso_total"],
            Decimal("300.00"),
        )

    def test_12_ignora_peso_invalido(self):

        self.pesar(
            280,
            dias=30,
        )

        self.pesar(0)

        dados = self.indicadores()

        self.assertEqual(
            dados["peso_total"],
            Decimal("280.00"),
        )

    # ======================================
    # PESO MÉDIO E UA
    # ======================================

    def test_13_peso_medio(self):

        self.vincular_segundo_animal()

        self.pesar(300)

        self.pesar(
            400,
            animal=self.animal,
        )

        dados = self.indicadores()

        self.assertEqual(
            dados["peso_medio"],
            Decimal("350.00"),
        )

    def test_14_media_exclui_animais_sem_peso(self):

        self.vincular_segundo_animal()

        self.pesar(300)

        dados = self.indicadores()

        self.assertEqual(
            dados["peso_medio"],
            Decimal("300.00"),
        )

        self.assertEqual(
            dados["cobertura_peso"],
            Decimal("50.00"),
        )

    def test_15_unidade_animal_total(self):

        self.pesar(450)

        dados = self.indicadores()

        self.assertEqual(
            dados["total_ua"],
            Decimal("1.000"),
        )

    def test_16_unidade_animal_media(self):

        self.vincular_segundo_animal()

        self.pesar(450)

        self.pesar(
            225,
            animal=self.animal,
        )

        dados = self.indicadores()

        self.assertEqual(
            dados["ua_media"],
            Decimal("0.750"),
        )

    def test_17_arrobas_peso_vivo(self):

        self.pesar(450)

        dados = self.indicadores()

        self.assertEqual(
            dados["arrobas_total"],
            Decimal("15.00"),
        )

    # ======================================
    # COMPOSIÇÃO DO REBANHO
    # ======================================

    def test_18_distribuicao_sexo(self):

        self.vincular_segundo_animal()

        dados = self.indicadores()

        self.assertEqual(
            dados["total_machos"],
            1,
        )

        self.assertEqual(
            dados["total_femeas"],
            1,
        )

    def test_19_distribuicao_categoria(self):

        self.definir_nascimento(
            dias=500,
        )

        dados = self.indicadores()

        categorias = {

            item["codigo"]: item["quantidade"]

            for item in dados["categorias"]

        }

        self.assertEqual(
            categorias[CategoriaAnimal.GARROTE],
            1,
        )

    # ======================================
    # GANHO MÉDIO DIÁRIO
    # ======================================

    def test_20_gmd_positivo(self):

        self.pesar(250, dias=60)

        self.pesar(310)

        dados = self.indicadores()

        self.assertEqual(
            dados["gmd_medio"],
            Decimal("1.000"),
        )

        self.assertEqual(
            dados["animais_gmd_positivo"],
            1,
        )

    def test_21_gmd_negativo(self):

        self.pesar(300, dias=30)

        self.pesar(285)

        dados = self.indicadores()

        self.assertEqual(
            dados["gmd_medio"],
            Decimal("-0.500"),
        )

        self.assertEqual(
            dados["animais_gmd_negativo"],
            1,
        )

    def test_22_gmd_zero(self):

        self.pesar(300, dias=30)

        self.pesar(300)

        dados = self.indicadores()

        self.assertEqual(
            dados["gmd_medio"],
            Decimal("0.000"),
        )

        self.assertEqual(
            dados["animais_gmd_zero"],
            1,
        )

    def test_23_gmd_exige_duas_pesagens(self):

        self.pesar(300)

        dados = self.indicadores()

        self.assertIsNone(
            dados["gmd_medio"]
        )

        self.assertEqual(
            dados["animais_sem_gmd"],
            1,
        )

    def test_24_gmd_nao_utiliza_estimativas(self):

        self.definir_nascimento()

        dados = self.indicadores()

        self.assertEqual(
            dados["animais_peso_estimado"],
            1,
        )

        self.assertEqual(
            dados["animais_com_gmd"],
            0,
        )

        self.assertIsNone(
            dados["gmd_medio"]
        )

    def test_25_gmd_medio_dois_animais(self):

        self.vincular_segundo_animal()

        self.pesar(250, dias=60)

        self.pesar(310)

        self.pesar(
            300,
            dias=60,
            animal=self.animal,
        )

        self.pesar(
            330,
            animal=self.animal,
        )

        dados = self.indicadores()

        self.assertEqual(
            dados["gmd_medio"],
            Decimal("0.750"),
        )

    # ======================================
    # SEGURANÇA
    # ======================================

    def test_26_lote_cliente_externo(self):

        with self.assertRaises(Http404):

            self.indicadores(
                lote_id=self.lote_externo.pk,
            )

    def test_27_lote_propriedade_restrita(self):

        with self.assertRaises(Http404):

            self.indicadores(
                usuario=self.operador,
                lote_id=self.lote_restrito.pk,
            )

    def test_28_sem_permissao_pesagens(self):

        def verificar(
            usuario,
            permissao,
            cliente_id=None,
        ):

            if permissao == "pesagens.view_pesagem":

                return False

            return possui_permissao(

                usuario,

                permissao,

                cliente_id=cliente_id,

            )

        with patch(

            "apps.lotes.indicadores_services."
            "possui_permissao",

            side_effect=verificar,

        ):

            self.assertFalse(

                pode_visualizar_indicadores_lote(

                    usuario=self.admin,

                    cliente_id=self.cliente.pk,

                )

            )

            with self.assertRaises(PermissionDenied):

                self.indicadores()

    # ======================================
    # INTEGRAÇÃO COM A INTERFACE
    # ======================================

    def test_29_detalhe_exibe_indicadores(self):

        self.autenticar()

        resposta = self.client.get(

            self.url(
                "detalhe",
                self.lote_a,
            )

        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertContains(
            resposta,
            "indicadoresZootecnicos",
        )

        self.assertIsNotNone(

            resposta.context[
                "indicadores_zootecnicos"
            ]

        )

    def test_30_oculta_indicadores_sem_permissao(self):

        self.autenticar()

        def verificar(
            usuario,
            permissao,
            cliente_id=None,
        ):

            if permissao == "pesagens.view_pesagem":

                return False

            return possui_permissao(

                usuario,

                permissao,

                cliente_id=cliente_id,

            )

        with patch(

            "apps.lotes.indicadores_services."
            "possui_permissao",

            side_effect=verificar,

        ):

            resposta = self.client.get(

                self.url(
                    "detalhe",
                    self.lote_a,
                )

            )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertNotContains(
            resposta,
            "indicadoresZootecnicos",
        )

        self.assertIsNone(

            resposta.context[
                "indicadores_zootecnicos"
            ]

        )
