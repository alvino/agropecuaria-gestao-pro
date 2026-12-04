from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connections
from django.test import TransactionTestCase, skipUnlessDBFeature
from . import test_models, services
from .models import AplicacaoSanitaria, AgendamentoSanitario


@skipUnlessDBFeature('has_select_for_update')
class SanidadeConcorrenciaTests(TransactionTestCase):
    def setUp(self):
        test_models.SanidadeModelsTests.setUpTestData.__func__(type(self))

    def disputar(self, operacoes):
        barreira = Barrier(2, timeout=15)
        usuario_id = self.admin.pk
        ctx = dict(cliente_id=self.cliente.pk, propriedade_id=self.propriedade.pk)

        def executar(operacao):
            close_old_connections()
            try:
                usuario = get_user_model().objects.get(pk=usuario_id)
                barreira.wait()
                try:
                    operacao(usuario=usuario, **ctx)
                except ValidationError:
                    return 'bloqueada'
                return 'gravada'
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            resultados = list(pool.map(executar, operacoes))
        self.assertCountEqual(resultados, ['gravada','bloqueada'])

    def dados(self):
        return dict(produto_id=self.produto.pk,dose='1.000',unidade='unidade teste',via='outra',data_aplicacao=self.hoje)

    def test_01_aplicacao_simultanea(self):
        dados = self.dados()
        animal = self.animal.pk
        def aplicar(**ctx):
            return services.registrar_aplicacao(**ctx,animal_id=animal,**dados)
        self.disputar([aplicar,aplicar])
        self.assertEqual(AplicacaoSanitaria.objects.count(),1)

    def test_02_coletivas_simultaneas(self):
        dados = self.dados()
        ids = [self.animal.pk,self.macho.pk]
        def aplicar(**ctx):
            return services.registrar_aplicacoes_coletivas(**ctx,animais_ids=ids,**dados)
        self.disputar([aplicar,aplicar])
        self.assertEqual(AplicacaoSanitaria.objects.count(),2)
        self.assertEqual(AplicacaoSanitaria.objects.order_by().values('operacao_coletiva').distinct().count(),1)

    def test_03_realizacao_simultanea(self):
        ctx = dict(usuario=self.admin,cliente_id=self.cliente.pk,propriedade_id=self.propriedade.pk,animal_id=self.animal.pk)
        a = services.registrar_aplicacao(**ctx,**self.dados())
        g = services.criar_agendamento(**ctx,titulo='Retorno fictício',data_prevista=self.hoje,produto_id=self.produto.pk)
        def realizar(**ctx):
            return services.realizar_agendamento(**ctx,animal_id=self.animal.pk,agendamento_id=g.pk,aplicacao_id=a.pk)
        self.disputar([realizar,realizar])
        self.assertEqual(AgendamentoSanitario.objects.filter(situacao='realizado',aplicacao=a).count(),1)
