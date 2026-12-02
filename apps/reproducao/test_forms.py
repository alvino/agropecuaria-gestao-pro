from datetime import timedelta
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.http import Http404
from apps.lotes.services import adicionar_animal_lote
from . import test_services, services
from .models import ProtocoloIATF, EtapaProtocoloIATF, DiagnosticoGestacao
from .forms import (ProtocoloIATFForm, FiltroProtocolosForm, EtapaProtocoloForm,
                    CancelamentoProtocoloForm, ExclusaoProtocoloForm)
from .participantes_forms import SelecaoIndividualForm, SelecaoPorLoteForm
from .acompanhamento_forms import ExecucaoEtapaForm, InseminacaoForm, DiagnosticoGestacaoForm


class ReproducaoFormsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_services.ReproducaoServicesTests.setUpTestData.__func__(cls)

    def ctx(self, detalhe=True, **alteracoes):
        d = dict(usuario=self.admin, cliente_id=self.cliente.pk)
        if detalhe:
            d['protocolo_id'] = self.protocolo.pk
        d.update(alteracoes)
        return d

    def protocolo_form(self, **alteracoes):
        d = dict(propriedade=self.propriedade.pk, nome='Novo IATF', data_inicio=self.hoje)
        d.update(alteracoes)
        return ProtocoloIATFForm(data=d, **self.ctx(False))

    def individual(self, **alteracoes):
        d = dict(animal=self.femea.pk, confirmacao=True)
        d.update(alteracoes)
        return SelecaoIndividualForm(data=d, **self.ctx())

    def coletiva(self, **alteracoes):
        d = dict(lote=self.lote.pk, animais=[self.femea.pk], confirmacao=True)
        d.update(alteracoes)
        return SelecaoPorLoteForm(data=d, **self.ctx())

    def vincular(self, animal=None):
        adicionar_animal_lote(animal_id=(animal or self.femea).pk, lote_id=self.lote.pk, responsavel=self.admin)

    def preparar(self):
        p = self.individual().save()
        e = services.cadastrar_etapa(**self.ctx(), nome='Manejo', ordem=1, data_prevista=self.hoje)
        i = services.cadastrar_etapa(**self.ctx(), nome='Inseminação', ordem=2, data_prevista=self.hoje,
                                     tipo=EtapaProtocoloIATF.Tipo.INSEMINACAO)
        services.iniciar_protocolo(**self.ctx())
        return p,e,i

    def executar(self,p,e):
        return ExecucaoEtapaForm(data=dict(participante=p.pk, etapa=e.pk, data_realizacao=self.hoje), **self.ctx()).save()

    def inseminar(self):
        p,e,i = self.preparar()
        self.executar(p,e)
        ins = InseminacaoForm(data=dict(participante=p.pk,data_inseminacao=self.hoje), **self.ctx()).save()
        services.aguardar_diagnostico(**self.ctx())
        return ins

    def diagnostico(self, ins, **alteracoes):
        d = dict(inseminacao=ins.pk, data_diagnostico=self.hoje, resultado=DiagnosticoGestacao.Resultado.POSITIVO,
                 metodo=DiagnosticoGestacao.Metodo.ULTRASSONOGRAFIA)
        d.update(alteracoes)
        return DiagnosticoGestacaoForm(data=d, intervalo_minimo_dias=0, **self.ctx())

    def test_01_cadastrar(self):
        f = self.protocolo_form()
        self.assertTrue(f.is_valid(), f.errors)
        self.assertEqual(f.save().responsavel,self.admin)

    def test_02_nome_obrigatorio(self):
        self.assertFalse(self.protocolo_form(nome=' ').is_valid())

    def test_03_propriedade_externa(self):
        self.assertFalse(self.protocolo_form(propriedade=self.propriedade_externa.pk).is_valid())

    def test_04_lote_externo(self):
        self.assertFalse(self.protocolo_form(lote_referencia=self.lote_externo.pk).is_valid())

    def test_05_data_invalida(self):
        self.assertFalse(self.protocolo_form(data_inicio='abc').is_valid())

    def test_06_consulta_nao_cadastra(self):
        with self.assertRaises(PermissionDenied):
            ProtocoloIATFForm(**self.ctx(False,usuario=self.consulta))

    def test_07_edicao_preserva_propriedade(self):
        f = ProtocoloIATFForm(data=dict(propriedade=self.propriedade_externa.pk,nome='Editado',data_inicio=self.hoje), **self.ctx())
        self.assertTrue(f.is_valid(), f.errors)
        self.assertEqual(f.save().propriedade_id,self.propriedade.pk)

    def test_08_filtro_propriedade(self):
        f = FiltroProtocolosForm(data={'propriedade':self.propriedade.pk},**self.ctx(False))
        self.assertEqual(f.obter_filtros()['propriedade'],self.propriedade.pk)

    def test_09_filtro_periodo_invertido(self):
        f = FiltroProtocolosForm(data={'data_inicio':self.hoje,'data_fim':self.hoje-timedelta(days=1)},**self.ctx(False))
        self.assertFalse(f.is_valid())

    def test_10_filtro_invalido(self):
        self.assertFalse(FiltroProtocolosForm(data={'situacao':'invalido'},**self.ctx(False)).is_valid())

    def test_11_individual(self):
        self.assertEqual(self.individual().save().animal,self.femea)

    def test_12_macho(self):
        self.assertFalse(self.individual(animal=self.macho.pk).is_valid())

    def test_13_animal_externo(self):
        self.assertFalse(self.individual(animal=self.femea_externa.pk).is_valid())

    def test_14_confirmacao(self):
        self.assertFalse(self.individual(confirmacao=False).is_valid())

    def test_15_duplicado(self):
        self.individual().save()
        self.assertFalse(self.individual().is_valid())

    def test_16_coletiva(self):
        self.vincular(); self.vincular(self.segunda_femea)
        f = self.coletiva(animais=[self.femea.pk,self.segunda_femea.pk])
        self.assertTrue(f.is_valid(),f.errors)
        self.assertEqual(len(f.save()),2)

    def test_17_sem_vinculo(self):
        self.assertFalse(self.coletiva().is_valid())

    def test_18_lote_externo(self):
        self.assertFalse(self.coletiva(lote=self.lote_externo.pk).is_valid())

    def test_19_coletiva_duplicada(self):
        self.vincular()
        self.assertFalse(self.coletiva(animais=[self.femea.pk]*2).is_valid())

    def test_20_coletiva_limite(self):
        self.vincular()
        self.assertFalse(self.coletiva(animais=[self.femea.pk]*501).is_valid())

    def test_21_etapa(self):
        f = EtapaProtocoloForm(data=dict(nome='Manejo',ordem=1,tipo='manejo',data_prevista=self.hoje),**self.ctx())
        self.assertEqual(f.save().ordem,1)

    def test_22_etapa_data_anterior(self):
        f = EtapaProtocoloForm(data=dict(nome='Manejo',ordem=1,tipo='manejo',data_prevista=self.hoje-timedelta(days=1)),**self.ctx())
        self.assertFalse(f.is_valid())

    def test_23_execucao(self):
        p,e,i = self.preparar()
        self.assertEqual(self.executar(p,e).responsavel,self.admin)

    def test_24_execucao_futura(self):
        p,e,i = self.preparar()
        f = ExecucaoEtapaForm(data=dict(participante=p.pk,etapa=e.pk,data_realizacao=self.hoje+timedelta(days=1)),**self.ctx())
        self.assertFalse(f.is_valid())

    def test_25_etapa_inseminacao_bloqueada(self):
        p,e,i = self.preparar()
        f = ExecucaoEtapaForm(data=dict(participante=p.pk,etapa=i.pk,data_realizacao=self.hoje),**self.ctx())
        self.assertFalse(f.is_valid())

    def test_26_inseminacao_sem_manejo(self):
        p,e,i = self.preparar()
        f = InseminacaoForm(data=dict(participante=p.pk,data_inseminacao=self.hoje),**self.ctx())
        self.assertFalse(f.is_valid())

    def test_27_diagnostico(self):
        ins = self.inseminar()
        self.assertEqual(self.diagnostico(ins).save().resultado,DiagnosticoGestacao.Resultado.POSITIVO)

    def test_28_diagnostico_futuro(self):
        ins = self.inseminar()
        self.assertFalse(self.diagnostico(ins,data_diagnostico=self.hoje+timedelta(days=1)).is_valid())

    def test_29_cancelamento(self):
        f = CancelamentoProtocoloForm(data=dict(justificativa='Teste',confirmacao=True),**self.ctx())
        self.assertEqual(f.save().situacao,ProtocoloIATF.Situacao.CANCELADO)

    def test_30_cancelamento_sem_justificativa(self):
        self.assertFalse(CancelamentoProtocoloForm(data=dict(confirmacao=True),**self.ctx()).is_valid())

    def test_31_exclusao(self):
        ExclusaoProtocoloForm(data=dict(confirmacao=True),**self.ctx()).save()
        self.assertFalse(ProtocoloIATF.objects.filter(pk=self.protocolo.pk).exists())

    def test_32_exclusao_sem_confirmacao(self):
        self.assertFalse(ExclusaoProtocoloForm(data={},**self.ctx()).is_valid())

    def test_33_formulario_invalido_nao_grava(self):
        with self.assertRaises(ValidationError):
            self.individual(confirmacao=False).save()
        self.assertFalse(self.protocolo.participantes.exists())

    def test_34_revalidacao_no_save(self):
        f = self.individual()
        self.assertTrue(f.is_valid(),f.errors)
        self.individual().save()
        with self.assertRaises(ValidationError):
            f.save()

    def test_35_contexto_externo(self):
        with self.assertRaises(Http404):
            SelecaoIndividualForm(**self.ctx(propriedade_id=self.propriedade_externa.pk))
