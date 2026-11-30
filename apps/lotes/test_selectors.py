
from django.contrib.auth import get_user_model

from django.contrib.auth.models import AnonymousUser

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.http import Http404

from django.test import TestCase

from django.utils import timezone

from apps.animais.models import Animal

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
    Propriedade,
    PermissaoPropriedade,
)

from .models import (
    Lote,
    MovimentacaoLote,
)

from .selectors import (
    lotes_autorizados,
    listar_lotes,
    obter_lote,
    listar_animais_lote,
    listar_animais_disponiveis,
    listar_movimentacoes_lote,
    obter_resumo_lote,
    obter_resumo_lotes,
)


class LoteSelectorsTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        Usuario = get_user_model()

        cls.admin = Usuario.objects.create_user(
            username="admin_lotes_selector",
            email="admin_lotes_selector@example.com",
            password="Agro#Teste2026!",
        )

        cls.operador = Usuario.objects.create_user(
            username="operador_lotes_selector",
            email="operador_lotes_selector@example.com",
            password="Agro#Teste2026!",
        )

        cls.sem_acesso = Usuario.objects.create_user(
            username="sem_acesso_lotes",
            email="sem_acesso_lotes@example.com",
            password="Agro#Teste2026!",
        )

        cls.cliente = Cliente.objects.create(
            nome="Cliente Lotes",
        )

        cls.cliente_externo = Cliente.objects.create(
            nome="Cliente Externo",
        )

        MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.admin,
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )

        membro = MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.operador,
            papel=MembroCliente.Papel.OPERADOR,
            tipo_acesso=(
                MembroCliente.TipoAcesso.RESTRITO
            ),
        )

        cls.propriedade = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Bacuri",
            municipio="Alto Horizonte",
            estado="GO",
        )

        cls.restrita = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Restrita",
            municipio="Goiânia",
            estado="GO",
        )

        cls.externa = Propriedade.objects.create(
            cliente=cls.cliente_externo,
            nome="Fazenda Externa",
            municipio="Brasília",
            estado="DF",
        )

        PermissaoPropriedade.objects.create(
            membro=membro,
            propriedade=cls.propriedade,
        )

        cls.lote_a = Lote.objects.create(
            propriedade=cls.propriedade,
            nome="Lote Recria",
            codigo="LT001",
            categoria="Novilhas",
            localizacao="Pasto Norte",
            finalidade=Lote.Finalidade.RECRIA,
            capacidade_animais=10,
        )

        cls.lote_b = Lote.objects.create(
            propriedade=cls.propriedade,
            nome="Lote Engorda",
            codigo="LT002",
            finalidade=Lote.Finalidade.ENGORDA,
            capacidade_animais=1,
        )

        cls.lote_vazio = Lote.objects.create(
            propriedade=cls.propriedade,
            nome="Lote Vazio",
            capacidade_animais=20,
        )

        cls.lote_sem_capacidade = Lote.objects.create(
            propriedade=cls.propriedade,
            nome="Lote Sem Limite",
        )

        cls.lote_inativo = Lote.objects.create(
            propriedade=cls.propriedade,
            nome="Lote Inativo",
            ativo=False,
        )

        cls.lote_restrito = Lote.objects.create(
            propriedade=cls.restrita,
            nome="Lote Restrito",
            capacidade_animais=100,
        )

        cls.lote_externo = Lote.objects.create(
            propriedade=cls.externa,
            nome="Lote Externo",
            capacidade_animais=100,
        )

        cls.animal_a = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="SEL001",
            sexo=Animal.Sexo.FEMEA,
            raca="Nelore",
        )

        cls.animal_b = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="SEL002",
            sexo=Animal.Sexo.MACHO,
            raca="Nelore",
        )

        cls.animal_livre = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="SEL003",
            sexo=Animal.Sexo.FEMEA,
            raca="Nelore",
        )

        cls.animal_vendido = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="SEL004",
            sexo=Animal.Sexo.MACHO,
            raca="Nelore",
            situacao=Animal.Situacao.VENDIDO,
        )

        cls.animal_externo = Animal.objects.create(
            propriedade=cls.externa,
            identificacao="SEL005",
            sexo=Animal.Sexo.FEMEA,
            raca="Nelore",
        )

        cls.mov_a = MovimentacaoLote.objects.create(
            animal=cls.animal_a,
            lote=cls.lote_a,
            responsavel=cls.admin,
        )

        cls.mov_b = MovimentacaoLote.objects.create(
            animal=cls.animal_b,
            lote=cls.lote_b,
            responsavel=cls.admin,
        )

        cls.mov_encerrada = (
            MovimentacaoLote.objects.create(
                animal=cls.animal_livre,
                lote=cls.lote_a,
                responsavel=cls.admin,
                data_saida=timezone.localdate(),
            )
        )

    # ======================================
    # FUNÇÕES AUXILIARES
    # ======================================

    def contexto(self, **alteracoes):

        dados = {
            "usuario": self.admin,
            "cliente_id": self.cliente.pk,
        }

        dados.update(alteracoes)

        return dados

    def listar(self, **alteracoes):

        return listar_lotes(
            **self.contexto(**alteracoes)
        )

    def resumo_lote(self, lote=None):

        return obter_resumo_lote(
            **self.contexto(
                lote_id=(
                    lote or self.lote_a
                ).pk,
            )
        )

    # ======================================
    # LISTAGEM
    # ======================================

    def test_01_listar_ativos_por_padrao(self):

        self.assertEqual(
            self.listar().count(),
            5,
        )

    def test_02_listar_todas_situacoes(self):

        self.assertEqual(
            self.listar(filtros={}).count(),
            6,
        )

    def test_03_listar_inativos(self):

        self.assertEqual(
            list(
                self.listar(
                    filtros={
                        "situacao": "inativo",
                    },
                )
            ),
            [self.lote_inativo],
        )

    def test_04_buscar_nome(self):

        self.assertEqual(
            list(
                self.listar(
                    filtros={"busca": "Recria"},
                )
            ),
            [self.lote_a],
        )

    def test_05_buscar_codigo(self):

        self.assertEqual(
            list(
                self.listar(
                    filtros={"busca": "LT001"},
                )
            ),
            [self.lote_a],
        )

    def test_06_buscar_localizacao(self):

        self.assertEqual(
            list(
                self.listar(
                    filtros={"busca": "Norte"},
                )
            ),
            [self.lote_a],
        )

    def test_07_filtrar_finalidade(self):

        self.assertEqual(
            list(
                self.listar(
                    filtros={
                        "finalidade": "engorda",
                    },
                )
            ),
            [self.lote_b],
        )

    def test_08_filtrar_categoria(self):

        self.assertEqual(
            list(
                self.listar(
                    filtros={
                        "categoria": "Novilhas",
                    },
                )
            ),
            [self.lote_a],
        )

    # ======================================
    # SEGURANÇA
    # ======================================

    def test_09_isolamento_clientes(self):

        self.assertNotIn(
            self.lote_externo,
            self.listar(filtros={}),
        )

    def test_10_operador_restrito(self):

        lotes = self.listar(
            usuario=self.operador,
        )

        self.assertEqual(
            lotes.count(),
            4,
        )

        self.assertNotIn(
            self.lote_restrito,
            lotes,
        )

    def test_11_usuario_sem_acesso(self):

        with self.assertRaises(PermissionDenied):

            self.listar(
                usuario=self.sem_acesso,
            )

    def test_12_usuario_anonimo(self):

        with self.assertRaises(PermissionDenied):

            self.listar(
                usuario=AnonymousUser(),
            )

    def test_13_cliente_nao_autorizado(self):

        with self.assertRaises(PermissionDenied):

            lotes_autorizados(
                usuario=self.admin,
                cliente_id=self.cliente_externo.pk,
            )

    def test_14_propriedade_nao_autorizada(self):

        with self.assertRaises(ValidationError):

            self.listar(
                usuario=self.operador,
                filtros={
                    "propriedade": self.restrita.pk,
                },
            )

    def test_15_contexto_nao_pode_ser_ampliado(self):

        with self.assertRaises(ValidationError):

            self.listar(
                propriedade_id=self.propriedade.pk,
                filtros={
                    "propriedade": self.restrita.pk,
                },
            )

    def test_16_obter_lote_autorizado(self):

        lote = obter_lote(
            **self.contexto(
                lote_id=self.lote_a.pk,
                usuario=self.operador,
            )
        )

        self.assertEqual(
            lote,
            self.lote_a,
        )

    def test_17_obter_lote_externo(self):

        with self.assertRaises(Http404):

            obter_lote(
                **self.contexto(
                    lote_id=self.lote_externo.pk,
                )
            )

    def test_18_obter_lote_restrito(self):

        with self.assertRaises(Http404):

            obter_lote(
                **self.contexto(
                    lote_id=self.lote_restrito.pk,
                    usuario=self.operador,
                )
            )

    def test_19_propriedade_inativa(self):

        Propriedade.objects.filter(
            pk=self.propriedade.pk,
        ).update(
            ativa=False,
        )

        self.assertEqual(
            list(self.listar()),
            [self.lote_restrito],
        )

    # ======================================
    # OCUPAÇÃO
    # ======================================

    def test_20_quantidade_animais(self):

        lote = obter_lote(
            **self.contexto(
                lote_id=self.lote_a.pk,
            )
        )

        self.assertEqual(
            lote.quantidade_animais,
            1,
        )

    def test_21_filtrar_lotes_vazios(self):

        lotes = self.listar(
            filtros={
                "ocupacao": "vazio",
                "situacao": "ativo",
            },
        )

        self.assertEqual(
            lotes.count(),
            3,
        )

    def test_22_filtrar_lotes_ocupados(self):

        lotes = self.listar(
            filtros={
                "ocupacao": "ocupado",
            },
        )

        self.assertEqual(
            lotes.count(),
            2,
        )

    def test_23_filtrar_lotes_lotados(self):

        self.assertEqual(
            list(
                self.listar(
                    filtros={
                        "ocupacao": "lotado",
                    },
                )
            ),
            [self.lote_b],
        )

    def test_24_filtrar_lotes_disponiveis(self):

        lotes = self.listar(
            filtros={
                "ocupacao": "disponivel",
            },
        )

        self.assertEqual(
            lotes.count(),
            4,
        )

    # ======================================
    # ANIMAIS VINCULADOS
    # ======================================

    def test_25_listar_animais_lote(self):

        animais = listar_animais_lote(
            **self.contexto(
                lote_id=self.lote_a.pk,
            )
        )

        self.assertEqual(
            list(animais),
            [self.animal_a],
        )

    def test_26_listar_animais_disponiveis(self):

        animais = listar_animais_disponiveis(
            **self.contexto(
                lote_id=self.lote_a.pk,
            )
        )

        self.assertEqual(
            list(animais),
            [self.animal_livre],
        )

    def test_27_lote_lotado_sem_disponiveis(self):

        animais = listar_animais_disponiveis(
            **self.contexto(
                lote_id=self.lote_b.pk,
            )
        )

        self.assertFalse(
            animais.exists()
        )

    def test_28_lote_inativo_sem_disponiveis(self):

        animais = listar_animais_disponiveis(
            **self.contexto(
                lote_id=self.lote_inativo.pk,
            )
        )

        self.assertFalse(
            animais.exists()
        )

    def test_29_animais_lote_externo(self):

        with self.assertRaises(Http404):

            listar_animais_lote(
                **self.contexto(
                    lote_id=self.lote_externo.pk,
                )
            )

    # ======================================
    # HISTÓRICO
    # ======================================

    def test_30_historico_completo(self):

        movimentacoes = listar_movimentacoes_lote(
            **self.contexto(
                lote_id=self.lote_a.pk,
            )
        )

        self.assertEqual(
            movimentacoes.count(),
            2,
        )

    def test_31_historico_ativo(self):

        movimentacoes = listar_movimentacoes_lote(
            **self.contexto(
                lote_id=self.lote_a.pk,
                situacao="ativo",
            )
        )

        self.assertEqual(
            list(movimentacoes),
            [self.mov_a],
        )

    def test_32_historico_encerrado(self):

        movimentacoes = listar_movimentacoes_lote(
            **self.contexto(
                lote_id=self.lote_a.pk,
                situacao="encerrado",
            )
        )

        self.assertEqual(
            list(movimentacoes),
            [self.mov_encerrada],
        )

    # ======================================
    # INDICADORES
    # ======================================

    def test_33_resumo_individual(self):

        resumo = self.resumo_lote()

        self.assertEqual(
            resumo["quantidade_animais"],
            1,
        )

        self.assertEqual(
            resumo["capacidade"],
            10,
        )

        self.assertEqual(
            resumo["vagas_disponiveis"],
            9,
        )

        self.assertEqual(
            resumo["percentual_ocupacao"],
            10,
        )

    def test_34_resumo_lote_lotado(self):

        resumo = self.resumo_lote(
            self.lote_b
        )

        self.assertTrue(
            resumo["lotado"]
        )

        self.assertEqual(
            resumo["vagas_disponiveis"],
            0,
        )

    def test_35_resumo_sem_capacidade(self):

        resumo = self.resumo_lote(
            self.lote_sem_capacidade
        )

        self.assertIsNone(
            resumo["vagas_disponiveis"]
        )

        self.assertIsNone(
            resumo["percentual_ocupacao"]
        )

    def test_36_resumo_geral(self):

        resumo = obter_resumo_lotes(
            **self.contexto()
        )

        self.assertEqual(
            resumo["total_lotes"],
            6,
        )

        self.assertEqual(
            resumo["lotes_ativos"],
            5,
        )

        self.assertEqual(
            resumo["lotes_inativos"],
            1,
        )

        self.assertEqual(
            resumo["total_animais"],
            2,
        )

        self.assertEqual(
            resumo["lotes_lotados"],
            1,
        )

        self.assertEqual(
            resumo["capacidade_total"],
            131,
        )

        self.assertEqual(
            resumo["vagas_disponiveis"],
            129,
        )

    def test_37_resumo_operador_restrito(self):

        resumo = obter_resumo_lotes(
            **self.contexto(
                usuario=self.operador,
            )
        )

        self.assertEqual(
            resumo["total_lotes"],
            5,
        )

        self.assertEqual(
            resumo["lotes_ativos"],
            4,
        )

        self.assertEqual(
            resumo["capacidade_total"],
            31,
        )

    # ======================================
    # FILTROS INVÁLIDOS
    # ======================================

    def test_38_finalidade_invalida(self):

        with self.assertRaises(ValidationError):

            self.listar(
                filtros={
                    "finalidade": "inexistente",
                },
            )

    def test_39_situacao_invalida(self):

        with self.assertRaises(ValidationError):

            self.listar(
                filtros={
                    "situacao": "inexistente",
                },
            )

    def test_40_ocupacao_invalida(self):

        with self.assertRaises(ValidationError):

            self.listar(
                filtros={
                    "ocupacao": "inexistente",
                },
            )

    def test_41_identificador_invalido(self):

        with self.assertRaises(ValidationError):

            obter_lote(
                **self.contexto(
                    lote_id="abc",
                )
            )

    def test_42_historico_situacao_invalida(self):

        with self.assertRaises(ValidationError):

            listar_movimentacoes_lote(
                **self.contexto(
                    lote_id=self.lote_a.pk,
                    situacao="inexistente",
                )
            )

    # ======================================
    # DESEMPENHO
    # ======================================

    def test_43_sem_consultas_adicionais(self):

        lotes = list(
            self.listar()
        )

        with self.assertNumQueries(0):

            for lote in lotes:

                _ = lote.propriedade.nome

                _ = lote.propriedade.cliente.nome

                _ = lote.quantidade_animais

                _ = lote.quantidade_animais_ativos

    def test_44_historico_sem_n_mais_um(self):

        movimentacoes = list(
            listar_movimentacoes_lote(
                **self.contexto(
                    lote_id=self.lote_a.pk,
                )
            )
        )

        with self.assertNumQueries(0):

            for movimentacao in movimentacoes:

                _ = movimentacao.animal.identificacao

                _ = movimentacao.lote.nome

                _ = movimentacao.responsavel.username

    # ======================================
    # INTEGRIDADE E SEGURANÇA ADICIONAL
    # ======================================

    def test_45_cliente_inativo(self):

        Cliente.objects.filter(
            pk=self.cliente.pk,
        ).update(
            ativo=False,
        )

        with self.assertRaises(PermissionDenied):

            self.listar()

    def test_46_usuario_inativo(self):

        self.operador.is_active = False

        self.operador.save()

        with self.assertRaises(PermissionDenied):

            self.listar(
                usuario=self.operador,
            )

    def test_47_revogar_acesso_propriedade(self):

        PermissaoPropriedade.objects.filter(
            membro__usuario=self.operador,
            propriedade=self.propriedade,
        ).update(
            ativo=False,
        )

        self.assertEqual(
            self.listar(
                usuario=self.operador,
            ).count(),
            0,
        )

    def test_48_historico_lote_restrito(self):

        with self.assertRaises(Http404):

            listar_movimentacoes_lote(
                **self.contexto(
                    usuario=self.operador,
                    lote_id=self.lote_restrito.pk,
                )
            )

    def test_49_disponiveis_lote_externo(self):

        with self.assertRaises(Http404):

            listar_animais_disponiveis(
                **self.contexto(
                    lote_id=self.lote_externo.pk,
                )
            )

    def test_50_resumo_lote_inativo(self):

        resumo = self.resumo_lote(
            self.lote_inativo
        )

        self.assertFalse(
            resumo["ativo"]
        )

        self.assertEqual(
            resumo["vagas_disponiveis"],
            0,
        )

