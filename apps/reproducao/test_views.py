from django.test import TestCase, Client
from django.urls import reverse
from . import test_forms
from .models import ProtocoloIATF


class ReproducaoViewsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_forms.ReproducaoFormsTests.setUpTestData.__func__(cls)
        cls.externo = ProtocoloIATF.objects.create(propriedade=cls.propriedade_externa,
            nome='Protocolo externo', responsavel=cls.admin)

    def autenticar(self, usuario=None):
        self.client.force_login(usuario or self.admin)
        sessao = self.client.session
        sessao['cliente_ativo_id'] = self.cliente.pk
        sessao.save()

    def url(self, nome, detalhe=True, **kwargs):
        if detalhe:
            kwargs.setdefault('pk', self.protocolo.pk)
        return reverse('reproducao:' + nome, kwargs=kwargs)

    def test_01_login(self):
        self.assertEqual(self.client.get(self.url('painel', False)).status_code, 302)

    def test_02_painel(self):
        self.autenticar()
        r = self.client.get(self.url('painel', False))
        self.assertContains(r, self.protocolo.nome)
        self.assertNotContains(r, self.externo.nome)

    def test_03_detalhe(self):
        self.autenticar()
        self.assertContains(self.client.get(self.url('detalhe')), self.protocolo.nome)

    def test_04_externo(self):
        self.autenticar()
        self.assertEqual(self.client.get(self.url('detalhe', pk=self.externo.pk)).status_code, 404)

    def test_05_consulta(self):
        self.autenticar(self.consulta)
        self.assertEqual(self.client.get(self.url('painel', False)).status_code, 200)

    def test_06_consulta_nao_cadastra(self):
        self.autenticar(self.consulta)
        self.assertEqual(self.client.get(self.url('novo', False)).status_code, 403)

    def test_07_cadastro_get(self):
        self.autenticar()
        self.assertEqual(self.client.get(self.url('novo', False)).status_code, 200)

    def test_08_cadastro_post(self):
        self.autenticar()
        r = self.client.post(self.url('novo', False), dict(propriedade=self.propriedade.pk, nome='IATF HTTP', data_inicio=self.hoje.isoformat()))
        self.assertEqual(r.status_code, 302)
        self.assertTrue(ProtocoloIATF.objects.filter(nome='IATF HTTP', responsavel=self.admin).exists())

    def test_09_cadastro_invalido(self):
        self.autenticar()
        self.assertEqual(self.client.post(self.url('novo', False), {}).status_code, 200)

    def test_10_editar(self):
        self.autenticar()
        self.assertEqual(self.client.get(self.url('editar')).status_code, 200)

    def test_11_participantes(self):
        self.autenticar()
        self.assertEqual(self.client.get(self.url('participantes')).status_code, 200)

    def test_12_individual(self):
        self.autenticar()
        r = self.client.post(self.url('selecao_individual'), dict(animal=self.femea.pk, confirmacao='on'))
        self.assertEqual(r.status_code, 302)
        self.assertTrue(self.protocolo.participantes.filter(animal=self.femea).exists())

    def test_13_animal_externo(self):
        self.autenticar()
        r = self.client.post(self.url('selecao_individual'), dict(animal=self.femea_externa.pk, confirmacao='on'))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(self.protocolo.participantes.exists())

    def test_14_lote_get(self):
        self.autenticar()
        self.assertEqual(self.client.get(self.url('selecao_lote'), {'lote':self.lote.pk}).status_code, 200)

    def test_15_cronograma(self):
        self.autenticar()
        self.assertEqual(self.client.get(self.url('cronograma')).status_code, 200)

    def test_16_iniciar_get_bloqueado(self):
        self.autenticar()
        self.assertEqual(self.client.get(self.url('iniciar')).status_code, 405)

    def test_17_concluir_get_bloqueado(self):
        self.autenticar()
        self.assertEqual(self.client.get(self.url('concluir')).status_code, 405)

    def test_18_csrf(self):
        self.autenticar()
        cliente = Client(enforce_csrf_checks=True)
        cliente.cookies.update(self.client.cookies)
        self.assertEqual(cliente.post(self.url('iniciar')).status_code, 403)

    def test_19_cancelamento_consulta(self):
        self.autenticar(self.consulta)
        self.assertEqual(self.client.post(self.url('cancelar'), {'justificativa':'Teste','confirmacao':'on'}).status_code, 403)

    def test_20_exclusao_get_nao_exclui(self):
        self.autenticar()
        self.assertEqual(self.client.get(self.url('excluir')).status_code, 200)
        self.assertTrue(ProtocoloIATF.objects.filter(pk=self.protocolo.pk).exists())

    def test_21_exclusao_confirmada(self):
        self.autenticar()
        self.assertEqual(self.client.post(self.url('excluir'), {'confirmacao':'on'}).status_code, 302)
        self.assertFalse(ProtocoloIATF.objects.filter(pk=self.protocolo.pk).exists())

    def test_22_historico(self):
        self.autenticar()
        self.assertNotContains(self.client.get(self.url('historico', False)), self.protocolo.nome)

    def test_23_acompanhamento(self):
        self.autenticar()
        self.assertEqual(self.client.get(self.url('acompanhamento')).status_code, 200)

    def test_24_diagnosticos(self):
        self.autenticar()
        self.assertEqual(self.client.get(self.url('diagnosticos')).status_code, 200)

    def test_25_iniciar_sem_participantes(self):
        self.autenticar()
        self.assertEqual(self.client.post(self.url('iniciar')).status_code, 302)
        self.protocolo.refresh_from_db()
        self.assertEqual(self.protocolo.situacao, ProtocoloIATF.Situacao.PLANEJADO)
