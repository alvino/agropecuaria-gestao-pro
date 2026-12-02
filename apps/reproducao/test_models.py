
from datetime import timedelta

from django.contrib.auth import get_user_model

from django.core.exceptions import ValidationError

from django.db.models.deletion import ProtectedError

from django.test import TestCase

from django.utils import timezone

from apps.propriedades.models import (
    Cliente,
    Propriedade,
    MembroCliente,
)

from apps.animais.models import Animal

from apps.lotes.models import Lote

from .models import (
    ProtocoloIATF,
    AnimalProtocoloIATF,
    EtapaProtocoloIATF,
    ExecucaoEtapaIATF,
    InseminacaoIATF,
    DiagnosticoGestacao,
)


class ReproducaoModelsTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        Usuario = get_user_model()

        cls.admin = Usuario.objects.create_user(

            username="admin_reproducao_models",

            email="admin_reproducao_models@example.com",

            password="Agro#Teste2026!",

        )

        cls.cliente = Cliente.objects.create(

            nome="Cliente Reprodução",

        )

        cls.cliente_externo = Cliente.objects.create(

            nome="Cliente Reprodução Externo",

        )

        MembroCliente.objects.create(

            cliente=cls.cliente,

            usuario=cls.admin,

            papel=MembroCliente.Papel.ADMINISTRADOR,

        )

        cls.propriedade = Propriedade.objects.create(

            cliente=cls.cliente,

            nome="Fazenda Reprodução",

            municipio="Alto Horizonte",

            estado="GO",

        )

        cls.propriedade_externa = (
            Propriedade.objects.create(

                cliente=cls.cliente_externo,

                nome="Fazenda Externa IATF",

                municipio="Brasília",

                estado="DF",

            )
        )

        cls.lote = Lote.objects.create(

            propriedade=cls.propriedade,

            nome="Lote Matrizes",

            finalidade=Lote.Finalidade.REPRODUCAO,

        )

        cls.lote_externo = Lote.objects.create(

            propriedade=cls.propriedade_externa,

            nome="Lote Externo",

        )

        cls.femea = Animal.objects.create(

            propriedade=cls.propriedade,

            identificacao="IATF001",

            sexo=Animal.Sexo.FEMEA,

            raca="Nelore",

        )

        cls.macho = Animal.objects.create(

            propriedade=cls.propriedade,

            identificacao="IATF002",

            sexo=Animal.Sexo.MACHO,

            raca="Nelore",

        )

        cls.femea_externa = Animal.objects.create(

            propriedade=cls.propriedade_externa,

            identificacao="IATF003",

            sexo=Animal.Sexo.FEMEA,

            raca="Nelore",

        )

        cls.protocolo = ProtocoloIATF.objects.create(

            propriedade=cls.propriedade,

            nome="Protocolo IATF 001",

            responsavel=cls.admin,

            lote_referencia=cls.lote,

            data_inicio=timezone.localdate(),

        )

    # ======================================
    # FUNÇÕES AUXILIARES
    # ======================================

    def criar_protocolo(self, **alteracoes):

        dados = {

            "propriedade": self.propriedade,

            "nome": "Novo protocolo",

            "responsavel": self.admin,

        }

        dados.update(alteracoes)

        return ProtocoloIATF.objects.create(
            **dados
        )

    def criar_participante(self, **alteracoes):

        dados = {

            "protocolo": self.protocolo,

            "animal": self.femea,

            "lote_origem": self.lote,

        }

        dados.update(alteracoes)

        return AnimalProtocoloIATF.objects.create(
            **dados
        )

    def criar_etapa(self, **alteracoes):

        dados = {

            "protocolo": self.protocolo,

            "nome": "Manejo inicial",

            "ordem": 1,

            "data_prevista": timezone.localdate(),

        }

        dados.update(alteracoes)

        return EtapaProtocoloIATF.objects.create(
            **dados
        )

    def criar_inseminacao(self, **alteracoes):

        participante = self.criar_participante()

        dados = {

            "participante": participante,

            "responsavel": self.admin,

            "data_inseminacao": timezone.localdate(),

        }

        dados.update(alteracoes)

        return InseminacaoIATF.objects.create(
            **dados
        )

    # ======================================
    # PROTOCOLOS
    # ======================================

    def test_01_criar_protocolo(self):

        self.assertIsNotNone(
            self.protocolo.pk
        )

        self.assertEqual(

            self.protocolo.situacao,

            ProtocoloIATF.Situacao.PLANEJADO,

        )

    def test_02_normalizar_nome(self):

        protocolo = self.criar_protocolo(

            nome="  Protocolo Teste  ",

        )

        self.assertEqual(

            protocolo.nome,

            "Protocolo Teste",

        )

    def test_03_nome_obrigatorio(self):

        with self.assertRaises(ValidationError):

            self.criar_protocolo(
                nome="   ",
            )

    def test_04_propriedade_inativa(self):

        Propriedade.objects.filter(

            pk=self.propriedade.pk,

        ).update(
            ativa=False,
        )

        self.propriedade.refresh_from_db()

        with self.assertRaises(ValidationError):

            self.criar_protocolo()

    def test_05_lote_outra_propriedade(self):

        with self.assertRaises(ValidationError):

            self.criar_protocolo(

                lote_referencia=self.lote_externo,

            )

    def test_06_protocolo_sem_lote(self):

        protocolo = self.criar_protocolo(

            lote_referencia=None,

        )

        self.assertIsNone(
            protocolo.lote_referencia
        )

    def test_07_planejamento_futuro(self):

        protocolo = self.criar_protocolo(

            data_inicio=(

                timezone.localdate()

                + timedelta(days=10)

            ),

        )

        self.assertIsNotNone(protocolo.pk)

    def test_08_encerramento_anterior_inicio(self):

        with self.assertRaises(ValidationError):

            self.criar_protocolo(

                data_inicio=timezone.localdate(),

                data_encerramento=(

                    timezone.localdate()

                    - timedelta(days=1)

                ),

            )

    def test_09_propriedade_imutavel(self):

        self.protocolo.propriedade = (
            self.propriedade_externa
        )

        self.protocolo.lote_referencia = None

        with self.assertRaises(ValidationError):

            self.protocolo.save()

    # ======================================
    # PARTICIPANTES
    # ======================================

    def test_10_incluir_femea(self):

        participante = self.criar_participante()

        self.assertEqual(

            participante.animal,

            self.femea,

        )

    def test_11_impede_macho(self):

        with self.assertRaises(ValidationError):

            self.criar_participante(

                animal=self.macho,

            )

    def test_12_impede_animal_inativo(self):

        Animal.objects.filter(

            pk=self.femea.pk,

        ).update(

            situacao=Animal.Situacao.VENDIDO,

        )

        self.femea.refresh_from_db()

        with self.assertRaises(ValidationError):

            self.criar_participante()

    def test_13_impede_animal_externo(self):

        with self.assertRaises(ValidationError):

            self.criar_participante(

                animal=self.femea_externa,

            )

    def test_14_impede_participante_duplicado(self):

        self.criar_participante()

        with self.assertRaises(ValidationError):

            self.criar_participante()

    def test_15_impede_protocolo_encerrado(self):

        self.protocolo.situacao = (
            ProtocoloIATF.Situacao.CANCELADO
        )

        self.protocolo.save()

        with self.assertRaises(ValidationError):

            self.criar_participante()

    def test_16_impede_lote_origem_externo(self):

        with self.assertRaises(ValidationError):

            self.criar_participante(

                lote_origem=self.lote_externo,

            )

    def test_17_preserva_relacionamento(self):

        participante = self.criar_participante()

        participante.animal = self.macho

        with self.assertRaises(ValidationError):

            participante.save()

    # ======================================
    # ETAPAS
    # ======================================

    def test_18_criar_etapa(self):

        etapa = self.criar_etapa()

        self.assertEqual(
            etapa.ordem,
            1,
        )

    def test_19_impede_ordem_zero(self):

        with self.assertRaises(ValidationError):

            self.criar_etapa(
                ordem=0,
            )

    def test_20_impede_ordem_duplicada(self):

        self.criar_etapa()

        with self.assertRaises(ValidationError):

            self.criar_etapa()

    def test_21_etapa_anterior_inicio(self):

        with self.assertRaises(ValidationError):

            self.criar_etapa(

                data_prevista=(

                    timezone.localdate()

                    - timedelta(days=1)

                ),

            )

    # ======================================
    # EXECUÇÃO DAS ETAPAS
    # ======================================

    def test_22_execucao_pendente(self):

        participante = self.criar_participante()

        etapa = self.criar_etapa()

        execucao = ExecucaoEtapaIATF.objects.create(

            participante=participante,

            etapa=etapa,

        )

        self.assertEqual(

            execucao.situacao,

            ExecucaoEtapaIATF.Situacao.PENDENTE,

        )

    def test_23_execucao_realizada(self):

        participante = self.criar_participante()

        etapa = self.criar_etapa()

        execucao = ExecucaoEtapaIATF.objects.create(

            participante=participante,

            etapa=etapa,

            situacao=(
                ExecucaoEtapaIATF.Situacao.REALIZADA
            ),

            data_realizacao=timezone.localdate(),

            responsavel=self.admin,

        )

        self.assertIsNotNone(
            execucao.pk
        )

    def test_24_execucao_outro_protocolo(self):

        participante = self.criar_participante()

        protocolo = self.criar_protocolo()

        etapa = self.criar_etapa(

            protocolo=protocolo,

        )

        with self.assertRaises(ValidationError):

            ExecucaoEtapaIATF.objects.create(

                participante=participante,

                etapa=etapa,

            )

    def test_25_execucao_sem_data(self):

        participante = self.criar_participante()

        etapa = self.criar_etapa()

        with self.assertRaises(ValidationError):

            ExecucaoEtapaIATF.objects.create(

                participante=participante,

                etapa=etapa,

                situacao=(
                    ExecucaoEtapaIATF.Situacao.REALIZADA
                ),

                responsavel=self.admin,

            )

    # ======================================
    # INSEMINAÇÃO
    # ======================================

    def test_26_criar_inseminacao(self):

        inseminacao = self.criar_inseminacao()

        self.assertIsNotNone(
            inseminacao.pk
        )

    def test_27_impede_inseminacao_futura(self):

        with self.assertRaises(ValidationError):

            self.criar_inseminacao(

                data_inseminacao=(

                    timezone.localdate()

                    + timedelta(days=1)

                ),

            )

    # ======================================
    # DIAGNÓSTICOS
    # ======================================

    def test_28_criar_diagnostico(self):

        inseminacao = self.criar_inseminacao()

        diagnostico = DiagnosticoGestacao.objects.create(

            inseminacao=inseminacao,

            resultado=(
                DiagnosticoGestacao.Resultado.POSITIVO
            ),

            responsavel=self.admin,

        )

        self.assertIsNotNone(
            diagnostico.pk
        )

    def test_29_diagnostico_anterior_inseminacao(self):

        inseminacao = self.criar_inseminacao()

        with self.assertRaises(ValidationError):

            DiagnosticoGestacao.objects.create(

                inseminacao=inseminacao,

                data_diagnostico=(

                    timezone.localdate()

                    - timedelta(days=1)

                ),

                resultado=(
                    DiagnosticoGestacao.Resultado.NEGATIVO
                ),

                responsavel=self.admin,

            )

    # ======================================
    # PROTEÇÃO DO HISTÓRICO
    # ======================================

    def test_30_protege_protocolo_com_participantes(self):

        self.criar_participante()

        with self.assertRaises(ProtectedError):

            self.protocolo.delete()
