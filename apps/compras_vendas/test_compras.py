from uuid import uuid4
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import close_old_connections, connections
from django.http import Http404
from django.test import TestCase, TransactionTestCase, skipUnlessDBFeature
from django.urls import reverse
from apps.propriedades.models import Cliente, Propriedade, MembroCliente
from apps.estoque.models import Categoria, Unidade, Produto, Almoxarifado, Saldo, Movimento
from .models import PessoaComercial
from .compras_models import Compra, ItemCompraInsumo, ItemCompraAnimal, DespesaComercial
from . import compras_services as s

class Dados:
    def setUp(self):
        identificador = f"cv2_admin_{uuid4().hex}"

        self.u = get_user_model().objects.create_user(
            username=identificador,
            email=f"{identificador}@example.com",
            password="teste",
        )
        self.c=Cliente.objects.create(nome='Comercial 2')
        MembroCliente.objects.create(cliente=self.c,usuario=self.u,papel=MembroCliente.Papel.ADMINISTRADOR)
        self.p=Propriedade.objects.create(cliente=self.c,nome='Fazenda',municipio='Goiania',estado='GO')
        self.f=PessoaComercial.objects.create(cliente=self.c,nome='Fornecedor',tipo='F',fornecedor=True)
        cat=Categoria.objects.create(cliente=self.c,nome='Insumos'); un=Unidade.objects.create(cliente=self.c,nome='Quilo',sigla='kg')
        self.prod=Produto.objects.create(cliente=self.c,nome='Sal',codigo='SAL',categoria=cat,unidade=un)
        self.a=Almoxarifado.objects.create(propriedade=self.p,nome='Deposito')
        self.ctx=dict(usuario=self.u,cliente_id=self.c.pk,propriedade_id=self.p.pk)
        self.compra=s.criar(**self.ctx,dados=dict(propriedade=self.p,fornecedor=self.f))
    def insumo(self):
        return s.adicionar(**self.ctx,pk=self.compra.pk,modelo=ItemCompraInsumo,dados=dict(produto=self.prod,almoxarifado=self.a,quantidade=Decimal('10'),custo_unitario=Decimal('2')))

class CompraTests(Dados,TestCase):
    def test_rascunho(self): self.insumo(); self.assertFalse(Saldo.objects.exists())
    def test_total(self):
        self.insumo(); s.adicionar(**self.ctx,pk=self.compra.pk,modelo=DespesaComercial,dados=dict(tipo='frete',valor=Decimal('5'))); self.assertEqual(self.compra.total,25)
    def test_confirmacao(self):
        x=self.insumo(); s.confirmar(**self.ctx,pk=self.compra.pk); x.refresh_from_db(); self.assertIsNotNone(x.movimento_id); self.assertEqual(Saldo.objects.get().quantidade,10)
    def test_confirmacao_vazia(self):
        with self.assertRaises(ValidationError): s.confirmar(**self.ctx,pk=self.compra.pk)
    def test_confirmacao_duplicada(self):
        self.insumo(); s.confirmar(**self.ctx,pk=self.compra.pk)
        with self.assertRaises(ValidationError): s.confirmar(**self.ctx,pk=self.compra.pk)
        self.assertEqual(Movimento.objects.count(),1)
    def test_cancelamento(self):
        x=self.insumo(); s.confirmar(**self.ctx,pk=self.compra.pk); s.cancelar(**self.ctx,pk=self.compra.pk,motivo='Erro'); x.refresh_from_db(); self.assertIsNotNone(x.estorno_id); self.assertEqual(Saldo.objects.get().quantidade,0)
    def test_cancelamento_rascunho(self):
        self.insumo(); self.assertEqual(s.cancelar(**self.ctx,pk=self.compra.pk,motivo='Erro').situacao,'cancelada'); self.assertFalse(Movimento.objects.exists())
    def test_consulta(self):
        u=get_user_model().objects.create_user(username='cv2_consulta',email='cv2_consulta@example.com',password='teste'); MembroCliente.objects.create(cliente=self.c,usuario=u,papel=MembroCliente.Papel.CONSULTA,tipo_acesso=MembroCliente.TipoAcesso.TOTAL)
        with self.assertRaises(PermissionDenied): s.confirmar(**dict(self.ctx,usuario=u),pk=self.compra.pk)
    def test_url(self): self.assertEqual(reverse('compras_vendas:compras'),'/compras-vendas/compras/')
    def test_remover(self):
        x=self.insumo(); s.remover(**self.ctx,pk=self.compra.pk,modelo=ItemCompraInsumo,item_id=x.pk); self.assertFalse(self.compra.insumos.exists())
    def test_animal_lote(self):
        from apps.animais.models import RacaBovina
        from apps.lotes.models import Lote
        RacaBovina.objects.get_or_create(cliente=self.c,nome='Nelore',defaults={'ativa':True})
        lote=Lote.objects.create(propriedade=self.p,nome='Lote compra')
        x=s.adicionar(**self.ctx,pk=self.compra.pk,modelo=ItemCompraAnimal,dados=dict(identificacao='CV2-1',sexo='M',raca='Nelore',lote=lote,valor=Decimal('1000')))
        s.confirmar(**self.ctx,pk=self.compra.pk); x.refresh_from_db(); self.assertEqual(x.animal.origem,'compra'); self.assertTrue(lote.movimentacoes.filter(animal=x.animal,data_saida__isnull=True).exists())
        with self.assertRaises(ValidationError): s.cancelar(**self.ctx,pk=self.compra.pk,motivo='Teste')

class ConcorrenciaCompraTests(Dados,TransactionTestCase):
    @skipUnlessDBFeature('has_select_for_update')
    def test_confirmar_simultaneo(self):
        self.insumo(); b=Barrier(2)
        def worker():
            close_old_connections()
            try:
                b.wait(timeout=10); s.confirmar(**self.ctx,pk=self.compra.pk); return True
            except ValidationError: return False
            finally: connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            fs=[pool.submit(worker) for _ in range(2)]; res=[f.result(timeout=30) for f in fs]
        self.assertEqual(sorted(res),[False,True]); self.assertEqual(Movimento.objects.count(),1)
