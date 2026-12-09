from datetime import timedelta
from decimal import Decimal
from uuid import uuid4
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase, SimpleTestCase
from django.urls import reverse
from django.utils import timezone
from apps.propriedades.models import Cliente, Propriedade, MembroCliente
from apps.animais.models import Animal
from apps.sanidade.models import ProdutoSanitario, AplicacaoSanitaria, OcorrenciaSanitaria
from apps.pastagens.models import Pasto, Piquete, OcupacaoPastagem
from apps.lotes.models import Lote
from apps.reproducao import test_diagnostico
from . import services_p2 as s
from .views_p2 import FiltrosP2

class CalculosP2Tests(SimpleTestCase):
    def test_taxa(self): self.assertEqual(s.taxa(2,1),Decimal('66.67'))
    def test_sem_conclusivos(self): self.assertIsNone(s.taxa(0,0))
    def test_urls(self):
        for tipo in ('iatf','sanidade','pastagens'):
            self.assertEqual(reverse('relatorios:'+tipo),f'/relatorios/{tipo}/')

class RelatoriosP2Tests(TestCase):
    def setUp(self):
        self.c=Cliente.objects.create(nome='Relatórios P2')
        self.p=Propriedade.objects.create(cliente=self.c,nome='Fazenda',municipio='Goiânia',estado='GO')
        k='rel18p2_'+uuid4().hex
        self.u=get_user_model().objects.create_user(username=k,email=k+'@example.com',password='teste')
        self.m=MembroCliente.objects.create(cliente=self.c,usuario=self.u,papel=MembroCliente.Papel.ADMINISTRADOR,tipo_acesso=MembroCliente.TipoAcesso.TOTAL)
        self.ctx=dict(usuario=self.u,cliente_id=self.c.pk,propriedade_id=self.p.pk)
        self.h=timezone.localdate(); self.f=dict(inicio=self.h-timedelta(days=30),fim=self.h)
        self.a=Animal.objects.create(propriedade=self.p,identificacao='F1',sexo='F',raca='Nelore')
        self.prod=ProdutoSanitario.objects.create(cliente=self.c,nome='Vacina de teste',tipo='vacina')
    def aplicacao(self,**kw):
        d=dict(propriedade=self.p,animal=self.a,responsavel=self.u,produto=self.prod,dose=Decimal('2'),unidade='mL',via='outra',data_aplicacao=self.h,carencia_abate_dias=5,carencia_leite_dias=0); d.update(kw)
        return AplicacaoSanitaria.objects.create(**d)
    def test_aplicacao_e_carencia(self):
        self.aplicacao(); d=s.sanidade(self.ctx,self.f)
        self.assertEqual(dict(d['indicadores'])['Aplicações'],1)
        self.assertEqual(d['secoes'][1]['linhas'][0][-1],Decimal('2'))
        self.assertEqual(d['secoes'][-1]['linhas'][0][-2],self.h+timedelta(days=5))
    def test_filtro_tipo(self):
        self.aplicacao(); d=s.sanidade(self.ctx,dict(self.f,produto_tipo='medicamento'))
        self.assertFalse(d['secoes'][0]['linhas']); self.assertTrue(d['secoes'][-1]['linhas'])
    def test_carencia_desconhecida(self):
        self.aplicacao(carencia_abate_dias=None,carencia_leite_dias=None)
        self.assertEqual(s.sanidade(self.ctx,self.f)['secoes'][-1]['linhas'][0][-2: ],('Não informada','Não informada'))
    def test_isolamento(self):
        c=Cliente.objects.create(nome='Externo'); p=Propriedade.objects.create(cliente=c,nome='Outra',municipio='Goiânia',estado='GO')
        a=Animal.objects.create(propriedade=p,identificacao='SEGREDO',sexo='F',raca='Nelore')
        OcorrenciaSanitaria.objects.create(propriedade=p,animal=a,responsavel=self.u,descricao='Externo')
        self.assertEqual(dict(s.sanidade(self.ctx,self.f)['indicadores'])['Ocorrências'],0)
        with self.assertRaises(PermissionDenied): s.sanidade(self.ctx,dict(self.f,propriedade=p))
    def test_vinculo_inativo(self):
        MembroCliente.objects.filter(pk=self.m.pk).update(ativo=False)
        for fn in (s.sanidade,s.iatf,s.pastagens):
            with self.assertRaises(PermissionDenied): fn(self.ctx,self.f)
    def test_periodo_invalido(self):
        f=dict(self.f,fim=self.h+timedelta(days=1))
        self.assertFalse(FiltrosP2(f,ctx=self.ctx,tipo='sanidade').is_valid())
        with self.assertRaises(ValidationError): s.pastagens(self.ctx,f)
    def test_piquete_sem_dupla_area(self):
        p=Pasto.objects.create(propriedade=self.p,nome='Pasto',area_hectares=Decimal('20'),modo='subdividido')
        Piquete.objects.create(pasto=p,nome='Piquete',area_hectares=Decimal('10'))
        d=s.pastagens(self.ctx,self.f)
        self.assertEqual(dict(d['indicadores'])['Área operacional ativa (ha)'],Decimal('10'))
        self.assertEqual(len(d['secoes'][0]['linhas']),1)
    def test_ocupacao(self):
        p=Pasto.objects.create(propriedade=self.p,nome='Pasto',area_hectares=Decimal('20'))
        l=Lote.objects.create(propriedade=self.p,nome='Lote')
        OcupacaoPastagem.objects.create(pasto=p,lote=l,responsavel=self.u,data_entrada=self.h)
        d=s.pastagens(self.ctx,self.f)
        self.assertEqual(dict(d['indicadores'])['Área ocupada consistente (ha)'],Decimal('20'))
        self.assertEqual(len(d['secoes'][1]['linhas']),1)
    def test_varios_lotes_mesma_area(self):
        p=Pasto.objects.create(propriedade=self.p,nome='Compartilhado',area_hectares=Decimal('20'))
        for nome in ('Lote A','Lote B'):
            l=Lote.objects.create(propriedade=self.p,nome=nome)
            OcupacaoPastagem.objects.create(pasto=p,lote=l,responsavel=self.u,data_entrada=self.h)
        d=s.pastagens(self.ctx,self.f)
        self.assertEqual(dict(d['indicadores'])['Área ocupada consistente (ha)'],Decimal('20'))
        self.assertEqual(d['secoes'][0]['linhas'][0][5],'Lote A, Lote B')
        self.assertEqual(len(d['secoes'][1]['linhas']),2)
    def test_central_e_telas(self):
        self.client.force_login(self.u); sessao=self.client.session; sessao['cliente_ativo_id']=self.c.pk; sessao.save()
        resp=self.client.get(reverse('relatorios:index'))
        self.assertContains(resp,reverse('relatorios:iatf'))
        for tipo in ('iatf','sanidade','pastagens'):
            self.assertEqual(self.client.get(reverse('relatorios:'+tipo)).status_code,200)

