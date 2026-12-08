from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from decimal import Decimal
from types import SimpleNamespace
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError, PermissionDenied
from django.core.management import call_command, CommandError
from django.db import close_old_connections, connections
from django.test import TestCase, TransactionTestCase, RequestFactory, skipUnlessDBFeature
from django.urls import reverse
from django.utils import timezone
from io import StringIO
from apps.propriedades.models import Cliente, Propriedade, MembroCliente
from apps.animais.models import Animal
from apps.lotes.models import Lote
from apps.lotes.services import adicionar_animal_lote
from apps.estoque.models import Movimento, Saldo
from apps.sanidade.models import AplicacaoSanitaria, ProdutoSanitario
from apps.reproducao.models import ProtocoloIATF, AnimalProtocoloIATF
from apps.usuarios.context_processors import menu_dinamico
from .test_vendas import DadosVenda
from . import compras_services as cs, vendas_services as vs, comercial_final_services as fs, comercial_relatorios as rel
from .auditoria_comercial import auditar
from .comercial_final_views import exportar, celula
from .compras_models import Compra, DespesaComercial
from .vendas_models import ItemVendaAnimal
from .parcelas_models import ParcelaComercial

class DadosFinal(DadosVenda):
    def parcela(self,tipo='compra',valor='20',numero=1):
        obj=self.compra if tipo=='compra' else self.v
        return fs.adicionar_parcela(**self.ctx,tipo=tipo,pk=obj.pk,dados={'numero':numero,'vencimento':timezone.localdate(),'valor':Decimal(valor),'forma':'pix'})

    def request(self,url,user=None,**params):
        req=RequestFactory().get(url,params)
        req.user=user or self.u
        req.contexto_ativo=SimpleNamespace(cliente=self.c,propriedade=self.p)
        return req

