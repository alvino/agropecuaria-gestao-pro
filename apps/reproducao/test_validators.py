
from datetime import date, timedelta

from django.contrib.auth import get_user_model

from django.core.exceptions import (

    PermissionDenied,

    ValidationError,

)

from django.test import TestCase

from django.utils import timezone

from apps.animais.models import Animal

from apps.propriedades.models import MembroCliente

from apps.lotes.services import adicionar_animal_lote

from .test_models import ReproducaoModelsTests

from .models import (

    ProtocoloIATF,

    AnimalProtocoloIATF,

    EtapaProtocoloIATF,

    ExecucaoEtapaIATF,

    InseminacaoIATF,

    DiagnosticoGestacao,

)

from .validators import (

    calcular_idade_meses,

    avaliar_elegibilidade_animal,

    validar_elegibilidade_animal,

    validar_lote_origem,

    validar_cronograma_protocolo,

    validar_transicao_protocolo,

    validar_execucao_etapa,

    validar_inseminacao,

    validar_diagnostico_gestacao,

    validar_exclusao_protocolo,

    validar_responsavel,

    validar_data_realizada,

)

from .permissions import exigir_acesso_protocolo


class ReproducaoValidatorsTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        ReproducaoModelsTests.setUpTestData.__func__(
            cls
        )

        Usuario = get_user_model()

        cls.consulta = Usuario.objects.create_user(

            username="consulta_iatf_validadores",

            email="consulta_iatf_validadores@example.com",

            password="Agro#Teste2026!",

        )

        MembroCliente.objects.create(

            cliente=cls.cliente,

            usuario=cls.consulta,

            papel=MembroCliente.Papel.CONSULTA,

            tipo_acesso=MembroCliente.TipoAcesso.TOTAL,

        )

        cls.hoje = timezone.localdate()

    # ======================================
    # AUXILIARES
    # ======================================

    def participante(self):

        return AnimalProtocoloIATF.objects.create(

            protocolo=self.protocolo,

            animal=self.femea,

        )

    def etapa(
        self,
        ordem=1,
        tipo=EtapaProtocoloIATF.Tipo.MANEJO,
        dias=0,
    ):

        return EtapaProtocoloIATF.objects.create(

            protocolo=self.protocolo,

            nome=f"Etapa {ordem}",

            ordem=ordem,

            tipo=tipo,

            data_prevista=(
                self.hoje + timedelta(days=dias)
            ),

        )

    def cronograma(self):

        manejo = self.etapa()

        inseminacao = self.etapa(

            ordem=2,

            tipo=EtapaProtocoloIATF.Tipo.INSEMINACAO,

        )

        return manejo, inseminacao

    def alterar_situacao(self, situacao):

        self.protocolo.situacao = situacao

        self.protocolo.save()

    def elegibilidade(self, **alteracoes):

        dados = {

            "animal": self.femea,

            "protocolo": self.protocolo,

        }

        dados.update(alteracoes)

        return avaliar_elegibilidade_animal(
            **dados
        )

    def preparar_execucao(self):

        participante = self.participante()

        manejo, inseminacao = self.cronograma()

        self.alterar_situacao(
            ProtocoloIATF.Situacao.EM_ANDAMENTO
        )

        participante.situacao = (
            AnimalProtocoloIATF.Situacao.EM_PROTOCOLO
        )

        participante.save()

        return participante, manejo, inseminacao

    def executar_manejo(self, participante, manejo):

        return ExecucaoEtapaIATF.objects.create(

            participante=participante,

            etapa=manejo,

            situacao=ExecucaoEtapaIATF.Situacao.REALIZADA,

            data_realizacao=self.hoje,

            responsavel=self.admin,

        )

    def preparar_diagnostico(self):

        participante, manejo, etapa = (
            self.preparar_execucao()
        )

        self.executar_manejo(
            participante,
            manejo,
        )

        inseminacao = InseminacaoIATF.objects.create(

            participante=participante,

            responsavel=self.admin,

            data_inseminacao=self.hoje,

        )

        participante.situacao = (
            AnimalProtocoloIATF.Situacao.INSEMINADA
        )

        participante.save()

        self.alterar_situacao(

            ProtocoloIATF.Situacao.AGUARDANDO_DIAGNOSTICO

        )

        return inseminacao

    def validar_diagnostico(
        self,
        inseminacao,
        **alteracoes,
    ):

        dados = {

            "inseminacao": inseminacao,

            "data_diagnostico": self.hoje,

            "resultado": (
                DiagnosticoGestacao.Resultado.POSITIVO
            ),

            "responsavel": self.admin,

            "intervalo_minimo_dias": 0,

        }

        dados.update(alteracoes)

        return validar_diagnostico_gestacao(
            **dados
        )

    # ======================================
    # ELEGIBILIDADE
    # ======================================

    def test_01_femea_elegivel(self):

        self.assertTrue(

            self.elegibilidade()["elegivel"]

        )

    def test_02_macho_bloqueado(self):

        self.assertFalse(

            self.elegibilidade(
                animal=self.macho,
            )["elegivel"]

        )

    def test_03_animal_inativo(self):

        self.femea.situacao = (
            Animal.Situacao.VENDIDO
        )

        self.femea.save()

        self.assertFalse(

            self.elegibilidade()["elegivel"]

        )

    def test_04_animal_externo(self):

        self.assertFalse(

            self.elegibilidade(
                animal=self.femea_externa,
            )["elegivel"]

        )

    def test_05_participacao_duplicada(self):

        self.participante()

        self.assertFalse(

            self.elegibilidade()["elegivel"]

        )

    def test_06_outro_protocolo_aberto(self):

        outro = ProtocoloIATF.objects.create(

            propriedade=self.propriedade,

            nome="Outro protocolo",

            responsavel=self.admin,

        )

        AnimalProtocoloIATF.objects.create(

            animal=self.femea,

            protocolo=outro,

        )

        self.assertFalse(

            self.elegibilidade()["elegivel"]

        )

    def test_07_protocolo_cancelado_anterior(self):

        outro = ProtocoloIATF.objects.create(

            propriedade=self.propriedade,

            nome="Protocolo anterior",

            responsavel=self.admin,

        )

        AnimalProtocoloIATF.objects.create(

            animal=self.femea,

            protocolo=outro,

        )

        outro.situacao = (
            ProtocoloIATF.Situacao.CANCELADO
        )

        outro.save()

        self.assertTrue(

            self.elegibilidade()["elegivel"]

        )

    def test_08_ausencia_nascimento_alerta(self):

        resultado = self.elegibilidade()

        self.assertTrue(
            resultado["elegivel"]
        )

        self.assertIn(

            "Animal sem data de nascimento.",

            resultado["alertas"],

        )

    def test_09_idade_minima_sem_nascimento(self):

        resultado = self.elegibilidade(

            idade_minima_meses=18,

        )

        self.assertFalse(
            resultado["elegivel"]
        )

    def test_10_idade_abaixo_minimo(self):

        self.femea.data_nascimento = (

            self.hoje - timedelta(days=300)

        )

        self.femea.save()

        self.assertFalse(

            self.elegibilidade(
                idade_minima_meses=18,
            )["elegivel"]

        )

    def test_11_calculo_idade_meses(self):

        self.assertEqual(

            calcular_idade_meses(

                date(2024, 1, 15),

                date(2026, 1, 14),

            ),

            23,

        )

    def test_12_calculo_idade_mes_completo(self):

        self.assertEqual(

            calcular_idade_meses(

                date(2024, 1, 15),

                date(2026, 1, 15),

            ),

            24,

        )

    def test_13_validacao_levanta_erro(self):

        with self.assertRaises(ValidationError):

            validar_elegibilidade_animal(

                animal=self.macho,

                protocolo=self.protocolo,

            )

    def test_14_lote_sem_vinculo(self):

        with self.assertRaises(ValidationError):

            validar_lote_origem(

                animal=self.femea,

                lote=self.lote,

                protocolo=self.protocolo,

            )

    def test_15_lote_com_vinculo(self):

        adicionar_animal_lote(

            animal_id=self.femea.pk,

            lote_id=self.lote.pk,

            responsavel=self.admin,

        )

        validar_lote_origem(

            animal=self.femea,

            lote=self.lote,

            protocolo=self.protocolo,

        )

    def test_16_diagnostico_positivo_anterior(self):

        inseminacao = self.preparar_diagnostico()

        DiagnosticoGestacao.objects.create(

            inseminacao=inseminacao,

            resultado=(
                DiagnosticoGestacao.Resultado.POSITIVO
            ),

            responsavel=self.admin,

        )

        self.alterar_situacao(

            ProtocoloIATF.Situacao.CONCLUIDO

        )

        novo = ProtocoloIATF.objects.create(

            propriedade=self.propriedade,

            nome="Novo protocolo",

            responsavel=self.admin,

        )

        resultado = self.elegibilidade(
            protocolo=novo,
        )

        self.assertFalse(
            resultado["elegivel"]
        )

        self.assertTrue(

            any(

                "diagnóstico positivo" in erro

                for erro in resultado["impedimentos"]

            )

        )

    # ======================================
    # CRONOGRAMA
    # ======================================

    def test_17_cronograma_vazio(self):

        with self.assertRaises(ValidationError):

            validar_cronograma_protocolo(
                self.protocolo
            )

    def test_18_cronograma_sem_inseminacao(self):

        self.etapa()

        with self.assertRaises(ValidationError):

            validar_cronograma_protocolo(
                self.protocolo
            )

    def test_19_cronograma_valido(self):

        self.cronograma()

        self.assertEqual(

            len(
                validar_cronograma_protocolo(
                    self.protocolo
                )
            ),

            2,

        )

    def test_20_cronograma_fora_de_ordem(self):

        self.etapa(
            dias=5,
        )

        self.etapa(

            ordem=2,

            tipo=EtapaProtocoloIATF.Tipo.INSEMINACAO,

            dias=2,

        )

        with self.assertRaises(ValidationError):

            validar_cronograma_protocolo(
                self.protocolo
            )

    # ======================================
    # TRANSIÇÕES
    # ======================================

    def test_21_inicio_sem_participantes(self):

        self.cronograma()

        with self.assertRaises(ValidationError):

            validar_transicao_protocolo(

                protocolo=self.protocolo,

                nova_situacao=(
                    ProtocoloIATF.Situacao.EM_ANDAMENTO
                ),

            )

    def test_22_inicio_valido(self):

        self.participante()

        self.cronograma()

        validar_transicao_protocolo(

            protocolo=self.protocolo,

            nova_situacao=(
                ProtocoloIATF.Situacao.EM_ANDAMENTO
            ),

        )

    def test_23_transicao_invalida(self):

        with self.assertRaises(ValidationError):

            validar_transicao_protocolo(

                protocolo=self.protocolo,

                nova_situacao=(
                    ProtocoloIATF.Situacao.CONCLUIDO
                ),

            )

    def test_24_cancelamento_sem_justificativa(self):

        with self.assertRaises(ValidationError):

            validar_transicao_protocolo(

                protocolo=self.protocolo,

                nova_situacao=(
                    ProtocoloIATF.Situacao.CANCELADO
                ),

            )

    def test_25_cancelamento_justificado(self):

        validar_transicao_protocolo(

            protocolo=self.protocolo,

            nova_situacao=(
                ProtocoloIATF.Situacao.CANCELADO
            ),

            justificativa="Cancelamento de teste.",

        )

    # ======================================
    # PROCEDIMENTOS E INSEMINAÇÃO
    # ======================================

    def test_26_execucao_valida(self):

        participante, manejo, etapa = (
            self.preparar_execucao()
        )

        validar_execucao_etapa(

            participante=participante,

            etapa=manejo,

            data_realizacao=self.hoje,

            responsavel=self.admin,

        )

    def test_27_execucao_futura(self):

        participante, manejo, etapa = (
            self.preparar_execucao()
        )

        with self.assertRaises(ValidationError):

            validar_execucao_etapa(

                participante=participante,

                etapa=manejo,

                data_realizacao=(
                    self.hoje + timedelta(days=1)
                ),

                responsavel=self.admin,

            )

    def test_28_inseminacao_sem_etapas_anteriores(self):

        participante, manejo, etapa = (
            self.preparar_execucao()
        )

        with self.assertRaises(ValidationError):

            validar_inseminacao(

                participante=participante,

                data_inseminacao=self.hoje,

                responsavel=self.admin,

            )

    def test_29_inseminacao_valida(self):

        participante, manejo, etapa = (
            self.preparar_execucao()
        )

        self.executar_manejo(
            participante,
            manejo,
        )

        resultado = validar_inseminacao(

            participante=participante,

            data_inseminacao=self.hoje,

            responsavel=self.admin,

        )

        self.assertEqual(
            resultado,
            etapa,
        )

    def test_30_inseminacao_duplicada(self):

        inseminacao = self.preparar_diagnostico()

        with self.assertRaises(ValidationError):

            validar_inseminacao(

                participante=inseminacao.participante,

                data_inseminacao=self.hoje,

                responsavel=self.admin,

            )

    # ======================================
    # DIAGNÓSTICOS
    # ======================================

    def test_31_diagnostico_valido(self):

        inseminacao = self.preparar_diagnostico()

        self.validar_diagnostico(
            inseminacao
        )

    def test_32_diagnostico_futuro(self):

        inseminacao = self.preparar_diagnostico()

        with self.assertRaises(ValidationError):

            self.validar_diagnostico(

                inseminacao,

                data_diagnostico=(
                    self.hoje + timedelta(days=1)
                ),

            )

    def test_33_intervalo_insuficiente(self):

        inseminacao = self.preparar_diagnostico()

        with self.assertRaises(ValidationError):

            self.validar_diagnostico(

                inseminacao,

                intervalo_minimo_dias=30,

            )

    def test_34_conclusao_sem_diagnostico(self):

        self.preparar_diagnostico()

        with self.assertRaises(ValidationError):

            validar_transicao_protocolo(

                protocolo=self.protocolo,

                nova_situacao=(
                    ProtocoloIATF.Situacao.CONCLUIDO
                ),

            )

    def test_35_conclusao_com_diagnostico(self):

        inseminacao = self.preparar_diagnostico()

        DiagnosticoGestacao.objects.create(

            inseminacao=inseminacao,

            resultado=(
                DiagnosticoGestacao.Resultado.POSITIVO
            ),

            responsavel=self.admin,

        )

        validar_transicao_protocolo(

            protocolo=self.protocolo,

            nova_situacao=(
                ProtocoloIATF.Situacao.CONCLUIDO
            ),

        )

    # ======================================
    # EXCLUSÃO E PERMISSÕES
    # ======================================

    def test_36_exclusao_planejamento(self):

        validar_exclusao_protocolo(
            self.protocolo
        )

    def test_37_bloqueia_exclusao_executado(self):

        self.preparar_diagnostico()

        with self.assertRaises(ValidationError):

            validar_exclusao_protocolo(
                self.protocolo
            )

    def test_38_permissao_administrador(self):

        exigir_acesso_protocolo(

            usuario=self.admin,

            cliente_id=self.cliente.pk,

            protocolo=self.protocolo,

            permissao=(
                "reproducao.change_protocoloiatf"
            ),

        )

    def test_39_consulta_nao_altera(self):

        with self.assertRaises(PermissionDenied):

            exigir_acesso_protocolo(

                usuario=self.consulta,

                cliente_id=self.cliente.pk,

                protocolo=self.protocolo,

                permissao=(
                    "reproducao.change_protocoloiatf"
                ),

            )

    def test_40_bloqueia_cliente_externo(self):

        with self.assertRaises(PermissionDenied):

            exigir_acesso_protocolo(

                usuario=self.admin,

                cliente_id=self.cliente_externo.pk,

                protocolo=self.protocolo,

            )

