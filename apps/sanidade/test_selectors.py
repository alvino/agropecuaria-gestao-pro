from datetime import timedelta
from unittest.mock import patch
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
from django.test import TestCase
from apps.animais.models import Animal
from apps.lotes.services import adicionar_animal_lote
from . import test_services, selectors as s
from .models import ProdutoSanitario, AplicacaoSanitaria, AgendamentoSanitario


class SanidadeSelectorsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_services.SanidadeServicesTests.setUpTestData.__func__(cls)

    contexto = test_services.SanidadeServicesTests.contexto
    cliente_ctx = test_services.SanidadeServicesTests.cliente_ctx
    aplicar = test_services.SanidadeServicesTests.aplicar
    coletivo = test_services.SanidadeServicesTests.coletivo
    ocorrencia = test_services.SanidadeServicesTests.ocorrencia
    tratamento = test_services.SanidadeServicesTests.tratamento
    agenda = test_services.SanidadeServicesTests.agenda
    procedimento = test_services.SanidadeServicesTests.procedimento

    def ctx(self, **extras):
        return dict(dict(usuario=self.admin, cliente_id=self.cliente.pk), **extras)

    def test_01_produtos_cliente(self):
        self.assertEqual(list(s.produtos_autorizados(**self.ctx())), [self.produto])

    def test_02_produto_externo_404(self):
        with self.assertRaises(Http404):
            s.obter_produto(**self.ctx(), produto_id=self.produto_externo.pk)

    def test_03_produtos_ativos_padrao(self):
        ProdutoSanitario.objects.filter(pk=self.produto.pk).update(ativo=False)
        self.assertFalse(s.listar_produtos(**self.ctx()).exists())
        self.assertEqual(s.listar_produtos(**self.ctx(), filtros={'situacao':'inativos'}).count(),1)

    def test_04_busca_produtos(self):
        self.assertEqual(s.listar_produtos(**self.ctx(), filtros={'busca':'fictícia'}).count(),1)

    def test_05_tipo_produto(self):
        self.assertFalse(s.listar_produtos(**self.ctx(), filtros={'tipo':'medicamento'}).exists())

    def test_06_animais_autorizados(self):
        self.assertEqual(set(s.listar_animais_disponiveis(**self.ctx()).values_list('pk',flat=True)), {self.animal.pk,self.macho.pk})

    def test_07_animais_inativos(self):
        Animal.objects.filter(pk=self.macho.pk).update(situacao=Animal.Situacao.VENDIDO)
        self.assertEqual(s.listar_animais_disponiveis(**self.ctx()).count(),1)

    def test_08_busca_animal(self):
        self.assertEqual(list(s.listar_animais_disponiveis(**self.ctx(),busca='SAN002')), [self.macho])

    def test_09_lote_sem_movimento(self):
        self.assertFalse(s.listar_animais_por_lote(**self.ctx(),lote_id=self.lote.pk).exists())

    def test_10_lote_externo(self):
        with self.assertRaises(Http404):
            s.listar_animais_por_lote(**self.ctx(),lote_id=self.lote_externo.pk)

    def test_11_lote_com_movimento(self):
        adicionar_animal_lote(animal_id=self.animal.pk,lote_id=self.lote.pk,responsavel=self.admin,data_entrada=self.hoje)
        self.assertEqual(list(s.listar_animais_por_lote(**self.ctx(),lote_id=self.lote.pk)),[self.animal])

    def test_12_ocorrencias(self):
        o = self.ocorrencia()
        self.assertEqual(list(s.listar_ocorrencias(**self.ctx(),filtros={'situacao':'aberta'})),[o])

    def test_13_tratamentos(self):
        t = self.tratamento()
        self.assertEqual(list(s.listar_tratamentos(**self.ctx(),filtros={'situacao':'em_andamento'})),[t])

    def test_14_aplicacoes(self):
        a = self.aplicar()
        self.assertEqual(list(s.listar_aplicacoes(**self.ctx(),filtros={'produto':self.produto.pk})),[a])

    def test_15_historico_inativo_preservado(self):
        a = self.aplicar()
        Animal.objects.filter(pk=self.animal.pk).update(situacao=Animal.Situacao.VENDIDO)
        ProdutoSanitario.objects.filter(pk=self.produto.pk).update(ativo=False)
        self.assertEqual(list(s.listar_aplicacoes(**self.ctx())),[a])

    def test_16_vacinacoes(self):
        a = self.aplicar()
        self.assertEqual(list(s.listar_vacinacoes(**self.ctx())),[a])
        self.assertFalse(s.listar_vermifugacoes(**self.ctx()).exists())
        self.assertFalse(s.listar_antiparasitarios(**self.ctx()).exists())

    def test_17_periodo_inclusivo(self):
        a = self.aplicar()
        self.assertEqual(list(s.listar_aplicacoes(**self.ctx(),filtros={'data_inicio':self.hoje,'data_fim':self.hoje})),[a])

    def test_18_periodo_invalido(self):
        with self.assertRaises(ValidationError):
            s.listar_aplicacoes(**self.ctx(),filtros={'data_inicio':self.hoje,'data_fim':self.hoje-timedelta(days=1)})

    def test_19_uuid_coletivo(self):
        a = self.coletivo()
        self.assertEqual(s.listar_aplicacoes(**self.ctx(),filtros={'operacao_coletiva':str(a[0].operacao_coletiva)}).count(),2)

    def test_20_procedimentos(self):
        p = self.procedimento()
        self.assertEqual(list(s.listar_procedimentos(**self.ctx(),filtros={'tipo':'exame'})),[p])

    def test_21_agenda_futura(self):
        g = self.agenda()
        self.assertEqual(list(s.listar_agendamentos(**self.ctx(),filtros={'prazo':'futuros'})),[g])

    def test_22_agenda_atrasada(self):
        g = self.agenda()
        AgendamentoSanitario.objects.filter(pk=g.pk).update(data_prevista=self.hoje-timedelta(days=1))
        self.assertEqual(list(s.listar_agendamentos(**self.ctx(),filtros={'prazo':'atrasados'})),[g])

    def test_23_historico_individual(self):
        a = self.aplicar()
        self.coletivo(partida='Outra partida')
        r = s.obter_historico_sanitario(**self.ctx(),animal_id=self.animal.pk)
        self.assertEqual(r['aplicacoes'].count(),2)
        self.assertIn(a,list(r['aplicacoes']))

    def test_24_animal_externo_404(self):
        with self.assertRaises(Http404):
            s.obter_historico_sanitario(**self.ctx(),animal_id=self.animal_externo.pk)

    def test_25_carencia_restricao(self):
        self.aplicar(carencia_abate_dias=10)
        r = s.listar_carencias(**self.ctx(),filtros={'animal':self.animal.pk})[0]
        self.assertEqual(r['situacao'],'restricao')
        self.assertFalse(r['historico_completo'])
        self.assertEqual(r['previsao'],self.hoje+timedelta(days=10))

    def test_26_carencia_sem_historico(self):
        r = s.listar_carencias(**self.ctx())
        self.assertEqual(len(r),2)
        self.assertTrue(all(a['situacao']=='indeterminada' for a in r))

    def test_27_carencia_zero(self):
        self.aplicar(carencia_abate_dias=0)
        r = s.listar_carencias(**self.ctx(),filtros={'animal':self.animal.pk})[0]
        self.assertEqual(r['situacao'],'sem_restricao_registrada')
        self.assertFalse(r['historico_completo'])

    def test_28_resumo_sem_duplicar_animais(self):
        self.coletivo()
        self.aplicar(partida='Outra partida')
        r = s.obter_resumo_sanidade(**self.ctx())
        self.assertEqual(r['vacinacoes'],3)
        self.assertEqual(r['animais_atendidos'],2)

    def test_29_consulta_autorizada(self):
        self.aplicar()
        self.assertEqual(s.listar_aplicacoes(**self.ctx(usuario=self.consulta)).count(),1)

    def test_30_sem_permissao(self):
        with patch('apps.sanidade.selectors.possui_permissao',return_value=False):
            with self.assertRaises(PermissionDenied):
                s.listar_aplicacoes(**self.ctx())

    def test_31_propriedade_externa(self):
        self.aplicar()
        self.assertFalse(s.listar_aplicacoes(**self.ctx(propriedade_id=self.propriedade_externa.pk)).exists())

    def test_32_filtro_invalido(self):
        with self.assertRaises(ValidationError):
            s.listar_aplicacoes(**self.ctx(),filtros={'tipo':'campanha'})

    def test_33_carencia_data_referencia(self):
        self.aplicar(carencia_abate_dias=10)
        r = s.listar_carencias(**self.ctx(),data_referencia=self.hoje-timedelta(days=1),filtros={'animal':self.animal.pk})[0]
        self.assertEqual(r['total'],0)
        self.assertEqual(r['situacao'],'indeterminada')

    def test_34_cliente_externo_negado(self):
        with self.assertRaises(PermissionDenied):
            s.listar_produtos(**self.ctx(cliente_id=self.externo.pk))
