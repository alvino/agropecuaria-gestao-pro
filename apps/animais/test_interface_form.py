
from django.test import TestCase
from django.urls import reverse

from .models import Animal
from . import test_views


class AnimalInterfaceFormTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        test_views.AnimalViewsTests.setUpTestData.__func__(
            cls
        )

    def autenticar(self, usuario=None, propriedade=None):

        test_views.AnimalViewsTests.autenticar(
            self,
            usuario=usuario,
            propriedade=propriedade,
        )

    def dados(self, **alteracoes):

        return test_views.AnimalViewsTests.dados(
            self,
            **alteracoes,
        )

    def novo(self):

        return self.client.get(
            reverse("animais:novo")
        )

    def editar(self, animal=None):

        animal = animal or self.animal

        return self.client.get(
            reverse(
                "animais:editar",
                args=[animal.pk],
            )
        )

    def test_template_formulario(self):

        self.autenticar()

        resposta = self.novo()

        self.assertEqual(resposta.status_code, 200)

        self.assertTemplateUsed(
            resposta,
            "animais/form.html",
        )

    def test_css_formulario(self):

        self.autenticar()

        self.assertContains(
            self.novo(),
            "css/animais.css",
        )

    def test_javascript_formulario(self):

        self.autenticar()

        self.assertContains(
            self.novo(),
            "js/animais-form.js",
        )

    def test_secoes_formulario(self):

        self.autenticar()

        resposta = self.novo()

        for secao in (

            "secaoIdentificacao",

            "secaoRastreabilidade",

            "secaoCaracteristicas",

            "secaoEntrada",

            "secaoGenealogia",

            "secaoObservacoes",

        ):

            self.assertContains(
                resposta,
                f'id="{secao}"',
            )

    def test_campos_identificacao(self):

        self.autenticar()

        resposta = self.novo()

        for campo in (

            "propriedade",

            "identificacao",

            "nome",

            "brinco_visual",

            "brinco_eletronico",

            "numero_sisbov",

        ):

            self.assertContains(
                resposta,
                f'name="{campo}"',
            )

    def test_campos_caracteristicas(self):

        self.autenticar()

        resposta = self.novo()

        for campo in (

            "sexo",

            "raca",

            "pelagem",

            "data_nascimento",

            "categoria_manual",

        ):

            self.assertContains(
                resposta,
                f'name="{campo}"',
            )

    def test_campos_entrada(self):

        self.autenticar()

        resposta = self.novo()

        for campo in (

            "origem",

            "data_entrada",

        ):

            self.assertContains(
                resposta,
                f'name="{campo}"',
            )

    def test_campos_genealogia(self):

        self.autenticar()

        resposta = self.novo()

        self.assertContains(
            resposta,
            'name="mae"',
        )

        self.assertContains(
            resposta,
            'name="pai"',
        )

    def test_campo_observacoes(self):

        self.autenticar()

        self.assertContains(
            self.novo(),
            'name="observacoes"',
        )

    def test_previa_classificacao(self):

        self.autenticar()

        resposta = self.novo()

        for elemento in (

            "previaIdade",

            "previaCategoria",

            "previaOrigemCategoria",

        ):

            self.assertContains(
                resposta,
                f'id="{elemento}"',
            )

    def test_botao_cadastrar(self):

        self.autenticar()

        self.assertContains(
            self.novo(),
            "Cadastrar animal",
        )

    def test_botao_salvar_edicao(self):

        self.autenticar()

        self.assertContains(
            self.editar(),
            "Salvar alterações",
        )

    def test_propriedade_bloqueada_edicao(self):

        self.autenticar()

        resposta = self.editar()

        self.assertTrue(

            resposta.context["form"]
            .fields["propriedade"]
            .disabled

        )

    def test_situacao_nao_editavel(self):

        self.autenticar()

        resposta = self.editar()

        self.assertNotIn(
            "situacao",
            resposta.context["form"].fields,
        )

    def test_formulario_possui_csrf(self):

        self.autenticar()

        self.assertContains(
            self.novo(),
            'name="csrfmiddlewaretoken"',
        )

    def test_exibicao_erro_identificacao(self):

        self.autenticar()

        resposta = self.client.post(
            reverse("animais:novo"),
            self.dados(identificacao=""),
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertContains(
            resposta,
            "animal-form-erro",
        )

        self.assertIn(
            "identificacao",
            resposta.context["form"].errors,
        )

    def test_preservar_dados_apos_erro(self):

        self.autenticar()

        resposta = self.client.post(
            reverse("animais:novo"),
            self.dados(
                identificacao="",
                nome="Estrela",
            ),
        )

        self.assertEqual(
            resposta.context["form"]["nome"].value(),
            "Estrela",
        )

    def test_consulta_nao_acessa_cadastro(self):

        self.autenticar(self.consulta)

        self.assertEqual(
            self.novo().status_code,
            403,
        )

    def test_consulta_nao_acessa_edicao(self):

        self.autenticar(self.consulta)

        self.assertEqual(
            self.editar().status_code,
            403,
        )

    def test_genealogia_protegida(self):

        mae = Animal.objects.create(
            propriedade=self.restrita,
            identificacao="MAE-PROTEGIDA",
            sexo=Animal.Sexo.FEMEA,
            raca="Nelore",
        )

        self.animal.mae = mae

        self.animal.save()

        self.autenticar(self.operador)

        resposta = self.editar()

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertNotIn(
            "mae",
            resposta.context["form"].fields,
        )

        self.assertContains(
            resposta,
            "Vínculo preservado",
        )

        self.assertNotContains(
            resposta,
            "MAE-PROTEGIDA",
        )
