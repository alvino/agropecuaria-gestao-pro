from django import forms
from django.core.exceptions import ValidationError
from .forms import AreaCadastroForm, ConfirmacaoForm
from .models import Pasto
from . import selectors as s, services as svc


class PastoForm(AreaCadastroForm):
    modo=forms.ChoiceField(choices=Pasto.Modo.choices,initial=Pasto.Modo.DIRETO)
    def __init__(self,*args,pasto_id=None,**kwargs):
        super().__init__(*args,**kwargs)
        self.exigir('pastagens.change_pasto' if pasto_id is not None else 'pastagens.add_pasto')
        self.registro=s.obter_pasto(**self.contexto(),pasto_id=pasto_id) if pasto_id is not None else None
        self.configurar_forrageira(self.registro.forrageira_id if self.registro else None)
        if self.registro:
            self.initial.update({k:getattr(self.registro,k) for k in self.fields if k!='propriedade'})
            self.fixar('propriedade',self.registro.propriedade_id)
    def clean(self):
        d=super().clean()
        if not self.errors:
            obj=self.registro or Pasto(); obj= Pasto.objects.get(pk=obj.pk) if obj.pk else obj
            for k,val in d.items(): setattr(obj,k,val)
            try: obj.full_clean()
            except ValidationError as exc: raise ValidationError(exc.messages)
        return d
    def save(self):
        d=self.dados_area(); return svc.editar_pasto(pasto_id=self.registro.pk,**d) if self.registro else svc.cadastrar_pasto(**d)


class AtividadePastoForm(ConfirmacaoForm):
    def __init__(self,*args,pasto_id,ativo,**kwargs):
        super().__init__(*args,**kwargs); self.exigir('pastagens.change_pasto')
        if type(ativo) is not bool: raise ValidationError('Situação inválida.')
        self.ativo=ativo; self.registro=s.obter_pasto(**self.contexto(),pasto_id=pasto_id)
    def save(self):
        self.dados_validos(); return svc.alterar_atividade_pasto(**self.operacional(self.registro.propriedade),pasto_id=self.registro.pk,ativo=self.ativo)
