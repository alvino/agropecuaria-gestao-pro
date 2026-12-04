from types import SimpleNamespace
from decimal import Decimal
from django.test import SimpleTestCase
from .complemento_views import linha, PeriodoForm, EstornoForm

class ComplementoTests(SimpleTestCase):
    def test_fornecimento(self):
        d=linha(SimpleNamespace(animais=50,dias=10,quantidade=Decimal('50'),valor=Decimal('250')))
        self.assertEqual(d['gramas'],100); self.assertEqual(d['custo'],Decimal('0.5'))
    def test_sem_denominador(self):
        self.assertIsNone(linha(SimpleNamespace(animais=None,dias=None,quantidade=Decimal('1'),valor=Decimal('1')))['gramas'])
    def test_periodo_invertido(self):
        self.assertFalse(PeriodoForm({'inicio':'2026-12-03','fim':'2026-12-01'}).is_valid())
    def test_periodo_vazio(self):
        self.assertTrue(PeriodoForm({}).is_valid())
    def test_confirmacao(self):
        self.assertFalse(EstornoForm({'chave':'12345678-1234-1234-1234-123456789abc','motivo':'Teste'}).is_valid())
