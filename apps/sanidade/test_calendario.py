from datetime import date, timedelta
from django.core.exceptions import ValidationError
from django.test import TestCase
from . import test_views
from .models import AgendamentoSanitario
from .calendario_services import periodo, obter_calendario, obter_alertas


class CalendarioSanitarioTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_views.SanidadeViewsTests.setUpTestData.__func__(cls)

    autenticar=test_views.SanidadeViewsTests.autenticar
    url=test_views.SanidadeViewsTests.url
    contexto=test_views.SanidadeViewsTests.contexto
    agenda=test_views.SanidadeViewsTests.agenda
    aplicar=test_views.SanidadeViewsTests.aplicar

    def ctx(self,**extras):
        return dict(dict(usuario=self.admin,cliente_id=self.cliente.pk,propriedade_id=self.propriedade.pk),**extras)

    def agendar(self,dias,situacao='pendente'):
        g=self.agenda()
        AgendamentoSanitario.objects.filter(pk=g.pk).update(data_prevista=self.hoje+timedelta(days=dias),situacao=situacao)
        return g

    def test_01_fevereiro_bissexto(self):
        self.assertEqual(periodo(date(2028,2,10),'mensal'),(date(2028,2,1),date(2028,2,29)))

    def test_02_semana_segunda(self):
        self.assertEqual(periodo(date(2026,12,3),'semanal'),(date(2026,11,30),date(2026,12,6)))

    def test_03_dia(self):
        self.assertEqual(periodo(self.hoje,'diario'),(self.hoje,self.hoje))

    def test_04_modo_invalido(self):
        with self.assertRaises(ValidationError): periodo(self.hoje,'outro')

    def test_05_calendario_dia(self):
        self.agendar(0); self.agendar(1)
        r=obter_calendario(**self.ctx(),data=self.hoje,modo='diario')
        self.assertEqual(r['total'],1)
        self.assertEqual(r['semanas'][0][0]['registros'][0]['classificacao'],'hoje')

    def test_06_atrasados(self):
        self.agendar(-1); self.agendar(-2,'cancelado')
        self.assertEqual(obter_alertas(**self.ctx(),incluir_carencias=False)['atrasados'].count(),1)

    def test_07_limite_horizonte(self):
        self.agendar(7); self.agendar(8); self.agendar(0)
        r=obter_alertas(**self.ctx(),dias=7,incluir_carencias=False)
        self.assertEqual(r['proximos'].count(),1)
        self.assertEqual(r['agenda_hoje'].count(),1)

    def test_08_horizonte_invalido(self):
        with self.assertRaises(ValidationError): obter_alertas(**self.ctx(),dias=8)

    def test_09_previsao_carencia(self):
        self.aplicar(carencia_abate_dias=7,carencia_leite_dias=15)
        r=obter_alertas(**self.ctx(),dias=7)
        self.assertEqual(len(r['carencias']['abate']['previsoes']),1)
        self.assertEqual(len(r['carencias']['leite']['previsoes']),0)

    def test_10_carencia_desconhecida(self):
        self.aplicar()
        r=obter_alertas(**self.ctx())
        self.assertEqual(r['carencias']['abate']['com_desconhecidas'],1)
        self.assertFalse(r['carencias']['abate']['previsoes'])

    def test_11_propriedade_externa(self):
        self.agendar(0)
        r=obter_calendario(**self.ctx(propriedade_id=self.propriedade_externa.pk),data=self.hoje)
        self.assertEqual(r['total'],0)

    def test_12_anonimo(self):
        for nome in ('calendario','alertas'):
            self.assertEqual(self.client.get(self.url(nome)).status_code,302)

    def test_13_consulta(self):
        self.autenticar(self.consulta)
        self.assertContains(self.client.get(self.url('calendario')),'calendarioSanitario')
        self.assertContains(self.client.get(self.url('alertas')),'alertasSanitarios')

    def test_14_post_bloqueado(self):
        self.autenticar()
        for nome in ('calendario','alertas'):
            self.assertEqual(self.client.post(self.url(nome)).status_code,405)

    def test_15_filtro_invalido(self):
        self.autenticar()
        self.assertEqual(self.client.get(self.url('calendario'),{'data':'invalida'}).status_code,400)
        self.assertEqual(self.client.get(self.url('alertas'),{'dias':'8'}).status_code,400)

    def test_16_sem_gravacao(self):
        g=self.agendar(-1)
        self.autenticar()
        self.assertEqual(self.client.get(self.url('alertas')).status_code,200)
        g.refresh_from_db()
        self.assertEqual(g.situacao,'pendente')
