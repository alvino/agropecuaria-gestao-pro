
from django.contrib.auth import get_user_model

from django.test import TestCase, Client

from django.urls import reverse

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
    Propriedade,
    PermissaoPropriedade,
)

from apps.propriedades.contexto import (
    CHAVE_CLIENTE,
    CHAVE_PROPRIEDADE,
)

from .models import Animal, RacaBovina


class AnimalViewsTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        Usuario = get_user_model()

        cls.admin = Usuario.objects.create_user(
            username="admin_animais_views",
            email="admin_animais_views@example.com",
            password="Agro#Teste2026!",
        )

        cls.operador = Usuario.objects.create_user(
            username="operador_animais_views",
            email="operador_animais_views@example.com",
            password="Agro#Teste2026!",
        )

        cls.consulta = Usuario.objects.create_user(
            username="consulta_animais_views",
            email="consulta_animais_views@example.com",
            password="Agro#Teste2026!",
        )

        cls.sem_vinculo = Usuario.objects.create_user(
            username="sem_vinculo_animais_views",
            email="sem_vinculo_animais_views@example.com",
            password="Agro#Teste2026!",
        )

        cls.cliente = Cliente.objects.create(
            nome="Cliente Animais Views",
        )

        cls.cliente_externo = Cliente.objects.create(
            nome="Cliente Externo",
        )

        MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.admin,
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )

        MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.consulta,
            papel=MembroCliente.Papel.CONSULTA,
        )

        vinculo = MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.operador,
            papel=MembroCliente.Papel.OPERADOR,
            tipo_acesso=(
                MembroCliente.TipoAcesso.RESTRITO
            ),
        )

        cls.propriedade = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Bacuri",
            municipio="Alto Horizonte",
            estado="GO",
        )

        cls.restrita = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Restrita",
            municipio="Goiânia",
            estado="GO",
        )

        cls.externa = Propriedade.objects.create(
            cliente=cls.cliente_externo,
            nome="Fazenda Externa",
            municipio="Brasília",
            estado="DF",
        )

        PermissaoPropriedade.objects.create(
            membro=vinculo,
            propriedade=cls.propriedade,
        )

        RacaBovina.objects.create(
            cliente=cls.cliente,
            nome="Nelore",
        )

        cls.animal = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="000001",
            sexo=Animal.Sexo.FEMEA,
            raca="Nelore",
        )

        cls.animal_restrito = Animal.objects.create(
            propriedade=cls.restrita,
            identificacao="RES001",
            sexo=Animal.Sexo.MACHO,
            raca="Nelore",
        )

        cls.animal_externo = Animal.objects.create(
            propriedade=cls.externa,
            identificacao="EXT001",
            sexo=Animal.Sexo.FEMEA,
            raca="Nelore",
        )

        cls.animal_vendido = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="VEN001",
            sexo=Animal.Sexo.MACHO,
            raca="Nelore",
            situacao=Animal.Situacao.VENDIDO,
        )

    def autenticar(
        self,
        usuario=None,
        propriedade=None,
    ):

        self.client.force_login(
            usuario or self.admin
        )

        sessao = self.client.session

        sessao[CHAVE_CLIENTE] = (
            self.cliente.pk
        )

        if propriedade:

            sessao[CHAVE_PROPRIEDADE] = (
                propriedade.pk
            )

        else:

            sessao.pop(
                CHAVE_PROPRIEDADE,
                None,
            )

        sessao.save()

    def dados(self, **alteracoes):

        dados = {

            "propriedade": self.propriedade.pk,

            "identificacao": "000002",

            "brinco_visual": "",

            "brinco_eletronico": "",

            "numero_sisbov": "",

            "nome": "",

            "sexo": Animal.Sexo.FEMEA,

            "raca": "Nelore",

            "pelagem": "",

            "data_nascimento": "",

            "categoria_manual": "",

            "origem": Animal.Origem.NASCIMENTO,

            "data_entrada": "",

            "mae": "",

            "pai": "",

            "observacoes": "",

        }

        dados.update(alteracoes)

        return dados

    # ======================================
    # AUTENTICAÇÃO
    # ======================================

    def test_lista_exige_autenticacao(self):

        resposta = self.client.get(
            reverse("animais:lista")
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

    def test_usuario_sem_vinculo(self):

        self.autenticar(self.sem_vinculo)

        resposta = self.client.get(
            reverse("animais:lista")
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    # ======================================
    # LISTAGEM
    # ======================================

    def test_lista_carrega(self):

        self.autenticar()

        resposta = self.client.get(
            reverse("animais:lista")
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertTemplateUsed(
            resposta,
            "animais/lista.html",
        )

    def test_lista_ativos_por_padrao(self):

        self.autenticar()

        resposta = self.client.get(
            reverse("animais:lista")
        )

        animais = list(
            resposta.context["animais"]
        )

        self.assertIn(
            self.animal,
            animais,
        )

        self.assertNotIn(
            self.animal_vendido,
            animais,
        )

    def test_lista_isola_clientes(self):

        self.autenticar()

        resposta = self.client.get(
            reverse("animais:lista")
        )

        self.assertNotIn(
            self.animal_externo,
            list(resposta.context["animais"]),
        )

    def test_lista_operador_restrito(self):

        self.autenticar(self.operador)

        resposta = self.client.get(
            reverse("animais:lista")
        )

        self.assertEqual(
            list(resposta.context["animais"]),
            [self.animal],
        )

    def test_lista_propriedade_selecionada(self):

        self.autenticar(
            propriedade=self.propriedade,
        )

        resposta = self.client.get(
            reverse("animais:lista")
        )

        self.assertEqual(
            list(resposta.context["animais"]),
            [self.animal],
        )

    def test_lista_filtro_identificacao(self):

        self.autenticar()

        resposta = self.client.get(
            reverse("animais:lista"),
            {"busca": "000001"},
        )

        self.assertEqual(
            list(resposta.context["animais"]),
            [self.animal],
        )

    def test_lista_filtro_invalido(self):

        self.autenticar()

        resposta = self.client.get(
            reverse("animais:lista"),
            {"idade_minima": -1},
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertIn(
            "idade_minima",
            resposta.context["form"].errors,
        )

        self.assertEqual(
            len(resposta.context["animais"]),
            0,
        )

    def test_lista_filtro_externo(self):

        self.autenticar()

        resposta = self.client.get(
            reverse("animais:lista"),
            {"propriedade": self.externa.pk},
        )

        self.assertEqual(
            len(resposta.context["animais"]),
            0,
        )

    def test_lista_paginacao(self):

        self.autenticar()

        for numero in range(25):

            Animal.objects.create(
                propriedade=self.propriedade,
                identificacao=f"PAG{numero:03}",
                sexo=Animal.Sexo.MACHO,
                raca="Nelore",
            )

        resposta = self.client.get(
            reverse("animais:lista"),
            {"situacao": "ativo", "page": 1},
        )

        self.assertEqual(
            len(resposta.context["animais"]),
            20,
        )

        self.assertTrue(
            resposta.context["pagina"].has_next()
        )

    # ======================================
    # CADASTRO
    # ======================================

    def test_novo_animal_get(self):

        self.autenticar()

        resposta = self.client.get(
            reverse("animais:novo")
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertTemplateUsed(
            resposta,
            "animais/form.html",
        )

    def test_cadastrar_animal(self):

        self.autenticar()

        resposta = self.client.post(
            reverse("animais:novo"),
            self.dados(),
        )

        animal = Animal.objects.get(
            propriedade=self.propriedade,
            identificacao="000002",
        )

        self.assertRedirects(
            resposta,
            reverse(
                "animais:detalhe",
                args=[animal.pk],
            ),
        )

    def test_cadastro_invalido(self):

        self.autenticar()

        resposta = self.client.post(
            reverse("animais:novo"),
            self.dados(identificacao=""),
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertIn(
            "identificacao",
            resposta.context["form"].errors,
        )

    def test_cadastro_duplicado(self):

        self.autenticar()

        resposta = self.client.post(
            reverse("animais:novo"),
            self.dados(
                identificacao="000001",
            ),
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertTrue(
            resposta.context["form"].errors
        )

    def test_consulta_nao_cadastra(self):

        self.autenticar(self.consulta)

        resposta = self.client.post(
            reverse("animais:novo"),
            self.dados(),
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    def test_cadastro_propriedade_externa(self):

        self.autenticar()

        resposta = self.client.post(
            reverse("animais:novo"),
            self.dados(
                propriedade=self.externa.pk,
            ),
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertIn(
            "propriedade",
            resposta.context["form"].errors,
        )

    def test_operador_cadastra_autorizado(self):

        self.autenticar(self.operador)

        resposta = self.client.post(
            reverse("animais:novo"),
            self.dados(),
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

    def test_operador_nao_cadastra_restrito(self):

        self.autenticar(self.operador)

        resposta = self.client.post(
            reverse("animais:novo"),
            self.dados(
                propriedade=self.restrita.pk,
            ),
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertIn(
            "propriedade",
            resposta.context["form"].errors,
        )

    # ======================================
    # DETALHE
    # ======================================

    def test_detalhe_animal(self):

        self.autenticar()

        resposta = self.client.get(
            reverse(
                "animais:detalhe",
                args=[self.animal.pk],
            )
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertEqual(
            resposta.context["animal"],
            self.animal,
        )

    def test_detalhe_animal_externo(self):

        self.autenticar()

        resposta = self.client.get(
            reverse(
                "animais:detalhe",
                args=[self.animal_externo.pk],
            )
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_detalhe_animal_restrito(self):

        self.autenticar(self.operador)

        resposta = self.client.get(
            reverse(
                "animais:detalhe",
                args=[self.animal_restrito.pk],
            )
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    # ======================================
    # EDIÇÃO
    # ======================================

    def test_editar_animal_get(self):

        self.autenticar()

        resposta = self.client.get(
            reverse(
                "animais:editar",
                args=[self.animal.pk],
            )
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertTrue(
            resposta.context["editando"]
        )

    def test_editar_animal_post(self):

        self.autenticar()

        resposta = self.client.post(
            reverse(
                "animais:editar",
                args=[self.animal.pk],
            ),
            self.dados(
                identificacao="000001",
                nome="Estrela",
            ),
        )

        self.animal.refresh_from_db()

        self.assertEqual(
            self.animal.nome,
            "Estrela",
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

    def test_edicao_animal_externo(self):

        self.autenticar()

        resposta = self.client.get(
            reverse(
                "animais:editar",
                args=[self.animal_externo.pk],
            )
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_consulta_nao_edita(self):

        self.autenticar(self.consulta)

        resposta = self.client.get(
            reverse(
                "animais:editar",
                args=[self.animal.pk],
            )
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    def test_animal_vendido_nao_editavel(self):

        self.autenticar()

        resposta = self.client.get(
            reverse(
                "animais:editar",
                args=[self.animal_vendido.pk],
            )
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    def test_edicao_preserva_propriedade(self):

        self.autenticar()

        resposta = self.client.post(
            reverse(
                "animais:editar",
                args=[self.animal.pk],
            ),
            self.dados(
                identificacao="000001",
                propriedade=self.restrita.pk,
            ),
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.animal.refresh_from_db()

        self.assertEqual(
            self.animal.propriedade_id,
            self.propriedade.pk,
        )

    # ======================================
    # SEGURANÇA HTTP
    # ======================================

    def test_lista_nao_aceita_post(self):

        self.autenticar()

        resposta = self.client.post(
            reverse("animais:lista")
        )

        self.assertEqual(
            resposta.status_code,
            405,
        )

    def test_cadastro_exige_csrf(self):

        navegador = Client(
            enforce_csrf_checks=True,
        )

        navegador.force_login(self.admin)

        resposta = navegador.post(
            reverse("animais:novo"),
            self.dados(),
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    def test_edicao_exige_csrf(self):

        navegador = Client(
            enforce_csrf_checks=True,
        )

        navegador.force_login(self.admin)

        resposta = navegador.post(
            reverse(
                "animais:editar",
                args=[self.animal.pk],
            ),
            self.dados(),
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )
