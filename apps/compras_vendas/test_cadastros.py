from django.test import TestCase, RequestFactory
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
from django.urls import reverse
from types import SimpleNamespace
from apps.propriedades.models import Cliente, Propriedade, MembroCliente
from .models import PessoaComercial
from . import services as s, selectors as sel, views
from .forms import PessoaForm

class CadastroComercialTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.c=Cliente.objects.create(nome='Comercial')
        cls.p=Propriedade.objects.create(cliente=cls.c,nome='Fazenda',municipio='Goiânia',estado='GO')
        cls.externo=Cliente.objects.create(nome='Externo')
        cls.u=get_user_model().objects.create_user(username='cv_admin', email='cv_admin@example.com',password='teste')
        cls.consulta=get_user_model().objects.create_user(username='cv_consulta', email='cv_consulta@example.com',password='teste')
        for u,papel in [(cls.u,MembroCliente.Papel.ADMINISTRADOR),(cls.consulta,MembroCliente.Papel.CONSULTA)]: MembroCliente.objects.create(cliente=cls.c,usuario=u,papel=papel)
    def ctx(self,u=None): return dict(usuario=u or self.u,cliente_id=self.c.pk,propriedade_id=self.p.pk)
    def criar(self,**dados): return s.cadastrar(**self.ctx(),dados=dict({'nome':'Fornecedor','tipo':'F','fornecedor':True},**dados))
    def test_cadastro(self): self.assertTrue(self.criar().ativo)
    def test_dupla_finalidade(self):
        p=self.criar(comprador=True)
        for g in ('fornecedores','compradores'): self.assertEqual(sel.pessoas(**self.ctx(),grupo=g).get(),p)
    def test_sem_finalidade(self):
        with self.assertRaises(ValidationError): self.criar(fornecedor=False)
    def test_documento_normalizado(self): self.assertEqual(self.criar(documento='123.456.789-00').documento,'12345678900')
    def test_documento_invalido(self):
        with self.assertRaises(ValidationError): self.criar(documento='123')
    def test_documento_duplicado(self):
        self.criar(documento='12345678900')
        with self.assertRaises(ValidationError): self.criar(documento='123.456.789-00')
    def test_documentos_ausentes(self): self.criar(); self.criar(); self.assertEqual(PessoaComercial.objects.count(),2)
    def test_edicao(self): self.assertEqual(s.editar(**self.ctx(),pk=self.criar().pk,dados={'nome':'Novo'}).nome,'Novo')
    def test_inativacao(self):
        p=self.criar(); s.alterar_situacao(**self.ctx(),pk=p.pk,ativo=False); self.assertFalse(sel.pessoas(**self.ctx()).exists()); self.assertTrue(sel.pessoas(**self.ctx(),situacao='inativos').exists())
    def test_reativacao(self):
        p=self.criar(); s.alterar_situacao(**self.ctx(),pk=p.pk,ativo=False); self.assertTrue(s.alterar_situacao(**self.ctx(),pk=p.pk,ativo=True).ativo)
    def test_consulta(self):
        self.criar(); self.assertEqual(sel.pessoas(**self.ctx(self.consulta)).count(),1)
        with self.assertRaises(PermissionDenied): s.cadastrar(**self.ctx(self.consulta),dados={'nome':'X'})
    def test_externo(self):
        p=PessoaComercial.objects.create(cliente=self.externo,nome='Externo',tipo='F',comprador=True)
        with self.assertRaises(Http404): sel.obter(**self.ctx(),pk=p.pk)
        with self.assertRaises(Http404): s.editar(**self.ctx(),pk=p.pk,dados={'nome':'X'})
    def test_campo_proibido(self):
        with self.assertRaises(ValidationError): s.editar(**self.ctx(),pk=self.criar().pk,dados={'cliente_id':self.externo.pk})
    def test_formulario(self):
        f=PessoaForm({'nome':'Empresa','tipo':'J','documento':'12.345.678/0001-90','fornecedor':'on'},instance=PessoaComercial(cliente=self.c)); self.assertTrue(f.is_valid(),f.errors)
    def test_painel(self):
        r=RequestFactory().get('/compras-vendas/'); r.user=self.u; r.contexto_ativo=SimpleNamespace(cliente=self.c,propriedade=self.p)
        # Exercita view sem depender da sessão; isola renderização de context processors globais.
        from unittest.mock import patch
        with patch('apps.compras_vendas.views.render') as render:
            views.painel(r); self.assertEqual(render.call_args.args[1],'compras_vendas/painel.html')
    def test_anonimo(self): self.assertEqual(self.client.get(reverse('compras_vendas:painel')).status_code,302)
    def test_post_obrigatorio(self):
        r=RequestFactory().get('/'); r.user=self.u; self.assertEqual(views.situacao(r,pk=1,ativo=False).status_code,405)
