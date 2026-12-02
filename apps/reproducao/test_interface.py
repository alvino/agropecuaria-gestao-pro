from django.test import TestCase
from django.urls import reverse
from django.contrib.staticfiles import finders
from . import test_views
from .models import ProtocoloIATF
from apps.lotes.services import adicionar_animal_lote


class ReproducaoInterfaceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_views.ReproducaoViewsTests.setUpTestData.__func__(cls)

    def autenticar(self, usuario=None):
        self.client.force_login(usuario or self.admin)
        sessao = self.client.session
        sessao['cliente_ativo_id'] = self.cliente.pk
        sessao.save()

    def get(self, nome, detalhe=True, **dados):
        kwargs = {'pk': self.protocolo.pk} if detalhe else {}
        return self.client.get(reverse('reproducao:' + nome, kwargs=kwargs), dados)

    def test_01_painel(self):
        self.autenticar()
        r = self.get('painel', False)
        self.assertContains(r, 'modulo-reproducao')
        self.assertContains(r, 'Novo protocolo')

    def test_02_css(self):
        self.assertTrue(finders.find('css/reproducao.css'))

    def test_03_js(self):
        self.assertTrue(finders.find('js/reproducao.js'))

    def test_04_detalhe(self):
        self.autenticar()
        self.assertContains(self.get('detalhe'), 'Dados do protocolo')

    def test_05_consulta_sem_acoes(self):
        self.autenticar(self.consulta)
        r = self.get('detalhe')
        self.assertNotContains(r, reverse('reproducao:iniciar', args=[self.protocolo.pk]))
        self.assertNotContains(r, reverse('reproducao:excluir', args=[self.protocolo.pk]))

    def test_06_formulario(self):
        self.autenticar()
        self.assertContains(self.get('novo', False), 'id="iatf-form"')

    def test_07_csrf(self):
        self.autenticar()
        self.assertContains(self.get('novo', False), 'name="csrfmiddlewaretoken"')

    def test_08_selecao_lote(self):
        self.autenticar()
        adicionar_animal_lote(animal_id=self.femea.pk, lote_id=self.lote.pk, responsavel=self.admin)
        r = self.get('selecao_lote', lote=self.lote.pk)
        self.assertContains(r, 'data-iatf-contador')
        self.assertContains(r, 'name="animais"')

    def test_09_selecao_individual(self):
        self.autenticar()
        self.assertContains(self.get('selecao_individual'), 'Pesquisar')

    def test_10_cronograma(self):
        self.autenticar()
        self.assertContains(self.get('cronograma'), 'Nova etapa')

    def test_11_historico(self):
        self.autenticar()
        self.assertContains(self.get('historico', False), 'Histórico IATF')

    def test_12_erro_formulario(self):
        self.autenticar()
        r = self.client.post(reverse('reproducao:novo'), {})
        self.assertContains(r, 'iatf-invalido')
        self.assertTrue(r.context['form'].errors)
