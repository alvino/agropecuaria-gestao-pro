
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import TestCase

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
    Propriedade,
)
from apps.animais.models import Animal

from .models import Pesagem
from .selectors import (
    obter_historico_pesagens,
    obter_resumo_evolucao,
)
from django.core.exceptions import ValidationError

from .models import FaixaUnidadeAnimal

from .configuracao_services import (
    criar_faixas_padrao,
    obter_faixa_unidade_animal,
)

Usuario = get_user_model()


class HistoricoPesagensTests(TestCase):

    def setUp(self):
        self.usuario = Usuario.objects.create_user(
            username="teste",
            email="teste@exemplo.com",
            password="senha_teste_123",
        )

        self.cliente = Cliente.objects.create(
            nome="Cliente Teste"
        )

        MembroCliente.objects.create(
            cliente=self.cliente,
            usuario=self.usuario,
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )

        self.propriedade = Propriedade.objects.create(
            cliente=self.cliente,
            nome="Fazenda Teste",
            municipio="Goiânia",
            estado="GO",
        )

        self.animal = Animal.objects.create(
            propriedade=self.propriedade,
            identificacao="001",
            sexo="M",
            data_nascimento=date(2024, 1, 1),
        )

        Pesagem.objects.create(
            animal=self.animal,
            propriedade=self.propriedade,
            data=date(2026, 1, 1),
            peso_kg=Decimal("300.00"),
            responsavel=self.usuario,
        )

        Pesagem.objects.create(
            animal=self.animal,
            propriedade=self.propriedade,
            data=date(2026, 2, 1),
            peso_kg=Decimal("330.00"),
            responsavel=self.usuario,
        )

    def test_historico_retorna_pesagens(self):
        historico = obter_historico_pesagens(
            self.usuario,
            self.animal.pk,
        )

        self.assertEqual(historico.count(), 2)

    def test_calcula_evolucao_e_gmd(self):
        resumo = obter_resumo_evolucao(
            self.usuario,
            self.animal.pk,
        )

        self.assertEqual(
            resumo["variacao_kg"],
            Decimal("30.00"),
        )

        self.assertEqual(resumo["dias"], 31)

        self.assertEqual(
            resumo["gmd"],
            Decimal("0.968"),
        )

    def test_impede_acesso_de_outro_usuario(self):
        outro_usuario = Usuario.objects.create_user(
            username="outro",
            email="outro@exemplo.com",
            password="senha_teste_123",
        )

        with self.assertRaises(PermissionDenied):
            obter_historico_pesagens(
                outro_usuario,
                self.animal.pk,
            )


    def test_nao_permite_peso_zero(self):
        pesagem = Pesagem(
            animal=self.animal,
            propriedade=self.propriedade,
            data=date(2026, 3, 1),
            peso_kg=Decimal("0"),
            responsavel=self.usuario,
        )

        from django.core.exceptions import ValidationError

        with self.assertRaises(ValidationError):
            pesagem.full_clean()

    def test_nao_permite_pesagem_futura(self):
        from datetime import timedelta
        from django.utils import timezone
        from django.core.exceptions import ValidationError

        pesagem = Pesagem(
            animal=self.animal,
            propriedade=self.propriedade,
            data=timezone.localdate() + timedelta(days=1),
            peso_kg=Decimal("350"),
            responsavel=self.usuario,
        )

        with self.assertRaises(ValidationError):
            pesagem.full_clean()

    def test_nao_permite_animal_de_outra_propriedade(self):
        outra_propriedade = Propriedade.objects.create(
            cliente=self.cliente,
            nome="Outra Fazenda",
            municipio="Anápolis",
            estado="GO",
        )

        pesagem = Pesagem(
            animal=self.animal,
            propriedade=outra_propriedade,
            data=date(2026, 3, 1),
            peso_kg=Decimal("350"),
            responsavel=self.usuario,
        )

        from django.core.exceptions import ValidationError

        with self.assertRaises(ValidationError):
            pesagem.full_clean()


from django.urls import reverse


