from decimal import Decimal
from uuid import uuid4
from django.contrib.auth import get_user_model
from django.test import TestCase, TransactionTestCase, skipUnlessDBFeature
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connections
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from apps.propriedades.models import Cliente, Propriedade, MembroCliente
from .models import Categoria, Unidade, Produto, Almoxarifado, Saldo, Movimento
from .services import movimentar
from .complemento_services import estornar
from .integracoes_services import editar, alertas, resumo_dashboard
from .auditoria_final import auditar

class Dados:
    def preparar(self):
        self.u=get_user_model().objects.create_user(username='estoque_c2',password='teste')
        self.c=Cliente.objects.create(nome='Cliente estoque')
        MembroCliente.objects.create(cliente=self.c,usuario=self.u,papel=MembroCliente.Papel.ADMINISTRADOR)
        self.p=Propriedade.objects.create(cliente=self.c,nome='Fazenda',municipio='Goiânia',estado='GO')
        self.cat=Categoria.objects.create(cliente=self.c,nome='Suplementos')
        self.un=Unidade.objects.create(cliente=self.c,nome='Quilo',sigla='kg')
        self.prod=Produto.objects.create(cliente=self.c,nome='Sal',codigo='SAL',categoria=self.cat,unidade=self.un,minimo=20,suplemento=True)
        self.a=Almoxarifado.objects.create(propriedade=self.p,nome='Depósito')
        self.ctx=dict(usuario=self.u,cliente_id=self.c.pk,propriedade_id=self.p.pk)
        self.args=dict(produto_id=self.prod.pk,almoxarifado_id=self.a.pk)
    def mov(self,tipo,q,**kw): return movimentar(**self.ctx,**self.args,chave=uuid4(),tipo=tipo,quantidade=Decimal(q),**kw)

class Complemento2Tests(Dados,TestCase):
    def setUp(self): self.preparar()
    def test_minimo_sem_saldo(self): self.assertEqual(len(alertas(**self.ctx)['baixos']),1)
    def test_dashboard(self): self.assertEqual(resumo_dashboard(**self.ctx)['abaixo'],1)
    def test_inativar_com_saldo(self):
        self.mov('entrada','10',custo_unitario='2')
        with self.assertRaises(ValidationError): editar(**self.ctx,modelo=Produto,pk=self.prod.pk,dados={'ativo':False})
    def test_unidade_em_uso(self):
        with self.assertRaises(ValidationError): editar(**self.ctx,modelo=Unidade,pk=self.un.pk,dados={'sigla':'g'})
    def test_edicao(self):
        editar(**self.ctx,modelo=Produto,pk=self.prod.pk,dados={'nome':'Sal mineral'}); self.prod.refresh_from_db(); self.assertEqual(self.prod.nome,'Sal mineral')
    def test_estorno(self):
        self.mov('entrada','10',custo_unitario='2'); m=self.mov('saida','4'); estornar(**self.ctx,movimento_id=m.pk,chave=uuid4(),motivo='Correção'); s=Saldo.objects.get(); self.assertEqual(s.quantidade,10); self.assertEqual(s.valor,20); self.assertEqual(auditar(self.c.pk)['erros'],0)
    def test_estorno_duplicado(self):
        m=self.mov('entrada','10',custo_unitario='2'); estornar(**self.ctx,movimento_id=m.pk,chave=uuid4(),motivo='Correção')
        with self.assertRaises(ValidationError): estornar(**self.ctx,movimento_id=m.pk,chave=uuid4(),motivo='Repetição')
    def test_auditoria_divergencia(self):
        self.mov('entrada','10',custo_unitario='2'); Saldo.objects.update(quantidade=9); self.assertGreater(auditar(self.c.pk)['erros'],0)

class ConcorrenciaEstoqueTests(Dados,TransactionTestCase):
    def setUp(self): self.preparar()
    @skipUnlessDBFeature('has_select_for_update')
    def test_saidas_concorrentes(self):
        self.mov('entrada','10',custo_unitario='2'); barreira=Barrier(2)
        def worker():
            close_old_connections()
            try:
                barreira.wait(timeout=10)
                self.mov('saida','7'); return True
            except ValidationError: return False
            finally: connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            fs=[pool.submit(worker) for _ in range(2)]; resultados=[f.result(timeout=30) for f in fs]
        self.assertEqual(sorted(resultados),[False,True]); self.assertEqual(Saldo.objects.get().quantidade,3)
