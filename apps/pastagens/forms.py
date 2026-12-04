from django import forms
from django.core.exceptions import ValidationError, PermissionDenied
from django.utils import timezone
from apps.propriedades.contexto import normalizar_id
from apps.propriedades.models import Propriedade
from . import selectors as s, services as svc, validators as v
from .models import Forrageira, Pasto, Piquete
from django.db.models import Q
from decimal import Decimal


def data(label, required=True):
    return forms.DateField(label=label, required=required, input_formats=['%Y-%m-%d','%d/%m/%Y'], widget=forms.DateInput(format='%Y-%m-%d', attrs={'type':'date'}))


def texto(label, required=False):
    return forms.CharField(label=label, required=required, max_length=5000, widget=forms.Textarea(attrs={'rows':3}))


class ContextoForm(forms.Form):
    def __init__(self,*args,usuario,cliente_id,propriedade_id=None,**kwargs):
        self.usuario=usuario
        self.cliente_id=normalizar_id(cliente_id)
        self.propriedade_id=normalizar_id(propriedade_id) if propriedade_id is not None else None
        if not self.cliente_id or (propriedade_id is not None and not self.propriedade_id):
            raise PermissionDenied('Contexto inválido.')
        super().__init__(*args,**kwargs)
        self.exigir('pastagens.view_forrageira')
        self.propriedades=s._propriedades(usuario,self.cliente_id,self.propriedade_id)
        for f in self.fields.values():
            f.widget.attrs['class']='form-check-input' if isinstance(f.widget,forms.CheckboxInput) else 'form-select' if isinstance(f.widget,forms.Select) else 'form-control'
    def exigir(self,*permissoes):
        s._permissoes(self.usuario,self.cliente_id,*permissoes)
    def contexto_cliente(self):
        return dict(usuario=self.usuario,cliente_id=self.cliente_id)
    def contexto(self):
        return dict(self.contexto_cliente(),propriedade_id=self.propriedade_id)
    def dados_validos(self):
        if not self.is_bound or not self.is_valid():
            raise ValidationError('Formulário inválido.')
        return self.cleaned_data.copy()
    def operacional(self,propriedade):
        return dict(self.contexto_cliente(),propriedade_id=propriedade.pk,propriedade_ativa_id=self.propriedade_id)
    def fixar(self,nome,valor):
        self.fields[nome].initial=valor
        self.initial[nome]=valor
        self.fields[nome].disabled=True


class PropriedadeForm(ContextoForm):
    propriedade=forms.ModelChoiceField(queryset=Propriedade.objects.none(),label='Propriedade')
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields['propriedade'].queryset=self.propriedades
        if self.propriedade_id is not None:
            self.fixar('propriedade',self.propriedade_id)


class AreaCadastroForm(PropriedadeForm):
    nome=forms.CharField(max_length=100)
    codigo=forms.CharField(max_length=30,required=False,label='Código')
    area_hectares=forms.DecimalField(max_digits=12,decimal_places=3,min_value=Decimal('0.001'),label='Área (ha)')
    forrageira=forms.ModelChoiceField(queryset=Forrageira.objects.none(),required=False)
    capacidade_ua_ha=forms.DecimalField(max_digits=12,decimal_places=3,min_value=Decimal('0.001'),required=False,label='Capacidade (UA/ha)')
    descanso_previsto_dias=forms.IntegerField(min_value=0,max_value=3650,required=False,label='Descanso previsto (dias)')
    observacoes=texto('Observações')
    def configurar_forrageira(self,anterior=None):
        self.fields['forrageira'].queryset=s.forrageiras_autorizadas(**self.contexto_cliente()).filter(Q(ativo=True)|Q(pk=anterior))
    def dados_area(self):
        d=self.dados_validos(); p=d.pop('propriedade'); f=d.pop('forrageira'); return dict(self.operacional(p),forrageira_id=f.pk if f else None,**d)


class RegistroAreaForm(PropriedadeForm):
    pasto=forms.ModelChoiceField(queryset=Pasto.objects.none())
    piquete=forms.ModelChoiceField(queryset=Piquete.objects.none(),required=False)
    observacoes=texto('Observações')
    ocupacao=False
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields['pasto'].queryset=s.pastos_autorizados(**self.contexto()).filter(ativo=True)
        self.fields['piquete'].queryset=s.piquetes_autorizados(**self.contexto()).filter(ativo=True,pasto__ativo=True)
    def clean(self):
        d=super().clean(); p=d.get('pasto'); q=d.get('piquete'); prop=d.get('propriedade')
        if p and prop:
            if p.propriedade_id!=prop.pk: self.add_error('pasto','Pasto de outra propriedade.')
            else: v.validar_area_operacional(pasto=p,piquete=q,ocupacao=self.ocupacao)
        return d
    def dados_registro(self):
        d=self.dados_validos(); prop=d.pop('propriedade'); p=d.pop('pasto'); q=d.pop('piquete'); return dict(self.operacional(prop),pasto_id=p.pk,piquete_id=q.pk if q else None,**d)


class ConfirmacaoForm(ContextoForm):
    confirmacao=forms.BooleanField(label='Confirmo a operação')
