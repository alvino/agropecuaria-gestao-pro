from uuid import uuid4
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_GET, require_http_methods
from django.views.decorators.csrf import csrf_protect
from .views import contexto, exibir, erro, CADASTROS
from .forms import estilo, CAMPOS
from .permissions import exigir
from .models import Produto, Almoxarifado, Categoria, Unidade
from .integracoes_services import cadastros, editar, FONTES, vincular_baixa, alertas

@login_required
@require_http_methods(['GET','POST'])
@csrf_protect
def editar_cadastro(request,grupo,pk):
    ctx=contexto(request); modelo=CADASTROS.get(grupo)
    if modelo is None: from django.http import Http404; raise Http404()
    exigir(request.user,ctx['cliente_id'],'estoque.change_'+modelo._meta.model_name)
    obj=get_object_or_404(cadastros(ctx,modelo),pk=pk)
    campos=[x for x in CAMPOS[modelo] if x!='propriedade']
    form=forms.modelform_factory(modelo,fields=campos)(request.POST if request.method=='POST' else None,instance=obj)
    for campo,m in [('categoria',Categoria),('unidade',Unidade)]:
        if campo in form.fields: form.fields[campo].queryset=cadastros(ctx,m).filter(ativo=True)
    estilo(form)
    if request.method=='POST' and form.is_valid():
        try: editar(**ctx,modelo=modelo,pk=pk,dados=form.cleaned_data)
        except (ValidationError,IntegrityError) as exc: erro(form,exc)
        else: return redirect('estoque:cadastro',grupo=grupo)
    return exibir(request,'form',form=form,titulo='Editar cadastro')

class BaixaForm(forms.Form):
    chave=forms.UUIDField(initial=uuid4,widget=forms.HiddenInput)
    tipo=forms.ChoiceField(choices=[('aplicacao','Aplicação sanitária'),('protocolo','Protocolo IATF'),('manejo','Manejo de pastagens')])
    fonte_id=forms.IntegerField(min_value=1,label='ID do registro de origem')
    produto=forms.ModelChoiceField(queryset=Produto.objects.none())
    almoxarifado=forms.ModelChoiceField(queryset=Almoxarifado.objects.none())
    lote_fabricacao=forms.CharField(max_length=80,required=False)
    quantidade=forms.DecimalField(max_digits=14,decimal_places=3,min_value=0.001)
    observacoes=forms.CharField(max_length=2000,widget=forms.Textarea,label='Justificativa e identificação do insumo')
    confirmar=forms.BooleanField(label='Confirmo produto, unidade, quantidade e origem; esta baixa ainda não foi registrada')
    def __init__(self,*args,ctx,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields['produto'].queryset=cadastros(ctx,Produto).filter(ativo=True)
        self.fields['almoxarifado'].queryset=cadastros(ctx,Almoxarifado).filter(ativo=True)
        estilo(self)

@login_required
@require_http_methods(['GET','POST'])
@csrf_protect
def baixa(request):
    ctx=contexto(request); exigir(request.user,ctx['cliente_id'],'estoque.add_movimento')
    from .final_services import origem_inicial
    inicial=origem_inicial(ctx,request.GET) if request.method=='GET' else {}
    form=BaixaForm(request.POST if request.method=='POST' else None,ctx=ctx,initial=inicial)
    if request.method=='POST' and form.is_valid():
        d=form.cleaned_data.copy(); d.pop('confirmar')
        for campo in ('produto','almoxarifado'): d[campo+'_id']=d.pop(campo).pk
        try: vincular_baixa(**ctx,**d)
        except (ValidationError,IntegrityError) as exc: erro(form,exc)
        else: return redirect('estoque:historico')
    return exibir(request,'form',form=form,titulo='Baixa vinculada a outro módulo')

@login_required
@require_GET
def painel_alertas(request):
    return exibir(request,'alertas',**alertas(**contexto(request)))
