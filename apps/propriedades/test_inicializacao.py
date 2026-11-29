
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
    Propriedade,
)

from apps.pesagens.models import (
    FaixaUnidadeAnimal,
)

from apps.pesagens.configuracao_services import (
    criar_faixas_padrao,
)


class InicializacaoSistemaTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        Usuario = get_user_model()

        cls.usuario = Usuario.objects.create_user(
            username="admin_teste",
            email="admin_teste@example.com",
            password="Agro#Teste2026!",
        )

    def executar_comando(self, **alteracoes):

        dados = {
            "usuario": "admin_teste",
            "cliente": "Cliente Teste",
            "propriedade": "Fazenda Teste",
            "municipio": "Alto Horizonte",
            "estado": "GO",
            "area": "389",
        }

        dados.update(alteracoes)

        saida = StringIO()

        call_command(
            "inicializar_sistema",
            stdout=saida,
            **dados,
        )

        return saida.getvalue()

    def criar_cliente(self, **alteracoes):

        dados = {
            "nome": "Cliente Teste",
            "ativo": True,
        }

        dados.update(alteracoes)

        return Cliente.objects.create(**dados)

    def criar_vinculo(self, cliente, **alteracoes):

        dados = {
            "cliente": cliente,
            "usuario": self.usuario,
            "papel": MembroCliente.Papel.ADMINISTRADOR,
            "tipo_acesso": MembroCliente.TipoAcesso.TOTAL,
            "ativo": True,
        }

        dados.update(alteracoes)

        return MembroCliente.objects.create(**dados)

    def criar_propriedade(self, cliente, **alteracoes):

        dados = {
            "cliente": cliente,
            "nome": "Fazenda Teste",
            "municipio": "Alto Horizonte",
            "estado": "GO",
            "area_hectares": Decimal("389.00"),
            "ativa": True,
        }

        dados.update(alteracoes)

        return Propriedade.objects.create(**dados)

    # ==========================================
    # 01 - INICIALIZAÇÃO COMPLETA
    # ==========================================

    def test_inicializacao_completa(self):

        saida = self.executar_comando()

        cliente = Cliente.objects.get(
            nome="Cliente Teste"
        )

        vinculo = MembroCliente.objects.get(
            cliente=cliente,
            usuario=self.usuario,
        )

        propriedade = Propriedade.objects.get(
            cliente=cliente,
            nome="Fazenda Teste",
        )

        self.assertTrue(cliente.ativo)

        self.assertTrue(vinculo.ativo)

        self.assertEqual(
            vinculo.papel,
            MembroCliente.Papel.ADMINISTRADOR,
        )

        self.assertEqual(
            vinculo.tipo_acesso,
            MembroCliente.TipoAcesso.TOTAL,
        )

        self.assertTrue(propriedade.ativa)

        self.assertEqual(
            propriedade.area_hectares,
            Decimal("389.00"),
        )

        self.assertEqual(
            FaixaUnidadeAnimal.objects.filter(
                cliente=cliente
            ).count(),
            5,
        )

        self.assertIn(
            "Sistema inicializado com sucesso!",
            saida,
        )

    # ==========================================
    # 02 - NÃO DUPLICAR REGISTROS
    # ==========================================

    def test_nao_duplica_registros(self):

        self.executar_comando()

        self.executar_comando()

        self.assertEqual(
            Cliente.objects.count(),
            1,
        )

        self.assertEqual(
            MembroCliente.objects.count(),
            1,
        )

        self.assertEqual(
            Propriedade.objects.count(),
            1,
        )

        self.assertEqual(
            FaixaUnidadeAnimal.objects.count(),
            5,
        )

    # ==========================================
    # 03 - USUÁRIO INEXISTENTE
    # ==========================================

    def test_usuario_inexistente(self):

        with self.assertRaises(CommandError):

            self.executar_comando(
                usuario="usuario_inexistente"
            )

        self.assertFalse(
            Cliente.objects.exists()
        )

    # ==========================================
    # 04 - USUÁRIO INATIVO
    # ==========================================

    def test_usuario_inativo(self):

        self.usuario.is_active = False

        self.usuario.save(
            update_fields=["is_active"]
        )

        with self.assertRaises(CommandError):

            self.executar_comando()

        self.assertFalse(
            Cliente.objects.exists()
        )

    # ==========================================
    # 05 - CLIENTE INATIVO
    # ==========================================

    def test_cliente_inativo(self):

        cliente = self.criar_cliente(
            ativo=False
        )

        with self.assertRaises(CommandError):

            self.executar_comando()

        cliente.refresh_from_db()

        self.assertFalse(cliente.ativo)

        self.assertFalse(
            MembroCliente.objects.exists()
        )

    # ==========================================
    # 06 - ESTADO INVÁLIDO
    # ==========================================

    def test_estado_invalido(self):

        with self.assertRaises(CommandError):

            self.executar_comando(
                estado="XX"
            )

        self.assertFalse(
            Cliente.objects.exists()
        )

    # ==========================================
    # 07 - ÁREA NEGATIVA
    # ==========================================

    def test_area_negativa(self):

        with self.assertRaises(CommandError):

            self.executar_comando(
                area="-100"
            )

        self.assertFalse(
            Cliente.objects.exists()
        )

    # ==========================================
    # 08 - ÁREA ZERO
    # ==========================================

    def test_area_zero(self):

        with self.assertRaises(CommandError):

            self.executar_comando(
                area="0"
            )

        self.assertFalse(
            Cliente.objects.exists()
        )

    # ==========================================
    # 09 - ÁREA INVÁLIDA
    # ==========================================

    def test_area_nao_numerica(self):

        with self.assertRaises(CommandError):

            self.executar_comando(
                area="abc"
            )

        self.assertFalse(
            Cliente.objects.exists()
        )

    # ==========================================
    # 10 - VÍNCULO SEM ADMINISTRAÇÃO
    # ==========================================

    def test_nao_promove_operador(self):

        cliente = self.criar_cliente()

        vinculo = self.criar_vinculo(
            cliente,
            papel=MembroCliente.Papel.OPERADOR,
        )

        with self.assertRaises(CommandError):

            self.executar_comando()

        vinculo.refresh_from_db()

        self.assertEqual(
            vinculo.papel,
            MembroCliente.Papel.OPERADOR,
        )

        self.assertFalse(
            Propriedade.objects.exists()
        )

    # ==========================================
    # 11 - VÍNCULO INATIVO
    # ==========================================

    def test_nao_reativa_vinculo(self):

        cliente = self.criar_cliente()

        vinculo = self.criar_vinculo(
            cliente,
            ativo=False,
        )

        with self.assertRaises(CommandError):

            self.executar_comando()

        vinculo.refresh_from_db()

        self.assertFalse(vinculo.ativo)

        self.assertFalse(
            Propriedade.objects.exists()
        )

    # ==========================================
    # 12 - PROPRIEDADE INATIVA
    # ==========================================

    def test_propriedade_inativa(self):

        cliente = self.criar_cliente()

        propriedade = self.criar_propriedade(
            cliente,
            ativa=False,
        )

        with self.assertRaises(CommandError):

            self.executar_comando()

        propriedade.refresh_from_db()

        self.assertFalse(propriedade.ativa)

        self.assertFalse(
            MembroCliente.objects.exists()
        )

        self.assertFalse(
            FaixaUnidadeAnimal.objects.exists()
        )

    # ==========================================
    # 13 - PRESERVAR FAIXAS UA
    # ==========================================

    def test_preserva_faixas_ua_existentes(self):

        cliente = self.criar_cliente()

        criar_faixas_padrao(cliente)

        faixa = FaixaUnidadeAnimal.objects.filter(
            cliente=cliente
        ).order_by("idade_minima").first()

        faixa.ua_macho = Decimal("0.300")

        faixa.save()

        self.executar_comando()

        faixa.refresh_from_db()

        self.assertEqual(
            faixa.ua_macho,
            Decimal("0.300"),
        )

        self.assertEqual(
            FaixaUnidadeAnimal.objects.filter(
                cliente=cliente
            ).count(),
            5,
        )

    # ==========================================
    # 14 - PRESERVAR PROPRIEDADE EXISTENTE
    # ==========================================

    def test_preserva_propriedade_existente(self):

        cliente = self.criar_cliente()

        propriedade = self.criar_propriedade(
            cliente,
            area_hectares=Decimal("500.00"),
        )

        self.executar_comando(
            area="389",
            municipio="Goiânia",
        )

        propriedade.refresh_from_db()

        self.assertEqual(
            propriedade.area_hectares,
            Decimal("500.00"),
        )

        self.assertEqual(
            propriedade.municipio,
            "Alto Horizonte",
        )

        self.assertEqual(
            Propriedade.objects.count(),
            1,
        )

    # ==========================================
    # 15 - REVERSÃO DA TRANSAÇÃO
    # ==========================================

    def test_rollback_em_caso_de_erro(self):

        caminho = (
            "apps.propriedades.management.commands."
            "inicializar_sistema.criar_faixas_padrao"
        )

        with patch(
            caminho,
            side_effect=RuntimeError("Falha simulada"),
        ):

            with self.assertRaises(RuntimeError):

                self.executar_comando()

        self.assertFalse(
            Cliente.objects.exists()
        )

        self.assertFalse(
            MembroCliente.objects.exists()
        )

        self.assertFalse(
            Propriedade.objects.exists()
        )

        self.assertFalse(
            FaixaUnidadeAnimal.objects.exists()
        )

        self.assertTrue(
            get_user_model().objects.filter(
                pk=self.usuario.pk
            ).exists()
        )
