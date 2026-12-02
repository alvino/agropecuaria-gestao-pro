from unittest.mock import patch
from django.core.exceptions import ValidationError, PermissionDenied
from django.test import TestCase
from django.urls import reverse
from . import test_views, services
from .models import AnimalProtocoloIATF, EtapaProtocoloIATF, InseminacaoIATF
from .acompanhamento_services import registrar_coletivo
from .acompanhamento_selectors import resumo_acompanhamento


class AcompanhamentoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_views.ReproducaoViewsTests.setUpTestData.__func__(cls)

    def ctx(self):
        return dict(usuario=self.admin, cliente_id=self.cliente.pk, protocolo_id=self.protocolo.pk)

    def preparar(self):
        ctx = self.ctx()
        participantes = services.incluir_animais_protocolo(**ctx, animais_ids=[self.femea.pk,self.segunda_femea.pk])
        etapa = services.cadastrar_etapa(**ctx, nome='Manejo', ordem=1, data_prevista=self.hoje)
        services.cadastrar_etapa(**ctx, nome='Inseminação', ordem=2, data_prevista=self.hoje, tipo=EtapaProtocoloIATF.Tipo.INSEMINACAO)
        services.iniciar_protocolo(**ctx)
        return [p.pk for p in participantes], etapa.pk

    def executar(self, ids, etapa):
        return registrar_coletivo(**self.ctx(), participantes_ids=ids, etapa_id=etapa, operacao='execucao')

    def test_execucao_coletiva(self):
        ids, etapa = self.preparar()
        self.assertEqual(len(self.executar(ids, etapa)),2)
        self.assertEqual(resumo_acompanhamento(**self.ctx())['realizadas'],2)

    def test_inseminacao_coletiva(self):
        ids, etapa = self.preparar()
        self.executar(ids, etapa)
        self.assertEqual(len(registrar_coletivo(**self.ctx(), participantes_ids=ids, operacao='inseminacao')),2)
        self.assertEqual(InseminacaoIATF.objects.count(),2)

    def test_rollback(self):
        ids, etapa = self.preparar()
        original = services.registrar_execucao_etapa
        def falhar(**kwargs):
            if kwargs['participante_id'] == max(ids):
                raise ValidationError('Falha simulada')
            return original(**kwargs)
        with patch.object(services,'registrar_execucao_etapa',side_effect=falhar):
            with self.assertRaises(ValidationError):
                self.executar(ids, etapa)
        self.assertEqual(resumo_acompanhamento(**self.ctx())['realizadas'],0)

    def test_duplicados(self):
        ids, etapa = self.preparar()
        with self.assertRaises(ValidationError):
            self.executar([ids[0],ids[0]], etapa)

    def test_inseminacao_sem_manejo(self):
        ids, etapa = self.preparar()
        with self.assertRaises(ValidationError):
            registrar_coletivo(**self.ctx(), participantes_ids=ids, operacao='inseminacao')
        self.assertFalse(InseminacaoIATF.objects.exists())

    def test_resumo(self):
        self.preparar()
        r = resumo_acompanhamento(**self.ctx())
        self.assertEqual(r['total'],4)
        self.assertEqual(r['hoje'],4)

    def test_consulta_bloqueada(self):
        ids, etapa = self.preparar()
        ctx = dict(self.ctx(),usuario=self.consulta)
        with self.assertRaises(PermissionDenied):
            registrar_coletivo(**ctx, participantes_ids=ids, etapa_id=etapa, operacao='execucao')

    def autenticar(self, usuario):
        self.client.force_login(usuario)
        sessao = self.client.session
        sessao['cliente_ativo_id'] = self.cliente.pk
        sessao.save()

    def test_painel(self):
        self.preparar()
        self.autenticar(self.admin)
        r = self.client.get(reverse('reproducao:acompanhamento',args=[self.protocolo.pk]))
        self.assertContains(r,'Execução coletiva')
        self.assertEqual(r.context['resumo']['pendentes'],4)

    def test_coletivo_consulta(self):
        self.preparar()
        self.autenticar(self.consulta)
        self.assertEqual(self.client.get(reverse('reproducao:coletivo',args=[self.protocolo.pk,'execucao'])).status_code,403)

    def test_coletivo_post(self):
        ids, etapa = self.preparar()
        self.autenticar(self.admin)
        r = self.client.post(reverse('reproducao:coletivo',args=[self.protocolo.pk,'execucao']),dict(participantes=ids,etapa=etapa,data_realizacao=self.hoje.isoformat(),confirmacao='on'))
        self.assertEqual(r.status_code,302)
        self.assertEqual(resumo_acompanhamento(**self.ctx())['realizadas'],2)

    def test_retirada(self):
        ids, etapa = self.preparar()
        self.autenticar(self.admin)
        r = self.client.post(reverse('reproducao:retirada',args=[self.protocolo.pk,ids[0]]),dict(justificativa='Retirada de teste',confirmacao='on'))
        self.assertEqual(r.status_code,302)
        self.assertEqual(AnimalProtocoloIATF.objects.get(pk=ids[0]).situacao,'excluida')
