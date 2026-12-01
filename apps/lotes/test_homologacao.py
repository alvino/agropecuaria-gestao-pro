from io import StringIO

from django.core.management import call_command, CommandError
from django.urls import reverse

from .models import Lote, MovimentacaoLote
from .test_views import BaseLoteViewTests
from .services import transferir_animal_lote
from .auditoria_services import auditar_lotes


class LoteHomologacaoTests(BaseLoteViewTests):
    def comando(self, **alteracoes):
        saida = StringIO()
        dados = dict(usuario_id=self.admin.pk, cliente_id=self.cliente.pk, stdout=saida)
        dados.update(alteracoes)
        call_command("auditar_lotes", **dados)
        return saida.getvalue()

    def test_01_comando_integridade(self):
        self.assertIn("Total de ocorrências: 0", self.comando())

    def test_02_comando_consulta_negada(self):
        with self.assertRaises(CommandError):
            self.comando(usuario_id=self.consulta.pk)

    def test_03_comando_cliente_externo(self):
        with self.assertRaises(CommandError):
            self.comando(cliente_id=self.cliente_externo.pk)

    def test_04_comando_propriedade_externa(self):
        with self.assertRaises(CommandError):
            self.comando(propriedade_id=self.externa.pk)

    def test_05_comando_detecta_inconsistencia(self):
        Lote.objects.filter(pk=self.lote_a.pk).update(ativo=False)
        self.assertIn("Total de ocorrências: 1", self.comando())
        with self.assertRaises(CommandError):
            self.comando(falhar_se_inconsistente=True)

    def test_06_comando_somente_leitura(self):
        antes = list(MovimentacaoLote.objects.order_by("pk").values())
        lotes = list(Lote.objects.order_by("pk").values())
        self.comando()
        self.assertEqual(antes, list(MovimentacaoLote.objects.order_by("pk").values()))
        self.assertEqual(lotes, list(Lote.objects.order_by("pk").values()))

    def test_07_transferencia_reflete_ficha_dashboard_historico(self):
        self.autenticar()
        transferir_animal_lote(animal_id=self.animal_vinculado.pk,
                                lote_destino_id=self.lote_b.pk, responsavel=self.admin)
        ficha = self.client.get(reverse("animais:detalhe", args=[self.animal_vinculado.pk]))
        self.assertEqual(ficha.status_code, 200)
        self.assertEqual(ficha.context["integracao_lotes"]["lote_atual"], self.lote_b)
        dashboard = self.client.get(reverse("dashboard"))
        self.assertEqual(dashboard.status_code, 200)
        self.assertEqual(dashboard.context["indicadores"]["resumo_lotes"]["animais_com_lote"], 1)
        historico = self.client.get(reverse("lotes:historico_animal", args=[self.animal_vinculado.pk]))
        self.assertEqual(historico.status_code, 200)
        self.assertEqual(len(historico.context["movimentacoes"]), 2)
        self.assertTrue(auditar_lotes(usuario=self.admin, cliente_id=self.cliente.pk)["integridade_ok"])

    def test_08_rotas_externas_bloqueadas(self):
        self.autenticar()
        for nome in ("detalhe", "historico", "editar"):
            with self.subTest(nome=nome):
                self.assertEqual(self.client.get(reverse(f"lotes:{nome}", args=[self.lote_externo.pk])).status_code, 404)

    def test_09_historico_animal_externo_bloqueado(self):
        self.autenticar()
        self.assertEqual(self.client.get(reverse("lotes:historico_animal", args=[self.animal_externo.pk])).status_code, 404)

    def test_10_auditoria_nao_permite_post(self):
        self.autenticar()
        self.assertEqual(self.client.post(reverse("lotes:auditoria")).status_code, 405)
