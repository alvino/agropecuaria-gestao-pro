from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from decimal import Decimal
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import close_old_connections, connections
from django.test import TestCase, TransactionTestCase, skipUnlessDBFeature
from django.utils import timezone
from apps.animais.models import Animal, RacaBovina, MovimentacaoAnimal
from apps.animais.situacao_services import reativar_animal
from apps.lotes.models import Lote
from apps.lotes.services import adicionar_animal_lote
from apps.pesagens.models import Pesagem
from apps.sanidade.models import ProdutoSanitario, AplicacaoSanitaria
from apps.reproducao.models import ProtocoloIATF, AnimalProtocoloIATF
from apps.estoque.models import Saldo, Movimento
from apps.propriedades.models import MembroCliente
from .test_vendas import DadosVenda
from . import compras_services as cs, vendas_services as vs
from .compras_models import ItemCompraAnimal, DespesaComercial
from .auditoria_comercial import auditar
from .complemento_final_services import pesagem_vinculada
from .comercial_final_services import adicionar_parcela, rateio_aquisicao


class DadosComplemento(DadosVenda):
    def item_compra(self, ident='CV5-A', lote=None, peso=None, valor='1000'):
        RacaBovina.objects.get_or_create(cliente=self.c,nome='Nelore',defaults={'ativa':True})
        return cs.adicionar(**self.ctx,pk=self.compra.pk,modelo=ItemCompraAnimal,
            dados=dict(identificacao=ident,sexo='M',raca='Nelore',lote=lote,peso_kg=peso,valor=Decimal(valor)))

    def cancelar_compra(self, **ctx):
        return cs.cancelar(**(ctx or self.ctx),pk=self.compra.pk,motivo='Erro no documento, operação desfeita',reverter_animais=True)

    def cancelar_venda(self, **ctx):
        return vs.cancelar(**(ctx or self.ctx),pk=self.v.pk,motivo='Erro no documento, animal não saiu',reverter_animais=True)


