from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from apps.lotes.models import Lote
from .forms import RegistroAreaForm, ConfirmacaoForm, data, texto
from .models import OcupacaoPastagem, Pasto, Piquete
from . import selectors as s, services as svc, validators as v


class EntradaOcupacaoForm(RegistroAreaForm):
    ocupacao=True
    lote=forms.ModelChoiceField(queryset=Lote.objects.none())
    data_entrada=data('Data de entrada')
    confirmacao=forms.BooleanField(label='Confirmo a entrada')
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs); self.exigir('pastagens.add_ocupacaopastagem')
        self.fields['lote'].queryset=s.listar_lotes_disponiveis(**self.contexto())
        self.initial.setdefault('data_entrada',timezone.localdate())
    def clean(self):
        d=super().clean()
        if not self.errors:
            try: v.validar_entrada(OcupacaoPastagem(pasto=d['pasto'],piquete=d['piquete'],lote=d['lote'],data_entrada=d['data_entrada'],responsavel=self.usuario,observacoes=d['observacoes']))
            except ValidationError as exc: raise ValidationError(exc.messages)
        return d
    def save(self):
        d=self.dados_registro(); d.pop('confirmacao'); d['lote_id']=d.pop('lote').pk; return svc.registrar_entrada(**d)


class TransicaoOcupacaoForm(ConfirmacaoForm):
    observacoes=texto('Observações')
    def __init__(self,*args,ocupacao_id,**kwargs):
        super().__init__(*args,**kwargs); self.exigir('pastagens.change_ocupacaopastagem')
        self.registro=s.obter_registro(**self.contexto(),modelo=OcupacaoPastagem,registro_id=ocupacao_id)
        if not self.registro.aberta: raise ValidationError('Ocupação encerrada.')
    def dados_transicao(self):
        d=self.dados_validos(); d.pop('confirmacao'); return dict(self.operacional(self.registro.pasto.propriedade),ocupacao_id=self.registro.pk,**d)


class SaidaOcupacaoForm(TransicaoOcupacaoForm):
    data_saida=data('Data de saída')
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs); self.initial.setdefault('data_saida',timezone.localdate())
    def clean(self):
        d=super().clean()
        if d.get('data_saida'): v.validar_saida(ocupacao=self.registro,data_saida=d['data_saida'],responsavel=self.usuario)
        return d
    def save(self): return svc.registrar_saida(**self.dados_transicao())


class TransferenciaOcupacaoForm(TransicaoOcupacaoForm):
    pasto_destino=forms.ModelChoiceField(queryset=Pasto.objects.none())
    piquete_destino=forms.ModelChoiceField(queryset=Piquete.objects.none(),required=False)
    data_transferencia=data('Data da transferência')
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs); self.exigir('pastagens.add_ocupacaopastagem')
        ctx=dict(self.contexto(),propriedade_id=self.registro.pasto.propriedade_id)
        self.fields['pasto_destino'].queryset=s.pastos_autorizados(**ctx).filter(ativo=True)
        self.fields['piquete_destino'].queryset=s.piquetes_autorizados(**ctx).filter(ativo=True,pasto__ativo=True)
        self.initial.setdefault('data_transferencia',timezone.localdate())
    def clean(self):
        d=super().clean(); p=d.get('pasto_destino'); q=d.get('piquete_destino'); dt=d.get('data_transferencia')
        if dt: v.validar_saida(ocupacao=self.registro,data_saida=dt,responsavel=self.usuario)
        if p:
            v.validar_area_operacional(pasto=p,piquete=q,ocupacao=True)
            if p.pk==self.registro.pasto_id and (q.pk if q else None)==self.registro.piquete_id: raise ValidationError('Destino igual à origem.')
        return d
    def save(self):
        d=self.dados_transicao(); d['pasto_destino_id']=d.pop('pasto_destino').pk; q=d.pop('piquete_destino'); d['piquete_destino_id']=q.pk if q else None; return svc.transferir_lote(**d)