class PainelPesagensTests(TestCase):

    def setUp(self):
        self.usuario = Usuario.objects.create_user(
            username="usuario_painel",
            password="senha123"
        )

        self.cliente = Cliente.objects.create(nome="Fazenda Teste")

        MembroCliente.objects.create(
            usuario=self.usuario,
            cliente=self.cliente,
            papel="administrador",
            ativo=True,
        )

        self.propriedade = Propriedade.objects.create(
            cliente=self.cliente,
            nome="Fazenda Principal",
        )

        self.client.force_login(self.usuario)

    def test_painel_exige_autenticacao(self):
        self.client.logout()

        resposta = self.client.get(
            reverse("pesagens:painel")
        )

        self.assertIn(resposta.status_code, [302, 401])

    def test_painel_carrega_para_usuario_autorizado(self):
        resposta = self.client.get(
            reverse("pesagens:painel")
        )

        self.assertEqual(resposta.status_code, 200)

    def test_painel_usa_padrao_visual_do_modulo(self):
        resposta = self.client.get(
            reverse("pesagens:painel")
        )

        self.assertTemplateUsed(resposta, "pesagens/painel.html")
        self.assertContains(
            resposta,
            'class="pagina-modulo modulo-pesagens agro-operacional"',
        )
        self.assertContains(resposta, 'class="pagina-cabecalho"')
        self.assertContains(resposta, 'class="card agro-filtros mb-4"')
        self.assertContains(resposta, "Pesquisar")
        self.assertContains(resposta, "Limpar filtros")
        self.assertContains(
            resposta,
            f'href="{reverse("pesagens:lista")}"',
        )
        self.assertContains(
            resposta,
            f'href="{reverse("pesagens:nova")}"',
        )


class CriacaoPesagensTests(TestCase):

    def setUp(self):
        self.usuario = Usuario.objects.create_user(
            username="usuario_criacao_pesagem",
            email="usuario_criacao_pesagem@exemplo.com",
            password="senha123",
        )

        self.cliente = Cliente.objects.create(
            nome="Cliente Teste",
        )

        MembroCliente.objects.create(
            usuario=self.usuario,
            cliente=self.cliente,
            papel=MembroCliente.Papel.ADMINISTRADOR,
            ativo=True,
        )

        self.propriedade = Propriedade.objects.create(
            cliente=self.cliente,
            nome="Fazenda Teste",
            municipio="Goiânia",
            estado="GO",
        )

        self.animal = Animal.objects.create(
            propriedade=self.propriedade,
            identificacao="001",
            sexo="M",
            data_nascimento=date(2024, 1, 1),
        )

        self.client.force_login(self.usuario)

    def test_carrega_formulario_nova_pesagem(self):
        resposta = self.client.get(
            reverse("pesagens:nova")
        )

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, self.animal.identificacao)

    def test_formulario_usa_padrao_visual_do_modulo(self):
        resposta = self.client.get(
            reverse("pesagens:nova")
        )

        self.assertTemplateUsed(resposta, "pesagens/form.html")
        self.assertContains(
            resposta,
            'class="pagina-modulo modulo-pesagens agro-operacional"',
        )
        self.assertContains(resposta, 'class="form-label"')
        self.assertContains(resposta, "Registrar pesagem")
        self.assertContains(resposta, "Cancelar")
        self.assertContains(resposta, "bi-floppy")

    def test_registra_nova_pesagem(self):
        resposta = self.client.post(
            reverse("pesagens:nova"),
            {
                "animal": self.animal.pk,
                "data": "2026-01-01",
                "peso_kg": "350.00",
                "observacoes": "Pesagem de controle",
            },
        )

        self.assertRedirects(
            resposta,
            reverse("pesagens:lista"),
        )

        pesagem = Pesagem.objects.get()

        self.assertEqual(pesagem.animal, self.animal)
        self.assertEqual(pesagem.propriedade, self.propriedade)
        self.assertEqual(pesagem.responsavel, self.usuario)
        self.assertEqual(pesagem.peso_kg, Decimal("350.00"))

    def test_rejeita_animal_de_propriedade_nao_autorizada(self):
        outro_cliente = Cliente.objects.create(
            nome="Outro Cliente",
        )
        outra_propriedade = Propriedade.objects.create(
            cliente=outro_cliente,
            nome="Fazenda Externa",
            municipio="Goiânia",
            estado="GO",
        )
        animal_externo = Animal.objects.create(
            propriedade=outra_propriedade,
            identificacao="002",
            sexo="F",
            data_nascimento=date(2024, 1, 1),
        )

        resposta = self.client.post(
            reverse("pesagens:nova"),
            {
                "animal": animal_externo.pk,
                "data": "2026-01-01",
                "peso_kg": "300.00",
            },
        )

        self.assertEqual(resposta.status_code, 200)
        self.assertFalse(Pesagem.objects.exists())


