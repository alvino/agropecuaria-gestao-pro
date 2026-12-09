from decimal import Decimal as D
from django.test import TestCase, SimpleTestCase
from django.core.exceptions import ValidationError
from django.urls import reverse
from .test_caixa_final import DadosCaixa
from .cadastros_models import CentroCusto, EventoFinanceiro
from .titulos_models import TituloFinanceiro
from . import cadastros_services as cs
from .integracao_services import substituir_rateio
from .complemento_final import repartir, distribuicoes
from .auditoria_financeira import auditar

class RateioPuroTests(SimpleTestCase):
    def test_centavos(self):
        a=repartir(D('.01'),{1:D('.01'),2:D('.01')})
        b=repartir(D('.01'),{k:D('.01')-v for k,v in a.items()})
        self.assertEqual({k:a[k]+b[k] for k in a},{1:D('.01'),2:D('.01')})
    def test_excesso(self):
        with self.assertRaises(ValidationError): repartir(D('1'),{1:D('.01')})

class ComplementoFinalTests(DadosCaixa,TestCase):
    def rateado(self):
        t=self.titulo(valor='.02')
        centros=[cs.salvar(self.ctx,CentroCusto,dict(nome=f'Centro {i}',codigo=str(i),propriedade=self.p)) for i in range(2)]
        substituir_rateio(self.ctx,t.pk,[(c.pk,D('.01')) for c in centros]); t.refresh_from_db(); return t,centros
    def test_liquidacao_integral(self):
        t,centros=self.rateado(); self.liquida(t,'.01'); self.liquida(t,'.01')
        mapa,restantes=distribuicoes(t); self.assertEqual(sum(restantes.values()),0)
        for c in centros: self.assertEqual(sum(p[c.pk] for p in mapa.values()),D('.01'))
    def test_estorno_exato(self):
        t,centros=self.rateado(); a=self.liquida(t,'.01'); self.liquida(t,'.01'); e=self.estorna(t,a)
        mapa,restantes=distribuicoes(t); self.assertEqual(mapa[e.pk],{k:-v for k,v in mapa[a.pk].items()}); self.assertEqual(sum(restantes.values()),D('.01'))
        self.liquida(t,'.01'); self.assertEqual(sum(distribuicoes(t)[1].values()),0)
    def test_proteger_titulo(self):
        t=self.titulo(); t.valor=D('99')
        with self.assertRaises(ValidationError): t.save()
    def test_exclusao(self):
        t=self.titulo()
        with self.assertRaises(ValidationError): t.delete()
    def test_evento_ausente(self):
        t=self.titulo(); self.liquida(t); EventoFinanceiro.objects.filter(modelo='titulofinanceiro',objeto_id=t.pk,acao='liquidado').delete()
        self.assertIn('liquidacao_sem_evento',[a['codigo'] for a in auditar(self.c.pk)['achados']])
    def test_titulo_corrompido(self):
        t=self.titulo(); TituloFinanceiro.objects.filter(pk=t.pk).update(descricao='Alterado')
        self.assertIn('titulo_alterado_indevidamente',[a['codigo'] for a in auditar(self.c.pk)['achados']])
    def test_auditoria_valida(self):
        t,_=self.rateado(); x=self.liquida(t,'.01'); self.estorna(t,x); self.assertEqual(auditar(self.c.pk)['erros'],0)
    def test_csv_url(self):
        self.assertEqual(reverse('financeiro:exportar_transferencias'),'/financeiro/transferencias/csv/')
    def test_cancelamento_direto(self):
        t=self.titulo(); t.cancelado=True
        with self.assertRaises(ValidationError): t.save(update_fields=['cancelado'])
    def test_filtro_centro(self):
        from .relatorios_financeiros import relatorio
        from django.utils import timezone
        t,centros=self.rateado(); self.liquida(t,'.01'); self.liquida(t,'.01')
        d=relatorio(self.ctx,timezone.localdate(),timezone.localdate(),centro_id=centros[0].pk)
        self.assertEqual(d['real_pagar'],D('.01')); self.assertIsNone(d['saldo_projetado'])

from django.test import TransactionTestCase, skipUnlessDBFeature
from threading import Barrier
from concurrent.futures import ThreadPoolExecutor
from django.db import connections, close_old_connections
class ConcorrenciaComplementoFinalTests(DadosCaixa,TransactionTestCase):
    @skipUnlessDBFeature('has_select_for_update')
    def test_rateio_liquidacoes_simultaneas(self):
        t=self.titulo(valor='.02'); centros=[cs.salvar(self.ctx,CentroCusto,dict(nome=f'C{i}',codigo=str(i),propriedade=self.p)) for i in range(2)]
        substituir_rateio(self.ctx,t.pk,[(c.pk,D('.01')) for c in centros]); b=Barrier(2)
        def worker():
            close_old_connections()
            try: b.wait(timeout=10); self.liquida(t,'.01')
            finally: connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            fs=[pool.submit(worker) for _ in range(2)]
            for f in fs: f.result(timeout=30)
        t.refresh_from_db(); mapa,saldo=distribuicoes(t)
        self.assertEqual(len(mapa),2); self.assertEqual(sum(saldo.values()),0)
        for c in centros: self.assertEqual(sum(m[c.pk] for m in mapa.values()),D('.01'))
