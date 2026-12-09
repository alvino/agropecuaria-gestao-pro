from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied,ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from apps.propriedades.models import Cliente,Propriedade,MembroCliente
from .cadastros_models import PlanoConta,ContaFinanceira,FormaPagamento,CentroCusto,EventoFinanceiro
from . import cadastros_services as s

class CadastrosTests(TestCase):
    def setUp(self):
        self.c=Cliente.objects.create(nome='Financeiro teste')
        self.p=Propriedade.objects.create(cliente=self.c,nome='Fazenda',municipio='Goiania',estado='GO')
        self.u=get_user_model().objects.create_user(username='fin17admin',email='fin17admin@example.com',password='teste')
        MembroCliente.objects.create(cliente=self.c,usuario=self.u,papel=MembroCliente.Papel.ADMINISTRADOR,tipo_acesso=MembroCliente.TipoAcesso.TOTAL)
        self.ctx=dict(usuario=self.u,cliente_id=self.c.pk,propriedade_id=self.p.pk)
    def plano(self,**kw):
        return s.salvar(self.ctx,PlanoConta,dict(nome='Conta',codigo='1',natureza='receita',analitica=False,**kw))
    def conta(self,**kw):
        dados=dict(nome='Caixa',propriedade=self.p,tipo='caixa',saldo_inicial=Decimal('10.00'),data_abertura=timezone.localdate()); dados.update(kw)
        return s.salvar(self.ctx,ContaFinanceira,dados)
    def test_plano_padrao(self):
        s.plano_padrao(self.ctx); self.assertEqual(PlanoConta.objects.filter(cliente=self.c).count(),25)
        with self.assertRaises(ValidationError): s.plano_padrao(self.ctx)
    def test_ciclo(self):
        p=self.plano(); f=s.salvar(self.ctx,PlanoConta,dict(nome='Filha',codigo='1.1',natureza='receita',analitica=False,pai=p))
        with self.assertRaises(ValidationError): s.salvar(self.ctx,PlanoConta,{'pai':f},p.pk)
    def test_inativar_pai(self):
        p=self.plano(); s.salvar(self.ctx,PlanoConta,dict(nome='Filha',codigo='1.1',natureza='receita',pai=p))
        with self.assertRaises(ValidationError): s.situacao(self.ctx,PlanoConta,p.pk,False)
    def test_conta_saldo(self):
        c=self.conta(); self.assertEqual(c.saldo_inicial,Decimal('10.00'))
        with self.assertRaises(ValidationError): s.situacao(self.ctx,ContaFinanceira,c.pk,False)
    def test_duplicidade(self):
        self.conta()
        with self.assertRaises(ValidationError): self.conta()
    def test_auditoria(self):
        c=self.conta(); s.salvar(self.ctx,ContaFinanceira,{'nome':'Novo'},c.pk)
        e=EventoFinanceiro.objects.filter(modelo='contafinanceira',objeto_id=c.pk).first(); self.assertEqual(e.anterior['nome'],'Caixa'); self.assertEqual(e.posterior['nome'],'Novo')
    def test_cliente_externo(self):
        c=Cliente.objects.create(nome='Outro'); p=Propriedade.objects.create(cliente=c,nome='Outra',municipio='Goiania',estado='GO')
        with self.assertRaises(PermissionDenied): self.conta(propriedade=p)
    def test_consulta_bloqueada(self):
        MembroCliente.objects.filter(cliente=self.c,usuario=self.u).update(papel=MembroCliente.Papel.CONSULTA)
        with self.assertRaises(PermissionDenied): s.listar(self.ctx,ContaFinanceira)
    def test_gerente_global_bloqueado(self):
        MembroCliente.objects.filter(cliente=self.c,usuario=self.u).update(papel=MembroCliente.Papel.GERENTE)
        with self.assertRaises(PermissionDenied): s.salvar(self.ctx,FormaPagamento,{'nome':'PIX'})
        self.conta()
    def test_urls(self):
        self.assertEqual(reverse('financeiro:painel'),'/financeiro/')