class ComplementoFinalTests(DadosComplemento,TestCase):
    def test_compra_cancelada_preserva_animal_lote_parcela(self):
        lote=Lote.objects.create(propriedade=self.p,nome='CV5 lote')
        x=self.item_compra(lote=lote)
        adicionar_parcela(**self.ctx,tipo='compra',pk=self.compra.pk,dados=dict(numero=1,vencimento=timezone.localdate(),valor=Decimal('1000'),forma='pix'))
        cs.confirmar(**self.ctx,pk=self.compra.pk)
        self.cancelar_compra(); x.refresh_from_db(); self.compra.refresh_from_db()
        self.assertEqual(self.compra.situacao,'cancelada')
        self.assertEqual(x.animal.situacao,'compra_cancelada')
        self.assertEqual(x.reversao.tipo,'cancelamento_compra')
        self.assertFalse(lote.movimentacoes.filter(data_saida__isnull=True).exists())
        self.assertEqual(self.compra.parcelas.get().situacao,'cancelada')
        self.assertEqual(auditar(self.c.pk)['erros'],0)
        with self.assertRaises(ValidationError):
            reativar_animal(responsavel=self.u,cliente_id=self.c.pk,propriedade_id=self.p.pk,animal_id=x.animal_id,data=timezone.localdate(),motivo='Tentativa')

    def test_compra_pesagem_posterior_bloqueia(self):
        x=self.item_compra(); cs.confirmar(**self.ctx,pk=self.compra.pk); x.refresh_from_db()
        Pesagem.objects.create(animal=x.animal,propriedade=self.p,data=timezone.localdate(),peso_kg=Decimal('300'),responsavel=self.u)
        with self.assertRaises(ValidationError): self.cancelar_compra()
        self.compra.refresh_from_db(); self.assertEqual(self.compra.situacao,'confirmada')

    def test_compra_sanidade_real_bloqueia(self):
        x=self.item_compra(); cs.confirmar(**self.ctx,pk=self.compra.pk); x.refresh_from_db()
        prod=ProdutoSanitario.objects.create(cliente=self.c,nome='CV5 medicamento',tipo='medicamento')
        AplicacaoSanitaria.objects.create(propriedade=self.p,animal=x.animal,responsavel=self.u,produto=prod,dose=Decimal('1'),unidade='ml',via='subcutanea',data_aplicacao=timezone.localdate(),carencia_abate_dias=0)
        with self.assertRaises(ValidationError): self.cancelar_compra()

    def test_compra_dependencia_iatf_real_bloqueia(self):
        RacaBovina.objects.get_or_create(cliente=self.c,nome='Nelore',defaults={'ativa':True})
        x=cs.adicionar(**self.ctx,pk=self.compra.pk,modelo=ItemCompraAnimal,dados=dict(identificacao='CV5-F',sexo='F',raca='Nelore',valor=Decimal('1000')))
        cs.confirmar(**self.ctx,pk=self.compra.pk); x.refresh_from_db()
        protocolo=ProtocoloIATF.objects.create(propriedade=self.p,nome='CV5 IATF',responsavel=self.u)
        AnimalProtocoloIATF.objects.create(protocolo=protocolo,animal=x.animal)
        with self.assertRaises(ValidationError): self.cancelar_compra()

    def test_compra_gerente_nao_reverte(self):
        self.item_compra(); cs.confirmar(**self.ctx,pk=self.compra.pk)
        u=get_user_model().objects.create_user(username='cv5_gerente',email='cv5_gerente@example.com',password='teste')
        MembroCliente.objects.create(cliente=self.c,usuario=u,papel=MembroCliente.Papel.GERENTE,tipo_acesso=MembroCliente.TipoAcesso.TOTAL)
        with self.assertRaises(PermissionDenied): self.cancelar_compra(**dict(self.ctx,usuario=u))

    def test_venda_reverte_lote_sem_apagar_historico(self):
        a=self.animal(); lote=Lote.objects.create(propriedade=self.p,nome='CV5 lote venda')
        original=adicionar_animal_lote(animal_id=a.pk,lote_id=lote.pk,responsavel=self.u)
        x=self.item_animal(a); vs.confirmar(**self.ctx,pk=self.v.pk)
        self.cancelar_venda(); a.refresh_from_db(); x.refresh_from_db(); original.refresh_from_db()
        self.assertEqual(a.situacao,'ativo'); self.assertEqual(x.reversao.tipo,'reativacao')
        self.assertTrue(original.data_saida); self.assertEqual(lote.movimentacoes.filter(data_saida__isnull=True).count(),1)
        self.assertEqual(auditar(self.c.pk)['erros'],0)

    def test_venda_sem_vaga_rollback(self):
        a=self.animal(); lote=Lote.objects.create(propriedade=self.p,nome='CV5 lotado',capacidade_animais=1)
        adicionar_animal_lote(animal_id=a.pk,lote_id=lote.pk,responsavel=self.u)
        x=self.item_animal(a); vs.confirmar(**self.ctx,pk=self.v.pk)
        b=self.animal('CV5-OUTRO'); adicionar_animal_lote(animal_id=b.pk,lote_id=lote.pk,responsavel=self.u)
        with self.assertRaises(ValidationError): self.cancelar_venda()
        a.refresh_from_db(); x.refresh_from_db(); self.v.refresh_from_db()
        self.assertEqual(a.situacao,'vendido'); self.assertIsNone(x.reversao_id); self.assertEqual(self.v.situacao,'confirmada')

    def test_venda_movimento_posterior_bloqueia(self):
        a=self.animal(); self.item_animal(a); vs.confirmar(**self.ctx,pk=self.v.pk)
        MovimentacaoAnimal.objects.create(animal=a,tipo='ajuste',data=timezone.localdate(),propriedade_origem=self.p,propriedade_destino=self.p,responsavel=self.u,observacoes='Registro posterior')
        with self.assertRaises(ValidationError): self.cancelar_venda()

    def test_compra_mista_estorno_e_rateio(self):
        x=self.item_compra(valor='20'); y=self.insumo()
        cs.adicionar(**self.ctx,pk=self.compra.pk,modelo=DespesaComercial,dados={'tipo':'frete','valor':Decimal('10')})
        cs.confirmar(**self.ctx,pk=self.compra.pk); x.refresh_from_db(); y.refresh_from_db()
        self.assertEqual(x.rateio_despesas,5); self.assertEqual(y.rateio_despesas,5)
        self.assertEqual(y.movimento.valor,25); self.assertEqual(Saldo.objects.get().valor,25)
        self.assertEqual(auditar(self.c.pk)['erros'],0)
        self.cancelar_compra(); y.refresh_from_db(); self.assertEqual(y.estorno.valor,25)
        self.assertEqual(Saldo.objects.get().valor,0); self.assertEqual(auditar(self.c.pk)['erros'],0)

    def test_venda_mista_reverte_estoque_e_animal(self):
        self.entrada(); a=self.animal(); x=self.item_animal(a); y=self.saida()
        vs.confirmar(**self.ctx,pk=self.v.pk)
        self.cancelar_venda(); a.refresh_from_db(); x.refresh_from_db(); y.refresh_from_db()
        self.assertEqual(a.situacao,'ativo'); self.assertTrue(x.reversao_id)
        self.assertEqual(y.estorno.estorno_de_id,y.movimento_id)
        self.assertEqual(Saldo.objects.get().quantidade,10)
        self.assertEqual(Saldo.objects.get().valor,20)
        self.assertEqual(auditar(self.c.pk)['erros'],0)

    def test_auditoria_reversao_ausente(self):
        x=self.item_compra(); cs.confirmar(**self.ctx,pk=self.compra.pk)
        self.cancelar_compra(); self.compra.animais.update(reversao=None)
        codigos=[x['codigo'] for x in auditar(self.c.pk)['achados']]
        self.assertIn('reversao_animal_inconsistente',codigos)
        self.assertIn('animal_compra_cancelada_sem_reversao',codigos)

    def test_rateio_apos_consumo_bloqueia_estorno(self):
        self.insumo(); cs.adicionar(**self.ctx,pk=self.compra.pk,modelo=DespesaComercial,dados={'tipo':'frete','valor':Decimal('5')})
        cs.confirmar(**self.ctx,pk=self.compra.pk)
        self.saida(); vs.confirmar(**self.ctx,pk=self.v.pk)
        with self.assertRaises(ValidationError): cs.cancelar(**self.ctx,pk=self.compra.pk,motivo='Teste')
        self.compra.refresh_from_db(); self.assertEqual(self.compra.situacao,'confirmada')

    def test_rateio_zero_distribui_centavo(self):
        self.item_compra('ZERO1',valor='0'); self.item_compra('ZERO2',valor='0')
        cs.adicionar(**self.ctx,pk=self.compra.pk,modelo=DespesaComercial,dados={'tipo':'frete','valor':Decimal('.01')})
        self.assertEqual(sum(x['rateio'] for x in rateio_aquisicao(self.compra)),Decimal('.01'))
        cs.confirmar(**self.ctx,pk=self.compra.pk); self.assertEqual(auditar(self.c.pk)['erros'],0)

    def test_pesagem_compra_opcional_preservada(self):
        x=self.item_compra(peso=Decimal('345.678'))
        cs.confirmar(**self.ctx,pk=self.compra.pk,registrar_pesagens=True); x.refresh_from_db()
        self.assertEqual(x.pesagem_comercial.peso_kg,Decimal('345.68'))
        self.assertTrue(pesagem_vinculada(x.pesagem_comercial))
        self.cancelar_compra(); self.assertTrue(Pesagem.objects.filter(pk=x.pesagem_comercial_id).exists())
        self.assertEqual(auditar(self.c.pk)['erros'],0)

    def test_pesagem_venda_opcional(self):
        a=self.animal(); x=self.item_animal(a)
        vs.confirmar(**self.ctx,pk=self.v.pk,registrar_pesagens=True); x.refresh_from_db()
        self.assertEqual(x.pesagem_comercial.peso_kg,Decimal('500'))
        self.cancelar_venda(); self.assertTrue(Pesagem.objects.filter(pk=x.pesagem_comercial_id).exists())
        self.assertEqual(auditar(self.c.pk)['erros'],0)

    def test_pesagem_modelo_protegido(self):
        x=self.item_compra(peso=Decimal('300'))
        cs.confirmar(**self.ctx,pk=self.compra.pk,registrar_pesagens=True); x.refresh_from_db()
        p=x.pesagem_comercial; p.peso_kg=Decimal('301')
        with self.assertRaises(ValidationError): p.save()
        p.refresh_from_db(); self.assertEqual(p.peso_kg,300)
        self.cancelar_compra()
        with self.assertRaises(ValidationError):
            Pesagem.objects.create(animal=x.animal,propriedade=self.p,data=timezone.localdate()-timedelta(days=1),peso_kg=Decimal('290'),responsavel=self.u)

    def test_pesagem_existente_nao_sobrescrita(self):
        a=self.animal(); self.item_animal(a)
        p=Pesagem.objects.create(animal=a,propriedade=self.p,data=timezone.localdate(),peso_kg=Decimal('420'),responsavel=self.u)
        with self.assertRaises(ValidationError): vs.confirmar(**self.ctx,pk=self.v.pk,registrar_pesagens=True)
        p.refresh_from_db(); a.refresh_from_db(); self.assertEqual(p.peso_kg,420); self.assertEqual(a.situacao,'ativo')

    def test_auditoria_rateio_adulterado(self):
        self.insumo(); cs.confirmar(**self.ctx,pk=self.compra.pk)
        self.compra.insumos.update(rateio_despesas=Decimal('1'))
        codigos=[x['codigo'] for x in auditar(self.c.pk)['achados']]
        self.assertIn('rateio_aquisicao_divergente',codigos); self.assertIn('custo_movimento_divergente',codigos)

    def test_auditoria_pesagem_adulterada(self):
        x=self.item_compra(peso=Decimal('300')); cs.confirmar(**self.ctx,pk=self.compra.pk,registrar_pesagens=True); x.refresh_from_db()
        Pesagem.objects.filter(pk=x.pesagem_comercial_id).update(peso_kg=Decimal('301'))
        self.assertIn('pesagem_comercial_inconsistente',[x['codigo'] for x in auditar(self.c.pk)['achados']])

    def test_reversao_retroativa_bloqueada(self):
        self.compra.data=timezone.localdate()-timedelta(days=1); self.compra.save(update_fields=['data'])
        self.item_compra(); cs.confirmar(**self.ctx,pk=self.compra.pk)
        with self.assertRaises(ValidationError): self.cancelar_compra()


