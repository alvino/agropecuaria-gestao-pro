from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from decimal import Decimal
from uuid import uuid4
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections, connections
from django.http import Http404
from django.test import TestCase, TransactionTestCase, skipUnlessDBFeature
from django.urls import reverse
from django.utils import timezone
from apps.compras_vendas.test_vendas import DadosVenda
from apps.compras_vendas import compras_services as compras, vendas_services as vendas, comercial_final_services as comercial
from apps.compras_vendas.vendas_models import DespesaVenda
from apps.propriedades.models import Propriedade, MembroCliente
from apps.estoque.models import Saldo
from . import cadastros_services as cs, titulos_services as ts, integracao_services as s
from .cadastros_models import PlanoConta, CentroCusto, ContaFinanceira, FormaPagamento
from .integracao_models import IntegracaoComercial as I, VinculoTituloComercial as V, RateioCentroCusto as R
from .titulos_models import TituloFinanceiro as T
from .auditoria_integracao import auditar


class DadosIntegracao(DadosVenda):
    def setUp(self):
        super().setUp()
        self.planos={tipo:cs.salvar(self.ctx,PlanoConta,dict(nome=tipo,codigo=str(i),natureza=natureza,analitica=True)) for i,(tipo,natureza) in enumerate([('compra','despesa'),('venda','receita')],1)}
        self.centros=[cs.salvar(self.ctx,CentroCusto,dict(nome='Centro '+str(i),codigo=str(i),propriedade=self.p)) for i in (1,2)]
        self.caixa=cs.salvar(self.ctx,ContaFinanceira,dict(nome='Caixa',propriedade=self.p,tipo='caixa',saldo_inicial=Decimal('100'),data_abertura=timezone.localdate()))
        self.forma=cs.salvar(self.ctx,FormaPagamento,dict(nome='PIX'))
    def parcela(self,numero,valor):
        return comercial.adicionar_parcela(**self.ctx,tipo='compra',pk=self.compra.pk,dados={'numero':numero,'valor':Decimal(valor),'vencimento':timezone.localdate(),'forma':'pix'})
    def integra(self,tipo='compra',**kwargs):
        d=dict(plano_id=self.planos[tipo].pk,vencimento=timezone.localdate()); d.update(kwargs)
        return s.importar(self.ctx,tipo,(self.compra if tipo=='compra' else self.v).pk,**d)
    def titulo_compra(self):
        self.entrada(); i,_=self.integra(); return i.vinculos.get().titulo
    def liquida(self,t,valor='10'):
        return ts.liquidar(self.ctx,t.pk,self.caixa.pk,self.forma.pk,Decimal(valor),uuid4())
    def estorna(self,t,x):
        return ts.estornar(self.ctx,t.pk,x.pk,uuid4(),'Correção de liquidação')