class IATFRelatorioTests(TestCase):
    @classmethod
    def setUpTestData(cls): test_diagnostico.DiagnosticoTests.setUpTestData.__func__(cls)
    ctx=test_diagnostico.DiagnosticoTests.ctx
    preparar=test_diagnostico.DiagnosticoTests.preparar
    registrar=test_diagnostico.DiagnosticoTests.registrar
    def rel(self,fim=None):
        return s.iatf(dict(usuario=self.admin,cliente_id=self.cliente.pk,propriedade_id=self.protocolo.propriedade_id),dict(inicio=self.hoje-timedelta(days=60),fim=fim or self.hoje))
    def test_coorte_e_diagnosticos(self):
        ids=self.preparar(); self.registrar(ids[:1]); self.registrar(ids[1:],resultado='negativo')
        d=dict(self.rel()['indicadores']); self.assertEqual(d['Inseminações elegíveis'],2); self.assertEqual(d['Prenhez entre conclusivos (%)'],Decimal('50.00'))
    def test_corte_temporal(self):
        ids=self.preparar(); self.registrar(ids)
        d=dict(self.rel(self.hoje-timedelta(days=1))['indicadores']); self.assertEqual(d['Sem conclusão'],2); self.assertEqual(d['Prenhez entre conclusivos (%)'],'—')