class FinalTests(DadosFinal,TestCase):
    def test_parcela_compra(self):
        self.insumo(); self.parcela(); cs.confirmar(**self.ctx,pk=self.compra.pk)
        self.assertEqual(self.compra.parcelas.get().natureza,'A pagar')
        self.assertEqual(auditar(self.c.pk)['erros'],0)

    def test_parcela_incompleta_rollback(self):
        self.insumo(); self.parcela(valor='19')
        with self.assertRaises(ValidationError): cs.confirmar(**self.ctx,pk=self.compra.pk)
        self.compra.refresh_from_db(); self.assertEqual(self.compra.situacao,'rascunho'); self.assertFalse(Movimento.objects.exists())

    def test_parcela_cancelada(self):
        self.insumo(); p=self.parcela(); cs.confirmar(**self.ctx,pk=self.compra.pk)
        cs.cancelar(**self.ctx,pk=self.compra.pk,motivo='Teste de cancelamento'); p.refresh_from_db()
        self.assertEqual(p.situacao,'cancelada'); self.assertEqual(auditar(self.c.pk)['erros'],0)

    def test_parcela_venda_receita_bruta(self):
        self.entrada(); self.saida(); self.parcela(tipo='venda',valor='12')
        from .vendas_models import DespesaVenda
        vs.adicionar(**self.ctx,pk=self.v.pk,modelo=DespesaVenda,dados={'tipo':'frete','valor':Decimal('2')})
        vs.confirmar(**self.ctx,pk=self.v.pk); self.assertEqual(self.v.parcelas.get().natureza,'A receber'); self.assertEqual(self.v.liquido,10)

    def test_parcela_duplicada(self):
        self.parcela()
        with self.assertRaises(ValidationError): self.parcela()

    def test_parcela_consulta(self):
        u=get_user_model().objects.create_user(username='cv4_consulta',email='cv4_consulta@example.com',password='teste')
        MembroCliente.objects.create(cliente=self.c,usuario=u,papel=MembroCliente.Papel.CONSULTA,tipo_acesso=MembroCliente.TipoAcesso.TOTAL)
        with self.assertRaises(PermissionDenied): fs.adicionar_parcela(**dict(self.ctx,usuario=u),tipo='compra',pk=self.compra.pk,dados={'numero':1,'valor':Decimal('20'),'forma':'pix','vencimento':timezone.localdate()})
        req=self.request('/',u); menu=menu_dinamico(req)['menu_principal']; grupo=next(x for x in menu if x.get('id')=='menuComprasVendas')
        self.assertNotIn('compras_vendas:compra_nova',[x['url'] for x in grupo['filhos']])
        self.assertIn('compras_vendas:compras',[x['url'] for x in grupo['filhos']])

    def test_cabecalho(self):
        fs.editar_cabecalho(**self.ctx,tipo='compra',pk=self.compra.pk,dados={'documento':'NF-1'})
        self.compra.refresh_from_db(); self.assertEqual(self.compra.documento,'NF-1')
        self.entrada()
        with self.assertRaises(ValidationError): fs.editar_cabecalho(**self.ctx,tipo='compra',pk=self.compra.pk,dados={'documento':'NF-2'})

    def test_compra_coletiva(self):
        from apps.animais.models import RacaBovina
        RacaBovina.objects.get_or_create(cliente=self.c,nome='Nelore',defaults={'ativa':True})
        fs.compra_coletiva(**self.ctx,pk=self.compra.pk,identificacoes='CV4-A\nCV4-B',sexo='M',raca='Nelore',valor=Decimal('1000'))
        cs.confirmar(**self.ctx,pk=self.compra.pk)
        self.assertEqual(Animal.objects.filter(propriedade=self.p).count(),2)
        self.assertEqual(auditar(self.c.pk)['erros'],0)

    def test_compra_coletiva_atomicidade(self):
        with self.assertRaises(ValidationError): fs.compra_coletiva(**self.ctx,pk=self.compra.pk,identificacoes='X\nX',sexo='M',raca='Nelore',valor=Decimal('1000'))
        self.assertEqual(self.compra.animais.count(),0)

    def test_venda_parcial_global(self):
        lote=Lote.objects.create(propriedade=self.p,nome='Lote CV4')
        animais=[self.animal(f'CV4-{i}') for i in range(4)]
        for a in animais: adicionar_animal_lote(animal_id=a.pk,lote_id=lote.pk,responsavel=self.u)
        fs.venda_coletiva(**self.ctx,pk=self.v.pk,lote_id=lote.pk,animais_ids=[x.pk for x in animais[:3]],preco=Decimal('100.00'),global_=True)
        self.assertEqual(self.v.bruto,Decimal('100.00')); self.assertEqual(self.v.animais.count(),3)
        vs.confirmar(**self.ctx,pk=self.v.pk); animais[3].refresh_from_db(); self.assertEqual(animais[3].situacao,'ativo')
        self.assertEqual(auditar(self.c.pk)['erros'],0)

    def test_rateio_centavos(self):
        fs.compra_coletiva(**self.ctx,pk=self.compra.pk,identificacoes='A\nB\nC',sexo='M',raca='Nelore',valor=Decimal('1'))
        cs.adicionar(**self.ctx,pk=self.compra.pk,modelo=DespesaComercial,dados={'tipo':'frete','valor':Decimal('0.01')})
        linhas=fs.rateio_aquisicao(self.compra)
        self.assertEqual(sum(x['rateio'] for x in linhas),Decimal('0.01')); self.assertEqual(sum(x['custo_total'] for x in linhas),self.compra.total)

    def test_dashboard_periodo_propriedade(self):
        self.entrada(); self.saida(); vs.confirmar(**self.ctx,pk=self.v.pk)
        r=rel.resumo(self.ctx); self.assertEqual(r['compra']['total'],20); self.assertEqual(r['venda']['total'],12)
        from datetime import timedelta
        r=rel.resumo(self.ctx,fim=timezone.localdate()-timedelta(days=1)); self.assertEqual(r['compra']['total'],0)
        c2=Cliente.objects.create(nome='Outro CV4'); p2=Propriedade.objects.create(cliente=c2,nome='Outra',municipio='Goiania',estado='GO')
        self.assertEqual(rel.resumo(dict(self.ctx,propriedade_id=p2.pk)),{})

    def test_csv_e_filtros(self):
        self.entrada(); self.f.nome='=1+1'; self.f.save()
        req=self.request('/compras-vendas/relatorios/csv/',tipo='compra',grupo='insumos')
        resp=exportar(req); csv=b''.join(resp.streaming_content).decode('utf-8-sig')
        self.assertIn("'=1+1",csv); self.assertIn('Sal',csv); self.assertIn('20.00',csv)
        self.assertEqual(celula('\ttexto'),"'\ttexto")
        bad=exportar(self.request('/',inicio='invalido')); self.assertEqual(bad.status_code,400)

    def test_auditoria_inconsistencia(self):
        self.entrada(); self.compra.insumos.update(movimento=None)
        r=auditar(self.c.pk); self.assertGreater(r['erros'],0)
        self.assertIn('movimento_ausente_ou_indevido',[x['codigo'] for x in r['achados']])
        with self.assertRaises(CommandError): call_command('auditar_comercial',cliente_id=self.c.pk,estrito=True,stdout=StringIO())

    def test_carencia_registro_real(self):
        a=self.animal(); self.item_animal(a)
        prod=ProdutoSanitario.objects.create(cliente=self.c,nome='Medicamento CV4',tipo='medicamento')
        AplicacaoSanitaria.objects.create(propriedade=self.p,animal=a,responsavel=self.u,produto=prod,dose=Decimal('1'),unidade='ml',via='subcutanea',data_aplicacao=timezone.localdate(),carencia_abate_dias=10)
        with self.assertRaises(ValidationError): vs.confirmar(**self.ctx,pk=self.v.pk)
        a.refresh_from_db(); self.assertEqual(a.situacao,'ativo')

    def test_iatf_registro_real(self):
        a=Animal.objects.create(propriedade=self.p,identificacao='CV4-F',sexo='F',raca='Nelore',origem='compra',data_entrada=timezone.localdate())
        p=ProtocoloIATF.objects.create(propriedade=self.p,nome='IATF CV4',responsavel=self.u)
        AnimalProtocoloIATF.objects.create(protocolo=p,animal=a)
        self.item_animal(a)
        with self.assertRaises(ValidationError): vs.confirmar(**self.ctx,pk=self.v.pk)
        a.refresh_from_db(); self.assertEqual(a.situacao,'ativo')

    def test_urls(self):
        self.assertEqual(reverse('compras_vendas:dashboard_comercial'),'/compras-vendas/dashboard/')
        self.assertEqual(reverse('compras_vendas:relatorios_comerciais'),'/compras-vendas/relatorios/')
        self.assertEqual(reverse('compras_vendas:exportar_comercial'),'/compras-vendas/relatorios/csv/')

class ConcorrenciaFinalTests(DadosFinal,TransactionTestCase):
    @skipUnlessDBFeature('has_select_for_update')
    def test_parcela_simultanea(self):
        self.insumo(); barrier=Barrier(2)
        def worker():
            close_old_connections()
            try:
                barrier.wait(timeout=10); self.parcela(); return True
            except ValidationError: return False
            finally: connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            fs_=[pool.submit(worker) for _ in range(2)]; r=[f.result(timeout=30) for f in fs_]
        self.assertEqual(sorted(r),[False,True]); self.assertEqual(ParcelaComercial.objects.filter(compra=self.compra).count(),1)
