from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connections, close_old_connections
from django.test import TransactionTestCase, skipUnlessDBFeature

from apps.animais.models import Animal
from apps.propriedades.models import Cliente, MembroCliente, Propriedade

from .models import Lote, MovimentacaoLote
from .services import adicionar_animal_lote, transferir_animal_lote
from .coletivo_services import movimentar_animais_coletivamente


@skipUnlessDBFeature("has_select_for_update", "supports_transactions")
class LoteConcorrenciaTests(TransactionTestCase):
    """Cada trabalhador utiliza sua própria conexão e transação."""

    def setUp(self):
        self.usuario = get_user_model().objects.create_user(
            username="concorrencia_lotes",
            email="concorrencia_lotes@example.com",
            password="Agro#Teste2026!",
        )
        self.cliente = Cliente.objects.create(nome="Cliente Concorrência")
        MembroCliente.objects.create(
            cliente=self.cliente, usuario=self.usuario,
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )
        self.propriedade = Propriedade.objects.create(
            cliente=self.cliente, nome="Fazenda Concorrência",
            municipio="Alto Horizonte", estado="GO",
        )
        self.a = Lote.objects.create(
            propriedade=self.propriedade, nome="Origem", capacidade_animais=10,
        )
        self.b = Lote.objects.create(
            propriedade=self.propriedade, nome="Destino", capacidade_animais=1,
        )
        self.c = Lote.objects.create(
            propriedade=self.propriedade, nome="Alternativo", capacidade_animais=10,
        )
        self.animais = [Animal.objects.create(
            propriedade=self.propriedade, identificacao=f"CONC{i:03d}",
            sexo=Animal.Sexo.FEMEA, raca="Nelore",
        ) for i in range(1, 4)]

    def executar_simultaneamente(self, *operacoes):
        barreira = Barrier(len(operacoes), timeout=15)
        usuario_id = self.usuario.pk

        def executar(operacao):
            close_old_connections()
            try:
                usuario = get_user_model().objects.get(pk=usuario_id)
                barreira.wait()
                try:
                    operacao(usuario)
                except ValidationError:
                    return "validacao"
                return "ok"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=len(operacoes)) as executor:
            futuros = [executor.submit(executar, op) for op in operacoes]
            return [f.result(timeout=120) for f in futuros]

    def entrada(self, animal, lote):
        return lambda usuario: adicionar_animal_lote(
            animal_id=animal.pk, lote_id=lote.pk, responsavel=usuario,
        )

    def transferir(self, animal, lote):
        return lambda usuario: transferir_animal_lote(
            animal_id=animal.pk, lote_destino_id=lote.pk, responsavel=usuario,
        )

    def abertos(self):
        return MovimentacaoLote.objects.filter(data_saida__isnull=True)

    def test_01_mesmo_animal_em_dois_lotes(self):
        resultados = self.executar_simultaneamente(
            self.entrada(self.animais[0], self.a),
            self.entrada(self.animais[0], self.c),
        )
        self.assertCountEqual(resultados, ["ok", "validacao"])
        self.assertEqual(self.abertos().filter(animal=self.animais[0]).count(), 1)

    def test_02_disputa_ultima_vaga(self):
        resultados = self.executar_simultaneamente(
            self.entrada(self.animais[0], self.b),
            self.entrada(self.animais[1], self.b),
        )
        self.assertCountEqual(resultados, ["ok", "validacao"])
        self.assertEqual(self.abertos().filter(lote=self.b).count(), 1)

    def test_03_transferencias_disputam_ultima_vaga(self):
        for animal in self.animais[:2]:
            self.entrada(animal, self.a)(self.usuario)
        resultados = self.executar_simultaneamente(
            self.transferir(self.animais[0], self.b),
            self.transferir(self.animais[1], self.b),
        )
        self.assertCountEqual(resultados, ["ok", "validacao"])
        self.assertEqual(self.abertos().filter(lote=self.b).count(), 1)
        self.assertEqual(self.abertos().filter(lote=self.a).count(), 1)
        self.assertEqual(MovimentacaoLote.objects.count(), 3)

    def test_04_coletiva_concorre_com_individual(self):
        self.b.capacidade_animais = 2
        self.b.save()

        def coletiva(usuario):
            movimentar_animais_coletivamente(
                operacao="entrada",
                animais_ids=[a.pk for a in self.animais[:2]],
                lote_id=self.b.pk, responsavel=usuario,
                cliente_id=self.cliente.pk,
            )

        resultados = self.executar_simultaneamente(
            coletiva, self.entrada(self.animais[2], self.b),
        )
        self.assertCountEqual(resultados, ["ok", "validacao"])
        coletivos = self.abertos().filter(animal__in=self.animais[:2]).count()
        individual = self.abertos().filter(animal=self.animais[2]).count()
        self.assertIn((coletivos, individual), [(2, 0), (0, 1)])

    def test_05_transferencias_em_sentidos_opostos(self):
        self.entrada(self.animais[0], self.a)(self.usuario)
        self.entrada(self.animais[1], self.c)(self.usuario)
        resultados = self.executar_simultaneamente(
            self.transferir(self.animais[0], self.c),
            self.transferir(self.animais[1], self.a),
        )
        self.assertCountEqual(resultados, ["ok", "ok"])
        self.assertTrue(self.abertos().filter(animal=self.animais[0], lote=self.c).exists())
        self.assertTrue(self.abertos().filter(animal=self.animais[1], lote=self.a).exists())
        self.assertEqual(self.abertos().count(), 2)
        self.assertEqual(MovimentacaoLote.objects.count(), 4)
