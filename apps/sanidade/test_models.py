from datetime import timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.utils import timezone
from apps.propriedades.models import Cliente, Propriedade, MembroCliente
from apps.animais.models import Animal
from apps.lotes.models import Lote
from .models import (ProdutoSanitario, OcorrenciaSanitaria, TratamentoSanitario,
                     AplicacaoSanitaria, ProcedimentoSanitario, AgendamentoSanitario)


class SanidadeModelsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_user(username='admin_sanidade_models', email='admin_sanidade_models@example.com', password='TesteSanidade2026!')
        cls.cliente = Cliente.objects.create(nome='Cliente Sanidade')
        cls.externo = Cliente.objects.create(nome='Cliente Externo Sanidade')
        MembroCliente.objects.create(cliente=cls.cliente, usuario=cls.admin, papel=MembroCliente.Papel.ADMINISTRADOR)
        cls.propriedade = Propriedade.objects.create(cliente=cls.cliente, nome='Fazenda Sanidade', municipio='Alto Horizonte', estado='GO')
        cls.propriedade_externa = Propriedade.objects.create(cliente=cls.externo, nome='Fazenda Externa Sanidade', municipio='Brasília', estado='DF')
        cls.animal = Animal.objects.create(propriedade=cls.propriedade, identificacao='SAN001', sexo='F', raca='Nelore')
        cls.macho = Animal.objects.create(propriedade=cls.propriedade, identificacao='SAN002', sexo='M', raca='Nelore')
        cls.animal_externo = Animal.objects.create(propriedade=cls.propriedade_externa, identificacao='SAN003', sexo='F', raca='Nelore')
        cls.lote = Lote.objects.create(propriedade=cls.propriedade, nome='Lote Sanidade')
        cls.lote_externo = Lote.objects.create(propriedade=cls.propriedade_externa, nome='Lote Externo Sanidade')
        cls.produto = ProdutoSanitario.objects.create(cliente=cls.cliente, nome='Vacina fictícia', tipo='vacina')
        cls.produto_externo = ProdutoSanitario.objects.create(cliente=cls.externo, nome='Produto externo', tipo='medicamento')
        cls.hoje = timezone.localdate()

    def ctx(self, **extras):
        return dict(dict(propriedade=self.propriedade, animal=self.animal, responsavel=self.admin), **extras)

    def ocorrencia(self, **extras):
        return OcorrenciaSanitaria.objects.create(**dict(self.ctx(descricao='Registro fictício'), **extras))

    def tratamento(self, **extras):
        return TratamentoSanitario.objects.create(**dict(self.ctx(nome='Tratamento fictício'), **extras))

    def aplicacao(self, **extras):
        return AplicacaoSanitaria.objects.create(**dict(self.ctx(produto=self.produto, dose=Decimal('1.000'), unidade='unidade teste', via='outra'), **extras))

    def procedimento(self, **extras):
        return ProcedimentoSanitario.objects.create(**dict(self.ctx(tipo='exame', descricao='Exame fictício'), **extras))

    def agenda(self, **extras):
        return AgendamentoSanitario.objects.create(**dict(self.ctx(titulo='Retorno', data_prevista=self.hoje+timedelta(days=5)), **extras))

    def test_01_produto(self):
        self.assertTrue(self.produto.ativo)

    def test_02_normalizacao(self):
        p = ProdutoSanitario.objects.create(cliente=self.cliente, nome='  Produto  ', tipo='outros')
        self.assertEqual(p.nome, 'Produto')

    def test_03_nome_vazio(self):
        with self.assertRaises(ValidationError): ProdutoSanitario.objects.create(cliente=self.cliente, nome='  ', tipo='outros')

    def test_04_cliente_imutavel(self):
        self.produto.cliente = self.externo
        with self.assertRaises(ValidationError): self.produto.save()

    def test_05_ocorrencia(self):
        self.assertEqual(self.ocorrencia().situacao, 'aberta')

    def test_06_ocorrencia_futura(self):
        with self.assertRaises(ValidationError): self.ocorrencia(data_ocorrencia=self.hoje+timedelta(days=1))

    def test_07_ocorrencia_externa(self):
        with self.assertRaises(ValidationError): self.ocorrencia(animal=self.animal_externo)

    def test_08_ocorrencia_resolvida(self):
        self.assertIsNotNone(self.ocorrencia(situacao='resolvida', data_encerramento=self.hoje).pk)

    def test_09_ocorrencia_sem_encerramento(self):
        with self.assertRaises(ValidationError): self.ocorrencia(situacao='resolvida')

    def test_10_tratamento(self):
        self.assertEqual(self.tratamento(ocorrencia=self.ocorrencia()).situacao, 'em_andamento')

    def test_11_tratamento_outro_animal(self):
        with self.assertRaises(ValidationError): self.tratamento(ocorrencia=self.ocorrencia(animal=self.macho))

    def test_12_tratamento_data_invalida(self):
        with self.assertRaises(ValidationError): self.tratamento(situacao='concluido', data_fim=self.hoje-timedelta(days=1))

    def test_13_aplicacao(self):
        self.assertEqual(self.aplicacao(lote_origem=self.lote).produto_id, self.produto.pk)

    def test_14_macho(self):
        self.assertEqual(self.aplicacao(animal=self.macho).animal_id, self.macho.pk)

    def test_15_produto_externo(self):
        with self.assertRaises(ValidationError): self.aplicacao(produto=self.produto_externo)

    def test_16_lote_externo(self):
        with self.assertRaises(ValidationError): self.aplicacao(lote_origem=self.lote_externo)

    def test_17_dose_zero(self):
        with self.assertRaises(ValidationError): self.aplicacao(dose=Decimal('0'))

    def test_18_validade(self):
        with self.assertRaises(ValidationError): self.aplicacao(validade_produto=self.hoje-timedelta(days=1))

    def test_19_carencia_desconhecida(self):
        a = self.aplicacao()
        self.assertIsNone(a.previsao_carencia_abate)
        self.assertIsNone(a.previsao_carencia_leite)

    def test_20_carencia_zero(self):
        self.assertEqual(self.aplicacao(carencia_abate_dias=0).previsao_carencia_abate, self.hoje)

    def test_21_carencia_informada(self):
        a = self.aplicacao(carencia_abate_dias=10, carencia_leite_dias=3)
        self.assertEqual(a.previsao_carencia_abate, self.hoje+timedelta(days=10))
        self.assertEqual(a.previsao_carencia_leite, self.hoje+timedelta(days=3))

    def test_22_carencia_negativa(self):
        with self.assertRaises(ValidationError): self.aplicacao(carencia_leite_dias=-1)

    def test_23_produto_protegido(self):
        self.aplicacao()
        with self.assertRaises(ProtectedError): self.produto.delete()

    def test_24_procedimento(self):
        self.assertIsNotNone(self.procedimento().pk)

    def test_25_procedimento_futuro(self):
        with self.assertRaises(ValidationError): self.procedimento(data_procedimento=self.hoje+timedelta(days=1))

    def test_26_agenda_futura(self):
        self.assertEqual(self.agenda().situacao, 'pendente')

    def test_27_agenda_realizada(self):
        self.assertIsNotNone(self.agenda(situacao='realizado', aplicacao=self.aplicacao()).pk)

    def test_28_agenda_sem_realizacao(self):
        with self.assertRaises(ValidationError): self.agenda(situacao='realizado')

    def test_29_agenda_dupla_realizacao(self):
        with self.assertRaises(ValidationError): self.agenda(situacao='realizado', aplicacao=self.aplicacao(), procedimento=self.procedimento())

    def test_30_agenda_outro_animal(self):
        with self.assertRaises(ValidationError): self.agenda(situacao='realizado', aplicacao=self.aplicacao(animal=self.macho))
