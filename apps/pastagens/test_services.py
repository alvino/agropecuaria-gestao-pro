from datetime import timedelta
from unittest.mock import patch
from django.core.exceptions import ValidationError, PermissionDenied
from django.test import TestCase
from . import services as s, test_validators
from .models import OcupacaoPastagem, Pasto, Piquete, Forrageira
from apps.lotes.models import Lote


class PastagensServicesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        test_validators.PastagensValidatorsTests.setUpTestData.__func__(cls)

    def cliente_ctx(self, **extras):
        return dict(dict(usuario=self.admin,cliente_id=self.cliente.pk),**extras)

    def ctx(self, **extras):
        return dict(self.cliente_ctx(propriedade_id=self.propriedade.pk),**extras)

    def entrada(self, **extras):
        return s.registrar_entrada(**self.ctx(**dict(dict(pasto_id=self.pasto.pk,lote_id=self.lote.pk),**extras)))

    def transferir(self, o, **extras):
        return s.transferir_lote(**self.ctx(**dict(dict(ocupacao_id=o.pk,pasto_destino_id=self.subdividido.pk,piquete_destino_id=self.piquete.pk),**extras)))

    def test_01_forrageira(self):
        f=s.cadastrar_forrageira(**self.cliente_ctx(),nome=' Capim teste ')
        self.assertEqual(f.nome,'Capim teste')

    def test_02_editar_forrageira(self):
        f=s.editar_forrageira(**self.cliente_ctx(),forrageira_id=self.forrageira.pk,nome='Novo nome')
        self.assertEqual(f.nome,'Novo nome')

    def test_03_atividade_forrageira(self):
        for ativo in (False,True):
            self.assertEqual(s.alterar_atividade_forrageira(**self.cliente_ctx(),forrageira_id=self.forrageira.pk,ativo=ativo).ativo,ativo)

    def test_04_forrageira_externa(self):
        with self.assertRaises(ValidationError):
            s.editar_forrageira(**self.cliente_ctx(),forrageira_id=self.forrageira_externa.pk,nome='Teste')

    def test_05_pasto(self):
        p=s.cadastrar_pasto(**self.ctx(),nome='Novo',area_hectares='5.125',forrageira_id=self.forrageira.pk)
        self.assertEqual(p.propriedade_id,self.propriedade.pk)

    def test_06_pasto_forrageira_externa(self):
        with self.assertRaises(ValidationError):
            s.cadastrar_pasto(**self.ctx(),nome='Novo',area_hectares='5',forrageira_id=self.forrageira_externa.pk)

    def test_07_editar_pasto(self):
        p=s.editar_pasto(**self.ctx(),pasto_id=self.pasto.pk,nome='Novo nome',area_hectares='25')
        self.assertEqual(p.area_hectares,25)

    def test_08_reduzir_area(self):
        with self.assertRaises(ValidationError):
            s.editar_pasto(**self.ctx(),pasto_id=self.subdividido.pk,nome='Teste',area_hectares='9',modo='subdividido')

    def test_09_atividade_pasto(self):
        for ativo in (False,True):
            self.assertEqual(s.alterar_atividade_pasto(**self.ctx(),pasto_id=self.pasto.pk,ativo=ativo).ativo,ativo)

    def test_10_pasto_ocupado(self):
        self.entrada()
        with self.assertRaises(ValidationError):
            s.alterar_atividade_pasto(**self.ctx(),pasto_id=self.pasto.pk,ativo=False)

    def test_11_piquete(self):
        q=s.cadastrar_piquete(**self.ctx(),pasto_id=self.subdividido.pk,nome='Novo',area_hectares='10')
        self.assertEqual(q.pasto_id,self.subdividido.pk)

    def test_12_excesso_area(self):
        with self.assertRaises(ValidationError):
            s.cadastrar_piquete(**self.ctx(),pasto_id=self.subdividido.pk,nome='Novo',area_hectares='11')

    def test_13_editar_piquete(self):
        q=s.editar_piquete(**self.ctx(),pasto_id=self.subdividido.pk,piquete_id=self.piquete.pk,nome='Novo nome',area_hectares='20')
        self.assertEqual(q.area_hectares,20)

    def test_14_atividade_piquete(self):
        for ativo in (False,True):
            self.assertEqual(s.alterar_atividade_piquete(**self.ctx(),pasto_id=self.subdividido.pk,piquete_id=self.piquete.pk,ativo=ativo).ativo,ativo)

    def test_15_entrada(self):
        self.assertTrue(self.entrada().aberta)

    def test_16_entrada_piquete(self):
        self.assertEqual(self.entrada(pasto_id=self.subdividido.pk,piquete_id=self.piquete.pk).piquete_id,self.piquete.pk)

    def test_17_duplicidade(self):
        self.entrada()
        with self.assertRaises(ValidationError): self.entrada()
        self.assertEqual(OcupacaoPastagem.objects.count(),1)

    def test_18_lote_externo(self):
        with self.assertRaises(ValidationError): self.entrada(lote_id=self.lote_externo.pk)

    def test_19_data_futura(self):
        with self.assertRaises(ValidationError): self.entrada(data_entrada=self.hoje+timedelta(days=1))

    def test_20_saida(self):
        o=self.entrada()
        o=s.registrar_saida(**self.ctx(),ocupacao_id=o.pk)
        self.assertEqual(o.data_saida,self.hoje)
        self.assertEqual(o.responsavel_saida_id,self.admin.pk)

    def test_21_saida_repetida(self):
        o=self.entrada()
        s.registrar_saida(**self.ctx(),ocupacao_id=o.pk)
        with self.assertRaises(ValidationError): s.registrar_saida(**self.ctx(),ocupacao_id=o.pk)

    def test_22_saida_lote_inativo(self):
        o=self.entrada()
        Lote.objects.filter(pk=self.lote.pk).update(ativo=False)
        self.assertFalse(s.registrar_saida(**self.ctx(),ocupacao_id=o.pk).aberta)

    def test_23_transferencia(self):
        o=self.entrada(data_entrada=self.hoje-timedelta(days=1))
        nova=self.transferir(o)
        o.refresh_from_db()
        self.assertEqual(o.data_saida,nova.data_entrada)
        self.assertEqual(nova.lote_id,o.lote_id)
        self.assertTrue(nova.aberta)

    def test_24_transferencia_mesmo_destino(self):
        o=self.entrada()
        with self.assertRaises(ValidationError): self.transferir(o,pasto_destino_id=self.pasto.pk,piquete_destino_id=None)
        o.refresh_from_db()
        self.assertTrue(o.aberta)

    def test_25_rollback_destino_inativo(self):
        o=self.entrada()
        Piquete.objects.filter(pk=self.piquete.pk).update(ativo=False)
        with self.assertRaises(ValidationError): self.transferir(o)
        o.refresh_from_db()
        self.assertTrue(o.aberta)
        self.assertEqual(OcupacaoPastagem.objects.count(),1)

    def test_26_rollback_falha_gravacao(self):
        o=self.entrada()
        with patch.object(s,'_entrada',side_effect=ValidationError('Falha simulada')):
            with self.assertRaises(ValidationError): self.transferir(o)
        o.refresh_from_db()
        self.assertTrue(o.aberta)

    def test_27_avaliacao(self):
        a=s.registrar_avaliacao(**self.ctx(),pasto_id=self.pasto.pk,condicao='boa',massa_seca_kg_ha='0')
        self.assertEqual(a.massa_seca_kg_ha,0)

    def test_28_manejo(self):
        m=s.registrar_manejo(**self.ctx(),pasto_id=self.pasto.pk,tipo='rocada',descricao='Teste')
        self.assertEqual(m.responsavel_id,self.admin.pk)

    def test_29_consulta_bloqueada(self):
        with self.assertRaises(PermissionDenied): self.entrada(usuario=self.consulta)

    def test_30_restrito_bloqueado(self):
        with self.assertRaises(PermissionDenied): self.entrada(usuario=self.restrito)

    def test_31_propriedade_ativa(self):
        with self.assertRaises(PermissionDenied): self.entrada(propriedade_ativa_id=self.propriedade_externa.pk)

    def test_32_atividade_invalida(self):
        with self.assertRaises(ValidationError): s.alterar_atividade_pasto(**self.ctx(),pasto_id=self.pasto.pk,ativo='false')
