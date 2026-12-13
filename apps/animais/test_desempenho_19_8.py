
from django.test import TestCase

from apps.animais.models import Animal

from apps.propriedades.models import (
    Cliente,
    Propriedade,
)


class Desempenho198Tests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.cliente = Cliente.objects.create(
            nome="Cliente Teste Desempenho"
        )

        cls.propriedade = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Teste Desempenho",
            municipio="Goiania",
            estado="GO",
        )

        Animal.objects.bulk_create([
            Animal(
                propriedade=cls.propriedade,
                identificacao=f"PERF-{i:04d}",
                sexo="F" if i % 2 == 0 else "M",
                raca="Nelore",
                situacao="ativo",
            )
            for i in range(100)
        ])

    def test_01_listagem_sem_n_mais_um(self):

        with self.assertNumQueries(1):

            animais = list(
                Animal.objects.filter(
                    propriedade=self.propriedade
                ).select_related("propriedade")
                .order_by("pk")[:20]
            )

            nomes = [
                a.propriedade.nome
                for a in animais
            ]

        self.assertEqual(len(nomes), 20)

    def test_02_consulta_com_100_animais(self):

        with self.assertNumQueries(1):

            animais = list(
                Animal.objects.filter(
                    propriedade=self.propriedade
                ).select_related("propriedade")
            )

            nomes = [
                a.propriedade.nome
                for a in animais
            ]

        self.assertEqual(len(nomes), 100)

    def test_03_contagem_animais(self):

        with self.assertNumQueries(1):

            quantidade = Animal.objects.filter(
                propriedade=self.propriedade,
                situacao="ativo",
            ).count()

        self.assertEqual(quantidade, 100)

    def test_04_paginacao(self):

        from django.core.paginator import Paginator

        qs = Animal.objects.filter(
            propriedade=self.propriedade
        ).select_related("propriedade").order_by("pk")

        with self.assertNumQueries(2):

            paginator = Paginator(qs, 20)

            pagina = paginator.page(1)

            nomes = [
                a.propriedade.nome
                for a in pagina
            ]

        self.assertEqual(len(nomes), 20)
        self.assertEqual(paginator.num_pages, 5)

    def test_05_resumo_agregado(self):

        from django.db.models import Count, Q

        with self.assertNumQueries(1):

            resumo = Animal.objects.filter(
                propriedade=self.propriedade,
                situacao="ativo",
            ).aggregate(
                total=Count("pk"),
                machos=Count(
                    "pk",
                    filter=Q(sexo="M"),
                ),
                femeas=Count(
                    "pk",
                    filter=Q(sexo="F"),
                ),
            )

        self.assertEqual(resumo["total"], 100)
        self.assertEqual(resumo["machos"], 50)
        self.assertEqual(resumo["femeas"], 50)

