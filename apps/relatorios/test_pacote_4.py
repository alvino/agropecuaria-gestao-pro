from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch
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
    titulos_secoes = [
        'Estratificação atual por propriedade',
        'Bovinos menores de 1 ano por mês de idade',
        'Eventos registrados no período (escopo integral)',
        'Contagem de eventos por tipo (não é saldo)',
    ]

    def setUp(self):
        k='rel18p4_'+uuid4().hex; self.u=get_user_model().objects.create_user(username=k,email=k+'@example.com',password='teste')
        self.c=Cliente.objects.create(nome='Rel P4'); self.p=Propriedade.objects.create(cliente=self.c,nome='Fazenda',municipio='Goiania',estado='GO'); self.m=MembroCliente.objects.create(cliente=self.c,usuario=self.u,papel=MembroCliente.Papel.ADMINISTRADOR,tipo_acesso=MembroCliente.TipoAcesso.TOTAL)
        self.h=timezone.localdate(); self.f=dict(inicio=self.h-timedelta(days=30),fim=self.h); self.ctx=dict(usuario=self.u,cliente_id=self.c.pk,propriedade_id=self.p.pk)
    def animal(self,id,**kw): return Animal.objects.create(**dict(dict(propriedade=self.p,identificacao=id,sexo='F',raca='Nelore'),**kw))
    def request(self,tipo,formato,params=None):
        r=RequestFactory().get('/relatorios/exportar/',params or {}); r.user=self.u; r.contexto_ativo=SimpleNamespace(cliente=self.c,propriedade=self.p); return exportar(r,tipo,formato)
    def test_saldo_atual(self):
        self.animal('001'); self.animal('002',situacao='vendido'); d=s.agrodefesa(self.ctx,self.f); self.assertEqual(dict(d['indicadores'])['Bovinos ativos'],1); self.assertEqual(dict(d['indicadores'])['Idade desconhecida'],1); self.assertEqual(sum(x[-1] for x in d['secoes'][0]['linhas']),1)

    def test_contagem_mensal_de_bovinos_menores_de_um_ano(self):
        outra = Propriedade.objects.create(
            cliente=self.c, nome='Outra fazenda', municipio='Goiania', estado='GO',
        )
        self.animal('macho-0', sexo='M', data_nascimento=self.h)
        self.animal('femea-0', data_nascimento=self.h, propriedade=outra)
        self.animal('femea-11', data_nascimento=self.h - timedelta(days=350))
        self.animal('macho-12', sexo='M', data_nascimento=self.h - timedelta(days=370))
        self.animal('sem-nascimento', sexo='M')
        self.animal('vendido', sexo='M', data_nascimento=self.h, situacao='vendido')

        ctx = dict(self.ctx, propriedade_id=None)
        esperado = [(0, 1, 1), *((mes, 0, 0) for mes in range(1, 11)), (11, 0, 1)]
        dados = s.agrodefesa(ctx, self.f)
        self.assertEqual(dados['secoes'][1]['linhas'], esperado)

        dados_filtrados = s.agrodefesa(ctx, dict(self.f, propriedade=self.p))
        esperado[0] = (0, 1, 0)
        self.assertEqual(dados_filtrados['secoes'][1]['linhas'], esperado)

    def test_eventos(self):
        a=self.animal('003'); MovimentacaoAnimal.objects.create(animal=a,tipo='nascimento',data=self.h,propriedade_destino=self.p,responsavel=self.u); self.assertEqual(len(s.agrodefesa(self.ctx,self.f)['secoes'][2]['linhas']),1)
    def test_escopo(self):
        c=Cliente.objects.create(nome='Outro'); p=Propriedade.objects.create(cliente=c,nome='Outra',municipio='Goiania',estado='GO'); self.animal('OUTRO',propriedade=p)
        dados = s.agrodefesa(self.ctx, self.f)
        self.assertEqual(dict(dados['indicadores'])['Bovinos ativos'], 0)
        self.assertEqual(self.request('agrodefesa', 'csv', dict(self.f, propriedade=p.pk)).status_code, 400)

    def test_tela_sem_relacao_individual(self):
        self.client.force_login(self.u)
        sessao = self.client.session
        sessao['cliente_ativo_id'] = self.c.pk
        sessao.save()

        resposta = self.client.get(reverse('relatorios:agrodefesa'))
        self.assertNotContains(resposta, 'Relação atual de bovinos ativos')
        self.assertEqual(
            [secao['titulo'] for secao in resposta.context['secoes']],
            self.titulos_secoes,
        )

    def test_exportacao_csv(self):
        self.animal('00123', data_nascimento=self.h)
        resposta = self.request('agrodefesa', 'csv')
        self.assertEqual(resposta.status_code, 200)
        self.assertIn('no-store', resposta['Cache-Control'])
        csv = resposta.content.decode('utf-8-sig')
        self.assertNotIn('Relação atual de bovinos ativos', csv)
        self.assertNotIn('00123', csv)
        titulos = [linha for linha in csv.splitlines() if linha in self.titulos_secoes]
        self.assertEqual(titulos, self.titulos_secoes)
        self.assertIn('Idade em meses completos;Machos;Fêmeas\r\n0;0;1\r\n', csv)
        self.assertIn('\r\n11;0;0\r\n', csv)

    def test_exportacao_xlsx(self):
        from openpyxl import load_workbook

        self.animal('00123', data_nascimento=self.h)
        resposta = self.request('agrodefesa', 'xlsx')
        self.assertEqual(resposta.status_code, 200)
        planilha = load_workbook(BytesIO(resposta.content))
        secoes = planilha.worksheets[2:]
        self.assertEqual([aba['A1'].value for aba in secoes], self.titulos_secoes)
        self.assertEqual(tuple(celula.value for celula in secoes[1][3]), (0, 0, 1))

    def test_exportacao_pdf(self):
        with patch.object(e, 'pdf_bytes', wraps=e.pdf_bytes) as renderizar_pdf:
            resposta = self.request('agrodefesa', 'pdf')

        self.assertEqual(resposta.status_code, 200)
        self.assertTrue(resposta.content.startswith(b'%PDF-'))
        blocos = renderizar_pdf.call_args.args[0]
        self.assertEqual([titulo for titulo, _, _ in blocos[2:]], self.titulos_secoes)

    def test_permissao_financeira(self):
        MembroCliente.objects.filter(pk=self.m.pk).update(papel=MembroCliente.Papel.CONSULTA)
        with self.assertRaises(PermissionDenied): self.request('financeiro','csv')
    def test_inativo(self):
        MembroCliente.objects.filter(pk=self.m.pk).update(ativo=False)
        with self.assertRaises(PermissionDenied): self.request('agrodefesa','xlsx')
    def test_periodo_invalido(self): self.assertEqual(self.request('agrodefesa','pdf',dict(inicio=self.h,fim=self.h-timedelta(days=1))).status_code,400)
