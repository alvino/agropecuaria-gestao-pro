from decimal import Decimal
from django.test import SimpleTestCase
from django.core.exceptions import ValidationError
from .services import decimal
class EstoqueDecimalTests(SimpleTestCase):
    def test_valido(self): self.assertEqual(decimal('1.250'),Decimal('1.250'))
    def test_negativo(self):
        with self.assertRaises(ValidationError): decimal('-1')
    def test_zero(self):
        with self.assertRaises(ValidationError): decimal('0')
    def test_zero_inventario(self): self.assertEqual(decimal('0',zero=True),0)
    def test_fracao_invalida(self):
        with self.assertRaises(ValidationError): decimal('0.0001')
    def test_float(self):
        with self.assertRaises(ValidationError): decimal(0.1)
    def test_nan(self):
        with self.assertRaises(ValidationError): decimal('NaN')
