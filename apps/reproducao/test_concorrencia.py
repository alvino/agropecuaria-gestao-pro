from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connections
from django.test import TransactionTestCase, skipUnlessDBFeature
from . import test_models, services
from .models import AnimalProtocoloIATF, ProtocoloIATF


@skipUnlessDBFeature('has_select_for_update')
class ConcorrenciaIATFTests(TransactionTestCase):
    def setUp(self):
        test_models.ReproducaoModelsTests.setUpTestData.__func__(type(self))

    def disputar(self, protocolos):
        barreira = Barrier(2, timeout=15)
        usuario_id, cliente_id, animal_id = self.admin.pk, self.cliente.pk, self.femea.pk

        def executar(protocolo_id):
            close_old_connections()
            try:
                usuario = get_user_model().objects.get(pk=usuario_id)
                barreira.wait()
                try:
                    services.incluir_animais_protocolo(usuario=usuario, cliente_id=cliente_id,
                        protocolo_id=protocolo_id, animais_ids=[animal_id])
                except ValidationError:
                    return 'bloqueada'
                return 'gravada'
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            resultados = list(pool.map(executar, protocolos))
        self.assertCountEqual(resultados, ['gravada','bloqueada'])
        self.assertEqual(AnimalProtocoloIATF.objects.filter(animal_id=animal_id).count(), 1)

    def test_inclusao_simultanea_mesmo_protocolo(self):
        self.disputar([self.protocolo.pk, self.protocolo.pk])

    def test_inclusao_simultanea_protocolos_distintos(self):
        outro = ProtocoloIATF.objects.create(propriedade=self.propriedade, nome='Outro protocolo',
                                            responsavel=self.admin, data_inicio=self.protocolo.data_inicio)
        self.disputar([self.protocolo.pk, outro.pk])