class EdicaoExclusaoPesagensTests(TestCase):

    def setUp(self):
        self.usuario = Usuario.objects.create_user(
            username="usuario_edicao",
            email="usuario_edicao@exemplo.com",
            password="senha123",
        )

        self.cliente = Cliente.objects.create(
            nome="Cliente Teste",
        )

        MembroCliente.objects.create(
            usuario=self.usuario,
            cliente=self.cliente,
            papel=MembroCliente.Papel.ADMINISTRADOR,
            ativo=True,
        )

        self.propriedade = Propriedade.objects.create(
            cliente=self.cliente,
            nome="Fazenda Teste",
            municipio="Goiânia",
            estado="GO",
        )

        self.animal = Animal.objects.create(
            propriedade=self.propriedade,
            identificacao="001",
            sexo="M",
            data_nascimento=date(2024, 1, 1),
        )

        self.pesagem = Pesagem.objects.create(
            animal=self.animal,
            propriedade=self.propriedade,
            data=date(2026, 1, 1),
            peso_kg=Decimal("300.00"),
            responsavel=self.usuario,
        )

        self.client.force_login(self.usuario)

    def test_carrega_formulario_edicao(self):
        resposta = self.client.get(
            reverse(
                "pesagens:editar",
                args=[self.pesagem.pk],
            )
        )

        self.assertEqual(resposta.status_code, 200)

    def test_lista_usa_padrao_visual_e_acoes_por_linha(self):
        resposta = self.client.get(
            reverse("pesagens:lista")
        )

        self.assertTemplateUsed(resposta, "pesagens/lista.html")
        self.assertContains(
            resposta,
            'class="pagina-modulo modulo-pesagens agro-operacional"',
        )
        self.assertContains(resposta, 'class="table-responsive"')
        self.assertContains(
            resposta,
            f'href="{reverse("pesagens:historico", args=[self.animal.pk])}"',
        )
        self.assertContains(
            resposta,
            f'href="{reverse("pesagens:editar", args=[self.pesagem.pk])}"',
        )
        self.assertContains(
            resposta,
            f'href="{reverse("pesagens:excluir", args=[self.pesagem.pk])}"',
        )
        self.assertContains(
            resposta,
            'class="btn btn-sm btn-outline-success"',
        )
        self.assertContains(
            resposta,
            'class="btn btn-sm btn-outline-danger"',
        )

    def test_lista_oculta_acoes_sem_permissao(self):
        usuario_consulta = Usuario.objects.create_user(
            username="usuario_consulta_pesagem",
            email="usuario_consulta_pesagem@exemplo.com",
            password="senha123",
        )
        MembroCliente.objects.create(
            usuario=usuario_consulta,
            cliente=self.cliente,
            papel=MembroCliente.Papel.CONSULTA,
            ativo=True,
        )
        self.client.force_login(usuario_consulta)

        resposta = self.client.get(
            reverse("pesagens:lista")
        )

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(
            resposta,
            f'href="{reverse("pesagens:historico", args=[self.animal.pk])}"',
        )
        self.assertNotContains(
            resposta,
            f'href="{reverse("pesagens:nova")}"',
        )
        self.assertNotContains(
            resposta,
            f'href="{reverse("pesagens:editar", args=[self.pesagem.pk])}"',
        )
        self.assertNotContains(
            resposta,
            f'href="{reverse("pesagens:excluir", args=[self.pesagem.pk])}"',
        )

    def test_confirmacao_exclusao_usa_padrao_visual(self):
        resposta = self.client.get(
            reverse(
                "pesagens:excluir",
                args=[self.pesagem.pk],
            )
        )

        self.assertTemplateUsed(
            resposta,
            "pesagens/confirmar_exclusao.html",
        )
        self.assertContains(
            resposta,
            'class="pagina-modulo modulo-pesagens agro-operacional"',
        )
        self.assertContains(resposta, "Confirmar exclusão")
        self.assertContains(resposta, "btn-outline-secondary")
        self.assertContains(resposta, "btn-danger")

    def test_editar_pesagem(self):
        resposta = self.client.post(
            reverse(
                "pesagens:editar",
                args=[self.pesagem.pk],
            ),
            {
                "animal": self.animal.pk,
                "propriedade": self.propriedade.pk,
                "data": "2026-01-01",
                "peso_kg": "350.00",
            },
        )

        self.assertRedirects(
            resposta,
            reverse("pesagens:lista"),
        )

        self.pesagem.refresh_from_db()

        self.assertEqual(
            self.pesagem.peso_kg,
            Decimal("350.00"),
        )

        self.assertEqual(
            self.pesagem.responsavel,
            self.usuario,
        )

    def test_carrega_confirmacao_exclusao(self):
        resposta = self.client.get(
            reverse(
                "pesagens:excluir",
                args=[self.pesagem.pk],
            )
        )

        self.assertEqual(resposta.status_code, 200)

        self.assertTrue(
            Pesagem.objects.filter(
                pk=self.pesagem.pk
            ).exists()
        )

    def test_excluir_pesagem(self):
        resposta = self.client.post(
            reverse(
                "pesagens:excluir",
                args=[self.pesagem.pk],
            )
        )

        self.assertRedirects(
            resposta,
            reverse("pesagens:lista"),
        )

        self.assertFalse(
            Pesagem.objects.filter(
                pk=self.pesagem.pk
            ).exists()
        )

    def test_impede_exclusao_sem_permissao(self):
        outro_usuario = Usuario.objects.create_user(
            username="usuario_externo",
            email="usuario_externo@exemplo.com",
            password="senha123",
        )

        self.client.force_login(outro_usuario)

        resposta = self.client.post(
            reverse(
                "pesagens:excluir",
                args=[self.pesagem.pk],
            )
        )

        self.assertEqual(resposta.status_code, 403)

        self.assertTrue(
            Pesagem.objects.filter(
                pk=self.pesagem.pk
            ).exists()
        )


