
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.pesagens.models import Pesagem

from .models import Animal
from .ficha_services import obter_ficha_animal
from . import test_views


class AnimalFichaTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        test_views.AnimalViewsTests.setUpTestData.__func__(
            cls
        )

    def autenticar(
        self,
        usuario=None,
        propriedade=None,
    ):

        test_views.AnimalViewsTests.autenticar(
            self,
            usuario=usuario,
            propriedade=propriedade,
        )

    def detalhe(self, animal=None):

        animal = animal or self.animal

        return self.client.get(
            reverse(
                "animais:detalhe",
                args=[animal.pk],
            )
        )

    def ficha(self, animal=None, usuario=None):

        animal = animal or self.animal

        return obter_ficha_animal(
            usuario=usuario or self.admin,
            cliente_id=self.cliente.pk,
            animal_id=animal.pk,
        )

    def criar_pesagem(
        self,
        peso,
        dias=0,
        animal=None,
        propriedade=None,
    ):

        animal = animal or self.animal

        return Pesagem.objects.create(

            animal=animal,

            propriedade=(
                propriedade
                or animal.propriedade
            ),

            data=(
                timezone.localdate()
                - timedelta(days=dias)
            ),

            peso_kg=Decimal(str(peso)),

            responsavel=self.admin,

        )

    # ======================================
    # INTERFACE
    # ======================================

    def test_ficha_carrega(self):

        self.autenticar()

        resposta = self.detalhe()

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertTemplateUsed(
            resposta,
            "animais/detalhe.html",
        )

    def test_identificacao(self):

        self.autenticar()

        self.assertContains(
            self.detalhe(),
            self.animal.identificacao,
        )

    def test_secoes(self):

        self.autenticar()

        resposta = self.detalhe()

        for titulo in (

            "Identificação e rastreabilidade",

            "Características e classificação",

            "Genealogia",

            "Histórico de pesagens",

            "Entrada no rebanho",

            "Histórico cadastral",

            "Observações",

        ):

            self.assertContains(
                resposta,
                titulo,
            )

    def test_consulta_nao_visualiza_edicao(self):

        self.autenticar(self.consulta)

        self.assertNotContains(
            self.detalhe(),
            reverse(
                "animais:editar",
                args=[self.animal.pk],
            ),
        )

    def test_animal_vendido_nao_visualiza_edicao(self):

        self.autenticar()

        resposta = self.detalhe(
            self.animal_vendido
        )

        self.assertNotContains(
            resposta,
            reverse(
                "animais:editar",
                args=[self.animal_vendido.pk],
            ),
        )

    # ======================================
    # CLASSIFICAÇÃO
    # ======================================

    def test_categoria_manual(self):

        self.animal.categoria_manual = "vaca"

        self.animal.save()

        ficha = self.ficha()

        self.assertEqual(
            ficha["categoria"],
            "vaca",
        )

        self.assertEqual(
            ficha["origem_categoria"],
            "manual",
        )

    def test_idade_desconhecida(self):

        ficha = self.ficha()

        self.assertIsNone(
            ficha["idade_meses"]
        )

    # ======================================
    # PESAGENS
    # ======================================

    def test_peso_real(self):

        self.criar_pesagem(450)

        dados = self.ficha()["pesagens"]

        self.assertEqual(
            dados["peso_kg"],
            Decimal("450.00"),
        )

        self.assertEqual(
            dados["origem"],
            "REAL",
        )

        self.assertEqual(
            dados["ua"],
            Decimal("1.000"),
        )

    def test_ultima_pesagem(self):

        self.criar_pesagem(
            400,
            dias=30,
        )

        self.criar_pesagem(
            450,
            dias=0,
        )

        dados = self.ficha()["pesagens"]

        self.assertEqual(
            dados["peso_kg"],
            Decimal("450.00"),
        )

    def test_variacao_peso(self):

        self.criar_pesagem(
            400,
            dias=30,
        )

        self.criar_pesagem(450)

        dados = self.ficha()["pesagens"]

        self.assertEqual(
            dados["variacao_peso"],
            Decimal("50.00"),
        )

    def test_peso_estimado(self):

        self.animal.data_nascimento = (
            timezone.localdate()
            - timedelta(days=365)
        )

        self.animal.save()

        dados = self.ficha()["pesagens"]

        self.assertEqual(
            dados["origem"],
            "ESTIMADO",
        )

        self.assertGreater(
            dados["peso_kg"],
            0,
        )

    def test_peso_indisponivel(self):

        dados = self.ficha()["pesagens"]

        self.assertIsNone(
            dados["peso_kg"]
        )

        self.assertEqual(
            dados["origem"],
            "INDISPONIVEL",
        )

    def test_vendido_nao_estima_peso(self):

        animal = self.animal_vendido

        animal.data_nascimento = (
            timezone.localdate()
            - timedelta(days=730)
        )

        animal.save()

        dados = self.ficha(
            animal=animal,
        )["pesagens"]

        self.assertIsNone(
            dados["peso_kg"]
        )

    def test_vendido_preserva_peso_historico(self):

        self.criar_pesagem(
            480,
            animal=self.animal_vendido,
        )

        dados = self.ficha(
            animal=self.animal_vendido,
        )["pesagens"]

        self.assertEqual(
            dados["peso_kg"],
            Decimal("480.00"),
        )

    def test_ignora_pesagem_futura(self):

        self.criar_pesagem(
            999,
            dias=-1,
        )

        dados = self.ficha()["pesagens"]

        self.assertEqual(
            dados["total"],
            0,
        )

    def test_limite_dez_pesagens(self):

        for numero in range(15):

            self.criar_pesagem(
                300 + numero,
                dias=numero,
            )

        dados = self.ficha()["pesagens"]

        self.assertEqual(
            dados["total"],
            15,
        )

        self.assertEqual(
            len(dados["ultimas"]),
            10,
        )

    def test_pesagem_propriedade_nao_autorizada(self):

        self.criar_pesagem(
            999,
            propriedade=self.restrita,
        )

        dados = self.ficha(
            usuario=self.operador,
        )["pesagens"]

        self.assertEqual(
            dados["total"],
            0,
        )

        self.assertIsNone(
            dados["peso_kg"]
        )

    def test_sem_permissao_pesagens(self):

        self.criar_pesagem(450)

        with patch(
            "apps.animais.ficha_services.possui_permissao",
            return_value=False,
        ):

            ficha = self.ficha()

        self.assertFalse(
            ficha["pode_visualizar_pesagens"]
        )

        self.assertIsNone(
            ficha["pesagens"]
        )

    # ======================================
    # GENEALOGIA
    # ======================================

    def test_mae_autorizada(self):

        mae = Animal.objects.create(

            propriedade=self.propriedade,

            identificacao="MAE001",

            sexo=Animal.Sexo.FEMEA,

            raca="Nelore",

        )

        self.animal.mae = mae

        self.animal.save()

        genealogia = self.ficha()["genealogia"]

        self.assertEqual(
            genealogia["mae"],
            mae,
        )

    def test_mae_protegida(self):

        mae = Animal.objects.create(

            propriedade=self.restrita,

            identificacao="MAE-SIGILOSA",

            sexo=Animal.Sexo.FEMEA,

            raca="Nelore",

        )

        self.animal.mae = mae

        self.animal.save()

        self.autenticar(self.operador)

        resposta = self.detalhe()

        self.assertContains(
            resposta,
            "Vínculo protegido",
        )

        self.assertNotContains(
            resposta,
            "MAE-SIGILOSA",
        )

        self.assertIsNone(
            resposta.context["ficha"]
            ["genealogia"]["mae"]
        )

    # ======================================
    # SEGURANÇA
    # ======================================

    def test_animal_externo(self):

        self.autenticar()

        resposta = self.detalhe(
            self.animal_externo
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_animal_restrito(self):

        self.autenticar(self.operador)

        resposta = self.detalhe(
            self.animal_restrito
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_contexto_propriedade(self):

        self.autenticar(
            propriedade=self.propriedade,
        )

        resposta = self.detalhe(
            self.animal_restrito
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_ficha_exige_autenticacao(self):

        resposta = self.detalhe()

        self.assertEqual(
            resposta.status_code,
            302,
        )

    def test_ficha_nao_aceita_post(self):

        self.autenticar()

        resposta = self.client.post(
            reverse(
                "animais:detalhe",
                args=[self.animal.pk],
            )
        )

        self.assertEqual(
            resposta.status_code,
            405,
        )
