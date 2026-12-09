from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4
from django.test import TestCase, SimpleTestCase
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.urls import reverse
from django.utils import timezone
from apps.propriedades.models import Cliente, Propriedade, MembroCliente
from apps.animais.models import Animal
from apps.pesagens.models import Pesagem
from .services import desempenho, inventario, rel_pesagens, rel_lotes
from .permissions import propriedades
from .forms import Filtros

class CalculosTests(SimpleTestCase):
    def test_gmd(self):
        hoje=timezone.localdate(); ps=[SimpleNamespace(data=hoje-timedelta(days=10),peso_kg=Decimal('200')),SimpleNamespace(data=hoje,peso_kg=Decimal('210'))]
        self.assertEqual(desempenho(ps),(Decimal('210'),Decimal('10'),Decimal('1')))
    def test_pesagem_unica(self):
        self.assertEqual(desempenho([SimpleNamespace(peso_kg=Decimal('200'))]),(Decimal('200'),None,None))
    def test_sem_pesagem(self): self.assertEqual(desempenho([]),(None,None,None))

class RelatoriosTests(TestCase):
    def setUp(self):
        self.c=Cliente.objects.create(nome='Relatórios'); self.p=Propriedade.objects.create(cliente=self.c,nome='Fazenda',municipio='Goiania',estado='GO')
        k='rel18_'+uuid4().hex; self.u=get_user_model().objects.create_user(username=k,email=k+'@example.com',password='teste')
        MembroCliente.objects.create(cliente=self.c,usuario=self.u,papel=MembroCliente.Papel.CONSULTA,tipo_acesso=MembroCliente.TipoAcesso.TOTAL)
        self.ctx=dict(usuario=self.u,cliente_id=self.c.pk,propriedade_id=self.p.pk)
        self.a=Animal.objects.create(propriedade=self.p,identificacao='A1',sexo='M',raca='Nelore')
        self.h=timezone.localdate(); self.f=dict(inicio=self.h-timedelta(days=30),fim=self.h)
    def test_inventario(self): self.assertEqual(len(inventario(self.ctx,{'situacao':'ativo'})['linhas']),1)
    def test_isolamento(self):
        c=Cliente.objects.create(nome='Outro'); p=Propriedade.objects.create(cliente=c,nome='Outra',municipio='Goiania',estado='GO'); Animal.objects.create(propriedade=p,identificacao='SEGREDO',sexo='F',raca='Nelore')
        self.assertEqual(len(inventario(self.ctx,{})['linhas']),1)
        with self.assertRaises(PermissionDenied): propriedades(dict(self.ctx,propriedade_id=p.pk),'inventario')
    def test_sem_vinculo(self):
        MembroCliente.objects.filter(usuario=self.u).update(ativo=False)
        with self.assertRaises(PermissionDenied): inventario(self.ctx,{})
    def test_pesagens(self):
        for d,v in [(self.h-timedelta(days=10),'200'),(self.h,'210')]: Pesagem.objects.create(animal=self.a,propriedade=self.p,data=d,peso_kg=Decimal(v),responsavel=self.u)
        self.assertEqual(rel_pesagens(self.ctx,self.f)['linhas'][0][-1],Decimal('1.000'))
    def test_lotes_vazios(self): self.assertEqual(rel_lotes(self.ctx,self.f)['linhas'],[])
    def test_periodo_invalido(self): self.assertFalse(Filtros({'inicio':self.h,'fim':self.h+timedelta(days=1)},ctx=self.ctx,tipo='pesagens').is_valid())
    def test_urls(self): self.assertEqual(reverse('relatorios:inventario'),'/relatorios/inventario/')
