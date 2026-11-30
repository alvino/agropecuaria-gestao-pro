
from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)
from django.urls import reverse
from django.utils import timezone

from .test_views import BaseLoteViewTests

from .models import MovimentacaoLote

from .services import (
    adicionar_animal_lote,
    obter_lote_atual,
)

from .coletivo_services import (
    movimentar_animais_coletivamente,
)


class LoteColetivoTests(BaseLoteViewTests):

    def movimentar(self, **alteracoes):

        dados = {
            "operacao": "entrada",
            "animais_ids": [self.animal.pk],
            "lote_id": self.lote_b.pk,
            "responsavel": self.admin,
            "cliente_id": self.cliente.pk,
            "data_movimentacao": timezone.localdate(),
        }

        dados.update(alteracoes)

        return movimentar_animais_coletivamente(
            **dados
        )

    def preparar_dois_animais(self):

        adicionar_animal_lote(
            animal_id=self.animal.pk,
            lote_id=self.lote_a.pk,
            responsavel=self.admin,
        )

        return [
            self.animal.pk,
            self.animal_vinculado.pk,
        ]

    def url_coletiva(
        self,
        operacao="entrada",
        lote=None,
    ):

        return reverse(
            "lotes:coletivo",
            kwargs={
                "pk": (lote or self.lote_b).pk,
                "operacao": operacao,
            },
        )

    def test_01_entrada_coletiva(self):

        resultado = self.movimentar()

        self.assertEqual(len(resultado), 1)

        self.assertEqual(
            obter_lote_atual(self.animal.pk),
            self.lote_b,
        )

    def test_02_retirada_coletiva(self):

        ids = self.preparar_dois_animais()

        resultado = self.movimentar(
            operacao="retirada",
            lote_id=self.lote_a.pk,
            animais_ids=ids,
        )

        self.assertEqual(len(resultado), 2)

        for animal_id in ids:

            self.assertIsNone(
                obter_lote_atual(animal_id)
            )

    def test_03_transferencia_coletiva(self):

        ids = self.preparar_dois_animais()

        resultado = self.movimentar(
            operacao="transferencia",
            lote_id=self.lote_a.pk,
            lote_destino_id=self.lote_b.pk,
            animais_ids=ids,
        )

        self.assertEqual(len(resultado), 2)

        for animal_id in ids:

            self.assertEqual(
                obter_lote_atual(animal_id),
                self.lote_b,
            )

    def test_04_selecao_vazia(self):

        with self.assertRaises(ValidationError):

            self.movimentar(animais_ids=[])

    def test_05_animais_duplicados(self):

        with self.assertRaises(ValidationError):

            self.movimentar(
                animais_ids=[
                    self.animal.pk,
                    self.animal.pk,
                ]
            )

    def test_06_animal_externo(self):

        with self.assertRaises(ValidationError):

            self.movimentar(
                animais_ids=[
                    self.animal.pk,
                    self.animal_externo.pk,
                ]
            )

        self.assertIsNone(
            obter_lote_atual(self.animal.pk)
        )

    def test_07_lote_externo(self):

        with self.assertRaises(PermissionDenied):

            self.movimentar(
                lote_id=self.lote_externo.pk,
            )

    def test_08_lote_inativo(self):

        with self.assertRaises(ValidationError):

            self.movimentar(
                lote_id=self.lote_inativo.pk,
            )

    def test_09_capacidade_insuficiente(self):

        ids = self.preparar_dois_animais()

        self.lote_b.capacidade_animais = 1
        self.lote_b.save()

        with self.assertRaises(ValidationError):

            self.movimentar(
                operacao="transferencia",
                lote_id=self.lote_a.pk,
                lote_destino_id=self.lote_b.pk,
                animais_ids=ids,
            )

        for animal_id in ids:

            self.assertEqual(
                obter_lote_atual(animal_id),
                self.lote_a,
            )

    def test_10_capacidade_exata(self):

        ids = self.preparar_dois_animais()

        self.lote_b.capacidade_animais = 2
        self.lote_b.save()

        resultado = self.movimentar(
            operacao="transferencia",
            lote_id=self.lote_a.pk,
            lote_destino_id=self.lote_b.pk,
            animais_ids=ids,
        )

        self.assertEqual(len(resultado), 2)

    def test_11_data_futura(self):

        with self.assertRaises(ValidationError):

            self.movimentar(
                data_movimentacao=(
                    timezone.localdate()
                    + timedelta(days=1)
                )
            )

    def test_12_consulta_nao_movimenta(self):

        with self.assertRaises(PermissionDenied):

            self.movimentar(
                responsavel=self.consulta,
            )

    def test_13_operador_restrito(self):

        with self.assertRaises(PermissionDenied):

            self.movimentar(
                responsavel=self.operador,
                lote_id=self.lote_restrito.pk,
            )

    def test_14_transferencia_mesmo_lote(self):

        with self.assertRaises(ValidationError):

            self.movimentar(
                operacao="transferencia",
                lote_id=self.lote_a.pk,
                lote_destino_id=self.lote_a.pk,
                animais_ids=[
                    self.animal_vinculado.pk
                ],
            )

    def test_15_preservar_historico(self):

        ids = self.preparar_dois_animais()

        self.movimentar(
            operacao="transferencia",
            lote_id=self.lote_a.pk,
            lote_destino_id=self.lote_b.pk,
            animais_ids=ids,
        )

        self.assertEqual(
            MovimentacaoLote.objects.filter(
                animal_id__in=ids,
            ).count(),
            4,
        )

        self.assertEqual(
            MovimentacaoLote.objects.filter(
                animal_id__in=ids,
                data_saida__isnull=True,
            ).count(),
            2,
        )

    def test_16_rollback_segundo_animal(self):

        ids = self.preparar_dois_animais()

        from .services import (
            transferir_animal_lote,
        )

        with patch(
            "apps.lotes.coletivo_services."
            "transferir_animal_lote",
            side_effect=[
                # Executado pelo mock abaixo.
            ],
        ) as mock_transferir:

            chamadas = 0

            def executar(**kwargs):

                nonlocal chamadas

                chamadas += 1

                if chamadas == 2:

                    raise ValidationError(
                        "Falha simulada."
                    )

                return transferir_animal_lote(
                    **kwargs
                )

            mock_transferir.side_effect = executar

            with self.assertRaises(ValidationError):

                self.movimentar(
                    operacao="transferencia",
                    lote_id=self.lote_a.pk,
                    lote_destino_id=self.lote_b.pk,
                    animais_ids=ids,
                )

        for animal_id in ids:

            self.assertEqual(
                obter_lote_atual(animal_id),
                self.lote_a,
            )

        self.assertEqual(
            MovimentacaoLote.objects.filter(
                animal_id__in=ids,
            ).count(),
            2,
        )

    def test_17_interface_carrega(self):

        self.autenticar()

        resposta = self.client.get(
            self.url_coletiva()
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertTemplateUsed(
            resposta,
            "lotes/coletivo.html",
        )

    def test_18_interface_exige_confirmacao(self):

        self.autenticar()

        resposta = self.client.post(
            self.url_coletiva(),
            {
                "animais": [self.animal.pk],
                "data_movimentacao": (
                    timezone.localdate().isoformat()
                ),
            },
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertIn(
            "confirmacao",
            resposta.context["form"].errors,
        )

        self.assertIsNone(
            obter_lote_atual(self.animal.pk)
        )

    def test_19_interface_post_valido(self):

        self.autenticar()

        resposta = self.client.post(
            self.url_coletiva(),
            {
                "animais": [self.animal.pk],
                "data_movimentacao": (
                    timezone.localdate().isoformat()
                ),
                "confirmacao": "on",
            },
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.assertEqual(
            obter_lote_atual(self.animal.pk),
            self.lote_b,
        )

    def test_20_interface_consulta_bloqueada(self):

        self.autenticar(self.consulta)

        resposta = self.client.get(
            self.url_coletiva()
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    def test_21_entrada_animal_ja_vinculado(self):

        with self.assertRaises(ValidationError):

            self.movimentar(
                animais_ids=[
                    self.animal_vinculado.pk
                ],
            )

    def test_22_operacao_invalida(self):

        with self.assertRaises(ValidationError):

            self.movimentar(
                operacao="invalida",
            )

    def test_23_origem_incorreta(self):

        with self.assertRaises(ValidationError):

            self.movimentar(
                operacao="retirada",
                lote_id=self.lote_b.pk,
                animais_ids=[
                    self.animal_vinculado.pk
                ],
            )

    def test_24_destino_outra_propriedade(self):

        with self.assertRaises(ValidationError):

            self.movimentar(
                operacao="transferencia",
                lote_id=self.lote_a.pk,
                lote_destino_id=self.lote_restrito.pk,
                animais_ids=[
                    self.animal_vinculado.pk
                ],
            )

    def test_25_responsavel_registrado(self):

        resultado = self.movimentar(
            observacoes="Teste coletivo",
        )

        mov = resultado[0]

        self.assertEqual(
            mov.responsavel_id,
            self.admin.pk,
        )

        self.assertIn(
            "Movimentação coletiva",
            mov.observacoes,
        )
