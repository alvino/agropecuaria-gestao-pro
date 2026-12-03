from datetime import timedelta
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from apps.lotes.services import adicionar_animal_lote
from . import test_views, services, selectors
from .models import AplicacaoSanitaria, ProdutoSanitario


class VacinacaoParasitasTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_views.SanidadeViewsTests.setUpTestData.__func__(cls)
        cls.vermifugo = ProdutoSanitario.objects.create(cliente=cls.cliente, nome='Vermífugo fictício', tipo='vermifugo')
        cls.antiparasitario = ProdutoSanitario.objects.create(cliente=cls.cliente, nome='Antiparasitário fictício', tipo='antiparasitario')

    autenticar = test_views.SanidadeViewsTests.autenticar
    url = test_views.SanidadeViewsTests.url
    contexto = test_views.SanidadeViewsTests.contexto
    dados_animal = test_views.SanidadeViewsTests.dados_animal
    dados_aplicacao = test_views.SanidadeViewsTests.dados_aplicacao
    dados_coletivos = test_views.SanidadeViewsTests.dados_coletivos
    aplicar = test_views.SanidadeViewsTests.aplicar

    def ctx(self):
        return dict(usuario=self.admin, cliente_id=self.cliente.pk, propriedade_id=self.propriedade.pk)

    def test_01_finalidade_individual(self):
        self.autenticar()
        r = self.client.post(self.url('parasitas_novo'), self.dados_aplicacao(produto=self.vermifugo.pk, finalidade='vermifugacao'))
        self.assertRedirects(r, self.url('parasitas'))
        self.assertEqual(AplicacaoSanitaria.objects.get().finalidade, 'vermifugacao')

    def test_02_finalidade_obrigatoria_unificada(self):
        self.autenticar()
        r = self.client.post(self.url('parasitas_novo'), self.dados_aplicacao(produto=self.vermifugo.pk))
        self.assertEqual(r.status_code, 200)
        self.assertIn('finalidade', r.context['form'].errors)
        self.assertFalse(AplicacaoSanitaria.objects.exists())

    def test_03_vacina_bloqueada_em_parasitas(self):
        self.autenticar()
        r = self.client.post(self.url('parasitas_novo'), self.dados_aplicacao(finalidade='vermifugacao'))
        self.assertEqual(r.status_code, 200)
        self.assertIn('produto', r.context['form'].errors)

    def test_04_finalidade_coletiva(self):
        self.autenticar()
        r = self.client.post(self.url('parasitas_coletivo'), self.dados_coletivos(produto=self.antiparasitario.pk, finalidade='carrapatos'))
        self.assertRedirects(r, self.url('parasitas'))
        qs = AplicacaoSanitaria.objects.all()
        self.assertEqual(qs.count(), 2)
        self.assertEqual(qs.filter(finalidade='carrapatos').count(), 2)
        self.assertEqual(qs.order_by().values('operacao_coletiva').distinct().count(), 1)
        self.assertIsNotNone(qs.first().operacao_coletiva)

    def test_05_listagem_unificada(self):
        self.aplicar()
        self.aplicar(produto_id=self.vermifugo.pk, finalidade='vermifugacao')
        self.aplicar(produto_id=self.antiparasitario.pk, finalidade='carrapatos')
        self.assertEqual(selectors.listar_controle_parasitas(**self.ctx()).count(), 2)

    def test_06_filtro_tipo(self):
        self.aplicar(produto_id=self.vermifugo.pk, finalidade='vermifugacao')
        self.aplicar(produto_id=self.antiparasitario.pk, finalidade='carrapatos')
        self.autenticar()
        r = self.client.get(self.url('parasitas'), {'tipo':'vermifugo'})
        self.assertEqual(r.context['pagina'].paginator.count, 1)

    def test_07_filtro_finalidade(self):
        self.aplicar(produto_id=self.vermifugo.pk, finalidade='vermifugacao')
        self.aplicar(produto_id=self.antiparasitario.pk, finalidade='carrapatos')
        self.autenticar()
        r = self.client.get(self.url('parasitas'), {'finalidade':'carrapatos'})
        self.assertEqual(r.context['pagina'].paginator.count, 1)
        self.assertEqual(r.context['pagina'][0].finalidade, 'carrapatos')

    def test_08_historico_sem_finalidade(self):
        self.aplicar(produto_id=self.vermifugo.pk)
        self.assertEqual(selectors.listar_controle_parasitas(**self.ctx(), filtros={'finalidade':'nao_informada'}).count(), 1)

    def test_09_finalidade_incompativel_servico(self):
        with self.assertRaises(ValidationError):
            self.aplicar(finalidade='carrapatos')
        self.assertFalse(AplicacaoSanitaria.objects.exists())

    def test_10_tipo_revalidado_servico(self):
        with self.assertRaises(ValidationError):
            self.aplicar(tipos_permitidos=('vermifugo','antiparasitario'))
        self.assertFalse(AplicacaoSanitaria.objects.exists())

    def test_11_api_lote(self):
        adicionar_animal_lote(animal_id=self.animal.pk, lote_id=self.lote.pk, responsavel=self.admin, data_entrada=self.hoje)
        self.autenticar()
        r = self.client.get(self.url('animais_disponiveis'), {'propriedade':self.propriedade.pk,'lote':self.lote.pk,'data':self.hoje.isoformat()})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['ids'], [self.animal.pk])

    def test_12_api_propriedade_externa(self):
        self.autenticar()
        r = self.client.get(self.url('animais_disponiveis'), {'propriedade':self.propriedade_externa.pk})
        self.assertIn(r.status_code, (403,404))

    def test_13_api_consulta_bloqueado(self):
        self.autenticar(self.consulta)
        r = self.client.get(self.url('animais_disponiveis'), {'propriedade':self.propriedade.pk})
        self.assertEqual(r.status_code,403)

    def test_14_api_busca_rfid(self):
        from apps.animais.models import Animal
        Animal.objects.filter(pk=self.animal.pk).update(brinco_eletronico='123456789012345')
        self.autenticar()
        r = self.client.get(self.url('animais_disponiveis'), {'propriedade':self.propriedade.pk,'busca':'123456789012345'})
        self.assertEqual(r.json()['ids'], [self.animal.pk])

    def test_15_indicadores_distintos(self):
        self.aplicar()
        self.aplicar(partida='Outra partida')
        self.autenticar()
        r = self.client.get(self.url('indicadores_vacinais'))
        self.assertEqual(r.status_code,200)
        linha = r.context['linhas'][0]
        self.assertEqual(linha['total'],2)
        self.assertEqual(linha['atendidos'],1)
        self.assertEqual(linha['aplicacoes'],2)
        self.assertEqual(linha['percentual'],50)

    def test_16_navegacao_unificada(self):
        self.autenticar()
        r = self.client.get(self.url('parasitas'))
        self.assertContains(r, self.url('parasitas'))
        self.assertContains(r, 'Controle de Parasitas')
        self.assertNotContains(r, f'href="{self.url("vermifugacoes")}"')
        self.assertNotContains(r, f'href="{self.url("antiparasitarios")}"')

    def test_17_historico_uuid(self):
        self.autenticar()
        self.client.post(self.url('parasitas_coletivo'), self.dados_coletivos(produto=self.vermifugo.pk, finalidade='vermifugacao'))
        a = AplicacaoSanitaria.objects.first()
        self.assertIsNotNone(a)
        r = self.client.get(self.url('aplicacao_detalhe', a.pk))
        self.assertContains(r, str(a.operacao_coletiva))
        self.assertEqual(selectors.listar_aplicacoes(**self.ctx(), filtros={'operacao_coletiva':a.operacao_coletiva}).count(),2)

    def test_18_consulta_sem_gravacao(self):
        self.autenticar(self.consulta)
        self.assertEqual(self.client.get(self.url('parasitas')).status_code,200)
        self.assertEqual(self.client.post(self.url('parasitas_novo'), self.dados_aplicacao(produto=self.vermifugo.pk, finalidade='vermifugacao')).status_code,403)