from datetime import timedelta

from django.utils import timezone

from .peso_services import (
    calcular_idade_meses,
    calcular_unidade_animal,
    obter_peso_estimado,
    obter_peso_atual,
)

class PesoAtualUnidadeAnimalTests(TestCase):

    def setUp(self):
        self.usuario = Usuario.objects.create_user(
            username="usuario_peso_ua",
            email="usuario_peso_ua@exemplo.com",
            password="senha123",
        )

        self.cliente = Cliente.objects.create(
            nome="Cliente Teste UA",
        )

        self.propriedade = Propriedade.objects.create(
            cliente=self.cliente,
            nome="Fazenda Teste UA",
            municipio="Goiânia",
            estado="GO",
        )

        self.animal = Animal.objects.create(
            propriedade=self.propriedade,
            identificacao="UA001",
            sexo="M",
            data_nascimento=date(2024, 1, 1),
        )

        self.data_referencia = date(2025, 7, 1)

    def test_calcular_idade_meses(self):
        idade = calcular_idade_meses(
            self.animal.data_nascimento,
            self.data_referencia,
        )

        self.assertEqual(idade, 18)

    def test_calcular_unidade_animal(self):
        resultado = calcular_unidade_animal(
            Decimal("450.00")
        )

        self.assertEqual(
            resultado,
            Decimal("1.000"),
        )

    def test_calcular_ua_fracionada(self):
        resultado = calcular_unidade_animal(
            Decimal("225.00")
        )

        self.assertEqual(
            resultado,
            Decimal("0.500"),
        )

    def test_peso_estimado_macho(self):
        peso = obter_peso_estimado(
            self.animal,
            self.data_referencia,
        )

        self.assertEqual(
            peso,
            Decimal("337.50"),
        )

    def test_peso_estimado_femea(self):
        self.animal.sexo = "F"

        peso = obter_peso_estimado(
            self.animal,
            self.data_referencia,
        )

        self.assertEqual(
            peso,
            Decimal("315.00"),
        )

    def test_utiliza_peso_estimado_sem_pesagem(self):
        resultado = obter_peso_atual(
            self.animal,
            self.data_referencia,
        )

        self.assertEqual(
            resultado["origem"],
            "ESTIMADO",
        )

        self.assertEqual(
            resultado["peso_kg"],
            Decimal("337.50"),
        )

    def test_prioriza_peso_real(self):
        Pesagem.objects.create(
            animal=self.animal,
            propriedade=self.propriedade,
            data=date(2025, 6, 1),
            peso_kg=Decimal("380.00"),
            responsavel=self.usuario,
        )

        resultado = obter_peso_atual(
            self.animal,
            self.data_referencia,
        )

        self.assertEqual(
            resultado["origem"],
            "REAL",
        )

        self.assertEqual(
            resultado["peso_kg"],
            Decimal("380.00"),
        )

        self.assertEqual(
            resultado["ua"],
            Decimal("0.844"),
        )

    def test_utiliza_ultima_pesagem(self):
        for data, peso in (
            (date(2025, 5, 1), "300.00"),
            (date(2025, 6, 1), "350.00"),
        ):
            Pesagem.objects.create(
                animal=self.animal,
                propriedade=self.propriedade,
                data=data,
                peso_kg=Decimal(peso),
                responsavel=self.usuario,
            )

        resultado = obter_peso_atual(
            self.animal,
            self.data_referencia,
        )

        self.assertEqual(
            resultado["peso_kg"],
            Decimal("350.00"),
        )

    def test_recalcula_peso_apos_edicao(self):
        pesagem = Pesagem.objects.create(
            animal=self.animal,
            propriedade=self.propriedade,
            data=date(2025, 6, 1),
            peso_kg=Decimal("300.00"),
            responsavel=self.usuario,
        )

        pesagem.peso_kg = Decimal("400.00")
        pesagem.save()

        resultado = obter_peso_atual(
            self.animal,
            self.data_referencia,
        )

        self.assertEqual(
            resultado["peso_kg"],
            Decimal("400.00"),
        )

    def test_retorna_estimado_apos_exclusao(self):
        pesagem = Pesagem.objects.create(
            animal=self.animal,
            propriedade=self.propriedade,
            data=date(2025, 6, 1),
            peso_kg=Decimal("380.00"),
            responsavel=self.usuario,
        )

        pesagem.delete()

        resultado = obter_peso_atual(
            self.animal,
            self.data_referencia,
        )

        self.assertEqual(
            resultado["origem"],
            "ESTIMADO",
        )

        self.assertEqual(
            resultado["peso_kg"],
            Decimal("337.50"),
        )

    def test_sem_data_nascimento(self):
        self.animal.data_nascimento = None

        resultado = obter_peso_atual(self.animal)

        self.assertEqual(
            resultado["origem"],
            "INDISPONIVEL",
        )

        self.assertIsNone(resultado["peso_kg"])
        self.assertIsNone(resultado["ua"])

    def test_ignora_pesagem_posterior_a_referencia(self):
        Pesagem.objects.create(
            animal=self.animal,
            propriedade=self.propriedade,
            data=date(2025, 8, 1),
            peso_kg=Decimal("400.00"),
            responsavel=self.usuario,
        )

        resultado = obter_peso_atual(
            self.animal,
            self.data_referencia,
        )

        self.assertEqual(
            resultado["origem"],
            "ESTIMADO",
        )


