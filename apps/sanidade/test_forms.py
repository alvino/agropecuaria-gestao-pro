
from datetime import timedelta

from django.core.exceptions import (
    ValidationError,
    PermissionDenied,
)

from django.http import Http404
from django.test import TestCase

from . import test_selectors

from .models import (
    ProdutoSanitario,
    AplicacaoSanitaria,
)

from .produtos_forms import (
    ProdutoSanitarioForm,
    AtividadeProdutoForm,
)

from .ocorrencias_forms import (
    OcorrenciaSanitariaForm,
)

from .tratamentos_forms import (
    TratamentoSanitarioForm,
)

from .aplicacoes_forms import (
    AplicacaoSanitariaForm,
    AplicacaoColetivaForm,
)

from .procedimentos_forms import (
    ProcedimentoSanitarioForm,
)

from .agendamentos_forms import (
    AgendamentoSanitarioForm,
)

from .transicoes_forms import (
    EncerramentoOcorrenciaForm,
    EncerramentoTratamentoForm,
    ReagendamentoSanitarioForm,
    RealizacaoAgendamentoForm,
    CancelamentoAgendamentoForm,
)

from .filtros_forms import (
    FiltroProdutosForm,
    FiltroAplicacoesForm,
    FiltroAgendamentosForm,
    FiltroCarenciasForm,
    FiltroRegistrosForm,
)


class SanidadeFormsTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        test_selectors.SanidadeSelectorsTests \
            .setUpTestData.__func__(cls)

    contexto = (
        test_selectors.SanidadeSelectorsTests.contexto
    )

    cliente_ctx = (
        test_selectors.SanidadeSelectorsTests.cliente_ctx
    )

    aplicar = (
        test_selectors.SanidadeSelectorsTests.aplicar
    )

    ocorrencia = (
        test_selectors.SanidadeSelectorsTests.ocorrencia
    )

    tratamento = (
        test_selectors.SanidadeSelectorsTests.tratamento
    )

    agenda = (
        test_selectors.SanidadeSelectorsTests.agenda
    )

    procedimento = (
        test_selectors.SanidadeSelectorsTests.procedimento
    )

    def ctx(self, **extras):

        return dict(
            dict(
                usuario=self.admin,
                cliente_id=self.cliente.pk,
                propriedade_id=self.propriedade.pk,
            ),
            **extras,
        )

    def dados_animal(self, **extras):

        return dict(
            dict(
                propriedade=self.propriedade.pk,
                animal=self.animal.pk,
            ),
            **extras,
        )

    def dados_aplicacao(self, **extras):

        return dict(
            self.dados_animal(
                produto=self.produto.pk,
                data_aplicacao=self.hoje.isoformat(),
                dose="1.000",
                unidade="unidade teste",
                via="outra",
                confirmacao=True,
            ),
            **extras,
        )

    def dados_coletivos(self, **extras):

        dados = self.dados_aplicacao()

        dados.pop("animal")

        dados["animais"] = [
            self.animal.pk,
            self.macho.pk,
        ]

        dados.update(extras)

        return dados

    def test_01_produto_novo(self):

        form = ProdutoSanitarioForm(
            data={
                "nome": "Produto fictício",
                "tipo": "outros",
            },
            **self.ctx(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        self.assertEqual(
            form.save().cliente_id,
            self.cliente.pk,
        )

    def test_02_produto_editar(self):

        form = ProdutoSanitarioForm(
            data={
                "nome": "Novo nome",
                "tipo": "vacina",
            },
            produto_id=self.produto.pk,
            **self.ctx(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        self.assertEqual(
            form.save().nome,
            "Novo nome",
        )

    def test_03_produto_externo(self):

        with self.assertRaises(Http404):

            ProdutoSanitarioForm(
                produto_id=self.produto_externo.pk,
                **self.ctx(),
            )

    def test_04_produto_tipo_protegido(self):

        self.aplicar()

        form = ProdutoSanitarioForm(
            produto_id=self.produto.pk,
            **self.ctx(),
        )

        self.assertTrue(
            form.fields["tipo"].disabled
        )

    def test_05_inativar_produto(self):

        form = AtividadeProdutoForm(
            data={"confirmacao": True},
            produto_id=self.produto.pk,
            ativo=False,
            **self.ctx(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        self.assertFalse(form.save().ativo)

    def test_06_consulta_nao_cadastra(self):

        with self.assertRaises(PermissionDenied):

            ProdutoSanitarioForm(
                **self.ctx(usuario=self.consulta),
            )

    def test_07_ocorrencia(self):

        form = OcorrenciaSanitariaForm(
            data=self.dados_animal(
                descricao="Ocorrência fictícia",
                data_ocorrencia=self.hoje,
            ),
            **self.ctx(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        self.assertEqual(
            form.save().situacao,
            "aberta",
        )

    def test_08_ocorrencia_futura(self):

        form = OcorrenciaSanitariaForm(
            data=self.dados_animal(
                descricao="Teste",
                data_ocorrencia=(
                    self.hoje + timedelta(days=1)
                ),
            ),
            **self.ctx(),
        )

        self.assertFalse(form.is_valid())

    def test_09_animal_externo(self):

        form = OcorrenciaSanitariaForm(
            data=self.dados_animal(
                animal=self.animal_externo.pk,
                descricao="Teste",
                data_ocorrencia=self.hoje,
            ),
            **self.ctx(),
        )

        self.assertFalse(form.is_valid())

    def test_10_tratamento(self):

        o = self.ocorrencia()

        form = TratamentoSanitarioForm(
            data=self.dados_animal(
                nome="Tratamento fictício",
                ocorrencia=o.pk,
                data_inicio=self.hoje,
            ),
            **self.ctx(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        self.assertEqual(
            form.save().ocorrencia_id,
            o.pk,
        )

    def test_11_tratamento_outro_animal(self):

        o = self.ocorrencia()

        form = TratamentoSanitarioForm(
            data=self.dados_animal(
                animal=self.macho.pk,
                nome="Teste",
                ocorrencia=o.pk,
                data_inicio=self.hoje,
            ),
            **self.ctx(),
        )

        self.assertFalse(form.is_valid())

    def test_12_aplicacao_individual(self):

        form = AplicacaoSanitariaForm(
            data=self.dados_aplicacao(),
            **self.ctx(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        self.assertEqual(
            form.save().animal_id,
            self.animal.pk,
        )

    def test_13_aplicacao_dose_zero(self):

        form = AplicacaoSanitariaForm(
            data=self.dados_aplicacao(dose="0"),
            **self.ctx(),
        )

        self.assertFalse(form.is_valid())

    def test_14_aplicacao_produto_externo(self):

        form = AplicacaoSanitariaForm(
            data=self.dados_aplicacao(
                produto=self.produto_externo.pk,
            ),
            **self.ctx(),
        )

        self.assertFalse(form.is_valid())

    def test_15_aplicacao_vencida(self):

        form = AplicacaoSanitariaForm(
            data=self.dados_aplicacao(
                validade_produto=(
                    self.hoje - timedelta(days=1)
                ),
            ),
            **self.ctx(),
        )

        self.assertFalse(form.is_valid())

    def test_16_carencia_zero_e_desconhecida(self):

        form = AplicacaoSanitariaForm(
            data=self.dados_aplicacao(
                carencia_abate_dias=0,
                carencia_leite_dias="",
            ),
            **self.ctx(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        a = form.save()

        self.assertEqual(
            a.carencia_abate_dias,
            0,
        )

        self.assertIsNone(
            a.carencia_leite_dias
        )

    def test_17_carencia_negativa(self):

        form = AplicacaoSanitariaForm(
            data=self.dados_aplicacao(
                carencia_abate_dias=-1,
            ),
            **self.ctx(),
        )

        self.assertFalse(form.is_valid())

    def test_18_aplicacao_sem_confirmacao(self):

        form = AplicacaoSanitariaForm(
            data=self.dados_aplicacao(
                confirmacao=False,
            ),
            **self.ctx(),
        )

        self.assertFalse(form.is_valid())

    def test_19_repeticao_sem_justificativa(self):

        form = AplicacaoSanitariaForm(
            data=self.dados_aplicacao(
                permitir_repeticao=True,
            ),
            **self.ctx(),
        )

        self.assertFalse(form.is_valid())

    def test_20_aplicacao_coletiva(self):

        form = AplicacaoColetivaForm(
            data=self.dados_coletivos(),
            **self.ctx(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        registros = form.save()

        self.assertEqual(len(registros), 2)

        self.assertIsNotNone(
            registros[0].operacao_coletiva
        )

        self.assertEqual(
            registros[0].operacao_coletiva,
            registros[1].operacao_coletiva,
        )

    def test_21_coletivo_animal_duplicado(self):

        form = AplicacaoColetivaForm(
            data=self.dados_coletivos(
                animais=[
                    self.animal.pk,
                    self.animal.pk,
                ],
            ),
            **self.ctx(),
        )

        self.assertFalse(form.is_valid())

    def test_22_coletivo_animal_externo(self):

        form = AplicacaoColetivaForm(
            data=self.dados_coletivos(
                animais=[
                    self.animal.pk,
                    self.animal_externo.pk,
                ],
            ),
            **self.ctx(),
        )

        self.assertFalse(form.is_valid())

    def test_23_procedimento(self):

        form = ProcedimentoSanitarioForm(
            data=self.dados_animal(
                tipo="exame",
                descricao="Exame fictício",
                data_procedimento=self.hoje,
            ),
            **self.ctx(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        self.assertIsNotNone(form.save().pk)

    def test_24_agendamento_futuro(self):

        form = AgendamentoSanitarioForm(
            data=self.dados_animal(
                titulo="Retorno",
                data_prevista=(
                    self.hoje + timedelta(days=10)
                ),
            ),
            **self.ctx(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        self.assertEqual(
            form.save().situacao,
            "pendente",
        )

    def test_25_encerrar_ocorrencia(self):

        o = self.ocorrencia()

        form = EncerramentoOcorrenciaForm(
            data={
                "nova_situacao": "resolvida",
                "data_encerramento": self.hoje,
                "confirmacao": True,
            },
            registro_id=o.pk,
            **self.ctx(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        self.assertEqual(
            form.save().situacao,
            "resolvida",
        )

    def test_26_cancelar_ocorrencia_sem_motivo(self):

        o = self.ocorrencia()

        form = EncerramentoOcorrenciaForm(
            data={
                "nova_situacao": "cancelada",
                "data_encerramento": self.hoje,
                "confirmacao": True,
            },
            registro_id=o.pk,
            **self.ctx(),
        )

        self.assertFalse(form.is_valid())

    def test_27_concluir_tratamento(self):

        t = self.tratamento()

        form = EncerramentoTratamentoForm(
            data={
                "nova_situacao": "concluido",
                "data_fim": self.hoje,
                "confirmacao": True,
            },
            registro_id=t.pk,
            **self.ctx(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        self.assertEqual(
            form.save().situacao,
            "concluido",
        )

    def test_28_tratamento_com_agenda_pendente(self):

        t = self.tratamento()

        self.agenda(tratamento_id=t.pk)

        form = EncerramentoTratamentoForm(
            data={
                "nova_situacao": "concluido",
                "data_fim": self.hoje,
                "confirmacao": True,
            },
            registro_id=t.pk,
            **self.ctx(),
        )

        self.assertFalse(form.is_valid())

    def test_29_reagendar(self):

        g = self.agenda()

        nova_data = (
            self.hoje + timedelta(days=15)
        )

        form = ReagendamentoSanitarioForm(
            data={
                "data_prevista": nova_data,
                "justificativa": "Motivo fictício",
                "confirmacao": True,
            },
            registro_id=g.pk,
            **self.ctx(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        self.assertEqual(
            form.save().data_prevista,
            nova_data,
        )

    def test_30_cancelar_agendamento(self):

        g = self.agenda()

        form = CancelamentoAgendamentoForm(
            data={
                "justificativa": "Motivo fictício",
                "confirmacao": True,
            },
            registro_id=g.pk,
            **self.ctx(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        self.assertEqual(
            form.save().situacao,
            "cancelado",
        )

    def test_31_realizar_com_aplicacao(self):

        g = self.agenda(
            produto_id=self.produto.pk,
        )

        a = self.aplicar()

        form = RealizacaoAgendamentoForm(
            data={
                "aplicacao": a.pk,
                "confirmacao": True,
            },
            registro_id=g.pk,
            **self.ctx(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        self.assertEqual(
            form.save().situacao,
            "realizado",
        )

    def test_32_realizar_sem_registro(self):

        g = self.agenda()

        form = RealizacaoAgendamentoForm(
            data={"confirmacao": True},
            registro_id=g.pk,
            **self.ctx(),
        )

        self.assertFalse(form.is_valid())

    def test_33_realizar_com_procedimento(self):

        g = self.agenda()

        p = self.procedimento()

        form = RealizacaoAgendamentoForm(
            data={
                "procedimento": p.pk,
                "confirmacao": True,
            },
            registro_id=g.pk,
            **self.ctx(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        self.assertEqual(
            form.save().procedimento_id,
            p.pk,
        )

    def test_34_filtro_produtos(self):

        form = FiltroProdutosForm(
            data={},
            **self.ctx(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        self.assertEqual(
            form.obter_filtros()["situacao"],
            "ativos",
        )

    def test_35_filtro_periodo_invalido(self):

        form = FiltroRegistrosForm(
            data={
                "data_inicio": self.hoje,
                "data_fim": (
                    self.hoje - timedelta(days=1)
                ),
            },
            **self.ctx(),
        )

        self.assertFalse(form.is_valid())

    def test_36_filtro_carencia_futura(self):

        form = FiltroCarenciasForm(
            data={
                "finalidade": "abate",
                "data_referencia": (
                    self.hoje + timedelta(days=1)
                ),
            },
            **self.ctx(),
        )

        self.assertFalse(form.is_valid())

    def test_37_filtro_vacinacao(self):

        form = FiltroAplicacoesForm(
            data={"tipo": "medicamento"},
            tipo_produto="vacina",
            **self.ctx(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        self.assertEqual(
            form.obter_filtros()["tipo"],
            "vacina",
        )

    def test_38_filtro_agenda_atrasada(self):

        form = FiltroAgendamentosForm(
            data={"prazo": "atrasados"},
            **self.ctx(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        self.assertEqual(
            form.obter_filtros()["prazo"],
            "atrasados",
        )

    def test_39_save_formulario_invalido(self):

        form = AplicacaoSanitariaForm(
            data={},
            **self.ctx(),
        )

        with self.assertRaises(ValidationError):

            form.save()

        self.assertFalse(
            AplicacaoSanitaria.objects.exists()
        )

    def test_40_produto_inativo_na_selecao(self):

        ProdutoSanitario.objects.filter(
            pk=self.produto.pk
        ).update(ativo=False)

        form = AplicacaoSanitariaForm(
            data=self.dados_aplicacao(),
            **self.ctx(),
        )

        self.assertFalse(form.is_valid())