class ConcorrenciaComplementoTests(DadosComplemento,TransactionTestCase):
    @skipUnlessDBFeature('has_select_for_update')
    def test_cancelar_compra_simultaneo(self):
        x=self.item_compra(); self.insumo(); cs.confirmar(**self.ctx,pk=self.compra.pk)
        b=Barrier(2)
        def worker():
            close_old_connections()
            try:
                b.wait(timeout=10); self.cancelar_compra(); return True
            except ValidationError: return False
            finally: connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            futuros=[pool.submit(worker) for _ in range(2)]; r=[f.result(timeout=30) for f in futuros]
        self.assertEqual(sorted(r),[False,True]); x.refresh_from_db()
        self.assertEqual(x.animal.situacao,'compra_cancelada')
        self.assertEqual(Movimento.objects.filter(tipo='estorno').count(),1)
        self.assertEqual(x.animal.movimentacoes.filter(tipo='cancelamento_compra').count(),1)

    @skipUnlessDBFeature('has_select_for_update')
    def test_cancelar_venda_simultaneo(self):
        a=self.animal(); x=self.item_animal(a); vs.confirmar(**self.ctx,pk=self.v.pk)
        b=Barrier(2)
        def worker():
            close_old_connections()
            try:
                b.wait(timeout=10); self.cancelar_venda(); return True
            except ValidationError: return False
            finally: connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            futuros=[pool.submit(worker) for _ in range(2)]; r=[f.result(timeout=30) for f in futuros]
        self.assertEqual(sorted(r),[False,True]); x.refresh_from_db(); a.refresh_from_db()
        self.assertEqual(a.situacao,'ativo'); self.assertEqual(a.movimentacoes.filter(tipo='reativacao').count(),1)
        self.assertTrue(x.reversao_id)
