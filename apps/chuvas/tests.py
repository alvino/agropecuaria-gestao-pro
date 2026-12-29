from datetime import date, timedelta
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
        self.painel = reverse("chuvas:painel")
        self.historico = reverse("chuvas:historico")
        self.nova = reverse("chuvas:nova")

    def test_registra_decimal_na_propriedade_ativa_e_recusa_valores_invalidos(self):
        dados = {"data": "2024-05-21", "propriedade": self.outra_fazenda.pk}
        for valor in ("0", "-1"):
            with self.subTest(valor=valor):
                resposta = self.client.post(self.nova, {**dados, "milimetros": valor})
                self.assertIn("milimetros", resposta.context["form"].errors)
        self.assertFalse(MedicaoChuva.objects.exists())

        resposta = self.client.post(self.nova, {**dados, "milimetros": "0,5"})
        self.assertRedirects(resposta, self.historico)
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
        self.assertRedirects(resposta, self.historico)
        medicao.refresh_from_db()
        self.assertEqual(medicao.milimetros, Decimal("20"))

    def test_banco_impede_duplicidade_e_precipitacao_zero(self):
        dados = {"propriedade": self.fazenda, "data": date(2024, 5, 21)}
        with self.assertRaises(IntegrityError), transaction.atomic():
            MedicaoChuva.objects.create(**dados, milimetros=0)

        MedicaoChuva.objects.create(**dados, milimetros=10)
        with self.assertRaises(IntegrityError), transaction.atomic():
            MedicaoChuva.objects.create(**dados, milimetros=20)

    def test_modulo_exibe_opcoes_painel_e_historico(self):
        for url in (self.painel, self.historico):
            with self.subTest(url=url):
                resposta = self.client.get(url)
                self.assertEqual(resposta.status_code, 200)
                self.assertContains(resposta, f'href="{self.painel}"')
                self.assertContains(resposta, f'href="{self.historico}"')
                self.assertContains(resposta, "Painel")
                self.assertContains(resposta, "Histórico de chuvas")

    def test_botoes_seguem_padrao_visual_do_modulo(self):
        resposta = self.client.get(self.painel)
        self.assertContains(resposta, f'class="btn btn-success" href="{self.nova}"')
        self.assertContains(resposta, 'class="btn btn-sm btn-success"')
        self.assertContains(resposta, 'class="btn btn-sm btn-outline-success"')
        self.assertContains(resposta, "Limpar filtros")
        self.assertNotContains(resposta, "Voltar ao mês atual")

        resposta = self.client.get(self.historico)
        self.assertContains(resposta, f'class="btn btn-success" href="{self.nova}"')
        self.assertContains(resposta, "Limpar filtros")
        self.assertNotContains(resposta, "Voltar ao mês atual")

        medicao = MedicaoChuva.objects.create(
            propriedade=self.fazenda, data=date(2024, 5, 21), milimetros=10,
        )
        resposta = self.client.get(self.historico, {
            "inicio": "2024-05-21", "fim": "2024-05-21",
        })
        self.assertContains(resposta, f'href="{reverse("chuvas:editar", args=[medicao.pk])}"')
        self.assertContains(resposta, 'class="btn btn-sm btn-outline-success"')
        self.assertContains(resposta, 'title="Editar medição"')

    @patch("apps.chuvas.views.timezone.localdate", return_value=date(2024, 5, 21))
    def test_painel_mostra_totais_filtro_e_grafico_do_periodo(self, _localdate):
        MedicaoChuva.objects.bulk_create([
            MedicaoChuva(propriedade=self.fazenda, data=date(2024, 5, 12), milimetros=5),
            MedicaoChuva(propriedade=self.fazenda, data=date(2024, 4, 30), milimetros=10),
            MedicaoChuva(propriedade=self.fazenda, data=date(2023, 12, 31), milimetros=15),
            MedicaoChuva(propriedade=self.outra_fazenda, data=date(2024, 5, 12), milimetros=120),
        ])

        resposta = self.client.get(self.painel, {"inicio": "2024-05-12", "fim": "2024-05-12"})
        self.assertTemplateUsed(resposta, "chuvas/painel.html")
        self.assertEqual(resposta.context["totais"], {"mes": Decimal("5"), "ano": Decimal("15")})
        self.assertNotIn("pagina", resposta.context)
        grafico = resposta.context["grafico_chuvas"]
        self.assertTrue(grafico["diario"])
        self.assertEqual(grafico["rotulos"], ["12/05/2024"])
        self.assertEqual(grafico["valores"], [5])
        self.assertContains(resposta, 'id="dadosGraficoChuvas"')
        self.assertContains(resposta, "Filtrar painel por período")

    def test_historico_filtra_periodo_e_respeita_propriedade(self):
        MedicaoChuva.objects.bulk_create([
            MedicaoChuva(propriedade=self.fazenda, data=date(2024, 5, 12), milimetros=5),
            MedicaoChuva(propriedade=self.fazenda, data=date(2024, 4, 30), milimetros=10),
            MedicaoChuva(propriedade=self.fazenda, data=date(2023, 12, 31), milimetros=15),
            MedicaoChuva(propriedade=self.outra_fazenda, data=date(2024, 5, 12), milimetros=120),
        ])

        resposta = self.client.get(self.historico, {"inicio": "2024-05-12", "fim": "2024-05-12"})
        self.assertTemplateUsed(resposta, "chuvas/historico.html")
        self.assertNotIn("grafico_chuvas", resposta.context)
        self.assertEqual([medicao.milimetros for medicao in resposta.context["pagina"]], [5])
        self.assertNotContains(resposta, 'id="dadosGraficoChuvas"')
        self.assertContains(resposta, "Filtrar histórico por período")

    def test_grafico_diario_cobre_todo_o_periodo_filtrado(self):
        MedicaoChuva.objects.bulk_create([
            MedicaoChuva(
                propriedade=self.fazenda,
                data=date(2024, 5, 1) + timedelta(days=dia),
                milimetros=Decimal("7.35"),
            )
            for dia in range(27)
        ])

        resposta = self.client.get(self.painel, {
            "inicio": "2024-05-01", "fim": "2024-05-31",
        })

        grafico = resposta.context["grafico_chuvas"]
        self.assertTrue(grafico["diario"])
        self.assertEqual(grafico["rotulos"][0], "01/05/2024")
        self.assertEqual(grafico["rotulos"][-1], "27/05/2024")
        self.assertEqual(grafico["valores"], [7.35] * 27)

    def test_historico_pagina_e_preserva_filtro(self):
        MedicaoChuva.objects.bulk_create([
            MedicaoChuva(
                propriedade=self.fazenda,
                data=date(2024, 5, 1) + timedelta(days=dia),
                milimetros=Decimal("7.35"),
            )
            for dia in range(27)
        ])

        resposta = self.client.get(self.historico, {
            "inicio": "2024-05-01", "fim": "2024-05-31", "page": 2,
        })

        self.assertEqual(resposta.context["pagina"].number, 2)
        self.assertEqual(len(resposta.context["pagina"]), 2)
        self.assertContains(resposta, 'href="?inicio=2024-05-01&amp;fim=2024-05-31&amp;page=1"')

    def test_grafico_mensal_soma_apenas_medicoes_dentro_das_datas_filtradas(self):
        MedicaoChuva.objects.bulk_create([
            MedicaoChuva(propriedade=self.fazenda, data=data, milimetros=volume)
            for data, volume in [
                (date(2024, 4, 30), 8),
                (date(2024, 5, 1), 12),
                (date(2024, 5, 2), Decimal("5.25")),
                (date(2024, 6, 1), 3),
                (date(2024, 6, 2), 6),
            ]
        ])

        resposta = self.client.get(self.painel, {"inicio": "2024-05-01", "fim": "2024-06-01"})

        grafico = resposta.context["grafico_chuvas"]
        self.assertFalse(grafico["diario"])
        self.assertEqual(grafico["rotulos"], ["05/2024", "06/2024"])
        self.assertEqual(grafico["valores"], [17.25, 3])

    @patch("apps.chuvas.views.timezone.localdate", return_value=date(2024, 5, 21))
    def test_filtro_padrao_do_inicio_do_mes_ate_hoje(self, _localdate):
        MedicaoChuva.objects.bulk_create([
            MedicaoChuva(propriedade=self.fazenda, data=data, milimetros=volume)
            for data, volume in [
                (date(2024, 4, 30), 9),
                (date(2024, 5, 1), 5),
                (date(2024, 5, 21), 10),
                (date(2024, 5, 22), 13),
            ]
        ])

        resposta = self.client.get(self.painel)
        filtro = resposta.context["filtro"]
        self.assertEqual(filtro["inicio"].value(), "2024-05-01")
        self.assertEqual(filtro["fim"].value(), "2024-05-21")
        grafico = resposta.context["grafico_chuvas"]
        self.assertTrue(grafico["diario"])
        self.assertEqual(grafico["rotulos"], ["01/05/2024", "21/05/2024"])
        self.assertEqual(grafico["valores"], [5, 10])

        resposta = self.client.get(self.historico)
        filtro = resposta.context["filtro"]
        self.assertEqual(filtro["inicio"].value(), "2024-05-01")
        self.assertEqual(filtro["fim"].value(), "2024-05-21")
        self.assertEqual(resposta.context["pagina"].paginator.count, 2)

        resposta = self.client.get(self.historico, {"inicio": "", "fim": ""})
        self.assertEqual(resposta.context["pagina"].paginator.count, 4)

    def test_grafico_sem_medicoes_e_com_filtro_invalido(self):
        resposta = self.client.get(self.painel, {"inicio": "2024-05-01"})
        self.assertContains(resposta, "Sem medições para o gráfico")
        self.assertNotContains(resposta, 'id="dadosGraficoChuvas"')

        resposta = self.client.get(self.painel, {"inicio": "2024-06-01", "fim": "2024-05-01"})
        self.assertIn("fim", resposta.context["filtro"].errors)
        self.assertIsNone(resposta.context["grafico_chuvas"])
        self.assertNotContains(resposta, 'id="dadosGraficoChuvas"')

    def test_edicao_exige_propriedade_ativa_e_permissao(self):
        medicao = MedicaoChuva.objects.create(
            propriedade=self.outra_fazenda, data=date(2024, 5, 21), milimetros=20,
        )
        dados = {"data": "2024-05-21", "milimetros": "30"}
        editar = reverse("chuvas:editar", args=[medicao.pk])
        self.assertEqual(self.client.post(editar, dados).status_code, 404)

        self.membro.papel = MembroCliente.Papel.CONSULTA
        self.membro.save(update_fields=["papel"])
        self.assertEqual(self.client.get(self.painel).status_code, 200)
        self.assertEqual(self.client.get(self.historico).status_code, 200)
        self.assertEqual(self.client.post(self.nova, dados).status_code, 403)

        medicao.refresh_from_db()
        self.assertEqual(medicao.milimetros, Decimal("20"))
