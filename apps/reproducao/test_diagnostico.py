from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch
from django.test import TestCase
from django.core.exceptions import ValidationError, PermissionDenied
from django.urls import reverse
from . import test_acompanhamento, services
from .acompanhamento_services import registrar_coletivo
from .diagnostico_services import registrar_diagnosticos_coletivos
from .diagnostico_selectors import agenda_diagnosticos, resumo_diagnosticos
from .models import DiagnosticoGestacao


class DiagnosticoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_acompanhamento.AcompanhamentoTests.setUpTestData.__func__(cls)

    def ctx(self):
        return dict(usuario=self.admin, cliente_id=self.cliente.pk, protocolo_id=self.protocolo.pk)

    def preparar(self):
        ctx = self.ctx()
        self.protocolo.data_inicio = self.hoje - timedelta(days=40)
        self.protocolo.save()
        participantes = services.incluir_animais_protocolo(**ctx, animais_ids=[self.femea.pk,self.segunda_femea.pk])
        # Dados sintéticos retroativos para testar a cronologia.
        for p in participantes:
            p.data_inclusao = self.hoje - timedelta(days=40)
            p.save()
        data = self.hoje - timedelta(days=30)
        from .models import EtapaProtocoloIATF
        etapa = services.cadastrar_etapa(**ctx,nome='Manejo',ordem=1,data_prevista=data)
        services.cadastrar_etapa(**ctx,nome='Inseminação',ordem=2,data_prevista=data,tipo=EtapaProtocoloIATF.Tipo.INSEMINACAO)
        services.iniciar_protocolo(**ctx)
        ids = [p.pk for p in participantes]
        registrar_coletivo(**ctx,participantes_ids=ids,operacao='execucao',etapa_id=etapa.pk,data_realizacao=data)
        ins = registrar_coletivo(**ctx,participantes_ids=ids,operacao='inseminacao',data_realizacao=data)
        services.aguardar_diagnostico(**ctx)
        return [i.pk for i in ins]

    def registrar(self, ids, **kwargs):
        dados = dict(self.ctx(),inseminacoes_ids=ids,resultado='positivo',data_diagnostico=self.hoje)
        dados.update(kwargs)
        return registrar_diagnosticos_coletivos(**dados)

    def autenticar(self, usuario):
        self.client.force_login(usuario)
        sessao = self.client.session
        sessao['cliente_ativo_id'] = self.cliente.pk
        sessao.save()

    def test_coletivo(self):
        self.assertEqual(len(self.registrar(self.preparar())),2)

    def test_rollback(self):
        ids = self.preparar()
        original = services.registrar_diagnostico
        def falhar(**kwargs):
            if kwargs['inseminacao_id'] == max(ids):
                raise ValidationError('Falha simulada')
            return original(**kwargs)
        with patch.object(services,'registrar_diagnostico',side_effect=falhar):
            with self.assertRaises(ValidationError): self.registrar(ids)
        self.assertFalse(DiagnosticoGestacao.objects.exists())

    def test_duplicados(self):
        ids = self.preparar()
        with self.assertRaises(ValidationError): self.registrar([ids[0],ids[0]])

    def test_consulta_bloqueada(self):
        ids = self.preparar()
        with self.assertRaises(PermissionDenied): self.registrar(ids,usuario=self.consulta)

    def test_resumo_sem_diagnostico(self):
        self.preparar()
        r = resumo_diagnosticos(**self.ctx())
        self.assertEqual(r['pendentes'],2)
        self.assertIsNone(r['taxa_prenhez'])

    def test_rediagnostico(self):
        ids = self.preparar()
        self.registrar(ids,resultado='inconclusivo',data_diagnostico=self.hoje-timedelta(days=1))
        self.registrar(ids[:1])
        r = resumo_diagnosticos(**self.ctx())
        self.assertEqual(r['positivas'],1)
        self.assertEqual(r['inconclusivas'],1)
        self.assertEqual(r['taxa_prenhez'],Decimal('100.00'))
        self.assertEqual(r['taxa_prenhez_inseminadas'],Decimal('50.00'))
        self.assertEqual(DiagnosticoGestacao.objects.count(),3)

    def test_agenda_hoje(self):
        self.preparar()
        self.assertEqual(agenda_diagnosticos(**self.ctx(),intervalo_dias=30,prazo='hoje').count(),2)

    def test_agenda_atrasadas(self):
        self.preparar()
        self.assertEqual(agenda_diagnosticos(**self.ctx(),intervalo_dias=29,prazo='atrasadas').count(),2)

    def test_agenda_futuras(self):
        self.preparar()
        self.assertEqual(agenda_diagnosticos(**self.ctx(),intervalo_dias=31,prazo='futuras').count(),2)

    def test_conclusao_pendente(self):
        ids = self.preparar()
        self.registrar(ids,resultado='inconclusivo')
        with self.assertRaises(ValidationError): services.concluir_protocolo(**self.ctx())

    def test_painel(self):
        self.preparar()
        self.autenticar(self.consulta)
        r = self.client.get(reverse('reproducao:painel_diagnostico',args=[self.protocolo.pk]))
        self.assertContains(r,'Painel de diagnóstico')
        self.assertEqual(r.context['resumo']['pendentes'],2)

    def test_coletivo_post(self):
        ids = self.preparar()
        self.autenticar(self.admin)
        r = self.client.post(reverse('reproducao:diagnostico_coletivo',args=[self.protocolo.pk]),dict(inseminacoes=ids,data_diagnostico=self.hoje.isoformat(),resultado='negativo',metodo='ultrassonografia',confirmacao='on'))
        self.assertEqual(r.status_code,302)
        self.assertEqual(DiagnosticoGestacao.objects.count(),2)

    def test_individual_post(self):
        ids = self.preparar()
        self.autenticar(self.admin)
        r = self.client.post(reverse('reproducao:diagnostico_individual',args=[self.protocolo.pk,ids[0]]),dict(data_diagnostico=self.hoje.isoformat(),resultado='positivo',metodo='ultrassonografia'))
        self.assertEqual(r.status_code,302)
        self.assertEqual(DiagnosticoGestacao.objects.get().inseminacao_id,ids[0])
