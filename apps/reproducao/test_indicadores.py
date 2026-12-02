from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse
from . import test_diagnostico, services
from .indicadores_services import obter_indicadores_iatf
from .indicadores_views import _celula
from .models import InseminacaoIATF, ProtocoloIATF


class IndicadoresIATFTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_diagnostico.DiagnosticoTests.setUpTestData.__func__(cls)

    def ctx(self):
        return dict(usuario=self.admin, cliente_id=self.cliente.pk, protocolo_id=self.protocolo.pk)

    preparar = test_diagnostico.DiagnosticoTests.preparar
    registrar = test_diagnostico.DiagnosticoTests.registrar
    autenticar = test_diagnostico.DiagnosticoTests.autenticar

    def dados(self, **extras):
        return obter_indicadores_iatf(**dict(self.ctx(), **extras))

    def resumo(self, **extras):
        return self.dados(**extras)['resumo']

    def grupo(self, nome):
        return next(g['linhas'] for g in self.dados()['grupos'] if g['codigo']==nome)

    def test_01_sem_participantes(self):
        self.assertIsNone(self.resumo()['taxa_inseminacao'])

    def test_02_sem_diagnosticos(self):
        self.preparar()
        r = self.resumo()
        self.assertEqual(r['inseminadas'], 2)
        self.assertEqual(r['pendentes'], 2)
        self.assertIsNone(r['taxa_prenhez'])
        self.assertEqual(r['cobertura'], Decimal('0.00'))

    def test_03_taxa_inseminacao(self):
        self.preparar()
        self.assertEqual(self.resumo()['taxa_inseminacao'], Decimal('100.00'))

    def test_04_resultados(self):
        ids = self.preparar()
        self.registrar(ids[:1])
        self.registrar(ids[1:], resultado='negativo')
        r = self.resumo()
        self.assertEqual(r['taxa_prenhez'], Decimal('50.00'))
        self.assertEqual(r['pendentes'], 0)

    def test_05_inconclusivo(self):
        ids = self.preparar()
        self.registrar(ids, resultado='inconclusivo')
        r = self.resumo()
        self.assertEqual(r['cobertura'], Decimal('100.00'))
        self.assertEqual(r['cobertura_conclusiva'], Decimal('0.00'))
        self.assertIsNone(r['taxa_prenhez'])

    def test_06_rediagnostico(self):
        ids = self.preparar()
        self.registrar(ids, resultado='inconclusivo', data_diagnostico=self.hoje-timedelta(days=1))
        self.registrar(ids[:1])
        r = self.resumo()
        self.assertEqual(r['inseminadas'], 2)
        self.assertEqual(r['positivas'], 1)
        self.assertEqual(r['inconclusivas'], 1)
        self.assertEqual(r['taxa_prenhez_inseminadas'], Decimal('50.00'))

    def test_07_referencia(self):
        ids = self.preparar()
        self.registrar(ids)
        self.assertEqual(self.resumo(data_referencia=self.hoje-timedelta(days=1))['sem_diagnostico'], 2)

    def test_08_referencia_futura(self):
        with self.assertRaises(ValidationError):
            self.dados(data_referencia=self.hoje+timedelta(days=1))

    def test_09_periodo(self):
        self.preparar()
        self.assertEqual(self.resumo(filtros={'data_inicio':self.hoje})['inseminadas'], 0)

    def test_10_grupo_propriedade(self):
        self.preparar()
        self.assertEqual(self.grupo('propriedade')[0]['inseminadas'], 2)

    def test_11_grupo_lote(self):
        self.preparar()
        self.assertEqual(self.grupo('lote')[0]['nome'], 'Sem lote de origem')

    def test_12_grupo_categoria(self):
        self.preparar()
        self.assertEqual(sum(r['inseminadas'] for r in self.grupo('categoria')), 2)

    def test_13_grupo_touro(self):
        ids = self.preparar()
        InseminacaoIATF.objects.filter(pk=ids[0]).update(touro='Touro A')
        self.assertEqual(len(self.grupo('touro')), 2)
        self.assertIsNone(self.grupo('touro')[0]['taxa_inseminacao'])

    def test_14_grupo_semen(self):
        ids = self.preparar()
        InseminacaoIATF.objects.filter(pk=ids[0]).update(codigo_semen='S1', partida_semen='P1')
        self.assertIn('S1 / P1', [r['nome'] for r in self.grupo('semen')])

    def test_15_grupo_mes(self):
        self.preparar()
        self.assertEqual(self.grupo('mes')[0]['nome'], (self.hoje-timedelta(days=30)).strftime('%Y-%m'))

    def test_16_cliente_externo(self):
        with self.assertRaises(PermissionDenied):
            self.dados(cliente_id=self.cliente_externo.pk)

    def test_17_sem_permissao(self):
        with patch('apps.reproducao.selectors.possui_permissao', return_value=False):
            with self.assertRaises(PermissionDenied): self.dados()

    def test_18_lote_sem_permissao(self):
        from apps.usuarios.permissions import possui_permissao
        def permitido(usuario, permissao, **kwargs):
            return permissao != 'lotes.view_lote' and possui_permissao(usuario, permissao, **kwargs)
        with patch('apps.reproducao.indicadores_services.possui_permissao', side_effect=permitido):
            self.assertNotIn('lote', [g['codigo'] for g in self.dados()['grupos']])

    def test_19_painel(self):
        self.preparar()
        self.autenticar(self.consulta)
        r = self.client.get(reverse('reproducao:indicadores'))
        self.assertContains(r, 'Indicadores reprodutivos')
        self.assertEqual(r.context['dados']['resumo']['inseminadas'], 2)

    def test_20_csv(self):
        self.preparar()
        self.autenticar(self.admin)
        r = self.client.get(reverse('reproducao:indicadores_csv'))
        self.assertEqual(r.status_code, 200)
        self.assertIn('text/csv', r['Content-Type'])
        self.assertIn('geral;Total;', r.content.decode('utf-8-sig'))
        self.assertEqual(_celula('=1+1'), "'=1+1")

    def test_21_csv_filtros_invalidos(self):
        self.autenticar(self.admin)
        r = self.client.get(reverse('reproducao:indicadores_csv'), {'data_inicio':'invalida'})
        self.assertEqual(r.status_code, 400)

    def test_22_post_bloqueado(self):
        self.autenticar(self.admin)
        self.assertEqual(self.client.post(reverse('reproducao:indicadores')).status_code,405)
