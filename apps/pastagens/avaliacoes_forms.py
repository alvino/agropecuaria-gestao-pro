from decimal import Decimal
from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from .forms import RegistroAreaForm,data,texto
from .models import AvaliacaoPastagem
from . import services as svc, validators as v


class AvaliacaoPastagemForm(RegistroAreaForm):
    data_avaliacao=data('Data da avaliação')
    condicao=forms.ChoiceField(choices=AvaliacaoPastagem.Condicao.choices)
    altura_cm=forms.DecimalField(max_digits=12,decimal_places=3,min_value=Decimal('0.001'),required=False,label='Altura (cm)')
    massa_seca_kg_ha=forms.DecimalField(max_digits=12,decimal_places=3,min_value=Decimal('0'),required=False,label='Massa seca (kg/ha)')
    descricao=texto('Descrição')
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs); self.exigir('pastagens.add_avaliacaopastagem'); self.initial.setdefault('data_avaliacao',timezone.localdate())
    def clean(self):
        d=super().clean()
        if not self.errors:
            try: v.validar_avaliacao(AvaliacaoPastagem(responsavel=self.usuario,**{k:x for k,x in d.items() if k!='propriedade'}))
            except ValidationError as exc: raise ValidationError(exc.messages)
        return d
    def save(self): return svc.registrar_avaliacao(**self.dados_registro())