class ConfiguracaoUnidadeAnimalTests(TestCase):

    def setUp(self):

        self.cliente = Cliente.objects.create(
            nome="Cliente Configuração UA",
        )

        self.propriedade = Propriedade.objects.create(
            cliente=self.cliente,
            nome="Fazenda Configuração UA",
            municipio="Goiânia",
            estado="GO",
        )

        self.animal = Animal.objects.create(
            propriedade=self.propriedade,
            identificacao="CFG001",
            sexo="M",
            data_nascimento=date(2024, 1, 1),
        )

        self.data_referencia = date(2025, 7, 1)

    def criar_faixa(self, **kwargs):

        dados = {
            "cliente": self.cliente,
            "idade_minima": 13,
            "idade_maxima": 24,
            "ua_macho": Decimal("0.800"),
            "ua_femea": Decimal("0.750"),
            "ativo": True,
        }

        dados.update(kwargs)

        return FaixaUnidadeAnimal.objects.create(
            **dados
        )

    def test_criar_faixas_padrao(self):

        quantidade = criar_faixas_padrao(
            self.cliente
        )

        self.assertEqual(quantidade, 5)

        self.assertEqual(
            FaixaUnidadeAnimal.objects.filter(
                cliente=self.cliente
            ).count(),
            5,
        )

    def test_nao_duplica_faixas_padrao(self):

        criar_faixas_padrao(self.cliente)

        quantidade = criar_faixas_padrao(
            self.cliente
        )

        self.assertEqual(quantidade, 0)

    def test_peso_estimado_personalizado(self):

        self.criar_faixa()

        resultado = obter_peso_atual(
            self.animal,
            self.data_referencia,
        )

        self.assertEqual(
            resultado["peso_kg"],
            Decimal("360.00"),
        )

        self.assertEqual(
            resultado["ua"],
            Decimal("0.800"),
        )

        self.assertEqual(
            resultado["origem"],
            "ESTIMADO",
        )

    def test_utiliza_tabela_padrao_sem_configuracao(self):

        resultado = obter_peso_atual(
            self.animal,
            self.data_referencia,
        )

        self.assertEqual(
            resultado["peso_kg"],
            Decimal("337.50"),
        )

    def test_nao_permite_faixas_sobrepostas(self):

        self.criar_faixa()

        with self.assertRaises(ValidationError):

            self.criar_faixa(
                idade_minima=20,
                idade_maxima=30,
            )

    def test_nao_permite_intervalo_invalido(self):

        with self.assertRaises(ValidationError):

            self.criar_faixa(
                idade_minima=24,
                idade_maxima=12,
            )

    def test_nao_permite_coeficiente_zero(self):

        with self.assertRaises(ValidationError):

            self.criar_faixa(
                ua_macho=Decimal("0"),
            )

    def test_ignora_faixa_inativa(self):

        self.criar_faixa(ativo=False)

        resultado = obter_peso_atual(
            self.animal,
            self.data_referencia,
        )

        self.assertEqual(
            resultado["peso_kg"],
            Decimal("337.50"),
        )

    def test_isolamento_entre_clientes(self):

        outro_cliente = Cliente.objects.create(
            nome="Outro Cliente UA",
        )

        self.criar_faixa(
            cliente=outro_cliente,
            ua_macho=Decimal("1.200"),
        )

        resultado = obter_peso_atual(
            self.animal,
            self.data_referencia,
        )

        self.assertEqual(
            resultado["peso_kg"],
            Decimal("337.50"),
        )

    def test_faixa_sem_limite_maximo(self):

        faixa = self.criar_faixa(
            idade_minima=37,
            idade_maxima=None,
        )

        resultado = obter_faixa_unidade_animal(
            self.cliente.pk,
            60,
        )

        self.assertEqual(resultado.pk, faixa.pk)

    def test_peso_real_tem_prioridade(self):

        self.criar_faixa()

        usuario = Usuario.objects.create_user(
            username="teste_config_ua",
            email="teste_config_ua@exemplo.com",
            password="senha123",
        )

        Pesagem.objects.create(
            animal=self.animal,
            propriedade=self.propriedade,
            data=date(2025, 6, 1),
            peso_kg=Decimal("400.00"),
            responsavel=usuario,
        )

        resultado = obter_peso_atual(
            self.animal,
            self.data_referencia,
        )

        self.assertEqual(
            resultado["peso_kg"],
            Decimal("400.00"),
        )

        self.assertEqual(
            resultado["origem"],
            "REAL",
        )

