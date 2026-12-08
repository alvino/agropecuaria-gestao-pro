from datetime import timedelta
from decimal import Decimal
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from django.test import TestCase, TransactionTestCase, skipUnlessDBFeature
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import close_old_connections, connections
from django.utils import timezone
from apps.animais.models import Animal
from apps.sanidade.models import AplicacaoSanitaria, ProdutoSanitario
from apps.reproducao.models import ProtocoloIATF
from apps.pastagens.models import Pasto, ManejoPastagem
from apps.propriedades.models import Cliente, Propriedade, MembroCliente
from .test_complemento2 import Dados
from .models import Almoxarifado, Saldo, Movimento, VinculoInsumo
from .integracoes_services import vincular_baixa, alertas
from .complemento_services import estornar
from .final_services import origem_inicial, contar_minimos
from .auditoria_homologacao import auditar


class IntegracaoFinalTests(Dados,TestCase):
    def setUp(self):
        self.preparar(); self.mov('entrada','20',custo_unitario='2')
    def fonte(self,tipo):
        if tipo=='protocolo':
            return ProtocoloIATF.objects.create(propriedade=self.p,nome='IATF teste',responsavel=self.u,situacao='em_andamento')
        if tipo=='manejo':
            p=Pasto.objects.create(propriedade=self.p,nome='Pasto teste',area_hectares=Decimal('10'))
            return ManejoPastagem.objects.create(pasto=p,responsavel=self.u,tipo='adubacao',descricao='Teste')
        # A fixture usa inserção em massa para não depender dos serviços de cadastro animal.
        animal=Animal(propriedade=self.p,identificacao='EST3',sexo='F',raca='Nelore',data_nascimento=timezone.localdate()-timedelta(days=400),data_entrada=timezone.localdate())
        Animal.objects.bulk_create([animal])
        produto=ProdutoSanitario.objects.create(cliente=self.c,nome='Vacina teste',tipo='vacina')
        return AplicacaoSanitaria.objects.create(propriedade=self.p,animal=animal,produto=produto,responsavel=self.u,dose=Decimal('1'),unidade='dose',via='oral')
    def baixa(self,tipo,fonte):
        return vincular_baixa(**dict(self.ctx,**self.args,tipo=tipo,fonte_id=fonte.pk,lote_fabricacao='',quantidade='2',chave=uuid4(),observacoes='Consumo confirmado'))
    def _testar_fonte(self,tipo):
        f=self.fonte(tipo); m=self.baixa(tipo,f)
        self.assertEqual(Saldo.objects.get().quantidade,18)
        self.assertEqual(getattr(m.vinculo_insumo,tipo+'_id'),f.pk)
        with self.assertRaises(ValidationError): self.baixa(tipo,f)
        estornar(**self.ctx,movimento_id=m.pk,chave=uuid4(),motivo='Correção')
        n=self.baixa(tipo,f); self.assertNotEqual(m.pk,n.pk)
        self.assertEqual(VinculoInsumo.objects.count(),2)
        self.assertEqual(Saldo.objects.get().quantidade,18)
        self.assertEqual(auditar(self.c.pk)['erros'],0)
    def test_sanidade(self): self._testar_fonte('aplicacao')
    def test_iatf(self): self._testar_fonte('protocolo')
    def test_pastagens(self): self._testar_fonte('manejo')
    def test_fonte_externa(self):
        f=self.fonte('protocolo'); c=Cliente.objects.create(nome='Externo'); p=Propriedade.objects.create(cliente=c,nome='Externa',municipio='Goiânia',estado='GO')
        ProtocoloIATF.objects.filter(pk=f.pk).update(propriedade=p)
        with self.assertRaises(PermissionDenied): self.baixa('protocolo',f)
        self.assertEqual(Saldo.objects.get().quantidade,20)
    def test_prefill(self):
        f=self.fonte('protocolo'); self.assertEqual(origem_inicial(self.ctx,dict(tipo='protocolo',fonte_id=str(f.pk)))['fonte_id'],f.pk)
    def test_consulta_sem_baixa(self):
        f=self.fonte('protocolo'); MembroCliente.objects.filter(usuario=self.u,cliente=self.c).update(papel=MembroCliente.Papel.CONSULTA)
        with self.assertRaises(PermissionDenied): origem_inicial(self.ctx,dict(tipo='protocolo',fonte_id=f.pk))
        with self.assertRaises(PermissionDenied): self.baixa('protocolo',f)
    def test_contagem_alertas(self):
        Almoxarifado.objects.create(propriedade=self.p,nome='Outro'); self.assertEqual(contar_minimos(**self.ctx),len(alertas(**self.ctx)['baixos']))
    def test_auditoria_duplicado(self):
        f=self.fonte('protocolo'); self.baixa('protocolo',f); m=self.mov('saida','1'); VinculoInsumo.objects.create(movimento=m,produto=self.prod,protocolo=f)
        self.assertTrue(any(x['codigo']=='vinculo_ativo_duplicado' for x in auditar(self.c.pk)['achados']))


class ConcorrenciaFinalEstoqueTests(Dados,TransactionTestCase):
    def setUp(self): self.preparar()
    def disputar(self,operacao):
        barreira=Barrier(2)
        def worker(i):
            close_old_connections()
            try:
                barreira.wait(timeout=10); operacao(i); return True
            except ValidationError: return False
            finally: connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            fs=[pool.submit(worker,i) for i in range(2)]; resultados=[f.result(timeout=40) for f in fs]
        self.assertEqual(sorted(resultados),[False,True])
    @skipUnlessDBFeature('has_select_for_update')
    def test_transferencias(self):
        self.mov('entrada','10',custo_unitario='2'); b=Almoxarifado.objects.create(propriedade=self.p,nome='B'); c=Almoxarifado.objects.create(propriedade=self.p,nome='C')
        self.disputar(lambda i:self.mov('transferencia','7',destino_id=[b.pk,c.pk][i]))
        self.assertEqual(Saldo.objects.get(almoxarifado=self.a).quantidade,3)
        self.assertEqual(auditar(self.c.pk)['erros'],0)
    @skipUnlessDBFeature('has_select_for_update')
    def test_estornos(self):
        self.mov('entrada','10',custo_unitario='2'); m=self.mov('saida','4')
        self.disputar(lambda i:estornar(**self.ctx,movimento_id=m.pk,chave=uuid4(),motivo='Correção'))
        self.assertEqual(Saldo.objects.get().quantidade,10); self.assertEqual(Movimento.objects.filter(estorno_de=m).count(),1)
        self.assertEqual(auditar(self.c.pk)['erros'],0)
