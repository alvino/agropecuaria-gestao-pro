from datetime import timedelta
from django.test import TestCase, Client
from django.urls import reverse
from . import test_forms
from .models import Forrageira, Pasto, Piquete, OcupacaoPastagem, AvaliacaoPastagem, ManejoPastagem


class PastagensViewsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_forms.PastagensFormsTests.setUpTestData.__func__(cls)

    ctx = test_forms.PastagensFormsTests.ctx
    area = test_forms.PastagensFormsTests.area
    entrada = test_forms.PastagensFormsTests.entrada
    ocupacao = test_forms.PastagensFormsTests.ocupacao

    def autenticar(self, usuario=None):
        self.client.force_login(usuario or self.admin)
        sessao = self.client.session
        sessao['cliente_ativo_id'] = self.cliente.pk
        sessao['propriedade_ativa_id'] = self.propriedade.pk
        sessao.save()

    def url(self,nome,pk=None):
        return reverse('pastagens:'+nome,args=[pk] if pk is not None else [])

    def test_01_anonimo(self):
        self.assertEqual(self.client.get(self.url('painel')).status_code,302)

    def test_02_painel(self):
        self.autenticar(); r=self.client.get(self.url('painel'))
        self.assertContains(r,'painelPastagens'); self.assertEqual(r.context['resumo']['total_pastos'],2)

    def test_03_listagens(self):
        self.autenticar()
        for nome in ('forrageiras','pastos','piquetes','ocupacoes','avaliacoes','manejos'):
            with self.subTest(nome=nome): self.assertEqual(self.client.get(self.url(nome)).status_code,200)

    def test_04_consulta(self):
        self.autenticar(self.consulta)
        self.assertNotContains(self.client.get(self.url('pastos')),'Novo registro')
        self.assertEqual(self.client.get(self.url('painel')).status_code,200)

    def test_05_consulta_sem_escrita(self):
        self.autenticar(self.consulta)
        self.assertEqual(self.client.get(self.url('pasto_novo')).status_code,403)
        self.assertEqual(self.client.post(self.url('ocupacao_novo'),self.entrada()).status_code,403)

    def test_06_forrageira_externa(self):
        self.autenticar()
        for nome in ('forrageira_detalhe','forrageira_editar'):
            self.assertEqual(self.client.get(self.url(nome,self.forrageira_externa.pk)).status_code,404)

    def test_07_pasto_externo(self):
        p=Pasto.objects.create(propriedade=self.propriedade_externa,nome='Externo HTTP',area_hectares='10')
        self.autenticar(); self.assertEqual(self.client.get(self.url('pasto_detalhe',p.pk)).status_code,404)

    def test_08_cadastro_forrageira(self):
        self.autenticar(); self.assertRedirects(self.client.post(self.url('forrageira_novo'),{'nome':'Nova HTTP'}),self.url('forrageiras'))
        self.assertTrue(Forrageira.objects.filter(cliente=self.cliente,nome='Nova HTTP').exists())

    def test_09_get_nao_inativa(self):
        self.autenticar(); self.assertEqual(self.client.get(self.url('forrageira_inativar',self.forrageira.pk)).status_code,200)
        self.forrageira.refresh_from_db(); self.assertTrue(self.forrageira.ativo)

    def test_10_post_inativa(self):
        self.autenticar(); self.assertRedirects(self.client.post(self.url('forrageira_inativar',self.forrageira.pk),{'confirmacao':'on'}),self.url('forrageiras'))
        self.forrageira.refresh_from_db(); self.assertFalse(self.forrageira.ativo)

    def test_11_cadastrar_pasto(self):
        self.autenticar(); self.assertRedirects(self.client.post(self.url('pasto_novo'),self.area(modo='direto')),self.url('pastos'))
        self.assertTrue(Pasto.objects.filter(propriedade=self.propriedade,nome='Novo').exists())

    def test_12_area_invalida(self):
        self.autenticar(); r=self.client.post(self.url('pasto_novo'),self.area(modo='direto',area_hectares='0'))
        self.assertEqual(r.status_code,200); self.assertTrue(r.context['form'].errors); self.assertEqual(Pasto.objects.count(),2)

    def test_13_cadastrar_piquete(self):
        self.autenticar(); self.assertRedirects(self.client.post(self.url('piquete_novo'),self.area(pasto=self.subdividido.pk)),self.url('piquetes'))
        self.assertTrue(Piquete.objects.filter(pasto=self.subdividido,nome='Novo').exists())

    def test_14_entrada(self):
        self.autenticar(); self.assertRedirects(self.client.post(self.url('ocupacao_novo'),self.entrada()),self.url('ocupacoes'))
        self.assertEqual(OcupacaoPastagem.objects.filter(lote=self.lote,data_saida__isnull=True).count(),1)

    def test_15_lote_externo(self):
        self.autenticar(); r=self.client.post(self.url('ocupacao_novo'),self.entrada(lote=self.lote_externo.pk))
        self.assertTrue(r.context['form'].errors); self.assertFalse(OcupacaoPastagem.objects.exists())

    def test_16_saida(self):
        o=self.ocupacao(); self.autenticar(); self.assertRedirects(self.client.post(self.url('ocupacao_saida',o.pk),{'data_saida':self.hoje,'confirmacao':'on'}),self.url('ocupacoes'))
        o.refresh_from_db(); self.assertEqual(o.data_saida,self.hoje)

    def test_17_transferencia(self):
        o=self.ocupacao(); self.autenticar(); r=self.client.post(self.url('ocupacao_transferir',o.pk),{'pasto_destino':self.subdividido.pk,'piquete_destino':self.piquete.pk,'data_transferencia':self.hoje,'confirmacao':'on'})
        self.assertRedirects(r,self.url('ocupacoes')); o.refresh_from_db(); self.assertEqual(o.data_saida,self.hoje)
        self.assertEqual(OcupacaoPastagem.objects.get(lote=self.lote,data_saida__isnull=True).piquete_id,self.piquete.pk)

    def test_18_transferencia_invalida(self):
        o=self.ocupacao(); self.autenticar(); r=self.client.post(self.url('ocupacao_transferir',o.pk),{'pasto_destino':self.pasto.pk,'data_transferencia':self.hoje,'confirmacao':'on'})
        self.assertTrue(r.context['form'].errors); o.refresh_from_db(); self.assertIsNone(o.data_saida)

    def test_19_avaliacao(self):
        self.autenticar(); self.assertRedirects(self.client.post(self.url('avaliacao_novo'),{'propriedade':self.propriedade.pk,'pasto':self.pasto.pk,'data_avaliacao':self.hoje,'condicao':'boa'}),self.url('avaliacoes'))
        self.assertEqual(AvaliacaoPastagem.objects.count(),1)

    def test_20_manejo(self):
        self.autenticar(); self.assertRedirects(self.client.post(self.url('manejo_novo'),{'propriedade':self.propriedade.pk,'pasto':self.pasto.pk,'data_manejo':self.hoje,'tipo':'rocada','descricao':'Teste HTTP'}),self.url('manejos'))
        self.assertEqual(ManejoPastagem.objects.count(),1)

    def test_21_filtro_invalido(self):
        self.autenticar(); self.assertEqual(self.client.get(self.url('pastos'),{'modo':'inexistente'}).status_code,400)

    def test_22_post_consulta(self):
        self.autenticar(); self.assertEqual(self.client.post(self.url('pastos')).status_code,405)

    def test_23_csrf(self):
        self.client=Client(enforce_csrf_checks=True); self.autenticar()
        self.assertEqual(self.client.post(self.url('forrageira_novo'),{'nome':'Sem token'}).status_code,403)

    def test_24_situacao_area(self):
        self.autenticar(); r=self.client.get(self.url('pasto_situacao',self.pasto.pk))
        self.assertEqual(r.status_code,200); self.assertEqual(r.context['lotacao']['quantidade_animais'],0)

    def test_25_situacao_subdividida(self):
        self.autenticar(); self.assertEqual(self.client.get(self.url('pasto_situacao',self.subdividido.pk)).status_code,400)

    def test_26_detalhes(self):
        self.autenticar()
        for nome,obj in [('forrageira',self.forrageira),('pasto',self.pasto),('piquete',self.piquete)]:
            self.assertEqual(self.client.get(self.url(nome+'_detalhe',obj.pk)).status_code,200)
