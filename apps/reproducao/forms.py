from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.contrib.auth import get_user_model
from django.utils import timezone
from apps.propriedades.models import Propriedade
from apps.propriedades.acesso_permissions import obter_propriedades_autorizadas
from apps.propriedades.contexto import normalizar_id
from apps.usuarios.permissions import possui_permissao
from apps.lotes.models import Lote
from .models import ProtocoloIATF, EtapaProtocoloIATF
from . import services, selectors
from .permissions import exigir_acesso_protocolo


def campo_data(label, required=True):
    return forms.DateField(label=label, required=required, input_formats=['%Y-%m-%d', '%d/%m/%Y'],
                           widget=forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}))


def texto(label, limite=5000, required=False):
    return forms.CharField(label=label, max_length=limite, required=required,
                           widget=forms.Textarea(attrs={'rows': 3}))


class ContextoForm(forms.Form):
    def __init__(self, *args, usuario, cliente_id, propriedade_id=None, **kwargs):
        self.usuario = usuario
        self.cliente_id = normalizar_id(cliente_id)
        self.propriedade_id = normalizar_id(propriedade_id) if propriedade_id is not None else None
        if self.cliente_id is None or (propriedade_id is not None and self.propriedade_id is None):
            raise ValidationError('Contexto inválido.')
        super().__init__(*args, **kwargs)
        self.exigir('reproducao.view_protocoloiatf')
        self.propriedades = obter_propriedades_autorizadas(usuario=usuario, cliente_id=self.cliente_id)
        if self.propriedade_id is not None:
            self.propriedades = self.propriedades.filter(pk=self.propriedade_id)
        for field in self.fields.values():
            w = field.widget
            w.attrs['class'] = ('form-check-input' if isinstance(w, forms.CheckboxInput) else
                                'form-select' if isinstance(w, forms.Select) else 'form-control')

    def exigir(self, *permissoes):
        if not all(possui_permissao(self.usuario, p, cliente_id=self.cliente_id) for p in permissoes):
            raise PermissionDenied('Operação não autorizada.')

    def contexto(self):
        return dict(usuario=self.usuario, cliente_id=self.cliente_id, propriedade_id=self.propriedade_id)

    def dados_validos(self):
        if not self.is_bound or not self.is_valid():
            raise ValidationError('Formulário inválido.')
        return self.cleaned_data.copy()


class ProtocoloFormBase(ContextoForm):
    def __init__(self, *args, protocolo_id, permissao='reproducao.change_protocoloiatf', **kwargs):
        super().__init__(*args, **kwargs)
        self.protocolo = selectors.obter_protocolo(**self.contexto(), protocolo_id=protocolo_id)
        exigir_acesso_protocolo(usuario=self.usuario, cliente_id=self.cliente_id,
            protocolo=self.protocolo, propriedade_ativa_id=self.propriedade_id, permissao=permissao)

    def contexto(self):
        dados = super().contexto()
        if hasattr(self, 'protocolo'):
            dados['protocolo_id'] = self.protocolo.pk
        return dados

    def exigir_situacao(self, situacao):
        if self.protocolo.situacao != situacao:
            raise ValidationError('Situação do protocolo incompatível com a operação.')