class IntegracaoTests(DadosIntegracao,TestCase):
    def test_compra_parcelada(self):
        self.insumo(); a=self.parcela(1,'8'); b=self.parcela(2,'12'); compras.confirmar(**self.ctx,pk=self.compra.pk)
        i,criado=self.integra(); self.assertTrue(criado); self.assertEqual(i.vinculos.count(),2)
        self.assertEqual(set(i.vinculos.values_list('parcela_id',flat=True)),{a.pk,b.pk}); self.assertEqual(sum(v.titulo.valor for v in i.vinculos.all()),20)
        self.assertEqual(auditar(self.c.pk)['erros'],0)
    def test_compra_sem_parcelas(self):
        t=self.titulo_compra(); self.assertEqual(t.valor,20); self.assertEqual(t.natureza,'pagar'); self.assertIsNone(t.origem_comercial.parcela_id)
    def test_venda_bruta(self):
        self.entrada(); self.saida(); vendas.adicionar(**self.ctx,pk=self.v.pk,modelo=DespesaVenda,dados={'tipo':'frete','valor':Decimal('2')}); vendas.confirmar(**self.ctx,pk=self.v.pk)
        i,_=self.integra('venda'); t=i.vinculos.get().titulo; self.assertEqual(t.valor,12); self.assertEqual(t.natureza,'receber')
    def test_repeticao(self):
        self.entrada(); i,a=self.integra(); j,b=self.integra(); self.assertTrue(a); self.assertFalse(b); self.assertEqual(i.pk,j.pk); self.assertEqual(T.objects.count(),1)
    def test_rascunho(self):
        self.insumo()
        with self.assertRaises(Http404): self.integra()
    def test_plano_errado(self):
        self.entrada()
        with self.assertRaises(ValidationError): self.integra(plano_id=self.planos['venda'].pk)
        self.assertFalse(I.objects.exists()); self.assertFalse(T.objects.exists())
    def test_vencimento_obrigatorio(self):
        self.entrada()
        with self.assertRaises(ValidationError): self.integra(vencimento=None)
    def test_cancelamento_independente(self):
        t=self.titulo_compra()
        with self.assertRaises(ValidationError): ts.cancelar(self.ctx,t.pk,'Teste')
    def test_cancelamento_comercial(self):
        t=self.titulo_compra(); compras.cancelar(**self.ctx,pk=self.compra.pk,motivo='Correção'); t.refresh_from_db(); self.assertTrue(t.cancelado); self.assertEqual(Saldo.objects.get().quantidade,0); self.assertEqual(auditar(self.c.pk)['erros'],0)
    def test_liquidacao_impede_cancelamento(self):
        t=self.titulo_compra(); x=self.liquida(t)
        with self.assertRaises(ValidationError): compras.cancelar(**self.ctx,pk=self.compra.pk,motivo='Correção')
        self.compra.refresh_from_db(); t.refresh_from_db(); self.assertEqual(self.compra.situacao,'confirmada'); self.assertFalse(t.cancelado); self.assertEqual(Saldo.objects.get().quantidade,10)
        self.estorna(t,x); compras.cancelar(**self.ctx,pk=self.compra.pk,motivo='Correção'); t.refresh_from_db(); self.assertTrue(t.cancelado); self.assertEqual(auditar(self.c.pk)['erros'],0)
    def test_cancelamento_venda_recebida(self):
        self.entrada(); self.saida(); vendas.confirmar(**self.ctx,pk=self.v.pk); i,_=self.integra('venda'); t=i.vinculos.get().titulo; x=self.liquida(t,'12')
        with self.assertRaises(ValidationError): vendas.cancelar(**self.ctx,pk=self.v.pk,motivo='Correção')
        self.estorna(t,x); vendas.cancelar(**self.ctx,pk=self.v.pk,motivo='Correção'); t.refresh_from_db(); self.assertTrue(t.cancelado)
    def test_rateio_exato(self):
        t=self.titulo_compra(); s.substituir_rateio(self.ctx,t.pk,[(self.centros[0].pk,'12.34'),(self.centros[1].pk,'7.66')]); t.refresh_from_db(); self.assertIsNone(t.centro_id); self.assertEqual(sum(r.valor for r in t.rateios.all()),20); self.assertEqual(auditar(self.c.pk)['erros'],0)
    def test_rateio_rollback(self):
        t=self.titulo_compra(); s.substituir_rateio(self.ctx,t.pk,[(self.centros[0].pk,'20')])
        with self.assertRaises(ValidationError): s.substituir_rateio(self.ctx,t.pk,[(self.centros[1].pk,'19')])
        self.assertEqual(t.rateios.get().centro_id,self.centros[0].pk)
    def test_rateio_duplicado(self):
        t=self.titulo_compra()
        with self.assertRaises(ValidationError): s.substituir_rateio(self.ctx,t.pk,[(self.centros[0].pk,'10'),(self.centros[0].pk,'10')])
    def test_rateio_apos_liquidacao(self):
        t=self.titulo_compra(); self.liquida(t)
        with self.assertRaises(ValidationError): s.substituir_rateio(self.ctx,t.pk,[(self.centros[0].pk,'20')])
    def test_contexto(self):
        self.entrada(); p=Propriedade.objects.create(cliente=self.c,nome='Outra',municipio='Goiania',estado='GO')
        with self.assertRaises(Http404): s.importar(dict(self.ctx,propriedade_id=p.pk),'compra',self.compra.pk,self.planos['compra'].pk,vencimento=timezone.localdate())
    def test_consulta(self):
        self.entrada(); MembroCliente.objects.filter(usuario=self.u,cliente=self.c).update(papel=MembroCliente.Papel.CONSULTA)
        with self.assertRaises(PermissionDenied): self.integra()
    def test_auditoria(self):
        t=self.titulo_compra(); s.substituir_rateio(self.ctx,t.pk,[(self.centros[0].pk,'20')]); R.objects.filter(titulo=t).update(valor=Decimal('19'))
        self.assertIn('rateio_inconsistente',[x['codigo'] for x in auditar(self.c.pk)['achados']])
        with self.assertRaises(ValidationError): self.liquida(t)
    def test_urls(self):
        self.assertEqual(reverse('financeiro:integracoes'),'/financeiro/integracoes/'); self.assertEqual(reverse('financeiro:titulo_ratear',args=[1]),'/financeiro/titulos/1/rateio/')


class ConcorrenciaIntegracaoTests(DadosIntegracao,TransactionTestCase):
    @skipUnlessDBFeature('has_select_for_update')
    def test_importar_simultaneamente(self):
        self.entrada(); b=Barrier(2)
        def worker():
            close_old_connections()
            try:
                b.wait(timeout=10); return self.integra()[1]
            finally: connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            fs=[pool.submit(worker) for _ in range(2)]; resultado=[f.result(timeout=30) for f in fs]
        self.assertEqual(sorted(resultado),[False,True]); self.assertEqual(I.objects.count(),1); self.assertEqual(T.objects.count(),1)
    @skipUnlessDBFeature('has_select_for_update')
    def test_liquidacao_contra_cancelamento(self):
        t=self.titulo_compra(); b=Barrier(2)
        def worker(cancelar):
            close_old_connections()
            try:
                b.wait(timeout=10)
                if cancelar: compras.cancelar(**self.ctx,pk=self.compra.pk,motivo='Correção')
                else: self.liquida(t,'20')
                return True
            except ValidationError: return False
            finally: connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            fs=[pool.submit(worker,x) for x in (True,False)]; resultado=[f.result(timeout=30) for f in fs]
        self.assertEqual(sorted(resultado),[False,True]); self.assertEqual(auditar(self.c.pk)['erros'],0)
