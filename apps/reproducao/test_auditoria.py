from datetime import timedelta
from io import StringIO
import json
from django.core.management import call_command, CommandError
from django.test import TestCase
from . import test_indicadores, services
from .auditoria_services import auditar_iatf
from .models import ProtocoloIATF, AnimalProtocoloIATF, DiagnosticoGestacao, ExecucaoEtapaIATF


class AuditoriaIATFTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_indicadores.IndicadoresIATFTests.setUpTestData.__func__(cls)

    ctx = test_indicadores.IndicadoresIATFTests.ctx
    preparar = test_indicadores.IndicadoresIATFTests.preparar
    registrar = test_indicadores.IndicadoresIATFTests.registrar

    def codigos(self, **kwargs):
        return {r['codigo'] for r in auditar_iatf(**kwargs)['achados']}

    def test_planejamento_valido(self):
        self.assertEqual(auditar_iatf()['erros'], 0)

    def test_fluxo_valido(self):
        ids = self.preparar()
        self.registrar(ids)
        services.concluir_protocolo(**self.ctx())
        self.assertEqual(auditar_iatf()['erros'], 0)

    def test_pendencias_normais(self):
        self.preparar()
        self.assertEqual(auditar_iatf()['erros'], 0)

    def test_concluido_sem_data(self):
        ProtocoloIATF.objects.filter(pk=self.protocolo.pk).update(situacao='concluido')
        self.assertIn('P03', self.codigos())

    def test_situacao_invalida(self):
        ProtocoloIATF.objects.filter(pk=self.protocolo.pk).update(situacao='invalida')
        self.assertIn('P01', self.codigos())

    def test_lote_externo(self):
        ProtocoloIATF.objects.filter(pk=self.protocolo.pk).update(lote_referencia=self.lote_externo)
        self.assertIn('P05', self.codigos())

    def test_participante_sem_inseminacao(self):
        p = services.incluir_animais_protocolo(**self.ctx(), animais_ids=[self.femea.pk])[0]
        AnimalProtocoloIATF.objects.filter(pk=p.pk).update(situacao='inseminada')
        self.assertIn('A09', self.codigos())

    def test_execucao_sem_data(self):
        self.preparar()
        ExecucaoEtapaIATF.objects.filter(participante__protocolo=self.protocolo).update(data_realizacao=None)
        self.assertIn('X03', self.codigos())
        self.assertIn('I02', self.codigos())

    def test_diagnostico_anterior(self):
        ids = self.preparar()
        self.registrar(ids)
        DiagnosticoGestacao.objects.filter(inseminacao_id=ids[0]).update(data_diagnostico=self.hoje-timedelta(days=60))
        self.assertIn('D01', self.codigos())

    def test_conclusao_sem_diagnostico(self):
        self.preparar()
        ProtocoloIATF.objects.filter(pk=self.protocolo.pk).update(situacao='concluido', data_encerramento=self.hoje)
        self.assertIn('D04', self.codigos())

    def test_escopo_cliente(self):
        ProtocoloIATF.objects.filter(pk=self.protocolo.pk).update(situacao='invalida')
        self.assertNotIn('P01', self.codigos(cliente_id=self.cliente_externo.pk))

    def test_comando_json(self):
        saida = StringIO()
        call_command('auditar_iatf', '--json', stdout=saida)
        self.assertEqual(json.loads(saida.getvalue())['erros'], 0)

    def test_comando_estrito(self):
        ProtocoloIATF.objects.filter(pk=self.protocolo.pk).update(situacao='invalida')
        with self.assertRaises(CommandError):
            call_command('auditar_iatf', '--estrito', stdout=StringIO())
        self.protocolo.refresh_from_db()
        self.assertEqual(self.protocolo.situacao, 'invalida')
