from decimal import Decimal
from uuid import uuid4
from datetime import timedelta
from threading import Barrier
from concurrent.futures import ThreadPoolExecutor
from django.db import connections,close_old_connections
from django.test import TestCase,TransactionTestCase,skipUnlessDBFeature
from django.core.exceptions import ValidationError,PermissionDenied
from django.urls import reverse
from django.utils import timezone
from django.core.management import call_command,CommandError
from io import StringIO
from apps.propriedades.models import MembroCliente,Propriedade
from .test_titulos import Dados
from . import caixa_services as s, titulos_services as ts, cadastros_services as cs, relatorios_financeiros as r
from .cadastros_models import ContaFinanceira,CentroCusto
from .caixa_models import TransferenciaFinanceira as X
from .integracao_services import substituir_rateio
from .auditoria_financeira import auditar
from .caixa_views import celula

class DadosCaixa(Dados):
    def setUp(self):
        super().setUp(); self.out=cs.salvar(self.ctx,ContaFinanceira,dict(nome='Banco',propriedade=self.p,tipo='caixa',saldo_inicial=Decimal('0'),data_abertura=timezone.localdate()))
    def transf(self,v='60',chave=None): return s.transferir(self.ctx,self.cnt.pk,self.out.pk,Decimal(v),chave or uuid4())
    def rel(self):
        hoje=timezone.localdate(); return r.relatorio(self.ctx,hoje,hoje+timedelta(days=30))

class CaixaFinalTests(DadosCaixa,TestCase):
    def test_transferencia(self):
        self.transf(); self.assertEqual(ts.saldo_conta(self.cnt),40); self.assertEqual(ts.saldo_conta(self.out),60); self.assertEqual(self.rel()['saldo'],100); self.assertEqual(self.rel()['real_receber'],0)
    def test_estorno(self):
        x=self.transf(); s.estornar(self.ctx,x.pk,uuid4(),'Correção'); self.assertEqual(ts.saldo_conta(self.cnt),100); self.assertEqual(ts.saldo_conta(self.out),0)
        with self.assertRaises(ValidationError): s.estornar(self.ctx,x.pk,uuid4(),'Duplicado')
    def test_saldo_insuficiente(self):
        with self.assertRaises(ValidationError): self.transf('101')
        self.assertFalse(X.objects.exists())
    def test_pagamento_considera_transferencia(self):
        self.transf(); t=self.titulo()
        with self.assertRaises(ValidationError): self.liquida(t,'80')
    def test_estorno_insuficiente(self):
        x=self.transf(); t=self.titulo(valor='60'); ts.liquidar(self.ctx,t.pk,self.out.pk,self.f.pk,Decimal('60'),uuid4())
        with self.assertRaises(ValidationError): s.estornar(self.ctx,x.pk,uuid4(),'Sem saldo')
    def test_duplicidade(self):
        k=uuid4(); self.transf('10',k)
        with self.assertRaises(ValidationError): self.transf('10',k)
    def test_proteger_abertura(self):
        self.transf()
        with self.assertRaises(ValidationError): cs.salvar(self.ctx,ContaFinanceira,{'saldo_inicial':Decimal('5')},self.out.pk)
    def test_mesma_conta(self):
        with self.assertRaises(ValidationError): s.transferir(self.ctx,self.cnt.pk,self.cnt.pk,Decimal('1'),uuid4())
    def test_outra_propriedade(self):
        p=Propriedade.objects.create(cliente=self.c,nome='Outra',municipio='Goiania',estado='GO'); ctx=dict(self.ctx,propriedade_id=None)
        c=cs.salvar(ctx,ContaFinanceira,dict(nome='Caixa',propriedade=p,tipo='caixa',saldo_inicial=Decimal('0'),data_abertura=timezone.localdate()))
        with self.assertRaises(ValidationError): s.transferir(ctx,self.cnt.pk,c.pk,Decimal('1'),uuid4())
    def test_consulta(self):
        MembroCliente.objects.filter(cliente=self.c,usuario=self.u).update(papel=MembroCliente.Papel.CONSULTA)
        with self.assertRaises(PermissionDenied): self.transf()
    def test_realizado_previsto(self):
        t=self.titulo(); self.liquida(t,'40'); self.titulo('receber',valor='50'); d=self.rel(); self.assertEqual(d['real_pagar'],40); self.assertEqual(d['prev_pagar'],40); self.assertEqual(d['prev_receber'],50); self.assertEqual(d['saldo_projetado'],70)
    def test_estorno_periodo(self):
        t=self.titulo(); x=self.liquida(t); self.estorna(t,x); d=self.rel(); self.assertEqual(d['real_pagar'],0); self.assertEqual(d['prev_pagar'],80)
    def test_rateio_centavos(self):
        t=self.titulo(valor='3'); centros=[cs.salvar(self.ctx,CentroCusto,dict(nome=f'C{i}',codigo=str(i),propriedade=self.p)) for i in range(3)]
        substituir_rateio(self.ctx,t.pk,[(c.pk,Decimal('1')) for c in centros]); self.liquida(t,'1'); d=self.rel(); self.assertEqual(sum(l['valor'] for l in d['linhas'] if l['tipo']=='realizado'),1); self.assertEqual(sum(l['valor'] for l in d['linhas'] if l['tipo']=='previsto'),2)
    def test_auditoria(self):
        self.transf(); self.liquida(self.titulo(),'10'); self.assertEqual(auditar(self.c.pk)['erros'],0)
    def test_auditoria_corrupcao(self):
        x=self.transf(); X.objects.filter(pk=x.pk).update(valor=Decimal('101')); self.assertGreater(auditar(self.c.pk)['erros'],0)
        with self.assertRaises(CommandError): call_command('auditar_financeiro',cliente_id=self.c.pk,estrito=True,stdout=StringIO())
    def test_csv_protecao(self):
        self.assertEqual(celula(' =1+1'),"' =1+1"); self.assertEqual(celula(Decimal('-1')),Decimal('-1'))
    def test_urls(self):
        self.assertEqual(reverse('financeiro:dashboard_financeiro'),'/financeiro/dashboard/'); self.assertEqual(reverse('financeiro:transferencias'),'/financeiro/transferencias/'); self.assertEqual(reverse('financeiro:exportar_financeiro'),'/financeiro/relatorios/csv/')
    def test_periodo_invalido(self):
        hoje=timezone.localdate()
        with self.assertRaises(ValidationError): r.relatorio(self.ctx,hoje,hoje-timedelta(days=1))

class ConcorrenciaCaixaTests(DadosCaixa,TransactionTestCase):
    @skipUnlessDBFeature('has_select_for_update')
    def test_transferencias_simultaneas(self):
        barrier=Barrier(2)
        def worker():
            close_old_connections()
            try:
                barrier.wait(timeout=10); self.transf('80'); return True
            except ValidationError: return False
            finally: connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures=[pool.submit(worker) for _ in range(2)]; resultados=[f.result(timeout=30) for f in futures]
        self.assertEqual(sorted(resultados),[False,True]); self.assertEqual(X.objects.count(),1); self.assertEqual(ts.saldo_conta(self.cnt),20)
