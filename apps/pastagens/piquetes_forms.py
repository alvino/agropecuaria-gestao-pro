from django import forms
from django.core.exceptions import ValidationError
from .forms import AreaCadastroForm, ConfirmacaoForm
from .models import Pasto, Piquete
from . import selectors as s, services as svc


class PiqueteForm(AreaCadastroForm):
    pasto=forms.ModelChoiceField(queryset=Pasto.objects.none())
    def __init__(self,*args,piquete_id=None,pasto_id=None,**kwargs):
        super().__init__(*args,**kwargs)
        self.exigir('pastagens.change_piquete' if piquete_id is not None else 'pastagens.add_piquete')
        self.registro=s.obter_piquete(**self.contexto(),piquete_id=piquete_id) if piquete_id is not None else None
        self.configurar_forrageira(self.registro.forrageira_id if self.registro else None)
        qs=s.pastos_autorizados(**self.contexto()); self.fields['pasto'].queryset=qs.filter(ativo=True,modo='subdividido') if not self.registro else qs.filter(pk=self.registro.pasto_id)
        if self.registro:
            self.initial.update({k:getattr(self.registro,k) for k in self.fields if k!='propriedade'})
        if self.registro or pasto_id is not None:
            p=self.registro.pasto if self.registro else s.obter_pasto(**self.contexto(),pasto_id=pasto_id)
            self.fixar('pasto',p.pk); self.fixar('propriedade',p.propriedade_id)
    def clean(self):
        d=super().clean(); p=d.get('pasto'); prop=d.get('propriedade')
        if p and prop and p.propriedade_id!=prop.pk: self.add_error('pasto','Pasto de outra propriedade.')
        if not self.errors:
            obj=Piquete.objects.get(pk=self.registro.pk) if self.registro else Piquete()
            for k,val in d.items():
                if k!='propriedade': setattr(obj,k,val)
            try: obj.full_clean()
            except ValidationError as exc: raise ValidationError(exc.messages)
        return d
    def save(self):
        d=self.dados_area(); p=d.pop('pasto'); d['pasto_id']=p.pk
        return svc.editar_piquete(piquete_id=self.registro.pk,**d) if self.registro else svc.cadastrar_piquete(**d)


class AtividadePiqueteForm(ConfirmacaoForm):
    def __init__(self,*args,piquete_id,ativo,**kwargs):
        super().__init__(*args,**kwargs); self.exigir('pastagens.change_piquete')
        if type(ativo) is not bool: raise ValidationError('Situação inválida.')
        self.ativo=ativo; self.registro=s.obter_piquete(**self.contexto(),piquete_id=piquete_id)
    def save(self):
        self.dados_validos(); return svc.alterar_atividade_piquete(**self.operacional(self.registro.pasto.propriedade),pasto_id=self.registro.pasto_id,piquete_id=self.registro.pk,ativo=self.ativo)
