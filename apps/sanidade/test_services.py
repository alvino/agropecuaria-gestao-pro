from datetime import timedelta
from unittest.mock import patch
from django.core.exceptions import ValidationError, PermissionDenied
from django.test import TestCase
from . import test_validators, services as s
from .models import AplicacaoSanitaria, AgendamentoSanitario, ProdutoSanitario


class SanidadeServicesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_validators.SanidadeValidatorsTests.setUpTestData.__func__(cls)

    def contexto(self, **extras):
        return dict(dict(usuario=self.admin, cliente_id=self.cliente.pk,
                         propriedade_id=self.propriedade.pk, animal_id=self.animal.pk), **extras)

    def cliente_ctx(self, **extras):
        return dict(dict(usuario=self.admin, cliente_id=self.cliente.pk), **extras)

    def aplicar(self, **extras):
        return s.registrar_aplicacao(**self.contexto(**dict(dict(produto_id=self.produto.pk, dose='1.000', unidade='unidade teste', via='outra'), **extras)))

    def coletivo(self, **extras):
        ctx = self.contexto()
        ctx.pop('animal_id')
        return s.registrar_aplicacoes_coletivas(**dict(dict(ctx, animais_ids=[self.animal.pk,self.macho.pk], produto_id=self.produto.pk,dose='1.000',unidade='unidade teste',via='outra'), **extras))

    def ocorrencia(self):
        return s.registrar_ocorrencia(**self.contexto(),descricao='Ocorrência fictícia')

    def tratamento(self, **extras):
        return s.iniciar_tratamento(**self.contexto(),nome='Tratamento fictício',**extras)

    def agenda(self, **extras):
        return s.criar_agendamento(**self.contexto(),titulo='Retorno fictício',data_prevista=self.hoje+timedelta(days=2),**extras)

    def procedimento(self, **extras):
        return s.registrar_procedimento(**self.contexto(),tipo='exame',descricao='Exame fictício',**extras)

    def test_cadastrar_produto(self):
        self.assertEqual(s.cadastrar_produto(**self.cliente_ctx(),nome='Produto fictício',tipo='outros').cliente_id,self.cliente.pk)

    def test_editar_produto(self):
        p = s.editar_produto(**self.cliente_ctx(),produto_id=self.produto.pk,nome='Novo nome',tipo='vacina')
        self.assertEqual(p.nome,'Novo nome')

    def test_tipo_historico_protegido(self):
        self.aplicar()
        with self.assertRaises(ValidationError):
            s.editar_produto(**self.cliente_ctx(),produto_id=self.produto.pk,nome='Produto',tipo='outros')

    def test_inativar_reativar(self):
        self.assertFalse(s.inativar_produto(**self.cliente_ctx(),produto_id=self.produto.pk).ativo)
        self.assertTrue(s.reativar_produto(**self.cliente_ctx(),produto_id=self.produto.pk).ativo)

    def test_produto_externo(self):
        with self.assertRaises(ValidationError):
            s.inativar_produto(**self.cliente_ctx(),produto_id=self.produto_externo.pk)

    def test_ocorrencia(self):
        self.assertEqual(self.ocorrencia().situacao,'aberta')

    def test_resolver_ocorrencia(self):
        o = self.ocorrencia()
        self.assertEqual(s.encerrar_ocorrencia(**self.contexto(),ocorrencia_id=o.pk).situacao,'resolvida')

    def test_cancelar_ocorrencia(self):
        o = self.ocorrencia()
        o = s.encerrar_ocorrencia(**self.contexto(),ocorrencia_id=o.pk,nova_situacao='cancelada',justificativa='Motivo fictício')
        self.assertIn('Motivo fictício',o.observacoes)

    def test_ocorrencia_tratamento_aberto(self):
        o = self.ocorrencia()
        self.tratamento(ocorrencia_id=o.pk)
        with self.assertRaises(ValidationError):
            s.encerrar_ocorrencia(**self.contexto(),ocorrencia_id=o.pk)

    def test_tratamento_ocorrencia_encerrada(self):
        o = self.ocorrencia()
        s.encerrar_ocorrencia(**self.contexto(),ocorrencia_id=o.pk)
        with self.assertRaises(ValidationError): self.tratamento(ocorrencia_id=o.pk)

    def test_concluir_tratamento(self):
        t = self.tratamento()
        self.assertEqual(s.encerrar_tratamento(**self.contexto(),tratamento_id=t.pk).situacao,'concluido')

    def test_tratamento_agenda_pendente(self):
        t = self.tratamento()
        self.agenda(tratamento_id=t.pk)
        with self.assertRaises(ValidationError): s.encerrar_tratamento(**self.contexto(),tratamento_id=t.pk)

    def test_aplicacao(self):
        a = self.aplicar(carencia_abate_dias=0)
        self.assertEqual(a.responsavel_id,self.admin.pk)
        self.assertEqual(a.carencia_abate_dias,0)
        self.assertIsNone(a.carencia_leite_dias)
        self.assertIsNone(a.operacao_coletiva)

    def test_duplicada(self):
        self.aplicar()
        with self.assertRaises(ValidationError): self.aplicar()
        self.assertEqual(AplicacaoSanitaria.objects.count(),1)

    def test_repeticao_justificada(self):
        self.aplicar()
        self.aplicar(permitir_repeticao=True,observacoes='Repetição fictícia confirmada')
        self.assertEqual(AplicacaoSanitaria.objects.count(),2)

    def test_repeticao_sem_justificativa(self):
        self.aplicar()
        with self.assertRaises(ValidationError): self.aplicar(permitir_repeticao=True)

    def test_aplicacao_produto_inativo(self):
        s.inativar_produto(**self.cliente_ctx(),produto_id=self.produto.pk)
        with self.assertRaises(ValidationError): self.aplicar()

    def test_aplicacao_tratamento_encerrado(self):
        t = self.tratamento()
        s.encerrar_tratamento(**self.contexto(),tratamento_id=t.pk)
        with self.assertRaises(ValidationError): self.aplicar(tratamento_id=t.pk)

    def test_coletivo(self):
        registros = self.coletivo()
        self.assertEqual(len(registros),2)
        self.assertIsNotNone(registros[0].operacao_coletiva)
        self.assertEqual(registros[0].operacao_coletiva,registros[1].operacao_coletiva)

    def test_coletivo_rollback(self):
        original = s.v.validar_aplicacao
        def falhar(obj, **kwargs):
            if obj.animal_id == max(self.animal.pk,self.macho.pk):
                raise ValidationError('Falha simulada')
            return original(obj,**kwargs)
        with patch.object(s.v,'validar_aplicacao',side_effect=falhar):
            with self.assertRaises(ValidationError): self.coletivo()
        self.assertFalse(AplicacaoSanitaria.objects.exists())

    def test_coletivo_duplicados(self):
        with self.assertRaises(ValidationError): self.coletivo(animais_ids=[self.animal.pk,self.animal.pk])

    def test_coletivo_externo(self):
        with self.assertRaises(ValidationError): self.coletivo(animais_ids=[self.animal.pk,self.animal_externo.pk])
        self.assertFalse(AplicacaoSanitaria.objects.exists())

    def test_procedimento(self):
        self.assertIsNotNone(self.procedimento().pk)

    def test_agendar(self):
        self.assertEqual(self.agenda().situacao,'pendente')

    def test_reagendar(self):
        a = self.agenda()
        data = self.hoje+timedelta(days=3)
        a = s.reagendar(**self.contexto(),agendamento_id=a.pk,data_prevista=data,justificativa='Ajuste fictício')
        self.assertEqual(a.data_prevista,data)
        self.assertIn('Ajuste fictício',a.observacoes)

    def test_realizar_agenda(self):
        a = self.agenda(produto_id=self.produto.pk)
        r = s.realizar_agendamento(**self.contexto(),agendamento_id=a.pk,aplicacao_id=self.aplicar().pk)
        self.assertEqual(r.situacao,'realizado')

    def test_realizacao_reutilizada(self):
        a,b = self.agenda(),self.agenda()
        p = self.procedimento()
        s.realizar_agendamento(**self.contexto(),agendamento_id=a.pk,procedimento_id=p.pk)
        with self.assertRaises(ValidationError): s.realizar_agendamento(**self.contexto(),agendamento_id=b.pk,procedimento_id=p.pk)
        b.refresh_from_db()
        self.assertEqual(b.situacao,'pendente')

    def test_cancelar_agenda(self):
        a = self.agenda()
        self.assertEqual(s.cancelar_agendamento(**self.contexto(),agendamento_id=a.pk,justificativa='Motivo fictício').situacao,'cancelado')

    def test_consulta_bloqueada(self):
        with self.assertRaises(PermissionDenied): self.aplicar(usuario=self.consulta)

    def test_contexto_ativo_bloqueado(self):
        with self.assertRaises(PermissionDenied): self.aplicar(propriedade_ativa_id=self.propriedade_externa.pk)

    def test_cliente_externo_bloqueado(self):
        with self.assertRaises(PermissionDenied): self.aplicar(cliente_id=self.externo.pk)

    def test_animal_externo_bloqueado(self):
        with self.assertRaises(ValidationError): self.aplicar(animal_id=self.animal_externo.pk)
