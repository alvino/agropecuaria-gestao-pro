
from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.test import TestCase
from django.utils import timezone

from apps.animais.models import Animal

from apps.lotes.services import (
    adicionar_animal_lote,
)

from . import test_validators

from .models import (
    ProtocoloIATF,
    AnimalProtocoloIATF,
    EtapaProtocoloIATF,
    ExecucaoEtapaIATF,
    InseminacaoIATF,
    DiagnosticoGestacao,
)

from .services import (
    cadastrar_protocolo,
    editar_protocolo,
    incluir_animais_protocolo,
    remover_participante,
    excluir_participante_protocolo,
    cadastrar_etapa,
    editar_etapa,
    excluir_etapa,
    iniciar_protocolo,
    registrar_execucao_etapa,
    registrar_inseminacao,
    aguardar_diagnostico,
    registrar_diagnostico,
    concluir_protocolo,
    cancelar_protocolo,
    excluir_protocolo,
)


class ReproducaoServicesTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        test_validators.ReproducaoValidatorsTests\
            .setUpTestData.__func__(cls)

        cls.segunda_femea = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="IATF004",
            sexo=Animal.Sexo.FEMEA,
            raca="Nelore",
        )

    # ======================================
    # FUNÇÕES AUXILIARES
    # ======================================

    def contexto(self, **alteracoes):

        dados = {
            "usuario": self.admin,
            "cliente_id": self.cliente.pk,
            "protocolo_id": self.protocolo.pk,
        }

        dados.update(alteracoes)

        return dados

    def incluir(self, **alteracoes):

        dados = self.contexto(
            animais_ids=[self.femea.pk],
        )

        dados.update(alteracoes)

        return incluir_animais_protocolo(
            **dados
        )

    def criar_etapa(self, **alteracoes):

        dados = self.contexto(
            nome="Manejo inicial",
            ordem=1,
            data_prevista=self.hoje,
        )

        dados.update(alteracoes)

        return cadastrar_etapa(**dados)

    def criar_cronograma(self):

        manejo = self.criar_etapa()

        inseminacao = self.criar_etapa(
            nome="Inseminação",
            ordem=2,
            tipo=EtapaProtocoloIATF.Tipo.INSEMINACAO,
        )

        return manejo, inseminacao

    def preparar_protocolo(self):

        participante = self.incluir()[0]

        manejo, etapa = self.criar_cronograma()

        iniciar_protocolo(
            **self.contexto()
        )

        participante.refresh_from_db()

        return participante, manejo, etapa

    def executar_manejo(
        self,
        participante,
        manejo,
    ):

        return registrar_execucao_etapa(
            **self.contexto(),
            participante_id=participante.pk,
            etapa_id=manejo.pk,
        )

    def preparar_inseminacao(self):

        participante, manejo, etapa = (
            self.preparar_protocolo()
        )

        self.executar_manejo(
            participante,
            manejo,
        )

        inseminacao = registrar_inseminacao(
            **self.contexto(),
            participante_id=participante.pk,
            touro="Touro Teste",
            codigo_semen="SEM001",
        )

        return inseminacao

    def preparar_diagnostico(self):

        inseminacao = self.preparar_inseminacao()

        aguardar_diagnostico(
            **self.contexto()
        )

        return inseminacao

    def diagnosticar(
        self,
        inseminacao,
        **alteracoes,
    ):

        dados = self.contexto(
            inseminacao_id=inseminacao.pk,
            resultado=DiagnosticoGestacao.Resultado.POSITIVO,
            data_diagnostico=self.hoje,
            intervalo_minimo_dias=0,
        )

        dados.update(alteracoes)

        return registrar_diagnostico(**dados)

    # ======================================
    # CADASTRO E EDIÇÃO
    # ======================================

    def test_01_cadastrar_protocolo(self):

        protocolo = cadastrar_protocolo(
            usuario=self.admin,
            cliente_id=self.cliente.pk,
            propriedade_id=self.propriedade.pk,
            nome="Novo protocolo",
        )

        self.assertEqual(
            protocolo.responsavel,
            self.admin,
        )

        self.assertEqual(
            protocolo.situacao,
            ProtocoloIATF.Situacao.PLANEJADO,
        )

    def test_02_cadastro_sem_permissao(self):

        with self.assertRaises(PermissionDenied):

            cadastrar_protocolo(
                usuario=self.consulta,
                cliente_id=self.cliente.pk,
                propriedade_id=self.propriedade.pk,
                nome="Protocolo não autorizado",
            )

    def test_03_cadastro_propriedade_externa(self):

        with self.assertRaises(PermissionDenied):

            cadastrar_protocolo(
                usuario=self.admin,
                cliente_id=self.cliente.pk,
                propriedade_id=self.propriedade_externa.pk,
                nome="Protocolo externo",
            )

    def test_04_editar_protocolo(self):

        protocolo = editar_protocolo(
            **self.contexto(),
            nome="Protocolo atualizado",
            data_inicio=self.hoje,
            codigo="IATF-001",
        )

        self.assertEqual(
            protocolo.nome,
            "Protocolo atualizado",
        )

    def test_05_impede_edicao_apos_inicio(self):

        self.preparar_protocolo()

        with self.assertRaises(ValidationError):

            editar_protocolo(
                **self.contexto(),
                nome="Alteração inválida",
                data_inicio=self.hoje,
            )

    # ======================================
    # PARTICIPANTES
    # ======================================

    def test_06_inclusao_individual(self):

        resultado = self.incluir()

        self.assertEqual(
            len(resultado),
            1,
        )

        self.assertEqual(
            resultado[0].animal,
            self.femea,
        )

    def test_07_inclusao_coletiva(self):

        resultado = self.incluir(
            animais_ids=[
                self.femea.pk,
                self.segunda_femea.pk,
            ],
        )

        self.assertEqual(
            len(resultado),
            2,
        )

    def test_08_inclusao_coletiva_com_macho(self):

        with self.assertRaises(ValidationError):

            self.incluir(
                animais_ids=[
                    self.femea.pk,
                    self.macho.pk,
                ],
            )

        self.assertEqual(
            self.protocolo.participantes.count(),
            0,
        )

    def test_09_inclusao_duplicada(self):

        self.incluir()

        with self.assertRaises(ValidationError):

            self.incluir()

        self.assertEqual(
            self.protocolo.participantes.count(),
            1,
        )

    def test_10_lista_ids_duplicados(self):

        with self.assertRaises(ValidationError):

            self.incluir(
                animais_ids=[
                    self.femea.pk,
                    self.femea.pk,
                ],
            )

    def test_11_inclusao_animal_externo(self):

        with self.assertRaises(ValidationError):

            self.incluir(
                animais_ids=[
                    self.femea_externa.pk,
                ],
            )

    def test_12_inclusao_por_lote(self):

        adicionar_animal_lote(
            animal_id=self.femea.pk,
            lote_id=self.lote.pk,
            responsavel=self.admin,
        )

        resultado = self.incluir(
            lote_origem_id=self.lote.pk,
        )

        self.assertEqual(
            resultado[0].lote_origem,
            self.lote,
        )

    def test_13_inclusao_lote_incorreto(self):

        with self.assertRaises(ValidationError):

            self.incluir(
                lote_origem_id=self.lote.pk,
            )

    def test_14_remover_participante_planejado(self):

        participante = self.incluir()[0]

        remover_participante(
            **self.contexto(),
            participante_id=participante.pk,
        )

        self.assertEqual(
            self.protocolo.participantes.count(),
            0,
        )

    def test_15_excluir_participante_preserva_historico(self):

        participante, manejo, etapa = (
            self.preparar_protocolo()
        )

        self.executar_manejo(
            participante,
            manejo,
        )

        excluir_participante_protocolo(
            **self.contexto(),
            participante_id=participante.pk,
            justificativa="Retirada operacional.",
        )

        participante.refresh_from_db()

        self.assertEqual(
            participante.situacao,
            AnimalProtocoloIATF.Situacao.EXCLUIDA,
        )

        self.assertTrue(
            participante.execucoes.filter(
                etapa=manejo,
                situacao=ExecucaoEtapaIATF.Situacao.REALIZADA,
            ).exists()
        )

    # ======================================
    # CRONOGRAMA
    # ======================================

    def test_16_cadastrar_etapa(self):

        etapa = self.criar_etapa()

        self.assertEqual(
            etapa.ordem,
            1,
        )

    def test_17_editar_etapa(self):

        etapa = self.criar_etapa()

        editar_etapa(
            **self.contexto(),
            etapa_id=etapa.pk,
            nome="Manejo atualizado",
            ordem=1,
            data_prevista=self.hoje,
            tipo=EtapaProtocoloIATF.Tipo.MANEJO,
        )

        etapa.refresh_from_db()

        self.assertEqual(
            etapa.nome,
            "Manejo atualizado",
        )

    def test_18_excluir_etapa(self):

        etapa = self.criar_etapa()

        excluir_etapa(
            **self.contexto(),
            etapa_id=etapa.pk,
        )

        self.assertFalse(
            self.protocolo.etapas.exists()
        )

    # ======================================
    # INICIAR PROTOCOLO
    # ======================================

    def test_19_inicio_valido(self):

        participante, manejo, etapa = (
            self.preparar_protocolo()
        )

        self.protocolo.refresh_from_db()

        self.assertEqual(
            self.protocolo.situacao,
            ProtocoloIATF.Situacao.EM_ANDAMENTO,
        )

        self.assertEqual(
            participante.situacao,
            AnimalProtocoloIATF.Situacao.EM_PROTOCOLO,
        )

    def test_20_inicio_gera_execucoes(self):

        participante, manejo, etapa = (
            self.preparar_protocolo()
        )

        self.assertEqual(
            participante.execucoes.count(),
            2,
        )

        self.assertEqual(
            participante.execucoes.filter(
                situacao=ExecucaoEtapaIATF.Situacao.PENDENTE,
            ).count(),
            2,
        )

    def test_21_inicio_sem_participantes(self):

        self.criar_cronograma()

        with self.assertRaises(ValidationError):

            iniciar_protocolo(
                **self.contexto()
            )

    def test_22_inicio_sem_cronograma(self):

        self.incluir()

        with self.assertRaises(ValidationError):

            iniciar_protocolo(
                **self.contexto()
            )

    # ======================================
    # EXECUÇÃO E INSEMINAÇÃO
    # ======================================

    def test_23_registrar_procedimento(self):

        participante, manejo, etapa = (
            self.preparar_protocolo()
        )

        execucao = self.executar_manejo(
            participante,
            manejo,
        )

        self.assertEqual(
            execucao.situacao,
            ExecucaoEtapaIATF.Situacao.REALIZADA,
        )

        self.assertEqual(
            execucao.responsavel,
            self.admin,
        )

    def test_24_impede_execucao_duplicada(self):

        participante, manejo, etapa = (
            self.preparar_protocolo()
        )

        self.executar_manejo(
            participante,
            manejo,
        )

        with self.assertRaises(ValidationError):

            self.executar_manejo(
                participante,
                manejo,
            )

    def test_25_inseminacao_sem_procedimentos(self):

        participante, manejo, etapa = (
            self.preparar_protocolo()
        )

        with self.assertRaises(ValidationError):

            registrar_inseminacao(
                **self.contexto(),
                participante_id=participante.pk,
            )

        self.assertFalse(
            InseminacaoIATF.objects.exists()
        )

    def test_26_inseminacao_valida(self):

        inseminacao = self.preparar_inseminacao()

        participante = inseminacao.participante

        participante.refresh_from_db()

        self.assertEqual(
            participante.situacao,
            AnimalProtocoloIATF.Situacao.INSEMINADA,
        )

        self.assertEqual(
            participante.execucoes.filter(
                situacao=ExecucaoEtapaIATF.Situacao.REALIZADA,
            ).count(),
            2,
        )

    def test_27_inseminacao_duplicada(self):

        inseminacao = self.preparar_inseminacao()

        with self.assertRaises(ValidationError):

            registrar_inseminacao(
                **self.contexto(),
                participante_id=inseminacao.participante_id,
            )

    def test_28_rollback_inseminacao(self):

        participante, manejo, etapa = (
            self.preparar_protocolo()
        )

        self.executar_manejo(
            participante,
            manejo,
        )

        with patch(
            "apps.reproducao.services._gravar_execucao",
            side_effect=ValidationError(
                "Falha simulada."
            ),
        ):

            with self.assertRaises(ValidationError):

                registrar_inseminacao(
                    **self.contexto(),
                    participante_id=participante.pk,
                )

        self.assertFalse(
            InseminacaoIATF.objects.filter(
                participante=participante,
            ).exists()
        )

        participante.refresh_from_db()

        self.assertEqual(
            participante.situacao,
            AnimalProtocoloIATF.Situacao.EM_PROTOCOLO,
        )

    # ======================================
    # DIAGNÓSTICOS E CONCLUSÃO
    # ======================================

    def test_29_aguardar_diagnostico(self):

        self.preparar_inseminacao()

        protocolo = aguardar_diagnostico(
            **self.contexto()
        )

        self.assertEqual(
            protocolo.situacao,
            ProtocoloIATF.Situacao.AGUARDANDO_DIAGNOSTICO,
        )

    def test_30_registrar_diagnostico(self):

        inseminacao = self.preparar_diagnostico()

        diagnostico = self.diagnosticar(
            inseminacao
        )

        self.assertEqual(
            diagnostico.resultado,
            DiagnosticoGestacao.Resultado.POSITIVO,
        )

    def test_31_concluir_com_pendencias(self):

        self.preparar_diagnostico()

        with self.assertRaises(ValidationError):

            concluir_protocolo(
                **self.contexto()
            )

    def test_32_concluir_protocolo(self):

        inseminacao = self.preparar_diagnostico()

        self.diagnosticar(inseminacao)

        protocolo = concluir_protocolo(
            **self.contexto()
        )

        self.assertEqual(
            protocolo.situacao,
            ProtocoloIATF.Situacao.CONCLUIDO,
        )

        self.assertEqual(
            protocolo.data_encerramento,
            self.hoje,
        )

        inseminacao.participante.refresh_from_db()

        self.assertEqual(
            inseminacao.participante.situacao,
            AnimalProtocoloIATF.Situacao.CONCLUIDA,
        )

    # ======================================
    # CANCELAMENTO E EXCLUSÃO
    # ======================================

    def test_33_cancelamento_preserva_historico(self):

        inseminacao = self.preparar_inseminacao()

        protocolo = cancelar_protocolo(
            **self.contexto(),
            justificativa="Cancelamento de teste.",
        )

        self.assertEqual(
            protocolo.situacao,
            ProtocoloIATF.Situacao.CANCELADO,
        )

        self.assertTrue(
            InseminacaoIATF.objects.filter(
                pk=inseminacao.pk,
            ).exists()
        )

    def test_34_excluir_planejamento(self):

        self.incluir()

        self.criar_cronograma()

        excluir_protocolo(
            **self.contexto()
        )

        self.assertFalse(
            ProtocoloIATF.objects.filter(
                pk=self.protocolo.pk,
            ).exists()
        )

    def test_35_impede_excluir_protocolo_executado(self):

        self.preparar_inseminacao()

        with self.assertRaises(ValidationError):

            excluir_protocolo(
                **self.contexto()
            )

