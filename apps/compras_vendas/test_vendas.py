from decimal import Decimal
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import close_old_connections, connections
from django.test import TestCase, TransactionTestCase, skipUnlessDBFeature
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.utils import timezone
from apps.propriedades.models import MembroCliente
from apps.animais.models import Animal
from apps.animais.situacao_services import reativar_animal
from apps.lotes.models import Lote
from apps.lotes.services import adicionar_animal_lote
from apps.estoque.models import Saldo, Movimento
from apps.estoque.complemento_services import estornar
from .test_compras import Dados as DadosCompra
from . import compras_services as compras, vendas_services as s
from .vendas_models import ItemVendaAnimal, ItemVendaInsumo, DespesaVenda

class DadosVenda(DadosCompra):
    def setUp(self):
        super().setUp()
        self.f.comprador=True; self.f.save()
        self.v=s.criar(**self.ctx,dados={'propriedade':self.p,'comprador':self.f})
    def entrada(self):
        x=self.insumo(); compras.confirmar(**self.ctx,pk=self.compra.pk); x.refresh_from_db(); return x
    def saida(self,quantidade='4',v=None):
        return s.adicionar(**self.ctx,pk=(v or self.v).pk,modelo=ItemVendaInsumo,dados={'produto':self.prod,'almoxarifado':self.a,'quantidade':Decimal(quantidade),'preco':Decimal('3')})
    def animal(self,ident='CV3-1'):
        return Animal.objects.create(propriedade=self.p,identificacao=ident,sexo='M',raca='Nelore',origem='compra',data_entrada=timezone.localdate())
    def item_animal(self,a,v=None):
        return s.adicionar(**self.ctx,pk=(v or self.v).pk,modelo=ItemVendaAnimal,dados={'animal':a,'modalidade':'arroba','peso_kg':Decimal('500'),'rendimento':Decimal('54'),'preco':Decimal('300')})

class VendaTests(DadosVenda,TestCase):
    def test_arrobas(self):
        x=self.item_animal(self.animal()); self.assertEqual(x.arrobas,18); self.assertEqual(x.valor,5400)
    def test_carcaca_real(self):
        x=ItemVendaAnimal(modalidade='arroba',carcaca_kg=Decimal('270'),preco=Decimal('300')); self.assertEqual(x.valor,5400)
    def test_vazia(self):
        with self.assertRaises(ValidationError): s.confirmar(**self.ctx,pk=self.v.pk)
    def test_insumo_estorno(self):
        self.entrada(); x=self.saida(); s.confirmar(**self.ctx,pk=self.v.pk); self.assertEqual(Saldo.objects.get().quantidade,6)
        s.cancelar(**self.ctx,pk=self.v.pk,motivo='Erro'); x.refresh_from_db(); self.assertTrue(x.estorno_id); self.assertEqual(Saldo.objects.get().quantidade,10)
    def test_estorno_compra_independente(self):
        x=self.entrada()
        with self.assertRaises(ValidationError): estornar(**self.ctx,movimento_id=x.movimento_id,chave=uuid4(),motivo='Teste')
        compras.cancelar(**self.ctx,pk=self.compra.pk,motivo='Teste'); self.assertEqual(Saldo.objects.get().quantidade,0)
    def test_estorno_venda_independente(self):
        self.entrada(); x=self.saida(); s.confirmar(**self.ctx,pk=self.v.pk); x.refresh_from_db()
        with self.assertRaises(ValidationError): estornar(**self.ctx,movimento_id=x.movimento_id,chave=uuid4(),motivo='Teste')
    def test_animal_lote(self):
        a=self.animal(); lote=Lote.objects.create(propriedade=self.p,nome='Lote CV3'); adicionar_animal_lote(animal_id=a.pk,lote_id=lote.pk,responsavel=self.u)
        s.adicionar_lote(**self.ctx,pk=self.v.pk,lote_id=lote.pk,preco=Decimal('2000')); s.confirmar(**self.ctx,pk=self.v.pk); a.refresh_from_db(); self.assertEqual(a.situacao,'vendido'); self.assertFalse(lote.movimentacoes.filter(data_saida__isnull=True).exists())
        with self.assertRaises(ValidationError): reativar_animal(responsavel=self.u,cliente_id=self.c.pk,animal_id=a.pk,propriedade_id=self.p.pk,data=timezone.localdate(),motivo='Teste')
        with self.assertRaises(ValidationError): s.cancelar(**self.ctx,pk=self.v.pk,motivo='Teste')
    def test_rollback(self):
        a=self.animal(); self.item_animal(a); self.saida();
        with self.assertRaises(ValidationError): s.confirmar(**self.ctx,pk=self.v.pk)
        a.refresh_from_db(); self.assertEqual(a.situacao,'ativo'); self.assertFalse(Movimento.objects.exists())
    def test_consulta(self):
        u=get_user_model().objects.create_user(username='cv3_consulta',email='cv3_consulta@example.com',password='teste'); MembroCliente.objects.create(cliente=self.c,usuario=u,papel=MembroCliente.Papel.CONSULTA,tipo_acesso=MembroCliente.TipoAcesso.TOTAL)
        with self.assertRaises(PermissionDenied): s.confirmar(**dict(self.ctx,usuario=u),pk=self.v.pk)
    def test_url(self): self.assertEqual(reverse('compras_vendas:vendas'),'/compras-vendas/vendas/')
    def test_total(self):
        self.saida(); s.adicionar(**self.ctx,pk=self.v.pk,modelo=DespesaVenda,dados={'tipo':'frete','valor':Decimal('2')}); self.assertEqual(self.v.liquido,10)
    def test_carencia(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        a=self.animal()
        with patch('apps.compras_vendas.vendas_services.AplicacaoSanitaria.objects.filter',return_value=[SimpleNamespace(data_aplicacao=timezone.localdate(),carencia_abate_dias=10)]):
            with self.assertRaises(ValidationError): s.restricoes(a,timezone.localdate())
    def test_iatf(self):
        from unittest.mock import patch
        a=self.animal()
        with patch('apps.compras_vendas.vendas_services.AnimalProtocoloIATF.objects.filter') as qs:
            qs.return_value.exists.return_value=True
            with self.assertRaises(ValidationError): s.restricoes(a,timezone.localdate())

class ConcorrenciaVendaTests(DadosVenda,TransactionTestCase):
    @skipUnlessDBFeature('has_select_for_update')
    def test_venda_simultanea_animal(self):
        a=self.animal(); v2=s.criar(**self.ctx,dados={'propriedade':self.p,'comprador':self.f}); self.item_animal(a); self.item_animal(a,v2); b=Barrier(2)
        def worker(pk):
            close_old_connections()
            try:
                b.wait(timeout=10); s.confirmar(**self.ctx,pk=pk); return True
            except ValidationError: return False
            finally: connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            fs=[pool.submit(worker,v.pk) for v in (self.v,v2)]; res=[f.result(timeout=30) for f in fs]
        self.assertEqual(sorted(res),[False,True]); self.assertEqual(ItemVendaAnimal.objects.filter(venda__situacao='confirmada').count(),1)
