from django.test import TestCase, Client
from django.urls import reverse
from . import test_forms
from .models import ProdutoSanitario, AplicacaoSanitaria, AgendamentoSanitario


class SanidadeViewsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_forms.SanidadeFormsTests.setUpTestData.__func__(cls)

    dados_animal = test_forms.SanidadeFormsTests.dados_animal
    dados_aplicacao = test_forms.SanidadeFormsTests.dados_aplicacao
    dados_coletivos = test_forms.SanidadeFormsTests.dados_coletivos
    contexto = test_forms.SanidadeFormsTests.contexto
    aplicar = test_forms.SanidadeFormsTests.aplicar
    ocorrencia = test_forms.SanidadeFormsTests.ocorrencia
    tratamento = test_forms.SanidadeFormsTests.tratamento
    agenda = test_forms.SanidadeFormsTests.agenda
    procedimento = test_forms.SanidadeFormsTests.procedimento

    def autenticar(self, usuario=None):
        self.client.force_login(usuario or self.admin)
        sessao = self.client.session
        sessao['cliente_ativo_id'] = self.cliente.pk
        sessao.save()

    def url(self, nome, pk=None):
        return reverse('sanidade:'+nome, args=[pk] if pk is not None else [])

    def test_01_anonimo(self):
        self.assertEqual(self.client.get(self.url('painel')).status_code,302)

    def test_02_painel(self):
        self.autenticar()
        self.aplicar()
        r=self.client.get(self.url('painel'))
        self.assertContains(r,'painelSanidade')
        self.assertEqual(r.context['resumo']['total_aplicacoes'],1)

    def test_03_listas(self):
        self.autenticar()
        for nome in ('produtos','ocorrencias','tratamentos','aplicacoes','vacinacoes','vermifugacoes','antiparasitarios','procedimentos','agendamentos','carencias'):
            with self.subTest(nome=nome):
                self.assertEqual(self.client.get(self.url(nome)).status_code,200)

    def test_04_consulta_listas(self):
        self.autenticar(self.consulta)
        self.assertEqual(self.client.get(self.url('painel')).status_code,200)
        self.assertNotContains(self.client.get(self.url('produtos')),'Novo registro')

    def test_05_consulta_sem_escrita(self):
        self.autenticar(self.consulta)
        self.assertEqual(self.client.get(self.url('produto_novo')).status_code,403)
        self.assertEqual(self.client.post(self.url('aplicacao_novo'),self.dados_aplicacao()).status_code,403)

    def test_06_produto_externo(self):
        self.autenticar()
        self.assertEqual(self.client.get(self.url('produto_detalhe',self.produto_externo.pk)).status_code,404)
        self.assertEqual(self.client.get(self.url('produto_editar',self.produto_externo.pk)).status_code,404)

    def test_07_criar_produto(self):
        self.autenticar()
        r=self.client.post(self.url('produto_novo'),{'nome':'Teste HTTP','tipo':'outros'})
        self.assertRedirects(r,self.url('produtos'))
        self.assertTrue(ProdutoSanitario.objects.filter(cliente=self.cliente,nome='Teste HTTP').exists())

    def test_08_get_nao_inativa(self):
        self.autenticar()
        self.assertEqual(self.client.get(self.url('produto_inativar',self.produto.pk)).status_code,200)
        self.produto.refresh_from_db()
        self.assertTrue(self.produto.ativo)

    def test_09_post_inativa(self):
        self.autenticar()
        self.assertEqual(self.client.post(self.url('produto_inativar',self.produto.pk),{'confirmacao':True}).status_code,302)
        self.produto.refresh_from_db()
        self.assertFalse(self.produto.ativo)

    def test_10_aplicacao_individual(self):
        self.autenticar()
        r=self.client.post(self.url('aplicacao_novo'),self.dados_aplicacao())
        self.assertEqual(r.status_code,302)
        self.assertEqual(AplicacaoSanitaria.objects.count(),1)

    def test_11_aplicacao_coletiva(self):
        self.autenticar()
        self.assertEqual(self.client.post(self.url('aplicacao_coletiva'),self.dados_coletivos()).status_code,302)
        self.assertEqual(AplicacaoSanitaria.objects.count(),2)

    def test_12_duplicidade(self):
        self.autenticar()
        self.aplicar()
        r=self.client.post(self.url('aplicacao_novo'),self.dados_aplicacao())
        self.assertEqual(r.status_code,200)
        self.assertTrue(r.context['form'].errors)
        self.assertEqual(AplicacaoSanitaria.objects.count(),1)

    def test_13_produto_externo_post(self):
        self.autenticar()
        r=self.client.post(self.url('aplicacao_novo'),self.dados_aplicacao(produto=self.produto_externo.pk))
        self.assertEqual(r.status_code,200)
        self.assertFalse(AplicacaoSanitaria.objects.exists())

    def test_14_vacina_tipo_fixo(self):
        self.autenticar()
        self.aplicar()
        r=self.client.get(self.url('vacinacoes'),{'tipo':'medicamento'})
        self.assertEqual(r.context['pagina'].paginator.count,1)

    def test_15_ocorrencia_encerrar(self):
        self.autenticar()
        o=self.ocorrencia()
        r=self.client.post(self.url('ocorrencia_encerrar',o.pk),{'nova_situacao':'resolvida','data_encerramento':self.hoje.isoformat(),'confirmacao':True})
        self.assertEqual(r.status_code,302)
        o.refresh_from_db()
        self.assertEqual(o.situacao,'resolvida')

    def test_16_tratamento_encerrar(self):
        self.autenticar()
        t=self.tratamento()
        r=self.client.post(self.url('tratamento_encerrar',t.pk),{'nova_situacao':'concluido','data_fim':self.hoje.isoformat(),'confirmacao':True})
        self.assertEqual(r.status_code,302)
        t.refresh_from_db()
        self.assertEqual(t.situacao,'concluido')

    def test_17_agenda_realizar(self):
        self.autenticar()
        g=self.agenda()
        a=self.aplicar()
        r=self.client.post(self.url('agendamento_realizar',g.pk),{'aplicacao':a.pk,'confirmacao':True})
        self.assertEqual(r.status_code,302)
        g.refresh_from_db()
        self.assertEqual(g.aplicacao_id,a.pk)

    def test_18_agenda_cancelar(self):
        self.autenticar()
        g=self.agenda()
        self.assertEqual(self.client.post(self.url('agendamento_cancelar',g.pk),{'justificativa':'Teste','confirmacao':True}).status_code,302)
        g.refresh_from_db()
        self.assertEqual(g.situacao,'cancelado')

    def test_19_carencia(self):
        self.autenticar()
        self.aplicar(carencia_abate_dias=10)
        r=self.client.get(self.url('carencias'))
        self.assertContains(r,'Restrição vigente')
        self.assertContains(r,'Histórico não certificado')

    def test_20_historico_externo(self):
        self.autenticar()
        self.assertEqual(self.client.get(self.url('historico',self.animal_externo.pk)).status_code,404)

    def test_21_historico(self):
        self.autenticar()
        self.aplicar()
        self.assertContains(self.client.get(self.url('historico',self.animal.pk)),self.produto.nome)

    def test_22_filtro_invalido(self):
        self.autenticar()
        self.assertEqual(self.client.get(self.url('aplicacoes'),{'tipo':'invalido'}).status_code,400)

    def test_23_consulta_post_bloqueado(self):
        self.autenticar()
        self.assertEqual(self.client.post(self.url('aplicacoes')).status_code,405)

    def test_24_csrf(self):
        self.autenticar()
        c=Client(enforce_csrf_checks=True)
        c.cookies=self.client.cookies.copy()
        self.assertEqual(c.post(self.url('produto_novo'),{'nome':'Teste','tipo':'outros'}).status_code,403)
        self.assertFalse(ProdutoSanitario.objects.filter(nome='Teste').exists())

    def test_25_detalhes(self):
        self.autenticar()
        for nome,obj in [('produto',self.produto),('ocorrencia',self.ocorrencia()),('tratamento',self.tratamento()),('aplicacao',self.aplicar()),('procedimento',self.procedimento()),('agendamento',self.agenda())]:
            with self.subTest(nome=nome):
                self.assertEqual(self.client.get(self.url(nome+'_detalhe',obj.pk)).status_code,200)
