
from django.test import Client as TestClient

from .test_views import BaseLoteViewTests

from .models import Lote

from .services import obter_lote_atual


class LotePermissionsTests(BaseLoteViewTests):

    # ======================================
    # AUTENTICAÇÃO
    # ======================================

    def test_01_lista_exige_login(self):

        resposta = self.client.get(
            self.url("lista")
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

    def test_02_detalhe_exige_login(self):

        resposta = self.client.get(
            self.url(
                "detalhe",
                self.lote_a,
            )
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

    def test_03_usuario_sem_cliente(self):

        self.autenticar(
            self.sem_acesso
        )

        resposta = self.client.get(
            self.url("lista")
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    # ======================================
    # PERFIL CONSULTA
    # ======================================

    def test_04_consulta_pode_listar(self):

        self.autenticar(
            self.consulta
        )

        resposta = self.client.get(
            self.url("lista")
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

    def test_05_consulta_nao_cadastra(self):

        self.autenticar(
            self.consulta
        )

        resposta = self.client.post(
            self.url("novo"),
            self.dados_lote(),
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    def test_06_consulta_nao_edita(self):

        self.autenticar(
            self.consulta
        )

        resposta = self.client.post(
            self.url(
                "editar",
                self.lote_a,
            ),
            self.dados_lote(),
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    def test_07_consulta_nao_adiciona_animal(self):

        self.autenticar(
            self.consulta
        )

        resposta = self.client.post(
            self.url(
                "entrada",
                self.lote_a,
            ),
            self.dados_movimentacao(),
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

        self.assertIsNone(
            obter_lote_atual(self.animal.pk)
        )

    def test_08_consulta_nao_transfere(self):

        self.autenticar(
            self.consulta
        )

        resposta = self.client.post(

            self.url(
                "transferencia",
                self.lote_a,
            ),

            self.dados_movimentacao(
                animal=self.animal_vinculado.pk,
                lote_destino=self.lote_b.pk,
            ),

        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    # ======================================
    # ISOLAMENTO ENTRE CLIENTES
    # ======================================

    def test_09_lista_nao_exibe_cliente_externo(self):

        self.autenticar()

        resposta = self.client.get(
            self.url("lista")
        )

        self.assertNotContains(
            resposta,
            "Lote Externo",
        )

    def test_10_detalhe_lote_externo(self):

        self.autenticar()

        resposta = self.client.get(
            self.url(
                "detalhe",
                self.lote_externo,
            )
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_11_editar_lote_externo(self):

        self.autenticar()

        resposta = self.client.post(

            self.url(
                "editar",
                self.lote_externo,
            ),

            self.dados_lote(),

        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_12_cadastro_propriedade_externa(self):

        self.autenticar()

        resposta = self.client.post(

            self.url("novo"),

            self.dados_lote(
                propriedade=self.externa.pk,
            ),

        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertFalse(
            Lote.objects.filter(
                propriedade=self.externa,
                nome="Novo Lote",
            ).exists()
        )

    # ======================================
    # ACESSO RESTRITO
    # ======================================

    def test_13_operador_lista_restrita(self):

        self.autenticar(
            self.operador
        )

        resposta = self.client.get(
            self.url("lista")
        )

        self.assertNotContains(
            resposta,
            "Lote Restrito",
        )

    def test_14_operador_detalhe_restrito(self):

        self.autenticar(
            self.operador
        )

        resposta = self.client.get(
            self.url(
                "detalhe",
                self.lote_restrito,
            )
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_15_operador_nao_inativa(self):

        self.autenticar(
            self.operador
        )

        resposta = self.client.post(
            self.url(
                "inativar",
                self.lote_b,
            )
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

        self.lote_b.refresh_from_db()

        self.assertTrue(
            self.lote_b.ativo
        )

    def test_16_contexto_propriedade(self):

        self.autenticar(
            propriedade=self.propriedade,
        )

        resposta = self.client.get(
            self.url(
                "detalhe",
                self.lote_restrito,
            )
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    # ======================================
    # MÉTODOS HTTP
    # ======================================

    def test_17_inativacao_somente_post(self):

        self.autenticar()

        resposta = self.client.get(
            self.url(
                "inativar",
                self.lote_b,
            )
        )

        self.assertEqual(
            resposta.status_code,
            405,
        )

    def test_18_reativacao_somente_post(self):

        self.autenticar()

        resposta = self.client.get(
            self.url(
                "reativar",
                self.lote_inativo,
            )
        )

        self.assertEqual(
            resposta.status_code,
            405,
        )

    # ======================================
    # PROTEÇÃO CSRF
    # ======================================

    def test_19_post_sem_csrf(self):

        cliente_http = TestClient(
            enforce_csrf_checks=True,
        )

        cliente_http.force_login(
            self.admin
        )

        resposta = cliente_http.post(
            self.url(
                "inativar",
                self.lote_b,
            )
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

        self.lote_b.refresh_from_db()

        self.assertTrue(
            self.lote_b.ativo
        )

    # ======================================
    # INTEGRIDADE DA TRANSFERÊNCIA
    # ======================================

    def test_20_destino_cliente_externo(self):

        self.autenticar()

        resposta = self.client.post(

            self.url(
                "transferencia",
                self.lote_a,
            ),

            self.dados_movimentacao(
                animal=self.animal_vinculado.pk,
                lote_destino=self.lote_externo.pk,
            ),

        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertEqual(
            obter_lote_atual(
                self.animal_vinculado.pk
            ),
            self.lote_a,
        )
