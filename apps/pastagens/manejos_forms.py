from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from .forms import RegistroAreaForm,data,texto
from .models import ManejoPastagem
from . import services as svc, validators as v


class ManejoPastagemForm(RegistroAreaForm):
    data_manejo=data('Data do manejo')
    tipo=forms.ChoiceField(choices=ManejoPastagem.Tipo.choices)
    descricao=texto('Descrição',required=True)
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs); self.exigir('pastagens.add_manejopastagem'); self.initial.setdefault('data_manejo',timezone.localdate())
    def clean(self):
        d=super().clean()
        if not self.errors:
            try: v.validar_manejo(ManejoPastagem(responsavel=self.usuario,**{k:x for k,x in d.items() if k!='propriedade'}))
            except ValidationError as exc: raise ValidationError(exc.messages)
        return d
    def save(self): return svc.registrar_manejo(**self.dados_registro())
