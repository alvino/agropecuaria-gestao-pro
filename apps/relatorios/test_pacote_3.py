from datetime import timedelta
from decimal import Decimal as D
from uuid import uuid4
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase, SimpleTestCase
from django.urls import reverse
from django.utils import timezone
from apps.propriedades.models import Cliente, Propriedade, MembroCliente
from apps.estoque.models import Categoria, Unidade, Produto, Almoxarifado, Saldo, Movimento
from apps.compras_vendas.models import PessoaComercial
from apps.compras_vendas.compras_models import Compra, ItemCompraAnimal
from apps.financeiro.cadastros_models import ContaFinanceira
from apps.financeiro import cadastros_services as cs
from . import services_p3 as s
from .views_p3 import FiltrosP3

class CalculosP3Tests(SimpleTestCase):
    def test_divisao(self): self.assertEqual(s.dividir(D('10'),3),D('3.33'))
    def test_sem_denominador(self): self.assertIsNone(s.dividir(D('10'),0))
    def test_urls(self):
        for t in ('estoque','comercial','financeiro'): self.assertEqual(reverse('relatorios:'+t),f'/relatorios/{t}/')

class RelatoriosP3Tests(TestCase):
    def setUp(self):
        self.c=Cliente.objects.create(nome='Relatórios P3'); self.p=Propriedade.objects.create(cliente=self.c,nome='Fazenda',municipio='Goiania',estado='GO')
        k='rel18p3_'+uuid4().hex; self.u=get_user_model().objects.create_user(username=k,email=k+'@example.com',password='teste')
        self.m=MembroCliente.objects.create(cliente=self.c,usuario=self.u,papel=MembroCliente.Papel.ADMINISTRADOR,tipo_acesso=MembroCliente.TipoAcesso.TOTAL)
        self.ctx=dict(usuario=self.u,cliente_id=self.c.pk,propriedade_id=self.p.pk); self.h=timezone.localdate(); self.f=dict(inicio=self.h-timedelta(days=30),fim=self.h)
        self.cat=Categoria.objects.create(cliente=self.c,nome='Suplementos'); self.un=Unidade.objects.create(cliente=self.c,nome='Quilo',sigla='kg')
        self.prod=Produto.objects.create(cliente=self.c,nome='Sal',codigo='S',categoria=self.cat,unidade=self.un,minimo=D('20'),suplemento=True)
        self.alm=Almoxarifado.objects.create(propriedade=self.p,nome='Depósito'); self.saldo=Saldo.objects.create(almoxarifado=self.alm,produto=self.prod,quantidade=D('10'),valor=D('30'))
    def test_saldo(self):
        r=s.estoque(self.ctx,self.f); self.assertEqual(dict(r['indicadores'])['Valor atual do estoque (R$)'],D('30')); self.assertEqual(len(r['secoes'][1]['linhas']),1)
    def test_consumo(self):
        Movimento.objects.create(cliente=self.c,chave=uuid4(),tipo='consumo',origem=self.saldo,quantidade=D('10'),valor=D('30'),responsavel=self.u,animais=5,dias=2)
        r=s.estoque(self.ctx,self.f); self.assertEqual(r['secoes'][3]['linhas'][0][7],D('1')); self.assertEqual(r['secoes'][3]['linhas'][0][-1],D('3'))
    def test_consumo_estornado(self):
        m=Movimento.objects.create(cliente=self.c,chave=uuid4(),tipo='consumo',origem=self.saldo,quantidade=D('10'),valor=D('30'),responsavel=self.u,animais=5,dias=2)
        Movimento.objects.create(cliente=self.c,chave=uuid4(),tipo='estorno',destino=self.saldo,quantidade=m.quantidade,valor=m.valor,responsavel=self.u,estorno_de=m)
        r=s.estoque(self.ctx,self.f); self.assertEqual(len(r['secoes'][2]['linhas']),2); self.assertFalse(r['secoes'][3]['linhas'])
    def test_transferencia_fora_escopo(self):
        p=Propriedade.objects.create(cliente=self.c,nome='Outra',municipio='Goiania',estado='GO'); a=Almoxarifado.objects.create(propriedade=p,nome='Outro'); saldo=Saldo.objects.create(almoxarifado=a,produto=self.prod)
        Movimento.objects.create(cliente=self.c,chave=uuid4(),tipo='transferencia',origem=self.saldo,destino=saldo,quantidade=D('1'),valor=D('3'),responsavel=self.u)
        self.assertFalse(s.estoque(self.ctx,self.f)['secoes'][2]['linhas'])
    def test_compra_confirmada(self):
        f=PessoaComercial.objects.create(cliente=self.c,nome='Fornecedor',tipo='F',fornecedor=True)
        for estado in ('confirmada','cancelada','rascunho'):
            c=Compra.objects.create(propriedade=self.p,fornecedor=f,situacao=estado,responsavel=self.u)
            ItemCompraAnimal.objects.create(compra=c,identificacao=estado,sexo='M',raca='Nelore',valor=D('100'),peso_kg=D('50'),rateio_despesas=D('0'))
        r=s.comercial(self.ctx,self.f); self.assertEqual(dict(r['indicadores'])['Compras confirmadas com despesas (R$)'],D('100')); self.assertEqual(len(r['secoes'][0]['linhas']),3); self.assertEqual(r['secoes'][2]['linhas'][0][-1],D('2'))
    def test_financeiro(self):
        cs.salvar(self.ctx,ContaFinanceira,dict(nome='Caixa',propriedade=self.p,tipo='caixa',saldo_inicial=D('100'),data_abertura=self.h))
        self.assertEqual(dict(s.financeiro(self.ctx,self.f)['indicadores'])['Saldo atual das contas (R$)'],D('100'))
    def test_financeiro_consulta(self):
        MembroCliente.objects.filter(pk=self.m.pk).update(papel=MembroCliente.Papel.CONSULTA)
        with self.assertRaises(PermissionDenied): s.financeiro(self.ctx,self.f)
        self.assertTrue(s.estoque(self.ctx,self.f)['secoes'])
    def test_propriedade_externa(self):
        c=Cliente.objects.create(nome='Outro'); p=Propriedade.objects.create(cliente=c,nome='Externa',municipio='Goiania',estado='GO')
        for fn in (s.estoque,s.comercial,s.financeiro):
            with self.assertRaises(PermissionDenied): fn(self.ctx,dict(self.f,propriedade=p))
    def test_periodo(self):
        d=dict(inicio=self.h,fim=self.h+timedelta(days=1))
        self.assertFalse(FiltrosP3(d,ctx=self.ctx,tipo='estoque').is_valid()); self.assertTrue(FiltrosP3(d,ctx=self.ctx,tipo='financeiro').is_valid())
    def test_vinculo_inativo(self):
        MembroCliente.objects.filter(pk=self.m.pk).update(ativo=False)
        for fn in (s.estoque,s.comercial,s.financeiro):
            with self.assertRaises(PermissionDenied): fn(self.ctx,self.f)
