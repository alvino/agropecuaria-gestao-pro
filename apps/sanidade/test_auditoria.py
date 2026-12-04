import json
from datetime import timedelta
from io import StringIO
from django.core.exceptions import ValidationError
from django.core.management import call_command, CommandError
from django.test import TestCase
from apps.animais.models import Animal
from . import test_services, services
from .auditoria_services import auditar_sanidade
from .models import AplicacaoSanitaria, OcorrenciaSanitaria, TratamentoSanitario, AgendamentoSanitario, ProdutoSanitario


class SanidadeAuditoriaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_services.SanidadeServicesTests.setUpTestData.__func__(cls)

    contexto = test_services.SanidadeServicesTests.contexto
    aplicar = test_services.SanidadeServicesTests.aplicar
    coletivo = test_services.SanidadeServicesTests.coletivo
    ocorrencia = test_services.SanidadeServicesTests.ocorrencia
    tratamento = test_services.SanidadeServicesTests.tratamento
    agenda = test_services.SanidadeServicesTests.agenda
    procedimento = test_services.SanidadeServicesTests.procedimento

    def auditar(self, **kwargs):
        return auditar_sanidade(**dict({'cliente_id':self.cliente.pk}, **kwargs))

    def codigos(self, **kwargs):
        return {i['codigo']:i for i in self.auditar(**kwargs)['achados']}

    def test_01_fluxo_valido(self):
        o = self.ocorrencia()
        t = self.tratamento(ocorrencia_id=o.pk)
        self.aplicar(tratamento_id=t.pk, carencia_abate_dias=5, carencia_leite_dias=0)
        self.procedimento(tratamento_id=t.pk)
        self.agenda(tratamento_id=t.pk)
        self.assertEqual(self.auditar()['erros'], 0)

    def test_02_produto_externo(self):
        a = self.aplicar()
        AplicacaoSanitaria.objects.filter(pk=a.pk).update(produto=self.produto_externo)
        self.assertIn('aplicacaosanitaria_modelo', self.codigos())

    def test_03_ocorrencia_inconsistente(self):
        o = self.ocorrencia()
        OcorrenciaSanitaria.objects.filter(pk=o.pk).update(situacao='resolvida')
        self.assertIn('ocorrenciasanitaria_modelo', self.codigos())

    def test_04_ocorrencia_com_tratamento_aberto(self):
        o = self.ocorrencia()
        self.tratamento(ocorrencia_id=o.pk)
        OcorrenciaSanitaria.objects.filter(pk=o.pk).update(situacao='resolvida',data_encerramento=self.hoje)
        self.assertIn('ocorrencia_tratamento_aberto', self.codigos())

    def test_05_tratamento_com_pendencia(self):
        t = self.tratamento()
        self.agenda(tratamento_id=t.pk)
        TratamentoSanitario.objects.filter(pk=t.pk).update(situacao='concluido',data_fim=self.hoje)
        self.assertIn('tratamento_agenda_pendente', self.codigos())

    def test_06_carencia_desconhecida(self):
        self.aplicar(carencia_abate_dias=None, carencia_leite_dias=0)
        c = self.codigos()
        self.assertIn('carencia_abate_desconhecida', c)
        self.assertNotIn('carencia_leite_desconhecida', c)
        self.assertEqual(self.auditar()['erros'],0)

    def test_07_carencia_invalida(self):
        a = self.aplicar()
        AplicacaoSanitaria.objects.filter(pk=a.pk).update(carencia_abate_dias=36501)
        self.assertGreater(self.auditar()['erros'],0)

    def test_08_duplicidade_justificada_alerta(self):
        self.aplicar()
        self.aplicar(permitir_repeticao=True, observacoes='Repetição fictícia justificada')
        self.assertEqual(self.codigos()['aplicacao_possivel_duplicidade']['nivel'],'alerta')
        self.assertEqual(self.auditar()['erros'],0)

    def test_09_coletivo_valido(self):
        self.coletivo()
        self.assertEqual(self.auditar()['erros'],0)

    def test_10_coletivo_divergente(self):
        a,b = self.coletivo()
        AplicacaoSanitaria.objects.filter(pk=b.pk).update(partida='Outra partida')
        self.assertIn('coletivo_dados_divergentes',self.codigos())

    def test_11_coletivo_animal_repetido(self):
        a,b = self.coletivo()
        AplicacaoSanitaria.objects.filter(pk=b.pk).update(animal_id=a.animal_id)
        self.assertIn('coletivo_animal_repetido',self.codigos())

    def test_12_inativos_historico_valido(self):
        self.aplicar()
        Animal.objects.filter(pk=self.animal.pk).update(situacao=Animal.Situacao.VENDIDO)
        ProdutoSanitario.objects.filter(pk=self.produto.pk).update(ativo=False)
        self.assertEqual(self.auditar()['erros'],0)

    def test_13_filtro_externo(self):
        self.aplicar()
        self.assertEqual(auditar_sanidade(cliente_id=self.externo.pk)['totais']['aplicacaosanitaria'],0)
        with self.assertRaises(ValidationError):
            self.auditar(propriedade_id=self.propriedade_externa.pk)

    def test_14_agenda_atrasada(self):
        g = self.agenda()
        AgendamentoSanitario.objects.filter(pk=g.pk).update(data_prevista=self.hoje-timedelta(days=1))
        self.assertEqual(self.codigos()['agenda_atrasada']['nivel'],'alerta')

    def test_15_json_somente_leitura(self):
        a = self.aplicar()
        antes = AplicacaoSanitaria.objects.get(pk=a.pk).atualizado_em
        saida = StringIO()
        call_command('auditar_sanidade', cliente_id=self.cliente.pk, json=True, stdout=saida)
        self.assertEqual(json.loads(saida.getvalue())['erros'],0)
        a.refresh_from_db()
        self.assertEqual(a.atualizado_em,antes)
        self.assertEqual(AplicacaoSanitaria.objects.count(),1)

    def test_16_estrito(self):
        a = self.aplicar()
        AplicacaoSanitaria.objects.filter(pk=a.pk).update(produto=self.produto_externo)
        with self.assertRaises(CommandError):
            call_command('auditar_sanidade', estrito=True, stdout=StringIO())

    def test_17_limite_exemplos(self):
        self.coletivo()
        c = self.codigos(limite=1)['carencia_abate_desconhecida']
        self.assertEqual(c['total'],2)
        self.assertEqual(len(c['exemplos']),1)

    def test_18_finalidade_incompativel(self):
        a = self.aplicar()
        AplicacaoSanitaria.objects.filter(pk=a.pk).update(finalidade='carrapatos')
        self.assertIn('aplicacaosanitaria_modelo',self.codigos())
