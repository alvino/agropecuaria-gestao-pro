from datetime import timedelta
from decimal import Decimal
from io import StringIO
from types import SimpleNamespace
from uuid import uuid4
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.test import TestCase, SimpleTestCase, RequestFactory
from django.urls import reverse
from django.utils import timezone
from apps.propriedades.models import Cliente, Propriedade, MembroCliente
from apps.animais.models import Animal
from apps.lotes.models import Lote, MovimentacaoLote
from apps.pesagens.models import Pesagem
from apps.pastagens.models import Pasto, OcupacaoPastagem
from .services_p5 import dashboard, desempenho_lotes, lotacao_real
from .views_p5 import painel, FiltrosDashboard
from .auditoria_p5 import auditar, validar_blocos

class EstruturaP5Tests(SimpleTestCase):
    def test_url(self): self.assertEqual(reverse('relatorios:dashboard'),'/relatorios/dashboard/')
    def test_auditoria(self): self.assertEqual(auditar()['erros'],0,auditar())
    def test_largura(self): self.assertTrue(validar_blocos('teste',[('X',['A','B'],[(1,)])]))
    def test_comando(self):
        out=StringIO(); call_command('auditar_relatorios',estrito=True,stdout=out); self.assertIn('"erros": 0',out.getvalue())

class DashboardP5Tests(TestCase):
    def setUp(self):
        k='rel18p5_'+uuid4().hex; self.u=get_user_model().objects.create_user(username=k,email=k+'@example.com',password='teste')
        self.c=Cliente.objects.create(nome='Rel P5'); self.p=Propriedade.objects.create(cliente=self.c,nome='Fazenda',municipio='Goiania',estado='GO')
        self.m=MembroCliente.objects.create(cliente=self.c,usuario=self.u,papel=MembroCliente.Papel.CONSULTA,tipo_acesso=MembroCliente.TipoAcesso.TOTAL)
        self.h=timezone.localdate(); self.f=dict(inicio=self.h-timedelta(days=30),fim=self.h); self.ctx=dict(usuario=self.u,cliente_id=self.c.pk,propriedade_id=self.p.pk)
    def animal(self,ident='A1',**kw): return Animal.objects.create(**dict(dict(propriedade=self.p,identificacao=ident,sexo='M',raca='Nelore'),**kw))
    def test_consulta(self):
        d=dashboard(self.ctx,self.f); self.assertNotIn('financeiro',[c['tipo'] for c in d['cards']]); self.assertIn('inventario',[c['tipo'] for c in d['cards']])
    def test_admin(self):
        MembroCliente.objects.filter(pk=self.m.pk).update(papel=MembroCliente.Papel.ADMINISTRADOR)
        self.assertIn('financeiro',[c['tipo'] for c in dashboard(self.ctx,self.f)['cards']])
    def test_isolamento(self):
        c=Cliente.objects.create(nome='Outro'); p=Propriedade.objects.create(cliente=c,nome='Outra',municipio='Goiania',estado='GO'); self.animal('SEGREDO',propriedade=p)
        self.animal(); r=dashboard(self.ctx,self.f); d=next(c for c in r['cards'] if c['tipo']=='inventario'); self.assertEqual(dict(d['indicadores'])['Animais selecionados'],1)
        with self.assertRaises(PermissionDenied): dashboard(self.ctx,dict(self.f,propriedade=p))
    def test_inativo(self):
        MembroCliente.objects.filter(pk=self.m.pk).update(ativo=False)
        with self.assertRaises(PermissionDenied): dashboard(self.ctx,self.f)
    def test_periodo(self): self.assertFalse(FiltrosDashboard(dict(self.f,fim=self.h+timedelta(days=1)),ctx=self.ctx).is_valid())
    def test_tela(self):
        self.client.force_login(self.u); sessao=self.client.session; sessao['cliente_ativo_id']=self.c.pk; sessao.save()
        resp=self.client.get(reverse('relatorios:dashboard'))
        self.assertEqual(resp.status_code,200); self.assertContains(resp,'Dashboard gerencial'); self.assertNotContains(resp,'Financeiro consolidado'); self.assertIn('no-store',resp['Cache-Control'])
    def test_lote_peso(self):
        a=self.animal(data_entrada=self.h-timedelta(days=20)); l=Lote.objects.create(propriedade=self.p,nome='Lote'); MovimentacaoLote.objects.create(lote=l,animal=a,responsavel=self.u,data_entrada=self.h-timedelta(days=15))
        for dt,v in [(self.h-timedelta(days=10),200),(self.h,220)]: Pesagem.objects.create(animal=a,propriedade=self.p,data=dt,peso_kg=v,responsavel=self.u)
        linhas,meses=desempenho_lotes(self.ctx,self.f); self.assertEqual(linhas[0][-1],Decimal('2')); self.assertEqual(linhas[0][5],Decimal('220')); self.assertTrue(meses)
    def test_lotacao_sem_peso(self):
        a=self.animal(data_entrada=self.h); l=Lote.objects.create(propriedade=self.p,nome='Lote'); MovimentacaoLote.objects.create(lote=l,animal=a,responsavel=self.u,data_entrada=self.h)
        p=Pasto.objects.create(propriedade=self.p,nome='Pasto',area_hectares=10); OcupacaoPastagem.objects.create(pasto=p,lote=l,data_entrada=self.h,responsavel=self.u)
        row=lotacao_real(self.ctx,self.f)[0]; self.assertEqual(row[4:6],(1,0)); self.assertIsNone(row[6])
        Pesagem.objects.create(animal=a,propriedade=self.p,data=self.h,peso_kg=450,responsavel=self.u); self.assertEqual(lotacao_real(self.ctx,self.f)[0][6],Decimal('0.100'))
    def test_auditoria_contexto(self):
        r=auditar(self.ctx); self.assertEqual(r['erros'],0,r); self.assertIn('financeiro',r['omitidos']); self.assertIn('inventario',r['consultados'])
