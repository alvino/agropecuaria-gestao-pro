from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from apps.propriedades.contexto import CHAVE_CLIENTE, CHAVE_PROPRIEDADE
from apps.propriedades.models import Cliente, MembroCliente, Propriedade

from .models import MedicaoChuva


class ChuvasTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.organizacao = Cliente.objects.create(nome="Cliente de teste")
        cls.fazenda = Propriedade.objects.create(cliente=cls.organizacao, nome="Fazenda A")
        cls.outra_fazenda = Propriedade.objects.create(cliente=cls.organizacao, nome="Fazenda B")
        cls.usuario = get_user_model().objects.create_user(
            username="operador_chuvas", email="chuvas@example.com",
        )
        cls.membro = MembroCliente.objects.create(
            usuario=cls.usuario, cliente=cls.organizacao, papel=MembroCliente.Papel.OPERADOR,
        )

    def setUp(self):
        self.client.force_login(self.usuario)
        sessao = self.client.session
        sessao[CHAVE_CLIENTE] = self.organizacao.pk
        sessao[CHAVE_PROPRIEDADE] = self.fazenda.pk
        sessao.save()
        self.lista = reverse("chuvas:lista")
        self.nova = reverse("chuvas:nova")

    def test_registra_decimal_na_propriedade_ativa_e_recusa_valores_invalidos(self):
        dados = {"data": "2024-05-21", "propriedade": self.outra_fazenda.pk}
        for valor in ("0", "-1"):
            with self.subTest(valor=valor):
                resposta = self.client.post(self.nova, {**dados, "milimetros": valor})
                self.assertIn("milimetros", resposta.context["form"].errors)
        self.assertFalse(MedicaoChuva.objects.exists())

        resposta = self.client.post(self.nova, {**dados, "milimetros": "0,5"})
        self.assertRedirects(resposta, self.lista)
        medicao = MedicaoChuva.objects.get()
        self.assertEqual(medicao.propriedade, self.fazenda)
        self.assertEqual(medicao.milimetros, Decimal("0.50"))

    def test_recusa_duplicidade_e_permite_corrigir_a_medicao_existente(self):
        dados = {"data": "2024-05-21", "milimetros": "18,25"}
        self.client.post(self.nova, dados)
        medicao = MedicaoChuva.objects.get()

        resposta = self.client.post(self.nova, dados)
        self.assertContains(resposta, "Já existe uma medição para esta data.")

        outra = MedicaoChuva.objects.create(
            propriedade=self.fazenda, data=date(2024, 5, 22), milimetros=10,
        )
        editar = reverse("chuvas:editar", args=[medicao.pk])
        resposta = self.client.post(editar, {**dados, "data": outra.data.isoformat()})
        self.assertContains(resposta, "Já existe uma medição para esta data.")

        resposta = self.client.post(editar, {**dados, "milimetros": "20"})
        self.assertRedirects(resposta, self.lista)
        medicao.refresh_from_db()
        self.assertEqual(medicao.milimetros, Decimal("20"))

    def test_banco_impede_duplicidade_e_precipitacao_zero(self):
        dados = {"propriedade": self.fazenda, "data": date(2024, 5, 21)}
        with self.assertRaises(IntegrityError), transaction.atomic():
            MedicaoChuva.objects.create(**dados, milimetros=0)

        MedicaoChuva.objects.create(**dados, milimetros=10)
        with self.assertRaises(IntegrityError), transaction.atomic():
            MedicaoChuva.objects.create(**dados, milimetros=20)

    @patch("apps.chuvas.views.timezone.localdate", return_value=date(2024, 5, 21))
    def test_historico_filtra_periodo_e_totais_respeitam_propriedade(self, _localdate):
        MedicaoChuva.objects.bulk_create([
            MedicaoChuva(propriedade=self.fazenda, data=date(2024, 5, 12), milimetros=5),
            MedicaoChuva(propriedade=self.fazenda, data=date(2024, 4, 30), milimetros=10),
            MedicaoChuva(propriedade=self.fazenda, data=date(2023, 12, 31), milimetros=15),
            MedicaoChuva(propriedade=self.outra_fazenda, data=date(2024, 5, 12), milimetros=120),
        ])

        resposta = self.client.get(self.lista, {"inicio": "2024-05-12", "fim": "2024-05-12"})
        self.assertEqual(resposta.context["totais"], {"mes": Decimal("5"), "ano": Decimal("15")})
        self.assertEqual([medicao.milimetros for medicao in resposta.context["pagina"]], [5])

    def test_edicao_exige_propriedade_ativa_e_permissao(self):
        medicao = MedicaoChuva.objects.create(
            propriedade=self.outra_fazenda, data=date(2024, 5, 21), milimetros=20,
        )
        dados = {"data": "2024-05-21", "milimetros": "30"}
        editar = reverse("chuvas:editar", args=[medicao.pk])
        self.assertEqual(self.client.post(editar, dados).status_code, 404)

        self.membro.papel = MembroCliente.Papel.CONSULTA
        self.membro.save(update_fields=["papel"])
        self.assertEqual(self.client.get(self.lista).status_code, 200)
        self.assertEqual(self.client.post(self.nova, dados).status_code, 403)

        medicao.refresh_from_db()
        self.assertEqual(medicao.milimetros, Decimal("20"))
