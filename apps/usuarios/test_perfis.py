from django.test import SimpleTestCase

from apps.usuarios.perfis import (
    PERMISSAO_ALTERAR_SITUACAO_ANIMAL,
    PERMISSAO_BAIXA_POR_MORTE,
    permissoes_do_papel,
)
from apps.propriedades.models import MembroCliente


class MatrizDePermissoesTests(SimpleTestCase):

    def permissoes(self, papel):
        return permissoes_do_papel(papel)

    def test_hierarquia_entre_papeis(self):
        papeis = [
            MembroCliente.Papel.CONSULTA,
            MembroCliente.Papel.OPERADOR,
            MembroCliente.Papel.GERENTE,
            MembroCliente.Papel.ADMINISTRADOR,
        ]
        for papel_anterior, papel_atual in zip(papeis, papeis[1:]):
            with self.subTest(papel=papel_atual):
                self.assertTrue(
                    self.permissoes(papel_anterior)
                    <= self.permissoes(papel_atual)
                )

    def test_consulta_somente_leitura(self):
        permissoes = self.permissoes(
            MembroCliente.Papel.CONSULTA
        )

        self.assertIn(
            "animais.view_animal",
            permissoes,
        )
        self.assertFalse(
            any(
                p.startswith("financeiro.")
                for p in permissoes
            )
        )
        for acao in ("add", "change", "delete"):
            with self.subTest(acao=acao):
                self.assertFalse(
                    any(
                        p.startswith(f"animais.{acao}_")
                        for p in permissoes
                    )
                )

    def test_operador_sem_exclusao_nem_gestao(self):
        permissoes = self.permissoes(
            MembroCliente.Papel.OPERADOR
        )

        self.assertIn(
            "animais.add_animal",
            permissoes,
        )
        self.assertNotIn(
            "animais.delete_animal",
            permissoes,
        )
        self.assertNotIn(
            "compras_vendas.confirmar_compra",
            permissoes,
        )
        self.assertNotIn(
            "sanidade.change_aplicacaosanitaria",
            permissoes,
        )

    def test_gerente_operacao_financeira_sem_administracao(self):
        permissoes = self.permissoes(
            MembroCliente.Papel.GERENTE
        )

        self.assertIn(
            "animais.delete_animal",
            permissoes,
        )
        self.assertIn(
            PERMISSAO_BAIXA_POR_MORTE,
            permissoes,
        )
        self.assertIn(
            "compras_vendas.confirmar_compra",
            permissoes,
        )
        self.assertIn(
            "financeiro.liquidar_titulo",
            permissoes,
        )
        self.assertNotIn(
            "propriedades.change_membrocliente",
            permissoes,
        )
        self.assertNotIn(
            "financeiro.add_planoconta",
            permissoes,
        )

    def test_administrador_permissoes_exclusivas(self):
        permissoes = self.permissoes(
            MembroCliente.Papel.ADMINISTRADOR
        )

        self.assertIn(
            PERMISSAO_ALTERAR_SITUACAO_ANIMAL,
            permissoes,
        )
        self.assertIn(
            "propriedades.change_membrocliente",
            permissoes,
        )
        self.assertIn(
            "reproducao.delete_protocoloiatf",
            permissoes,
        )
        self.assertIn(
            "financeiro.add_planoconta",
            permissoes,
        )
