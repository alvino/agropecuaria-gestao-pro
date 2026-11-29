
from django.test import TestCase
from django.urls import reverse

from .models import Animal
from . import test_views


class AnimalInterfaceListaTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        test_views.AnimalViewsTests.setUpTestData.__func__(
            cls
        )

    def autenticar(
        self,
        usuario=None,
        propriedade=None,
    ):

        test_views.AnimalViewsTests.autenticar(
            self,
            usuario=usuario,
            propriedade=propriedade,
        )

    def listar(self, **filtros):

        return self.client.get(
            reverse("animais:lista"),
            filtros,
        )

    def test_template_listagem(self):

        self.autenticar()

        resposta = self.listar()

        self.assertEqual(
            resposta.status_code, 200
        )

        self.assertTemplateUsed(
            resposta,
            "animais/lista.html",
        )

    def test_css_animais(self):

        self.autenticar()

        resposta = self.listar()

        self.assertContains(
            resposta,
            "css/animais.css",
        )

    def test_indicadores(self):

        self.autenticar()

        resposta = self.listar()

        for titulo in (
            "Total cadastrado",
            "Animais ativos",
            "Machos ativos",
            "Fêmeas ativas",
            "Vendidos",
            "Mortos",
            "Transferidos",
            "Sem nascimento",
        ):

            self.assertContains(
                resposta, titulo
            )

    def test_filtros_principais(self):

        self.autenticar()

        resposta = self.listar()

        for campo in (
            "busca",
            "propriedade",
            "sexo",
            "raca",
            "categoria",
            "situacao",
        ):

            self.assertContains(
                resposta,
                f'name="{campo}"',
            )

    def test_filtros_avancados(self):

        self.autenticar()

        resposta = self.listar()

        for campo in (
            "origem",
            "idade_minima",
            "idade_maxima",
        ):

            self.assertContains(
                resposta,
                f'name="{campo}"',
            )

    def test_administrador_visualiza_cadastro(self):

        self.autenticar()

        resposta = self.listar()

        self.assertContains(
            resposta,
            reverse("animais:novo"),
        )

    def test_consulta_nao_visualiza_cadastro(self):

        self.autenticar(self.consulta)

        resposta = self.listar()

        self.assertNotContains(
            resposta,
            reverse("animais:novo"),
        )

    def test_consulta_nao_visualiza_edicao(self):

        self.autenticar(self.consulta)

        resposta = self.listar()

        self.assertNotContains(
            resposta,
            reverse(
                "animais:editar",
                args=[self.animal.pk],
            ),
        )

    def test_administrador_visualiza_edicao(self):

        self.autenticar()

        resposta = self.listar()

        self.assertContains(
            resposta,
            reverse(
                "animais:editar",
                args=[self.animal.pk],
            ),
        )

    def test_vendido_nao_visualiza_edicao(self):

        self.autenticar()

        resposta = self.listar(
            situacao="vendido"
        )

        self.assertNotContains(
            resposta,
            reverse(
                "animais:editar",
                args=[self.animal_vendido.pk],
            ),
        )

    def test_situacao_ativo(self):

        self.autenticar()

        resposta = self.listar()

        self.assertContains(
            resposta,
            "animal-status-ativo",
        )

    def test_situacao_vendido(self):

        self.autenticar()

        resposta = self.listar(
            situacao="vendido"
        )

        self.assertContains(
            resposta,
            "animal-status-vendido",
        )

    def test_lista_vazia(self):

        self.autenticar()

        resposta = self.listar(
            busca="INEXISTENTE123"
        )

        self.assertContains(
            resposta,
            "Nenhum animal encontrado",
        )

    def test_paginacao_preserva_ativos(self):

        self.autenticar()

        resposta = self.listar(page=1)

        self.assertNotIn(
            self.animal_vendido,
            list(resposta.context["animais"]),
        )

    def test_filtro_sexo_preserva_ativos(self):

        self.autenticar()

        resposta = self.listar(sexo="M")

        self.assertNotIn(
            self.animal_vendido,
            list(resposta.context["animais"]),
        )

    def test_todas_situacoes_explicitamente(self):

        self.autenticar()

        resposta = self.listar(situacao="")

        self.assertIn(
            self.animal_vendido,
            list(resposta.context["animais"]),
        )

    def test_paginacao_preserva_busca(self):

        self.autenticar()

        for numero in range(25):

            Animal.objects.create(
                propriedade=self.propriedade,
                identificacao=f"TESTE{numero:03}",
                sexo=Animal.Sexo.MACHO,
                raca="Nelore",
            )

        resposta = self.listar(
            busca="TESTE",
            situacao="ativo",
        )

        self.assertTrue(
            resposta.context["pagina"].has_next()
        )

        self.assertContains(
            resposta,
            "busca=TESTE",
        )

        self.assertContains(
            resposta,
            "situacao=ativo",
        )

        self.assertContains(
            resposta,
            "page=2",
        )

    def test_erro_filtro_idade(self):

        self.autenticar()

        resposta = self.listar(
            idade_minima=36,
            idade_maxima=12,
        )

        self.assertIn(
            "idade_maxima",
            resposta.context["form"].errors,
        )

    def test_alerta_sem_nascimento(self):

        self.autenticar()

        resposta = self.listar()

        self.assertContains(
            resposta,
            "sem data de nascimento",
        )

    def test_contexto_propriedade(self):

        self.autenticar(
            propriedade=self.propriedade,
        )

        resposta = self.listar()

        self.assertContains(
            resposta,
            self.propriedade.nome,
        )
