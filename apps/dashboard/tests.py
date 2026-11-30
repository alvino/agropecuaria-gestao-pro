from django.test import TestCase

# Create your tests here.
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
    Propriedade,
)

from apps.animais.models import Animal

from apps.pesagens.models import (
    Pesagem,
    FaixaUnidadeAnimal,
)

from apps.pesagens.rebanho_services import (
    resumir_rebanho,
)


Usuario = get_user_model()


class DashboardTests(TestCase):

    def setUp(self):

        self.usuario = Usuario.objects.create_user(
            username="dashboard_admin",
            email="dashboard_admin@exemplo.com",
            password="senha123",
        )

        self.outro_usuario = Usuario.objects.create_user(
            username="dashboard_externo",
            email="dashboard_externo@exemplo.com",
            password="senha123",
        )

        self.cliente = Cliente.objects.create(
            nome="Cliente Dashboard",
        )

        self.outro_cliente = Cliente.objects.create(
            nome="Cliente Externo",
        )

        MembroCliente.objects.create(
            usuario=self.usuario,
            cliente=self.cliente,
            papel=MembroCliente.Papel.ADMINISTRADOR,
            ativo=True,
        )

        MembroCliente.objects.create(
            usuario=self.outro_usuario,
            cliente=self.outro_cliente,
            papel=MembroCliente.Papel.ADMINISTRADOR,
            ativo=True,
        )

        self.propriedade = Propriedade.objects.create(
            cliente=self.cliente,
            nome="Fazenda Dashboard",
            municipio="Goiânia",
            estado="GO",
        )

        self.outra_propriedade = Propriedade.objects.create(
            cliente=self.outro_cliente,
            nome="Fazenda Externa",
            municipio="Anápolis",
            estado="GO",
        )

        self.hoje = timezone.localdate()

        nascimento = self.hoje - timedelta(
            days=550
        )

        self.animal_macho = Animal.objects.create(
            propriedade=self.propriedade,
            identificacao="DASH001",
            sexo="M",
            data_nascimento=nascimento,
        )

        self.animal_femea = Animal.objects.create(
            propriedade=self.propriedade,
            identificacao="DASH002",
            sexo="F",
            data_nascimento=nascimento,
        )

        self.animal_externo = Animal.objects.create(
            propriedade=self.outra_propriedade,
            identificacao="EXT001",
            sexo="M",
            data_nascimento=nascimento,
        )

        Pesagem.objects.create(
            animal=self.animal_macho,
            propriedade=self.propriedade,
            data=self.hoje,
            peso_kg=Decimal("450.00"),
            responsavel=self.usuario,
        )

        Pesagem.objects.create(
            animal=self.animal_externo,
            propriedade=self.outra_propriedade,
            data=self.hoje,
            peso_kg=Decimal("600.00"),
            responsavel=self.outro_usuario,
        )

        self.client.force_login(
            self.usuario
        )

    def obter_indicadores(self):

        resposta = self.client.get(
            reverse("dashboard")
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        return resposta.context["indicadores"]

    def test_dashboard_exige_autenticacao(self):

        self.client.logout()

        resposta = self.client.get(
            reverse("dashboard")
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

    def test_dashboard_carrega(self):

        resposta = self.client.get(
            reverse("dashboard")
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertTemplateUsed(
            resposta,
            "dashboard/index.html",
        )

    def test_total_propriedades(self):

        indicadores = self.obter_indicadores()

        self.assertEqual(
            indicadores["total_propriedades"],
            1,
        )

    def test_total_animais(self):

        indicadores = self.obter_indicadores()

        self.assertEqual(
            indicadores["total_animais"],
            2,
        )

    def test_total_machos_e_femeas(self):

        indicadores = self.obter_indicadores()

        self.assertEqual(
            indicadores["total_machos"],
            1,
        )

        self.assertEqual(
            indicadores["total_femeas"],
            1,
        )

    def test_peso_real_e_estimado(self):

        indicadores = self.obter_indicadores()

        self.assertEqual(
            indicadores["animais_peso_real"],
            1,
        )

        self.assertEqual(
            indicadores["animais_peso_estimado"],
            1,
        )

    def test_peso_total(self):

        indicadores = self.obter_indicadores()

        self.assertEqual(
            indicadores["peso_total"],
            Decimal("765.00"),
        )

    def test_peso_medio(self):

        indicadores = self.obter_indicadores()

        self.assertEqual(
            indicadores["peso_medio"],
            Decimal("382.50"),
        )

    def test_total_unidade_animal(self):

        indicadores = self.obter_indicadores()

        self.assertEqual(
            indicadores["total_ua"],
            Decimal("1.700"),
        )

    def test_pesagens_mes(self):

        indicadores = self.obter_indicadores()

        self.assertEqual(
            indicadores["pesagens_mes"],
            1,
        )

    def test_filtrar_propriedade_autorizada(self):

        resposta = self.client.get(
            reverse("dashboard"),
            {
                "propriedade": self.propriedade.pk,
            },
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertEqual(
            resposta.context["indicadores"]["total_animais"],
            2,
        )

    def test_impede_acesso_outra_propriedade(self):

        resposta = self.client.get(
            reverse("dashboard"),
            {
                "propriedade": self.outra_propriedade.pk,
            },
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_nao_exibe_pesagens_outro_cliente(self):

        indicadores = self.obter_indicadores()

        identificacoes = [

            pesagem.animal.identificacao

            for pesagem in indicadores["ultimas_pesagens"]

        ]

        self.assertNotIn(
            "EXT001",
            identificacoes,
        )

    def test_propriedade_invalida(self):

        resposta = self.client.get(
            reverse("dashboard"),
            {
                "propriedade": "invalida",
            },
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    
    def test_usuario_sem_propriedades(self):

        usuario = Usuario.objects.create_user(
            username="dashboard_sem_propriedade",
            email="dashboard_sem_propriedade@exemplo.com",
            password="senha123",
        )

        self.client.force_login(usuario)

        indicadores = self.obter_indicadores()

        # Nenhuma propriedade autorizada.

        self.assertEqual(
            indicadores["total_propriedades"],
            0,
        )

        # Indicadores protegidos por permissões.

        self.assertIsNone(
            indicadores["total_animais"]
        )

        self.assertIsNone(
            indicadores["total_ua"]
        )

        self.assertIsNone(
            indicadores["peso_medio"]
        )

        self.assertIsNone(
            indicadores["total_lotes"]
        )

        self.assertIsNone(
            indicadores["pesagens_mes"]
        )

        # Permissões de visualização.

        self.assertFalse(
            indicadores["pode_visualizar_animais"]
        )

        self.assertFalse(
            indicadores["pode_visualizar_pesagens"]
        )

        self.assertFalse(
            indicadores["pode_visualizar_lotes"]
        )

        self.assertEqual(
            list(indicadores["ultimas_pesagens"]),
            [],
        )


    def test_respeita_faixa_ua_personalizada(self):

        FaixaUnidadeAnimal.objects.create(
            cliente=self.cliente,
            idade_minima=13,
            idade_maxima=24,
            ua_macho=Decimal("0.900"),
            ua_femea=Decimal("0.800"),
            ativo=True,
        )

        indicadores = self.obter_indicadores()

        self.assertEqual(
            indicadores["peso_total"],
            Decimal("810.00"),
        )

        self.assertEqual(
            indicadores["total_ua"],
            Decimal("1.800"),
        )

    def test_consultas_resumo_rebanho(self):

        animais = Animal.objects.filter(
            propriedade=self.propriedade
        )

        with self.assertNumQueries(2):

            resumo = resumir_rebanho(
                animais,
                self.hoje,
            )

        self.assertEqual(
            resumo["total_animais"],
            2,
        )