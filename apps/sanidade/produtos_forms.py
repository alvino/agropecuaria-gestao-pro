
from django import forms
from django.core.exceptions import ValidationError

from . import selectors, services
from .forms import ContextoForm, texto
from .models import ProdutoSanitario


class ProdutoSanitarioForm(ContextoForm):

    nome = forms.CharField(max_length=150)

    codigo = forms.CharField(
        max_length=40,
        required=False,
    )

    tipo = forms.ChoiceField(
        choices=ProdutoSanitario.Tipo.choices,
    )

    fabricante = forms.CharField(
        max_length=150,
        required=False,
    )

    principio_ativo = forms.CharField(
        max_length=200,
        required=False,
        label="Princípio ativo",
    )

    registro = forms.CharField(
        max_length=80,
        required=False,
    )

    observacoes = texto("Observações")

    def __init__(
        self,
        *args,
        produto_id=None,
        **kwargs,
    ):

        super().__init__(*args, **kwargs)

        self.produto = None

        if produto_id is None:

            self.exigir(
                "sanidade.add_produtosanitario"
            )

        else:

            self.exigir(
                "sanidade.change_produtosanitario"
            )

            self.produto = selectors.obter_produto(
                **self.contexto_cliente(),
                produto_id=produto_id,
            )

            self.initial.update({
                campo: getattr(self.produto, campo)
                for campo in self.fields
            })

            if self.produto.aplicacoes.exists():
                self.fields["tipo"].disabled = True

    def save(self):

        dados = self.dados_validos()

        if self.produto:

            return services.editar_produto(
                **self.contexto_cliente(),
                produto_id=self.produto.pk,
                **dados,
            )

        return services.cadastrar_produto(
            **self.contexto_cliente(),
            **dados,
        )


class AtividadeProdutoForm(ContextoForm):

    confirmacao = forms.BooleanField(
        label="Confirmo a alteração de situação",
    )

    def __init__(
        self,
        *args,
        produto_id,
        ativo,
        **kwargs,
    ):

        super().__init__(*args, **kwargs)

        self.exigir(
            "sanidade.change_produtosanitario"
        )

        if type(ativo) is not bool:
            raise ValidationError("Situação inválida.")

        self.ativo = ativo

        self.produto = selectors.obter_produto(
            **self.contexto_cliente(),
            produto_id=produto_id,
        )

    def save(self):

        self.dados_validos()

        return services.alterar_atividade_produto(
            **self.contexto_cliente(),
            produto_id=self.produto.pk,
            ativo=self.ativo,
        )

