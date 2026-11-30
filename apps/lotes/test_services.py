
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from apps.animais.models import Animal

from apps.propriedades.models import (
    Cliente,
    Propriedade,
)

from .models import (
    Lote,
    MovimentacaoLote,
)

from .services import (
    adicionar_animal_lote,
    retirar_animal_lote,
    transferir_animal_lote,
    obter_lote_atual,
    obter_movimentacao_atual,
    quantidade_animais_lote,
    vagas_disponiveis_lote,
)


class LoteServicesTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.hoje = timezone.localdate()

        Usuario = get_user_model()

        cls.usuario = Usuario.objects.create_user(
            username="teste_servicos_lotes",
            email="servicos_lotes@example.com",
            password="Teste@2026",
        )

        cls.cliente = Cliente.objects.create(
            nome="Cliente Serviços",
        )

        cls.propriedade = (
            Propriedade.objects.create(
                cliente=cls.cliente,
                nome="Fazenda Serviços",
                municipio="Alto Horizonte",
                estado="GO",
            )
        )

        cls.outra_propriedade = (
            Propriedade.objects.create(
                cliente=cls.cliente,
                nome="Fazenda Externa",
                municipio="Goiânia",
                estado="GO",
            )
        )

        cls.animal = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="SERV001",
            sexo=Animal.Sexo.FEMEA,
            raca="Nelore",
            data_entrada=(
                cls.hoje - timedelta(days=60)
            ),
        )

        cls.outro_animal = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="SERV002",
            sexo=Animal.Sexo.MACHO,
            raca="Nelore",
            data_entrada=(
                cls.hoje - timedelta(days=60)
            ),
        )

        cls.lote_a = Lote.objects.create(
            propriedade=cls.propriedade,
            nome="Lote A",
            capacidade_animais=100,
        )

        cls.lote_b = Lote.objects.create(
            propriedade=cls.propriedade,
            nome="Lote B",
            capacidade_animais=100,
        )

        cls.lote_externo = Lote.objects.create(
            propriedade=cls.outra_propriedade,
            nome="Lote Externo",
        )

    # ======================================
    # FUNÇÕES AUXILIARES
    # ======================================

    def adicionar(self, **alteracoes):

        dados = {
            "animal_id": self.animal.pk,
            "lote_id": self.lote_a.pk,
            "responsavel": self.usuario,
        }

        dados.update(alteracoes)

        return adicionar_animal_lote(
            **dados
        )

    def retirar(self, **alteracoes):

        dados = {
            "animal_id": self.animal.pk,
            "responsavel": self.usuario,
        }

        dados.update(alteracoes)

        return retirar_animal_lote(
            **dados
        )

    def transferir(self, **alteracoes):

        dados = {
            "animal_id": self.animal.pk,
            "lote_destino_id": self.lote_b.pk,
            "responsavel": self.usuario,
        }

        dados.update(alteracoes)

        return transferir_animal_lote(
            **dados
        )

    # ======================================
    # ENTRADAS
    # ======================================

    def test_01_adicionar_animal(self):

        mov = self.adicionar()

        self.assertIsNotNone(mov.pk)

        self.assertEqual(
            mov.lote_id,
            self.lote_a.pk,
        )

        self.assertTrue(mov.vinculo_ativo)

    def test_02_impede_entrada_duplicada(self):

        self.adicionar()

        with self.assertRaises(ValidationError):

            self.adicionar()

    def test_03_impede_entrada_em_outro_lote(self):

        self.adicionar()

        with self.assertRaises(ValidationError):

            self.adicionar(
                lote_id=self.lote_b.pk,
            )

    def test_04_animal_inexistente(self):

        with self.assertRaises(ValidationError):

            self.adicionar(
                animal_id=999999,
            )

    def test_05_lote_inexistente(self):

        with self.assertRaises(ValidationError):

            self.adicionar(
                lote_id=999999,
            )

    def test_06_lote_inativo(self):

        self.lote_a.ativo = False
        self.lote_a.save()

        with self.assertRaises(ValidationError):

            self.adicionar()

    def test_07_propriedade_diferente(self):

        with self.assertRaises(ValidationError):

            self.adicionar(
                lote_id=self.lote_externo.pk,
            )

    def test_08_capacidade_maxima(self):

        self.lote_a.capacidade_animais = 1
        self.lote_a.save()

        self.adicionar()

        with self.assertRaises(ValidationError):

            self.adicionar(
                animal_id=self.outro_animal.pk,
            )

    def test_09_entrada_futura(self):

        with self.assertRaises(ValidationError):

            self.adicionar(
                data_entrada=(
                    self.hoje + timedelta(days=1)
                ),
            )

    def test_10_responsavel_obrigatorio(self):

        with self.assertRaises(ValidationError):

            self.adicionar(
                responsavel=None,
            )

    # ======================================
    # RETIRADAS
    # ======================================

    def test_11_retirar_animal(self):

        mov = self.adicionar()

        self.retirar()

        mov.refresh_from_db()

        self.assertEqual(
            mov.data_saida,
            self.hoje,
        )

        self.assertFalse(
            mov.vinculo_ativo
        )

    def test_12_retirar_animal_sem_lote(self):

        with self.assertRaises(ValidationError):

            self.retirar()

    def test_13_impede_retirada_duplicada(self):

        self.adicionar()

        self.retirar()

        with self.assertRaises(ValidationError):

            self.retirar()

    def test_14_saida_anterior_entrada(self):

        self.adicionar()

        with self.assertRaises(ValidationError):

            self.retirar(
                data_saida=(
                    self.hoje - timedelta(days=1)
                ),
            )

    def test_15_preservar_historico(self):

        mov = self.adicionar(
            observacoes="Entrada inicial",
        )

        self.retirar(
            observacoes="Saída do lote",
        )

        mov.refresh_from_db()

        self.assertIn(
            "Entrada inicial",
            mov.observacoes,
        )

        self.assertIn(
            "Saída do lote",
            mov.observacoes,
        )

        self.assertEqual(
            mov.responsavel_id,
            self.usuario.pk,
        )

    # ======================================
    # TRANSFERÊNCIAS
    # ======================================

    def test_16_transferir_animal(self):

        origem = self.adicionar()

        destino = self.transferir()

        origem.refresh_from_db()

        self.assertFalse(
            origem.vinculo_ativo
        )

        self.assertTrue(
            destino.vinculo_ativo
        )

        self.assertEqual(
            destino.lote_id,
            self.lote_b.pk,
        )

    def test_17_transferencia_sem_origem(self):

        with self.assertRaises(ValidationError):

            self.transferir()

    def test_18_transferencia_mesmo_lote(self):

        self.adicionar()

        with self.assertRaises(ValidationError):

            self.transferir(
                lote_destino_id=self.lote_a.pk,
            )

    def test_19_transferencia_destino_inativo(self):

        origem = self.adicionar()

        self.lote_b.ativo = False
        self.lote_b.save()

        with self.assertRaises(ValidationError):

            self.transferir()

        origem.refresh_from_db()

        self.assertTrue(
            origem.vinculo_ativo
        )

    def test_20_transferencia_destino_lotado(self):

        self.lote_b.capacidade_animais = 1
        self.lote_b.save()

        origem = self.adicionar()

        self.adicionar(
            animal_id=self.outro_animal.pk,
            lote_id=self.lote_b.pk,
        )

        with self.assertRaises(ValidationError):

            self.transferir()

        origem.refresh_from_db()

        self.assertTrue(
            origem.vinculo_ativo
        )

    def test_21_transferencia_propriedade_diferente(self):

        origem = self.adicionar()

        with self.assertRaises(ValidationError):

            self.transferir(
                lote_destino_id=(
                    self.lote_externo.pk
                ),
            )

        origem.refresh_from_db()

        self.assertTrue(
            origem.vinculo_ativo
        )

    def test_22_transferencia_futura(self):

        origem = self.adicionar()

        with self.assertRaises(ValidationError):

            self.transferir(
                data_transferencia=(
                    self.hoje + timedelta(days=1)
                ),
            )

        origem.refresh_from_db()

        self.assertTrue(
            origem.vinculo_ativo
        )

    def test_23_transferencia_preserva_historico(self):

        self.adicionar()

        self.transferir()

        self.assertEqual(
            MovimentacaoLote.objects.filter(
                animal=self.animal,
            ).count(),
            2,
        )

        self.assertEqual(
            MovimentacaoLote.objects.filter(
                animal=self.animal,
                data_saida__isnull=True,
            ).count(),
            1,
        )

    def test_24_rollback_erro_criacao_destino(self):

        origem = self.adicionar()

        with patch(
            "apps.lotes.services."
            "MovimentacaoLote.objects.create",
            side_effect=RuntimeError(
                "Falha simulada"
            ),
        ):

            with self.assertRaises(RuntimeError):

                self.transferir()

        origem.refresh_from_db()

        self.assertIsNone(
            origem.data_saida
        )

        self.assertEqual(
            MovimentacaoLote.objects.filter(
                animal=self.animal,
            ).count(),
            1,
        )

    # ======================================
    # CONSULTAS
    # ======================================

    def test_25_obter_lote_atual(self):

        self.adicionar()

        lote = obter_lote_atual(
            self.animal.pk
        )

        self.assertEqual(
            lote.pk,
            self.lote_a.pk,
        )

    def test_26_animal_sem_lote_atual(self):

        self.assertIsNone(
            obter_lote_atual(
                self.animal.pk
            )
        )

    def test_27_obter_movimentacao_atual(self):

        mov = self.adicionar()

        atual = obter_movimentacao_atual(
            self.animal.pk
        )

        self.assertEqual(
            atual.pk,
            mov.pk,
        )

    def test_28_quantidade_animais_lote(self):

        self.adicionar()

        self.adicionar(
            animal_id=self.outro_animal.pk,
        )

        self.assertEqual(
            quantidade_animais_lote(
                self.lote_a.pk
            ),
            2,
        )

    def test_29_vagas_disponiveis(self):

        self.lote_a.capacidade_animais = 10
        self.lote_a.save()

        self.adicionar()

        self.assertEqual(
            vagas_disponiveis_lote(
                self.lote_a.pk
            ),
            9,
        )

    def test_30_vagas_sem_capacidade_definida(self):

        self.lote_a.capacidade_animais = None
        self.lote_a.save()

        self.assertIsNone(
            vagas_disponiveis_lote(
                self.lote_a.pk
            )
        )

    def test_31_liberar_vaga_apos_retirada(self):

        self.lote_a.capacidade_animais = 1
        self.lote_a.save()

        self.adicionar()

        self.retirar()

        self.assertEqual(
            vagas_disponiveis_lote(
                self.lote_a.pk
            ),
            1,
        )

    def test_32_atualizar_lote_apos_transferencia(self):

        self.adicionar()

        self.transferir()

        lote = obter_lote_atual(
            self.animal.pk
        )

        self.assertEqual(
            lote.pk,
            self.lote_b.pk,
        )

    def test_33_ocupacao_apos_transferencia(self):

        self.adicionar()

        self.transferir()

        self.assertEqual(
            quantidade_animais_lote(
                self.lote_a.pk
            ),
            0,
        )

        self.assertEqual(
            quantidade_animais_lote(
                self.lote_b.pk
            ),
            1,
        )

