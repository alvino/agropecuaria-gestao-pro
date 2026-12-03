from datetime import timedelta
from decimal import Decimal
from django.core.exceptions import ValidationError, PermissionDenied
from django.test import TestCase
from django.contrib.auth import get_user_model
from apps.propriedades.models import MembroCliente
from apps.usuarios.perfis import permissoes_do_papel
from . import test_models, validators as v
from .permissions import exigir_acesso_sanidade, exigir_acesso_produto
from .models import AplicacaoSanitaria


class SanidadeValidatorsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_models.SanidadeModelsTests.setUpTestData.__func__(cls)
        cls.consulta = get_user_model().objects.create_user(username='consulta_sanidade_validadores', email='consulta_sanidade_validadores@example.com', password='TesteSanidade2026!')
        MembroCliente.objects.create(cliente=cls.cliente, usuario=cls.consulta, papel=MembroCliente.Papel.CONSULTA, tipo_acesso=MembroCliente.TipoAcesso.TOTAL)

    ctx = test_models.SanidadeModelsTests.ctx
    ocorrencia = test_models.SanidadeModelsTests.ocorrencia
    tratamento = test_models.SanidadeModelsTests.tratamento
    aplicacao = test_models.SanidadeModelsTests.aplicacao
    procedimento = test_models.SanidadeModelsTests.procedimento
    agenda = test_models.SanidadeModelsTests.agenda

    def test_ids(self):
        self.assertEqual(v.normalizar_animais_ids(['2',1]), [1,2])

    def test_ids_invalidos(self):
        for ids in ([1,'1'], [True], [], [0], list(range(1,502))):
            with self.subTest(ids=ids), self.assertRaises(ValidationError): v.normalizar_animais_ids(ids)

    def test_data_futura(self):
        with self.assertRaises(ValidationError): v.validar_data_realizada(self.hoje+timedelta(days=1))

    def test_dose(self):
        self.assertEqual(v.validar_dose('1.250'), Decimal('1.250'))

    def test_dose_invalida(self):
        for dose in ('NaN', 'Infinity', 0, '-1', '0.0001', True):
            with self.subTest(dose=dose), self.assertRaises(ValidationError): v.validar_dose(dose)

    def test_animal_macho(self):
        v.validar_animal_operacional(animal=self.macho, propriedade=self.propriedade, responsavel=self.admin)

    def test_animal_externo(self):
        with self.assertRaises(ValidationError): v.validar_animal_operacional(animal=self.animal_externo, propriedade=self.propriedade, responsavel=self.admin)

    def test_produto_externo(self):
        with self.assertRaises(ValidationError): v.validar_produto(produto=self.produto_externo, propriedade=self.propriedade)

    def test_produto_inativo(self):
        self.produto.ativo = False
        with self.assertRaises(ValidationError): v.validar_produto(produto=self.produto, propriedade=self.propriedade)

    def test_lote_sem_vinculo(self):
        with self.assertRaises(ValidationError): v.validar_lote_origem(animal=self.animal, propriedade=self.propriedade, lote=self.lote, data_referencia=self.hoje)

    def test_carencia_desconhecida(self):
        self.assertIsNone(v.calcular_previsao_carencia(self.hoje,None))

    def test_carencia_zero(self):
        self.assertEqual(v.calcular_previsao_carencia(self.hoje,0), self.hoje)

    def test_carencia_invalida(self):
        for dias in (-1, True, 36501, '10'):
            with self.subTest(dias=dias), self.assertRaises(ValidationError): v.validar_carencia(dias)

    def test_carencia_consolidada(self):
        a = self.aplicacao(carencia_abate_dias=3)
        b = self.aplicacao(carencia_abate_dias=8)
        c = self.aplicacao()
        r = v.avaliar_carencia(aplicacoes=[a,b,c], finalidade='abate')
        self.assertEqual(r['previsao'], self.hoje+timedelta(days=8))
        self.assertEqual(r['desconhecidas'],1)
        self.assertEqual(r['situacao'],'restricao')

    def test_carencia_sem_historico(self):
        self.assertEqual(v.avaliar_carencia(aplicacoes=[], finalidade='leite')['situacao'],'indeterminada')

    def test_carencia_ignora_futuro_referencia(self):
        a = self.aplicacao(carencia_leite_dias=0)
        self.assertEqual(v.avaliar_carencia(aplicacoes=[a], finalidade='leite', data_referencia=self.hoje-timedelta(days=1))['total'],0)

    def test_carencia_data_limite(self):
        a = self.aplicacao(data_aplicacao=self.hoje-timedelta(days=1),carencia_abate_dias=1)
        self.assertEqual(v.avaliar_carencia(aplicacoes=[a],finalidade='abate')['situacao'],'restricao')

    def test_aplicacao_duplicada(self):
        a = self.aplicacao()
        a.pk = None
        a._state.adding = True
        with self.assertRaises(ValidationError): v.validar_aplicacao(a)
        a.observacoes = 'Repetição fictícia confirmada'
        v.validar_aplicacao(a, permitir_repeticao=True)

    def test_ocorrencia_resolver(self):
        v.validar_transicao_ocorrencia(ocorrencia=self.ocorrencia(), nova_situacao='resolvida', data_encerramento=self.hoje)

    def test_ocorrencia_tratamento_aberto(self):
        o = self.ocorrencia()
        self.tratamento(ocorrencia=o)
        with self.assertRaises(ValidationError): v.validar_transicao_ocorrencia(ocorrencia=o,nova_situacao='resolvida',data_encerramento=self.hoje)

    def test_cancelamento_justificativa(self):
        with self.assertRaises(ValidationError): v.validar_transicao_tratamento(tratamento=self.tratamento(),nova_situacao='cancelado',data_fim=self.hoje)

    def test_tratamento_agenda_pendente(self):
        t = self.tratamento()
        self.agenda(tratamento=t)
        with self.assertRaises(ValidationError): v.validar_transicao_tratamento(tratamento=t,nova_situacao='concluido',data_fim=self.hoje)

    def test_agenda_realizar(self):
        v.validar_transicao_agendamento(agendamento=self.agenda(produto=self.produto),nova_situacao='realizado',aplicacao=self.aplicacao())

    def test_agenda_sem_realizacao(self):
        with self.assertRaises(ValidationError): v.validar_transicao_agendamento(agendamento=self.agenda(),nova_situacao='realizado')

    def test_agenda_reutilizacao(self):
        a = self.aplicacao()
        self.agenda(situacao='realizado',aplicacao=a)
        with self.assertRaises(ValidationError): v.validar_transicao_agendamento(agendamento=self.agenda(),nova_situacao='realizado',aplicacao=a)

    def test_consulta_leitura(self):
        exigir_acesso_sanidade(usuario=self.consulta,cliente_id=self.cliente.pk,propriedade_id=self.propriedade.pk,permissao='sanidade.view_aplicacaosanitaria')

    def test_consulta_escrita(self):
        with self.assertRaises(PermissionDenied): exigir_acesso_sanidade(usuario=self.consulta,cliente_id=self.cliente.pk,propriedade_id=self.propriedade.pk,permissao='sanidade.add_aplicacaosanitaria')

    def test_propriedade_externa(self):
        with self.assertRaises(PermissionDenied): exigir_acesso_sanidade(usuario=self.admin,cliente_id=self.cliente.pk,propriedade_id=self.propriedade_externa.pk,permissao='sanidade.view_aplicacaosanitaria')

    def test_produto_externo_permissao(self):
        with self.assertRaises(PermissionDenied): exigir_acesso_produto(usuario=self.admin,cliente_id=self.cliente.pk,produto=self.produto_externo,permissao='sanidade.view_produtosanitario')

    def test_perfis_sem_exclusao(self):
        for papel in MembroCliente.Papel.values:
            permissoes = permissoes_do_papel(papel)
            self.assertIn('sanidade.view_produtosanitario', permissoes)
            self.assertFalse(any(p.startswith('sanidade.delete_') for p in permissoes))
            self.assertNotIn('sanidade.change_aplicacaosanitaria', permissoes)
