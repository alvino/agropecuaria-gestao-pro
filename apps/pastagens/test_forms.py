from datetime import timedelta
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
from django.test import TestCase
from . import test_validators, services as svc
from .forrageiras_forms import ForrageiraForm, AtividadeForrageiraForm
from .pastos_forms import PastoForm, AtividadePastoForm
from .piquetes_forms import PiqueteForm, AtividadePiqueteForm
from .ocupacoes_forms import EntradaOcupacaoForm, SaidaOcupacaoForm, TransferenciaOcupacaoForm
from .avaliacoes_forms import AvaliacaoPastagemForm
from .manejos_forms import ManejoPastagemForm
from .filtros_forms import FiltroForrageirasForm, FiltroPastosForm, FiltroPiquetesForm, FiltroOcupacoesForm, FiltroAvaliacoesForm, FiltroManejosForm
from .models import OcupacaoPastagem


class PastagensFormsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_validators.PastagensValidatorsTests.setUpTestData.__func__(cls)
    def ctx(self, **extra):
        return dict(dict(usuario=self.admin,cliente_id=self.cliente.pk,propriedade_id=self.propriedade.pk),**extra)
    def area(self, **extra):
        return dict(dict(propriedade=self.propriedade.pk,nome='Novo',area_hectares='5.125'),**extra)
    def entrada(self, **extra):
        return dict(dict(propriedade=self.propriedade.pk,pasto=self.pasto.pk,lote=self.lote.pk,data_entrada=self.hoje,confirmacao='on'),**extra)
    def gravar(self, form):
        self.assertTrue(form.is_valid(),form.errors.as_json()); return form.save()
    def ocupacao(self):
        return svc.registrar_entrada(**self.ctx(),pasto_id=self.pasto.pk,lote_id=self.lote.pk)
    def test_01_forrageira(self):
        self.assertEqual(self.gravar(ForrageiraForm({'nome':'Capim novo'},**self.ctx())).nome,'Capim novo')
    def test_02_forrageira_duplicada(self):
        self.assertFalse(ForrageiraForm({'nome':self.forrageira.nome,'cultivar':self.forrageira.cultivar},**self.ctx()).is_valid())
    def test_03_editar_forrageira(self):
        self.assertEqual(self.gravar(ForrageiraForm({'nome':'Alterada'},forrageira_id=self.forrageira.pk,**self.ctx())).pk,self.forrageira.pk)
    def test_04_forrageira_externa(self):
        with self.assertRaises(Http404): ForrageiraForm(forrageira_id=self.forrageira_externa.pk,**self.ctx())
    def test_05_atividade_forrageira(self):
        self.assertFalse(self.gravar(AtividadeForrageiraForm({'confirmacao':'on'},forrageira_id=self.forrageira.pk,ativo=False,**self.ctx())).ativo)
    def test_06_consulta_sem_escrita(self):
        with self.assertRaises(PermissionDenied): PastoForm(**self.ctx(usuario=self.consulta))
    def test_07_pasto(self):
        self.assertEqual(self.gravar(PastoForm(self.area(modo='direto'),**self.ctx())).propriedade_id,self.propriedade.pk)
    def test_08_area_zero(self):
        self.assertFalse(PastoForm(self.area(modo='direto',area_hectares='0'),**self.ctx()).is_valid())
    def test_09_forrageira_externa_no_pasto(self):
        self.assertFalse(PastoForm(self.area(modo='direto',forrageira=self.forrageira_externa.pk),**self.ctx()).is_valid())
    def test_10_propriedade_fixa(self):
        f=PastoForm(self.area(modo='direto',propriedade=self.propriedade_externa.pk),**self.ctx())
        self.assertEqual(self.gravar(f).propriedade_id,self.propriedade.pk)
    def test_11_editar_pasto(self):
        self.assertEqual(self.gravar(PastoForm(self.area(modo='direto'),pasto_id=self.pasto.pk,**self.ctx())).pk,self.pasto.pk)
    def test_12_reduzir_pasto(self):
        self.assertFalse(PastoForm(self.area(modo='subdividido',area_hectares='9'),pasto_id=self.subdividido.pk,**self.ctx()).is_valid())
    def test_13_inativar_pasto(self):
        self.assertFalse(self.gravar(AtividadePastoForm({'confirmacao':'on'},pasto_id=self.pasto.pk,ativo=False,**self.ctx())).ativo)
    def test_14_piquete(self):
        self.assertEqual(self.gravar(PiqueteForm(self.area(pasto=self.subdividido.pk),**self.ctx())).pasto_id,self.subdividido.pk)
    def test_15_piquete_excesso(self):
        self.assertFalse(PiqueteForm(self.area(pasto=self.subdividido.pk,area_hectares='11'),**self.ctx()).is_valid())
    def test_16_piquete_pasto_direto(self):
        self.assertFalse(PiqueteForm(self.area(pasto=self.pasto.pk),**self.ctx()).is_valid())
    def test_17_editar_piquete(self):
        self.assertEqual(self.gravar(PiqueteForm(self.area(),piquete_id=self.piquete.pk,**self.ctx())).pk,self.piquete.pk)
    def test_18_inativar_piquete(self):
        self.assertFalse(self.gravar(AtividadePiqueteForm({'confirmacao':'on'},piquete_id=self.piquete.pk,ativo=False,**self.ctx())).ativo)
    def test_19_entrada(self):
        self.assertTrue(self.gravar(EntradaOcupacaoForm(self.entrada(),**self.ctx())).aberta)
    def test_20_entrada_piquete(self):
        self.assertEqual(self.gravar(EntradaOcupacaoForm(self.entrada(pasto=self.subdividido.pk,piquete=self.piquete.pk),**self.ctx())).piquete_id,self.piquete.pk)
    def test_21_entrada_futura(self):
        self.assertFalse(EntradaOcupacaoForm(self.entrada(data_entrada=self.hoje+timedelta(days=1)),**self.ctx()).is_valid())
    def test_22_lote_externo(self):
        self.assertFalse(EntradaOcupacaoForm(self.entrada(lote=self.lote_externo.pk),**self.ctx()).is_valid())
    def test_23_lote_ocupado(self):
        self.ocupacao(); self.assertFalse(EntradaOcupacaoForm(self.entrada(),**self.ctx()).is_valid())
    def test_24_confirmacao(self):
        self.assertFalse(EntradaOcupacaoForm(self.entrada(confirmacao=''),**self.ctx()).is_valid())
    def test_25_saida(self):
        o=self.ocupacao(); self.assertFalse(self.gravar(SaidaOcupacaoForm({'data_saida':self.hoje,'confirmacao':'on'},ocupacao_id=o.pk,**self.ctx())).aberta)
    def test_26_saida_anterior(self):
        o=self.ocupacao(); self.assertFalse(SaidaOcupacaoForm({'data_saida':self.hoje-timedelta(days=1),'confirmacao':'on'},ocupacao_id=o.pk,**self.ctx()).is_valid())
    def test_27_transferencia(self):
        o=self.ocupacao(); f=TransferenciaOcupacaoForm({'pasto_destino':self.subdividido.pk,'piquete_destino':self.piquete.pk,'data_transferencia':self.hoje,'confirmacao':'on'},ocupacao_id=o.pk,**self.ctx()); self.assertEqual(self.gravar(f).piquete_id,self.piquete.pk); o.refresh_from_db(); self.assertFalse(o.aberta)
    def test_28_transferencia_origem(self):
        o=self.ocupacao(); self.assertFalse(TransferenciaOcupacaoForm({'pasto_destino':self.pasto.pk,'data_transferencia':self.hoje,'confirmacao':'on'},ocupacao_id=o.pk,**self.ctx()).is_valid())
    def test_29_avaliacao(self):
        f=AvaliacaoPastagemForm(dict(propriedade=self.propriedade.pk,pasto=self.pasto.pk,data_avaliacao=self.hoje,condicao='boa',massa_seca_kg_ha='0'),**self.ctx()); self.assertEqual(self.gravar(f).massa_seca_kg_ha,0)
    def test_30_manejo(self):
        f=ManejoPastagemForm(dict(propriedade=self.propriedade.pk,pasto=self.pasto.pk,data_manejo=self.hoje,tipo='rocada',descricao='Teste'),**self.ctx()); self.assertEqual(self.gravar(f).tipo,'rocada')
    def test_31_filtros(self):
        for cls in (FiltroForrageirasForm,FiltroPastosForm,FiltroPiquetesForm,FiltroOcupacoesForm,FiltroAvaliacoesForm,FiltroManejosForm):
            with self.subTest(cls=cls):
                f=cls({'busca':'Teste'},**self.ctx()); self.assertTrue(f.is_valid(),f.errors.as_json()); self.assertEqual(f.obter_filtros()['busca'],'Teste')
    def test_32_periodo_invertido(self):
        self.assertFalse(FiltroOcupacoesForm({'data_inicio':self.hoje,'data_fim':self.hoje-timedelta(days=1)},**self.ctx()).is_valid())
    def test_33_save_invalido(self):
        with self.assertRaises(ValidationError): EntradaOcupacaoForm({},**self.ctx()).save()
        self.assertFalse(OcupacaoPastagem.objects.exists())
    def test_34_restrito(self):
        self.assertFalse(PastoForm(self.area(modo='direto'),**self.ctx(usuario=self.restrito)).is_valid())
