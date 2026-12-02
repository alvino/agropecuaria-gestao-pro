from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
from django.test import TestCase
from django.utils import timezone

from apps.lotes.services import adicionar_animal_lote
from apps.usuarios.permissions import possui_permissao
from . import test_services
from . import selectors as s
from .models import ProtocoloIATF, AnimalProtocoloIATF, EtapaProtocoloIATF, DiagnosticoGestacao
from .services import (incluir_animais_protocolo, cadastrar_etapa, iniciar_protocolo,
                       registrar_inseminacao, aguardar_diagnostico, registrar_diagnostico)


class ReproducaoSelectorsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_services.ReproducaoServicesTests.setUpTestData.__func__(cls)
        cls.externo = ProtocoloIATF.objects.create(propriedade=cls.propriedade_externa,
            nome='Protocolo externo', responsavel=cls.admin)

    def contexto(self, **kwargs):
        return dict(usuario=self.admin, cliente_id=self.cliente.pk, **kwargs)

    def detalhe(self, **kwargs):
        return self.contexto(protocolo_id=self.protocolo.pk, **kwargs)

    def incluir(self):
        return incluir_animais_protocolo(**self.detalhe(), animais_ids=[self.femea.pk])[0]

    def inseminar(self):
        p = self.incluir()
        cadastrar_etapa(**self.detalhe(), nome='Inseminação', ordem=1,
            tipo=EtapaProtocoloIATF.Tipo.INSEMINACAO, data_prevista=self.hoje)
        iniciar_protocolo(**self.detalhe())
        i = registrar_inseminacao(**self.detalhe(), participante_id=p.pk)
        aguardar_diagnostico(**self.detalhe())
        return i

    def diagnosticar(self, i, resultado):
        return registrar_diagnostico(**self.detalhe(), inseminacao_id=i.pk,
            resultado=resultado, intervalo_minimo_dias=0)

    def test_01_protocolos_autorizados(self):
        self.assertEqual(list(s.protocolos_autorizados(**self.contexto())), [self.protocolo])

    def test_02_contexto_propriedade(self):
        self.assertFalse(s.protocolos_autorizados(**self.contexto(propriedade_id=self.propriedade_externa.pk)).exists())

    def test_03_cliente_externo(self):
        with self.assertRaises(Http404):
            s.obter_protocolo(**self.contexto(protocolo_id=self.externo.pk))

    def test_04_cliente_invalido(self):
        with self.assertRaises(ValidationError):
            s.protocolos_autorizados(usuario=self.admin, cliente_id=None)

    def test_05_sem_permissao(self):
        with patch('apps.reproducao.selectors.possui_permissao', return_value=False):
            with self.assertRaises(PermissionDenied):
                s.protocolos_autorizados(**self.contexto())

    def test_06_consulta_autorizada(self):
        self.assertTrue(s.protocolos_autorizados(usuario=self.consulta, cliente_id=self.cliente.pk).exists())

    def test_07_busca_nome(self):
        self.assertTrue(s.listar_protocolos(**self.contexto(), filtros={'busca': self.protocolo.nome}).exists())

    def test_08_busca_sem_resultado(self):
        self.assertFalse(s.listar_protocolos(**self.contexto(), filtros={'busca': 'ZZZ'}).exists())

    def test_09_filtro_abertos(self):
        self.assertEqual(s.listar_protocolos(**self.contexto(), filtros={'situacao':'abertos'}).count(), 1)

    def test_10_filtro_concluidos(self):
        self.assertFalse(s.listar_protocolos(**self.contexto(), filtros={'situacao':'concluido'}).exists())

    def test_11_filtro_invalido(self):
        with self.assertRaises(ValidationError):
            s.listar_protocolos(**self.contexto(), filtros={'situacao':'errada'})

    def test_12_periodo(self):
        self.assertEqual(s.listar_protocolos(**self.contexto(), filtros={'data_inicio':self.hoje.isoformat(),'data_fim':self.hoje}).count(),1)

    def test_13_periodo_invertido(self):
        with self.assertRaises(ValidationError):
            s.listar_protocolos(**self.contexto(), filtros={'data_inicio':self.hoje,'data_fim':self.hoje-timedelta(days=1)})

    def test_14_femeas_disponiveis(self):
        self.assertEqual(set(s.listar_femeas_disponiveis(**self.detalhe()).values_list('pk',flat=True)), {self.femea.pk,self.segunda_femea.pk})

    def test_15_exclui_ja_selecionada(self):
        self.incluir()
        self.assertFalse(s.listar_femeas_disponiveis(**self.detalhe()).filter(pk=self.femea.pk).exists())

    def test_16_idade_desconhecida(self):
        self.assertFalse(s.listar_femeas_disponiveis(**self.detalhe(), idade_minima_meses=18).exists())

    def test_17_femeas_por_lote(self):
        adicionar_animal_lote(animal_id=self.femea.pk,lote_id=self.lote.pk,responsavel=self.admin)
        self.assertEqual(list(s.listar_femeas_por_lote(**self.detalhe(),lote_id=self.lote.pk)),[self.femea])

    def test_18_lote_externo(self):
        with self.assertRaises(Http404):
            s.listar_femeas_por_lote(**self.detalhe(),lote_id=self.lote_externo.pk)

    def test_19_participantes(self):
        p=self.incluir()
        self.assertEqual(list(s.listar_participantes(**self.detalhe())),[p])

    def test_20_participantes_filtro(self):
        self.incluir()
        self.assertFalse(s.listar_participantes(**self.detalhe(),situacao='inseminada').exists())

    def test_21_etapas_ordem(self):
        for ordem in (2,1):
            cadastrar_etapa(**self.detalhe(), nome=f'Etapa {ordem}', ordem=ordem,data_prevista=self.hoje)
        self.assertEqual(list(s.listar_etapas_protocolo(**self.detalhe()).values_list('ordem',flat=True)),[1,2])

    def test_22_execucoes_pendentes(self):
        self.incluir()
        cadastrar_etapa(**self.detalhe(),nome='Inseminação',ordem=1,tipo=EtapaProtocoloIATF.Tipo.INSEMINACAO,data_prevista=self.hoje)
        iniciar_protocolo(**self.detalhe())
        self.assertEqual(s.listar_execucoes_pendentes(**self.detalhe()).count(),1)

    def test_23_inseminacoes(self):
        i=self.inseminar()
        self.assertEqual(list(s.listar_inseminacoes(**self.detalhe())),[i])

    def test_24_diagnostico_pendente(self):
        i=self.inseminar()
        self.assertEqual(list(s.listar_diagnosticos_pendentes(**self.detalhe())),[i])

    def test_25_inconclusivo_pendente(self):
        i=self.inseminar()
        self.diagnosticar(i,DiagnosticoGestacao.Resultado.INCONCLUSIVO)
        self.assertEqual(s.listar_diagnosticos_pendentes(**self.detalhe()).count(),1)

    def test_26_positivo_nao_pendente(self):
        i=self.inseminar()
        self.diagnosticar(i,DiagnosticoGestacao.Resultado.POSITIVO)
        self.assertFalse(s.listar_diagnosticos_pendentes(**self.detalhe()).exists())

    def test_27_resumo_vazio(self):
        r=s.obter_resumo_protocolo(**self.detalhe())
        self.assertEqual(r['total_participantes'],0)
        self.assertIsNone(r['taxa_prenhez'])

    def test_28_resumo_positivo(self):
        i=self.inseminar()
        self.diagnosticar(i,DiagnosticoGestacao.Resultado.POSITIVO)
        r=s.obter_resumo_protocolo(**self.detalhe())
        self.assertEqual(r['positivas'],1)
        self.assertEqual(r['taxa_prenhez'],Decimal('100.00'))

    def test_29_resumo_pendente(self):
        self.inseminar()
        r=s.obter_resumo_protocolo(**self.detalhe())
        self.assertEqual(r['pendentes'],1)
        self.assertIsNone(r['taxa_prenhez'])
        self.assertEqual(r['taxa_prenhez_inseminadas'],Decimal('0.00'))

    def test_30_historico_animal(self):
        self.inseminar()
        r=s.obter_historico_reprodutivo(**self.contexto(),animal_id=self.femea.pk)
        self.assertEqual(r['participacoes'].count(),1)
        self.assertEqual(r['inseminacoes'].count(),1)

    def test_31_historico_externo(self):
        with self.assertRaises(Http404):
            s.obter_historico_reprodutivo(**self.contexto(),animal_id=self.femea_externa.pk)

    def test_32_resumo_geral(self):
        self.inseminar()
        r=s.obter_resumo_iatf(**self.contexto())
        self.assertEqual(r['total_protocolos'],1)
        self.assertEqual(r['inseminadas'],1)

    def test_33_sem_permissao_diagnostico(self):
        def verificar(usuario, permissao, cliente_id=None):
            return permissao != 'reproducao.view_diagnosticogestacao' and possui_permissao(usuario,permissao,cliente_id=cliente_id)
        with patch('apps.reproducao.selectors.possui_permissao',side_effect=verificar):
            with self.assertRaises(PermissionDenied):
                s.obter_resumo_protocolo(**self.detalhe())

    def test_34_diagnosticos_filtro(self):
        i=self.inseminar()
        d=self.diagnosticar(i,DiagnosticoGestacao.Resultado.NEGATIVO)
        self.assertEqual(list(s.listar_diagnosticos(**self.detalhe(),resultado='negativo')),[d])

    def test_35_consultas_nao_gravam(self):
        self.incluir()
        antes=list(AnimalProtocoloIATF.objects.order_by('pk').values())
        s.listar_femeas_disponiveis(**self.detalhe())
        s.obter_resumo_iatf(**self.contexto())
        self.assertEqual(antes,list(AnimalProtocoloIATF.objects.order_by('pk').values()))
