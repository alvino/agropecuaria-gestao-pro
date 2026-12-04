from decimal import Decimal
from django.test import TestCase
from . import test_views
from .models import Pasto, Piquete


class CadastroAreasTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_views.PastagensViewsTests.setUpTestData.__func__(cls)

    autenticar = test_views.PastagensViewsTests.autenticar
    url = test_views.PastagensViewsTests.url
    area = test_views.PastagensViewsTests.area

    def test_painel(self):
        self.autenticar(); r=self.client.get(self.url('cadastro_areas'))
        self.assertContains(r,'cadastroAreas'); self.assertEqual(r.context['resumo']['area'],Decimal('50'))

    def test_subdivisoes(self):
        self.autenticar(); r=self.client.get(self.url('pasto_subdivisoes',self.subdividido.pk))
        self.assertEqual(r.context['resumo']['saldo'],Decimal('10')); self.assertContains(r,'gradePiquetes')

    def test_filtro_inativos(self):
        self.piquete.ativo=False; self.piquete.save(); self.autenticar()
        r=self.client.get(self.url('pasto_subdivisoes',self.subdividido.pk),{'situacao':'inativos'})
        self.assertEqual(r.context['resumo']['saldo'],Decimal('20')); self.assertEqual(list(r.context['pagina']),[self.piquete])

    def test_filtro_invalido(self):
        self.autenticar(); self.assertEqual(self.client.get(self.url('pasto_subdivisoes',self.subdividido.pk),{'situacao':'x'}).status_code,400)

    def test_externo(self):
        p=Pasto.objects.create(propriedade=self.propriedade_externa,nome='Pasto externo',area_hectares='20',modo='subdividido')
        self.autenticar()
        for rota in ('pasto_subdivisoes','pasto_piquete_novo'):
            self.assertEqual(self.client.get(self.url(rota,p.pk)).status_code,404)

    def test_consulta(self):
        self.autenticar(self.consulta)
        self.assertNotContains(self.client.get(self.url('pasto_subdivisoes',self.subdividido.pk)),'novoPiqueteVinculado')
        self.assertEqual(self.client.post(self.url('pasto_piquete_novo',self.subdividido.pk),self.area()).status_code,403)

    def test_cadastro_vinculado(self):
        self.autenticar(); url=self.url('pasto_piquete_novo',self.subdividido.pk)
        self.assertRedirects(self.client.post(url,self.area(pasto=self.pasto.pk)),self.url('pasto_subdivisoes',self.subdividido.pk))
        self.assertTrue(Piquete.objects.filter(pasto=self.subdividido,nome='Novo').exists())

    def test_excesso(self):
        self.autenticar(); r=self.client.post(self.url('pasto_piquete_novo',self.subdividido.pk),self.area(area_hectares='11'))
        self.assertFalse(r.context['form'].is_valid()); self.assertEqual(Piquete.objects.filter(pasto=self.subdividido).count(),1)

    def test_pasto_direto(self):
        self.autenticar(); self.assertEqual(self.client.get(self.url('pasto_piquete_novo',self.pasto.pk)).status_code,400)

    def test_get_sem_gravar(self):
        self.autenticar(); antes=Piquete.objects.count()
        self.assertEqual(self.client.get(self.url('pasto_piquete_novo',self.subdividido.pk)).status_code,200)
        self.assertEqual(Piquete.objects.count(),antes)

    def test_post_em_consulta(self):
        self.autenticar(); self.assertEqual(self.client.post(self.url('cadastro_areas')).status_code,405)

    def test_anonimo(self):
        self.assertEqual(self.client.get(self.url('cadastro_areas')).status_code,302)