class ProtocoloIATFForm(ContextoForm):
    propriedade = forms.ModelChoiceField(queryset=Propriedade.objects.none())
    nome = forms.CharField(max_length=150)
    codigo = forms.CharField(max_length=30, required=False)
    lote_referencia = forms.ModelChoiceField(queryset=Lote.objects.none(), required=False)
    data_inicio = campo_data('Data de início')
    medico_veterinario = forms.CharField(max_length=150, required=False, label='Médico-veterinário')
    observacoes = texto('Observações')

    def __init__(self, *args, protocolo_id=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.protocolo = None
        self.fields['propriedade'].queryset = self.propriedades
        if protocolo_id is not None:
            self.protocolo = selectors.obter_protocolo(**self.contexto(), protocolo_id=protocolo_id)
            self.exigir('reproducao.change_protocoloiatf')
            if self.protocolo.situacao != ProtocoloIATF.Situacao.PLANEJADO:
                raise ValidationError('Somente planejamentos podem ser editados.')
            self.initial.update({k: getattr(self.protocolo, k) for k in ('nome','codigo','data_inicio','medico_veterinario','observacoes')})
            self.initial.update(propriedade=self.protocolo.propriedade_id, lote_referencia=self.protocolo.lote_referencia_id)
            self.fields['propriedade'].disabled = True
        else:
            self.exigir('reproducao.add_protocoloiatf')
            self.initial.setdefault('data_inicio', timezone.localdate())
            if self.propriedade_id is not None:
                self.initial['propriedade'] = self.propriedade_id
                self.fields['propriedade'].disabled = True
        if possui_permissao(self.usuario, 'lotes.view_lote', cliente_id=self.cliente_id):
            qs = Lote.objects.filter(propriedade__in=self.propriedades, ativo=True)
            self.fields['lote_referencia'].queryset = qs.order_by('nome','pk')
        else:
            self.fields['lote_referencia'].disabled = True

    def clean(self):
        d = super().clean()
        p, l = d.get('propriedade'), d.get('lote_referencia')
        if p and l and l.propriedade_id != p.pk:
            self.add_error('lote_referencia', 'Selecione um lote da mesma propriedade.')
        return d

    def save(self):
        d = self.dados_validos()
        p, l = d.pop('propriedade'), d.pop('lote_referencia')
        d['lote_referencia_id'] = l.pk if l else None
        if self.protocolo:
            # Não apagar referência invisível por falta de permissão.
            if self.fields['lote_referencia'].disabled and self.protocolo.lote_referencia_id:
                raise PermissionDenied('Edição exige acesso ao lote de referência.')
            return services.editar_protocolo(**self.contexto(), protocolo_id=self.protocolo.pk, **d)
        return services.cadastrar_protocolo(usuario=self.usuario, cliente_id=self.cliente_id,
            propriedade_id=p.pk, propriedade_ativa_id=self.propriedade_id, **d)


class FiltroProtocolosForm(ContextoForm):
    busca = forms.CharField(required=False, max_length=150)
    propriedade = forms.ModelChoiceField(queryset=Propriedade.objects.none(), required=False)
    responsavel = forms.ModelChoiceField(queryset=get_user_model().objects.none(), required=False, label='Responsável')
    situacao = forms.ChoiceField(required=False, choices=[('', 'Todas'), ('abertos','Abertos'), *ProtocoloIATF.Situacao.choices])
    data_inicio = campo_data('De', False)
    data_fim = campo_data('Até', False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['propriedade'].queryset = self.propriedades
        ids = selectors.protocolos_autorizados(**self.contexto()).order_by().values('responsavel_id')
        self.fields['responsavel'].queryset = get_user_model().objects.filter(pk__in=ids).order_by('username')

    def clean(self):
        d = super().clean()
        if d.get('data_inicio') and d.get('data_fim') and d['data_inicio'] > d['data_fim']:
            self.add_error('data_fim','Período inválido.')
        return d

    def obter_filtros(self):
        d = self.dados_validos()
        for k in ('propriedade','responsavel'):
            d[k] = d[k].pk if d[k] else None
        return d


class EtapaProtocoloForm(ProtocoloFormBase):
    nome = forms.CharField(max_length=150)
    ordem = forms.IntegerField(min_value=1)
    tipo = forms.ChoiceField(choices=EtapaProtocoloIATF.Tipo.choices)
    data_prevista = campo_data('Data prevista')
    descricao = texto('Descrição')

    def __init__(self, *args, etapa_id=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.exigir_situacao(ProtocoloIATF.Situacao.PLANEJADO)
        self.exigir('reproducao.change_etapaprotocoloiatf' if etapa_id is not None else 'reproducao.add_etapaprotocoloiatf')
        self.etapa = None
        if etapa_id is not None:
            from django.shortcuts import get_object_or_404
            self.etapa = get_object_or_404(selectors.listar_etapas_protocolo(**self.contexto()), pk=normalizar_id(etapa_id))
            self.initial.update({k:getattr(self.etapa,k) for k in self.fields})

    def clean_data_prevista(self):
        d = self.cleaned_data['data_prevista']
        if d < self.protocolo.data_inicio:
            raise ValidationError('Data anterior ao início do protocolo.')
        return d

    def clean_ordem(self):
        n = self.cleaned_data['ordem']
        qs = self.protocolo.etapas.filter(ordem=n)
        if self.etapa:
            qs = qs.exclude(pk=self.etapa.pk)
        if qs.exists():
            raise ValidationError('Ordem já utilizada.')
        return n

    def save(self):
        d = self.dados_validos()
        if self.etapa:
            return services.editar_etapa(**self.contexto(), etapa_id=self.etapa.pk, **d)
        return services.cadastrar_etapa(**self.contexto(), **d)


class CancelamentoProtocoloForm(ProtocoloFormBase):
    justificativa = texto('Justificativa', required=True)
    confirmacao = forms.BooleanField(label='Confirmo o cancelamento')

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        exigir_acesso_protocolo(usuario=self.usuario, cliente_id=self.cliente_id, protocolo=self.protocolo,
            propriedade_ativa_id=self.propriedade_id, permissao='reproducao.change_protocoloiatf', somente_admin=True)

    def save(self):
        d = self.dados_validos()
        return services.cancelar_protocolo(**self.contexto(), justificativa=d['justificativa'])


class ExclusaoProtocoloForm(ProtocoloFormBase):
    confirmacao = forms.BooleanField(label='Confirmo a exclusão definitiva do planejamento')

    def __init__(self,*args,**kwargs):
        super().__init__(*args, permissao='reproducao.delete_protocoloiatf', **kwargs)
        exigir_acesso_protocolo(usuario=self.usuario, cliente_id=self.cliente_id, protocolo=self.protocolo,
            propriedade_ativa_id=self.propriedade_id, permissao='reproducao.delete_protocoloiatf', somente_admin=True)
        self.exigir_situacao(ProtocoloIATF.Situacao.PLANEJADO)

    def save(self):
        self.dados_validos()
        return services.excluir_protocolo(**self.contexto())
