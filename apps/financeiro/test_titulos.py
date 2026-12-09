from decimal import Decimal
from uuid import uuid4
from threading import Barrier
from concurrent.futures import ThreadPoolExecutor
from django.db import connections,close_old_connections
from django.test import TestCase,TransactionTestCase,skipUnlessDBFeature
from django.core.exceptions import ValidationError,PermissionDenied
from django.http import Http404
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.urls import reverse
from apps.propriedades.models import Cliente,Propriedade,MembroCliente
from . import cadastros_services as cs,titulos_services as s
from .cadastros_models import PlanoConta,ContaFinanceira,FormaPagamento
from .titulos_models import TituloFinanceiro as T,LiquidacaoFinanceira as L
class Dados:
    def setUp(self):
        self.c=Cliente.objects.create(nome='Fin17P2'); self.p=Propriedade.objects.create(cliente=self.c,nome='Fazenda',municipio='Goiania',estado='GO')
        identificador = f"fin17p2_{uuid4().hex}"

        self.u = get_user_model().objects.create_user(
            username=identificador,
            email=f"{identificador}@example.com",
            password="teste",
        )
        MembroCliente.objects.create(cliente=self.c,usuario=self.u,papel=MembroCliente.Papel.ADMINISTRADOR,tipo_acesso=MembroCliente.TipoAcesso.TOTAL)
        self.ctx=dict(usuario=self.u,cliente_id=self.c.pk,propriedade_id=self.p.pk)
        self.cnt=cs.salvar(self.ctx,ContaFinanceira,dict(nome='Caixa',propriedade=self.p,tipo='caixa',saldo_inicial=Decimal('100'),data_abertura=timezone.localdate()))
        self.f=cs.salvar(self.ctx,FormaPagamento,dict(nome='PIX'))
        self.planos={n:cs.salvar(self.ctx,PlanoConta,dict(nome=n,codigo=str(i),natureza=k,analitica=True)) for i,(n,k) in enumerate([('pagar','despesa'),('receber','receita')],1)}
    def titulo(self,n='pagar',valor='80',chave=None,**kw):
        d=dict(propriedade=self.p,natureza=n,descricao='Teste',contraparte='Pessoa',plano=self.planos[n],emissao=timezone.localdate(),vencimento=timezone.localdate(),valor=Decimal(valor)); d.update(kw)
        return s.criar(self.ctx,d,chave or uuid4())
    def liquida(self,t,v='40',chave=None): return s.liquidar(self.ctx,t.pk,self.cnt.pk,self.f.pk,Decimal(v),chave or uuid4())
    def estorna(self,t,x): return s.estornar(self.ctx,t.pk,x.pk,uuid4(),'Correção')
class TitulosTests(Dados,TestCase):
    def test_parcial(self):
        t=self.titulo(); self.liquida(t); self.assertEqual(t.aberto,40); self.assertEqual(s.saldo_conta(self.cnt),60)
    def test_integral(self):
        t=self.titulo(); self.liquida(t,'80'); self.assertEqual(t.situacao,'Liquidado')
    def test_receber(self):
        t=self.titulo('receber'); self.liquida(t,'80'); self.assertEqual(s.saldo_conta(self.cnt),180)
    def test_estorno(self):
        t=self.titulo(); x=self.liquida(t); self.estorna(t,x); self.assertEqual(t.aberto,80); self.assertEqual(s.saldo_conta(self.cnt),100); self.assertEqual(L.objects.count(),2)
        with self.assertRaises(ValidationError): self.estorna(t,x)
    def test_excesso(self):
        t=self.titulo()
        with self.assertRaises(ValidationError): self.liquida(t,'81')
    def test_saldo_insuficiente(self):
        t=self.titulo(valor='101')
        with self.assertRaises(ValidationError): self.liquida(t,'101')
    def test_estorno_recebimento_insuficiente(self):
        t=self.titulo('receber'); x=self.liquida(t,'80'); self.liquida(self.titulo(valor='180'),'180')
        with self.assertRaises(ValidationError): self.estorna(t,x)
    def test_cancelar(self):
        t=self.titulo(); x=self.liquida(t)
        with self.assertRaises(ValidationError): s.cancelar(self.ctx,t.pk,'Motivo')
        self.estorna(t,x); s.cancelar(self.ctx,t.pk,'Motivo'); t.refresh_from_db(); self.assertTrue(t.cancelado); self.assertEqual(t.aberto,0)
    def test_chave(self):
        k=uuid4(); self.titulo(chave=k)
        with self.assertRaises(ValidationError): self.titulo(chave=k)
    def test_plano(self):
        with self.assertRaises(ValidationError): self.titulo(plano=self.planos['receber'])
    def test_abertura_protegida(self):
        self.liquida(self.titulo())
        with self.assertRaises(ValidationError): cs.salvar(self.ctx,ContaFinanceira,{'saldo_inicial':Decimal('200')},self.cnt.pk)
    def test_imutabilidade(self):
        x=self.liquida(self.titulo()); x.valor=Decimal('1')
        with self.assertRaises(ValidationError): x.save()
    def test_consulta(self):
        MembroCliente.objects.filter(usuario=self.u).update(papel=MembroCliente.Papel.CONSULTA)
        with self.assertRaises(PermissionDenied): s.titulos(self.ctx)
    def test_outra_propriedade(self):
        p=Propriedade.objects.create(cliente=self.c,nome='Outra',municipio='Goiania',estado='GO')
        with self.assertRaises(PermissionDenied): self.titulo(propriedade=p)
    def test_urls(self):
        self.assertEqual(reverse('financeiro:pagar'),'/financeiro/pagar/'); self.assertEqual(reverse('financeiro:receber'),'/financeiro/receber/')
class ConcorrenciaTitulosTests(Dados,TransactionTestCase):
    @skipUnlessDBFeature('has_select_for_update')
    def test_liquidacao_simultanea(self):
        t=self.titulo(); b=Barrier(2)
        def worker():
            close_old_connections()
            try:
                b.wait(timeout=10); self.liquida(t,'80'); return True
            except ValidationError: return False
            finally: connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            fs=[pool.submit(worker) for _ in range(2)]; results=[f.result(timeout=30) for f in fs]
        self.assertEqual(sorted(results),[False,True]); self.assertEqual(L.objects.count(),1)
