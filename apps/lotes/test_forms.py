
from datetime import timedelta

from django.contrib.auth import get_user_model

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.test import TestCase

from django.utils import timezone

from apps.animais.models import Animal

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
    Propriedade,
    PermissaoPropriedade,
)

from .models import (
    Lote,
    MovimentacaoLote,
)

from .forms import (
    LoteForm,
    FiltroLotesForm,
)

from .movimentacao_forms import (
    EntradaAnimalLoteForm,
    RetiradaAnimalLoteForm,
    TransferenciaAnimalLoteForm,
)

from .services import (
    adicionar_animal_lote,
    transferir_animal_lote,
    obter_lote_atual,
)


class LoteFormsTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        Usuario = get_user_model()

        cls.admin = Usuario.objects.create_user(
            username="admin_forms_lotes",
            email="admin_forms_lotes@example.com",
            password="Agro#Teste2026!",
        )

        cls.operador = Usuario.objects.create_user(
            username="operador_forms_lotes",
            email="operador_forms_lotes@example.com",
            password="Agro#Teste2026!",
        )

        cls.consulta = Usuario.objects.create_user(
            username="consulta_forms_lotes",
            email="consulta_forms_lotes@example.com",
            password="Agro#Teste2026!",
        )

        cls.cliente = Cliente.objects.create(
            nome="Cliente Formulários",
        )

        cls.cliente_externo = Cliente.objects.create(
            nome="Cliente Externo",
        )

        MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.admin,
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )

        membro = MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.operador,
            papel=MembroCliente.Papel.OPERADOR,
            tipo_acesso=(
                MembroCliente.TipoAcesso.RESTRITO
            ),
        )

        MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.consulta,
            papel=MembroCliente.Papel.CONSULTA,
            tipo_acesso=(
                MembroCliente.TipoAcesso.TOTAL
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
            membro=membro,
            propriedade=cls.propriedade,
        )

        cls.lote_a = Lote.objects.create(
            propriedade=cls.propriedade,
            nome="Lote A",
            finalidade=Lote.Finalidade.RECRIA,
            capacidade_animais=10,
        )

        cls.lote_b = Lote.objects.create(
            propriedade=cls.propriedade,
            nome="Lote B",
            capacidade_animais=10,
        )

        cls.lote_restrito = Lote.objects.create(
            propriedade=cls.restrita,
            nome="Lote Restrito",
        )

        cls.lote_externo = Lote.objects.create(
            propriedade=cls.externa,
            nome="Lote Externo",
        )

        cls.lote_inativo = Lote.objects.create(
            propriedade=cls.propriedade,
            nome="Lote Inativo",
            ativo=False,
        )

        cls.animal = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="FORM001",
            sexo=Animal.Sexo.FEMEA,
            raca="Nelore",
            data_entrada=(
                timezone.localdate()
                - timedelta(days=30)
            ),
        )

        cls.animal_vinculado = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="FORM002",
            sexo=Animal.Sexo.MACHO,
            raca="Nelore",
            data_entrada=(
                timezone.localdate()
                - timedelta(days=30)
            ),
        )

        cls.animal_externo = Animal.objects.create(
            propriedade=cls.externa,
            identificacao="FORM003",
            sexo=Animal.Sexo.FEMEA,
            raca="Nelore",
        )

        cls.animal_vendido = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="FORM004",
            sexo=Animal.Sexo.MACHO,
            raca="Nelore",
            situacao=Animal.Situacao.VENDIDO,
        )

        cls.movimentacao = adicionar_animal_lote(
            animal_id=cls.animal_vinculado.pk,
            lote_id=cls.lote_a.pk,
            responsavel=cls.admin,
        )

    # ======================================
    # FUNÇÕES AUXILIARES
    # ======================================

    def contexto(self, **alteracoes):

        dados = {
            "usuario": self.admin,
            "cliente_id": self.cliente.pk,
        }

        dados.update(alteracoes)

        return dados

    def dados_lote(self, **alteracoes):

        dados = {
            "propriedade": self.propriedade.pk,
            "nome": "Novo Lote",
            "codigo": "LT001",
            "finalidade": Lote.Finalidade.RECRIA,
            "categoria": "Novilhas",
            "localizacao": "Pasto Norte",
            "capacidade_animais": 100,
            "observacoes": "",
        }

        dados.update(alteracoes)

        return dados

    def dados_movimentacao(
        self,
        **alteracoes,
    ):

        dados = {
            "animal": self.animal.pk,
            "data_movimentacao": (
                timezone.localdate().isoformat()
            ),
            "observacoes": "Teste",
        }

        dados.update(alteracoes)

        return dados

    def entrada(self, **alteracoes):

        dados = self.dados_movimentacao(
            **alteracoes
        )

        return EntradaAnimalLoteForm(
            data=dados,
            lote_id=self.lote_a.pk,
            **self.contexto(),
        )

    def retirada(self, **alteracoes):

        dados = {
            "animal": self.animal_vinculado.pk,
        }

        dados.update(alteracoes)

        return RetiradaAnimalLoteForm(
            data=self.dados_movimentacao(**dados),
            lote_id=self.lote_a.pk,
            **self.contexto(),
        )

    def transferencia(self, **alteracoes):

        dados = {
            "animal": self.animal_vinculado.pk,
            "lote_destino": self.lote_b.pk,
        }

        dados.update(alteracoes)

        return TransferenciaAnimalLoteForm(
            data=self.dados_movimentacao(**dados),
            lote_id=self.lote_a.pk,
            **self.contexto(),
        )

    # ======================================
    # CADASTRO DE LOTES
    # ======================================

    def test_01_formulario_valido(self):

        form = LoteForm(
            data=self.dados_lote(),
            **self.contexto(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

    def test_02_salvar_lote(self):

        form = LoteForm(
            data=self.dados_lote(),
            **self.contexto(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        lote = form.save()

        self.assertEqual(
            lote.nome,
            "Novo Lote",
        )

    def test_03_nome_obrigatorio(self):

        form = LoteForm(
            data=self.dados_lote(nome=""),
            **self.contexto(),
        )

        self.assertFalse(form.is_valid())
        self.assertIn("nome", form.errors)

    def test_04_nome_duplicado(self):

        form = LoteForm(
            data=self.dados_lote(
                nome=self.lote_a.nome,
            ),
            **self.contexto(),
        )

        self.assertFalse(form.is_valid())
        self.assertIn("nome", form.errors)

    def test_05_normalizar_nome(self):

        form = LoteForm(
            data=self.dados_lote(
                nome="  Novo Lote  ",
            ),
            **self.contexto(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        self.assertEqual(
            form.cleaned_data["nome"],
            "Novo Lote",
        )

    def test_06_capacidade_zero(self):

        form = LoteForm(
            data=self.dados_lote(
                capacidade_animais=0,
            ),
            **self.contexto(),
        )

        self.assertFalse(form.is_valid())

        self.assertIn(
            "capacidade_animais",
            form.errors,
        )

    def test_07_capacidade_negativa(self):

        form = LoteForm(
            data=self.dados_lote(
                capacidade_animais=-1,
            ),
            **self.contexto(),
        )

        self.assertFalse(form.is_valid())

    def test_08_capacidade_opcional(self):

        form = LoteForm(
            data=self.dados_lote(
                capacidade_animais="",
            ),
            **self.contexto(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        self.assertIsNone(
            form.cleaned_data[
                "capacidade_animais"
            ]
        )

    # ======================================
    # SEGURANÇA
    # ======================================

    def test_09_propriedade_externa(self):

        form = LoteForm(
            data=self.dados_lote(
                propriedade=self.externa.pk,
            ),
            **self.contexto(),
        )

        self.assertFalse(form.is_valid())

        self.assertIn(
            "propriedade",
            form.errors,
        )

    def test_10_operador_restrito(self):

        form = LoteForm(
            **self.contexto(
                usuario=self.operador,
            )
        )

        self.assertEqual(
            list(
                form.fields[
                    "propriedade"
                ].queryset
            ),
            [self.propriedade],
        )

    def test_11_operador_propriedade_restrita(self):

        form = LoteForm(
            data=self.dados_lote(
                propriedade=self.restrita.pk,
            ),
            **self.contexto(
                usuario=self.operador,
            ),
        )

        self.assertFalse(form.is_valid())

    def test_12_consulta_nao_cadastra(self):

        with self.assertRaises(PermissionDenied):

            LoteForm(
                **self.contexto(
                    usuario=self.consulta,
                )
            )

    def test_13_editar_lote_externo(self):

        with self.assertRaises(PermissionDenied):

            LoteForm(
                instance=self.lote_externo,
                **self.contexto(),
            )

    def test_14_propriedade_bloqueada_edicao(self):

        form = LoteForm(
            instance=self.lote_a,
            **self.contexto(),
        )

        self.assertTrue(
            form.fields[
                "propriedade"
            ].disabled
        )

    def test_15_preservar_propriedade_edicao(self):

        form = LoteForm(
            instance=self.lote_a,
            data=self.dados_lote(
                propriedade=self.restrita.pk,
            ),
            **self.contexto(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        lote = form.save()

        self.assertEqual(
            lote.propriedade_id,
            self.propriedade.pk,
        )

    def test_16_capacidade_inferior_ocupacao(self):

        adicionar_animal_lote(
            animal_id=self.animal.pk,
            lote_id=self.lote_a.pk,
            responsavel=self.admin,
        )

        form = LoteForm(
            instance=self.lote_a,
            data=self.dados_lote(
                capacidade_animais=1,
            ),
            **self.contexto(),
        )

        self.assertFalse(form.is_valid())

        self.assertIn(
            "capacidade_animais",
            form.errors,
        )

    # ======================================
    # FILTROS
    # ======================================

    def test_17_filtro_valido(self):

        form = FiltroLotesForm(
            data={
                "busca": "Recria",
                "situacao": "ativo",
            },
            **self.contexto(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

    def test_18_filtro_situacao_invalida(self):

        form = FiltroLotesForm(
            data={"situacao": "invalido"},
            **self.contexto(),
        )

        self.assertFalse(form.is_valid())

    def test_19_filtro_finalidade_invalida(self):

        form = FiltroLotesForm(
            data={"finalidade": "invalida"},
            **self.contexto(),
        )

        self.assertFalse(form.is_valid())

    def test_20_filtro_propriedade_externa(self):

        form = FiltroLotesForm(
            data={
                "propriedade": self.externa.pk,
            },
            **self.contexto(),
        )

        self.assertFalse(form.is_valid())

    def test_21_obter_filtros(self):

        form = FiltroLotesForm(
            data={
                "propriedade": self.propriedade.pk,
                "busca": "Lote",
            },
            **self.contexto(),
        )

        self.assertTrue(form.is_valid())

        filtros = form.obter_filtros()

        self.assertEqual(
            filtros["propriedade"],
            self.propriedade.pk,
        )

    def test_22_consulta_pode_filtrar(self):

        form = FiltroLotesForm(
            data={},
            **self.contexto(
                usuario=self.consulta,
            ),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

    # ======================================
    # ENTRADA
    # ======================================

    def test_23_entrada_valida(self):

        form = self.entrada()

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        mov = form.save()

        self.assertEqual(
            mov.animal_id,
            self.animal.pk,
        )

        self.assertTrue(mov.vinculo_ativo)

    def test_24_animal_ja_vinculado(self):

        form = self.entrada(
            animal=self.animal_vinculado.pk,
        )

        self.assertFalse(form.is_valid())

    def test_25_animal_externo(self):

        form = self.entrada(
            animal=self.animal_externo.pk,
        )

        self.assertFalse(form.is_valid())

    def test_26_animal_vendido(self):

        form = self.entrada(
            animal=self.animal_vendido.pk,
        )

        self.assertFalse(form.is_valid())

    def test_27_data_futura(self):

        form = self.entrada(
            data_movimentacao=(
                timezone.localdate()
                + timedelta(days=1)
            ).isoformat(),
        )

        self.assertFalse(form.is_valid())

        self.assertIn(
            "data_movimentacao",
            form.errors,
        )

    def test_28_entrada_lote_inativo(self):

        form = EntradaAnimalLoteForm(
            data=self.dados_movimentacao(),
            lote_id=self.lote_inativo.pk,
            **self.contexto(),
        )

        self.assertFalse(form.is_valid())

    def test_29_consulta_nao_movimenta(self):

        with self.assertRaises(PermissionDenied):

            EntradaAnimalLoteForm(
                lote_id=self.lote_a.pk,
                **self.contexto(
                    usuario=self.consulta,
                ),
            )

    # ======================================
    # RETIRADA
    # ======================================

    def test_30_retirada_valida(self):

        form = self.retirada()

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        mov = form.save()

        self.assertFalse(
            mov.vinculo_ativo
        )

    def test_31_retirada_animal_sem_lote(self):

        form = self.retirada(
            animal=self.animal.pk,
        )

        self.assertFalse(form.is_valid())

    def test_32_saida_anterior_entrada(self):

        form = self.retirada(
            data_movimentacao=(
                timezone.localdate()
                - timedelta(days=1)
            ).isoformat(),
        )

        self.assertFalse(form.is_valid())

    # ======================================
    # TRANSFERÊNCIA
    # ======================================

    def test_33_transferencia_valida(self):

        form = self.transferencia()

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        mov = form.save()

        self.assertEqual(
            mov.lote_id,
            self.lote_b.pk,
        )

    def test_34_transferencia_mesmo_lote(self):

        form = self.transferencia(
            lote_destino=self.lote_a.pk,
        )

        self.assertFalse(form.is_valid())

    def test_35_transferencia_lote_externo(self):

        form = self.transferencia(
            lote_destino=self.lote_externo.pk,
        )

        self.assertFalse(form.is_valid())

    def test_36_transferencia_outra_propriedade(self):

        form = self.transferencia(
            lote_destino=self.lote_restrito.pk,
        )

        self.assertFalse(form.is_valid())

    def test_37_transferencia_lote_inativo(self):

        form = self.transferencia(
            lote_destino=self.lote_inativo.pk,
        )

        self.assertFalse(form.is_valid())

    def test_38_transferencia_lote_lotado(self):

        self.lote_b.capacidade_animais = 1
        self.lote_b.save()

        adicionar_animal_lote(
            animal_id=self.animal.pk,
            lote_id=self.lote_b.pk,
            responsavel=self.admin,
        )

        form = self.transferencia()

        self.assertFalse(form.is_valid())

        self.assertIn(
            "lote_destino",
            form.errors,
        )

    # ======================================
    # REVALIDAÇÃO ANTES DE SALVAR
    # ======================================

    def test_39_impede_retirada_origem_alterada(self):

        form = self.retirada()

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        transferir_animal_lote(
            animal_id=self.animal_vinculado.pk,
            lote_destino_id=self.lote_b.pk,
            responsavel=self.admin,
        )

        with self.assertRaises(ValidationError):

            form.save()

        lote = obter_lote_atual(
            self.animal_vinculado.pk
        )

        self.assertEqual(
            lote.pk,
            self.lote_b.pk,
        )

    def test_40_impede_transferencia_origem_alterada(self):

        form = self.transferencia()

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        transferir_animal_lote(
            animal_id=self.animal_vinculado.pk,
            lote_destino_id=self.lote_b.pk,
            responsavel=self.admin,
        )

        with self.assertRaises(ValidationError):

            form.save()

        self.assertEqual(
            MovimentacaoLote.objects.filter(
                animal=self.animal_vinculado,
            ).count(),
            2,
        )
