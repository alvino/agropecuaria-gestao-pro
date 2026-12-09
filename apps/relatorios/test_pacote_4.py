from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from types import SimpleNamespace
from uuid import uuid4
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import TestCase, SimpleTestCase, RequestFactory
from django.urls import reverse
from django.utils import timezone
from apps.animais.models import Animal, MovimentacaoAnimal
from apps.propriedades.models import Cliente, Propriedade, MembroCliente
from . import services_p4 as s, exportacoes as e
from .views_p4 import exportar

class FormatosP4Tests(SimpleTestCase):
    def blocos(self): return [('Teste',['Identificação','Valor'],[('=1+1',Decimal('-1.25')),('00123',Decimal('10.00'))])]
    def test_faixas(self):
        self.assertEqual([s.faixa(x) for x in (0,12,13,24,25,36,37,None)],[s.FAIXAS[i] for i in (0,0,1,1,2,2,3,4)])
    def test_csv(self):
        b=e.csv_bytes(self.blocos()); self.assertTrue(b.startswith(b'\xef\xbb\xbf')); self.assertIn("'=1+1;-1.25",b.decode('utf-8-sig'))
    def test_xlsx(self):
        from openpyxl import load_workbook
        w=load_workbook(BytesIO(e.xlsx_bytes(self.blocos()))); a=w.active
        self.assertEqual(a['A3'].data_type,'s'); self.assertEqual(a['A3'].value,'=1+1'); self.assertEqual(a['A4'].value,'00123'); self.assertEqual(a['B3'].value,-1.25)
    def test_pdf(self): self.assertTrue(e.pdf_bytes(self.blocos()).startswith(b'%PDF-'))
    def test_urls(self):
        self.assertEqual(reverse('relatorios:agrodefesa'),'/relatorios/agrodefesa/'); self.assertEqual(reverse('relatorios:exportar',args=['inventario','csv']),'/relatorios/exportar/inventario/csv/')

class AgrodefesaP4Tests(TestCase):
    def setUp(self):
        k='rel18p4_'+uuid4().hex; self.u=get_user_model().objects.create_user(username=k,email=k+'@example.com',password='teste')
        self.c=Cliente.objects.create(nome='Rel P4'); self.p=Propriedade.objects.create(cliente=self.c,nome='Fazenda',municipio='Goiania',estado='GO'); self.m=MembroCliente.objects.create(cliente=self.c,usuario=self.u,papel=MembroCliente.Papel.ADMINISTRADOR,tipo_acesso=MembroCliente.TipoAcesso.TOTAL)
        self.h=timezone.localdate(); self.f=dict(inicio=self.h-timedelta(days=30),fim=self.h); self.ctx=dict(usuario=self.u,cliente_id=self.c.pk,propriedade_id=self.p.pk)
    def animal(self,id,**kw): return Animal.objects.create(**dict(dict(propriedade=self.p,identificacao=id,sexo='F',raca='Nelore'),**kw))
    def request(self,tipo,formato,params=None):
        r=RequestFactory().get('/relatorios/exportar/',params or {}); r.user=self.u; r.contexto_ativo=SimpleNamespace(cliente=self.c,propriedade=self.p); return exportar(r,tipo,formato)
    def test_saldo_atual(self):
        self.animal('001'); self.animal('002',situacao='vendido'); d=s.agrodefesa(self.ctx,self.f); self.assertEqual(dict(d['indicadores'])['Bovinos ativos'],1); self.assertEqual(dict(d['indicadores'])['Idade desconhecida'],1); self.assertEqual(sum(x[-1] for x in d['secoes'][0]['linhas']),1)
    def test_eventos(self):
        a=self.animal('003'); MovimentacaoAnimal.objects.create(animal=a,tipo='nascimento',data=self.h,propriedade_destino=self.p,responsavel=self.u); self.assertEqual(len(s.agrodefesa(self.ctx,self.f)['secoes'][2]['linhas']),1)
    def test_escopo(self):
        c=Cliente.objects.create(nome='Outro'); p=Propriedade.objects.create(cliente=c,nome='Outra',municipio='Goiania',estado='GO'); self.animal('OUTRO',propriedade=p)
        self.assertFalse(s.agrodefesa(self.ctx,self.f)['secoes'][1]['linhas']); self.assertEqual(self.request('agrodefesa','csv',dict(self.f,propriedade=p.pk)).status_code,400)
    def test_exportacao(self):
        self.animal('00123'); r=self.request('agrodefesa','csv'); self.assertEqual(r.status_code,200); self.assertIn(b'00123',r.content); self.assertIn('no-store',r['Cache-Control'])
    def test_permissao_financeira(self):
        MembroCliente.objects.filter(pk=self.m.pk).update(papel=MembroCliente.Papel.CONSULTA)
        with self.assertRaises(PermissionDenied): self.request('financeiro','csv')
    def test_inativo(self):
        MembroCliente.objects.filter(pk=self.m.pk).update(ativo=False)
        with self.assertRaises(PermissionDenied): self.request('agrodefesa','xlsx')
    def test_periodo_invalido(self): self.assertEqual(self.request('agrodefesa','pdf',dict(inicio=self.h,fim=self.h-timedelta(days=1))).status_code,400)
