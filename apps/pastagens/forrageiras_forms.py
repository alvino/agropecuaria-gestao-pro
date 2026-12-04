from django import forms
from django.core.exceptions import ValidationError
from .forms import ContextoForm, ConfirmacaoForm, texto
from . import selectors as s, services as svc


class ForrageiraForm(ContextoForm):
    nome=forms.CharField(max_length=150)
    nome_cientifico=forms.CharField(max_length=180,required=False,label='Nome científico')
    cultivar=forms.CharField(max_length=100,required=False)
    observacoes=texto('Observações')
    def __init__(self,*args,forrageira_id=None,**kwargs):
        super().__init__(*args,**kwargs)
        self.exigir('pastagens.change_forrageira' if forrageira_id is not None else 'pastagens.add_forrageira')
        self.registro=s.obter_forrageira(**self.contexto_cliente(),forrageira_id=forrageira_id) if forrageira_id is not None else None
        if self.registro:
            self.initial.update({k:getattr(self.registro,k) for k in self.fields})
    def clean(self):
        d=super().clean()
        if d.get('nome') and s.forrageiras_autorizadas(**self.contexto_cliente()).filter(nome__iexact=d['nome'],cultivar__iexact=d.get('cultivar','')).exclude(pk=self.registro.pk if self.registro else None).exists():
            self.add_error('nome','Forrageira já cadastrada.')
        return d
    def save(self):
        d=dict(self.contexto_cliente(),**self.dados_validos())
        return svc.editar_forrageira(forrageira_id=self.registro.pk,**d) if self.registro else svc.cadastrar_forrageira(**d)


class AtividadeForrageiraForm(ConfirmacaoForm):
    def __init__(self,*args,forrageira_id,ativo,**kwargs):
        super().__init__(*args,**kwargs); self.exigir('pastagens.change_forrageira')
        if type(ativo) is not bool: raise ValidationError('Situação inválida.')
        self.ativo=ativo; self.registro=s.obter_forrageira(**self.contexto_cliente(),forrageira_id=forrageira_id)
    def save(self):
        self.dados_validos(); return svc.alterar_atividade_forrageira(**self.contexto_cliente(),forrageira_id=self.registro.pk,ativo=self.ativo)