class InterfaceConfiguracaoUATests(TestCase):

    def setUp(self):

        self.usuario = Usuario.objects.create_user(
            username="admin_interface_ua",
            email="admin_interface_ua@exemplo.com",
            password="senha123",
        )

        self.outro_usuario = Usuario.objects.create_user(
            username="externo_interface_ua",
            email="externo_interface_ua@exemplo.com",
            password="senha123",
        )

        self.cliente = Cliente.objects.create(
            nome="Cliente Interface UA",
        )

        self.outro_cliente = Cliente.objects.create(
            nome="Outro Cliente Interface UA",
        )

        MembroCliente.objects.create(
            usuario=self.usuario,
            cliente=self.cliente,
            papel=MembroCliente.Papel.ADMINISTRADOR,
            ativo=True,
        )

        MembroCliente.objects.create(
            usuario=self.outro_usuario,
            cliente=self.outro_cliente,
            papel=MembroCliente.Papel.ADMINISTRADOR,
            ativo=True,
        )

        self.faixa = FaixaUnidadeAnimal.objects.create(
            cliente=self.cliente,
            idade_minima=13,
            idade_maxima=24,
            ua_macho=Decimal("0.750"),
            ua_femea=Decimal("0.700"),
            ativo=True,
        )

        self.client.force_login(self.usuario)

    def dados_formulario(self, **kwargs):

        dados = {
            "idade_minima": 13,
            "idade_maxima": 24,
            "ua_macho": "0.800",
            "ua_femea": "0.750",
            "ativo": "on",
        }

        dados.update(kwargs)

        return dados

    def test_lista_exige_autenticacao(self):

        self.client.logout()

        resposta = self.client.get(
            reverse("pesagens:faixas_ua")
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

    def test_lista_faixas_autorizadas(self):

        resposta = self.client.get(
            reverse("pesagens:faixas_ua"),
            {"cliente": self.cliente.pk},
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertContains(
            resposta,
            "Cliente Interface UA",
        )

    def test_cadastrar_faixa(self):

        resposta = self.client.post(
            reverse(
                "pesagens:nova_faixa_ua",
                args=[self.cliente.pk],
            ),
            self.dados_formulario(
                idade_minima=25,
                idade_maxima=36,
            ),
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.assertTrue(
            FaixaUnidadeAnimal.objects.filter(
                cliente=self.cliente,
                idade_minima=25,
            ).exists()
        )

    def test_editar_faixa(self):

        resposta = self.client.post(
            reverse(
                "pesagens:editar_faixa_ua",
                args=[self.faixa.pk],
            ),
            self.dados_formulario(),
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.faixa.refresh_from_db()

        self.assertEqual(
            self.faixa.ua_macho,
            Decimal("0.800"),
        )

    def test_desativar_faixa(self):

        resposta = self.client.post(
            reverse(
                "pesagens:alternar_faixa_ua",
                args=[self.faixa.pk],
            )
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.faixa.refresh_from_db()

        self.assertFalse(self.faixa.ativo)

    def test_ativar_faixa(self):

        self.faixa.ativo = False
        self.faixa.save()

        self.client.post(
            reverse(
                "pesagens:alternar_faixa_ua",
                args=[self.faixa.pk],
            )
        )

        self.faixa.refresh_from_db()

        self.assertTrue(self.faixa.ativo)

    def test_alternar_nao_permite_get(self):

        resposta = self.client.get(
            reverse(
                "pesagens:alternar_faixa_ua",
                args=[self.faixa.pk],
            )
        )

        self.assertEqual(
            resposta.status_code,
            405,
        )

    def test_impede_listar_outro_cliente(self):

        resposta = self.client.get(
            reverse("pesagens:faixas_ua"),
            {"cliente": self.outro_cliente.pk},
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_impede_editar_faixa_outro_cliente(self):

        self.client.force_login(
            self.outro_usuario
        )

        resposta = self.client.post(
            reverse(
                "pesagens:editar_faixa_ua",
                args=[self.faixa.pk],
            ),
            self.dados_formulario(),
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

        self.faixa.refresh_from_db()

        self.assertEqual(
            self.faixa.ua_macho,
            Decimal("0.750"),
        )

    def test_impede_alternar_faixa_outro_cliente(self):

        self.client.force_login(
            self.outro_usuario
        )

        resposta = self.client.post(
            reverse(
                "pesagens:alternar_faixa_ua",
                args=[self.faixa.pk],
            )
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

        self.faixa.refresh_from_db()

        self.assertTrue(self.faixa.ativo)

    def test_impede_cadastrar_outro_cliente(self):

        resposta = self.client.post(
            reverse(
                "pesagens:nova_faixa_ua",
                args=[self.outro_cliente.pk],
            ),
            self.dados_formulario(),
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_inicializar_tabela_padrao(self):

        self.faixa.delete()

        resposta = self.client.post(
            reverse(
                "pesagens:inicializar_faixas_ua",
                args=[self.cliente.pk],
            )
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.assertEqual(
            FaixaUnidadeAnimal.objects.filter(
                cliente=self.cliente
            ).count(),
            5,
        )

    def test_impede_inicializar_outro_cliente(self):

        resposta = self.client.post(
            reverse(
                "pesagens:inicializar_faixas_ua",
                args=[self.outro_cliente.pk],
            )
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_impede_faixa_sobreposta(self):

        resposta = self.client.post(
            reverse(
                "pesagens:nova_faixa_ua",
                args=[self.cliente.pk],
            ),
            self.dados_formulario(
                idade_minima=20,
                idade_maxima=30,
            ),
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertTrue(
            resposta.context["form"].errors
        )

        self.assertEqual(
            FaixaUnidadeAnimal.objects.filter(
                cliente=self.cliente
            ).count(),
            1,
        )

    def test_lista_configuracao_usa_padrao_visual(self):
        resposta = self.client.get(
            reverse("pesagens:faixas_ua"),
            {"cliente": self.cliente.pk},
        )

        self.assertTemplateUsed(
            resposta,
            "pesagens/configuracao/lista.html",
        )
        self.assertContains(
            resposta,
            'class="pagina-modulo modulo-pesagens agro-operacional"',
        )
        self.assertContains(resposta, 'class="card agro-filtros mb-4"')
        self.assertContains(resposta, "Referência de 1 UA")
        self.assertContains(resposta, "Faixas ativas")
        self.assertContains(resposta, "Pesquisar")
        self.assertContains(resposta, "Limpar filtros")
        self.assertContains(resposta, 'class="card dashboard-card h-100"')
        self.assertContains(
            resposta,
            'class="btn btn-sm btn-outline-success"',
        )

    def test_formulario_configuracao_usa_padrao_visual(self):
        resposta_nova = self.client.get(
            reverse(
                "pesagens:nova_faixa_ua",
                args=[self.cliente.pk],
            )
        )
        resposta_edicao = self.client.get(
            reverse(
                "pesagens:editar_faixa_ua",
                args=[self.faixa.pk],
            )
        )

        for resposta in (resposta_nova, resposta_edicao):
            self.assertEqual(resposta.status_code, 200)
            self.assertTemplateUsed(
                resposta,
                "pesagens/configuracao/form.html",
            )
            self.assertContains(
                resposta,
                'class="pagina-modulo modulo-pesagens agro-operacional"',
            )
            self.assertContains(resposta, 'class="agro-contexto mb-4"')
            self.assertContains(resposta, "Referência de peso")
            self.assertContains(resposta, "Cancelar")
            self.assertContains(resposta, "bi-floppy")