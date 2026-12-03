from django import forms
from .aplicacoes_forms import AplicacaoSanitariaForm, AplicacaoColetivaForm
from .filtros_forms import FiltroAplicacoesForm
from .models import AplicacaoSanitaria, ProdutoSanitario
from . import selectors

TIPOS_PARASITAS = (ProdutoSanitario.Tipo.VERMIFUGO, ProdutoSanitario.Tipo.ANTIPARASITARIO)


class ParasitasMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['produto'].queryset = self.fields['produto'].queryset.filter(tipo__in=TIPOS_PARASITAS)
        self.fields['finalidade'].required = True
        self.tipos_permitidos = TIPOS_PARASITAS


class ControleParasitasForm(ParasitasMixin, AplicacaoSanitariaForm):
    pass


class ControleParasitasColetivoForm(ParasitasMixin, AplicacaoColetivaForm):
    pass


class FiltroParasitasForm(FiltroAplicacoesForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['produto'].queryset = self.fields['produto'].queryset.filter(tipo__in=TIPOS_PARASITAS)
        self.fields['tipo'].choices = [('', 'Todos os tipos'), *[(v, l) for v, l in ProdutoSanitario.Tipo.choices if v in TIPOS_PARASITAS]]

    def clean(self):
        dados = super().clean()
        produto, tipo = dados.get('produto'), dados.get('tipo')
        if produto and tipo and produto.tipo != tipo:
            self.add_error('produto', 'Produto incompatível com o tipo selecionado.')
        return dados

