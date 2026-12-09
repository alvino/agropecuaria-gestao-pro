from decimal import Decimal
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError, PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.http import Http404
from django.shortcuts import render, redirect
from django.views.decorators.http import require_GET, require_http_methods
from .cadastros_views import contexto
from .titulos_views import estilo
from . import integracao_services as s, titulos_services as ts, cadastros_services as cs
from .cadastros_models import PlanoConta, CentroCusto


def tipo_valido(tipo):
    if tipo not in ('compra','venda'): raise Http404()
    return tipo


@login_required
@require_GET
def lista(request, tipo='compra'):
    ctx=contexto(request); tipo=tipo_valido(tipo)
    qs=s.documentos(ctx,tipo).select_related('integracao_financeira')
    busca=request.GET.get('busca','')[:100]
    if busca:
        qs=qs.filter(**{('fornecedor' if tipo=='compra' else 'comprador')+'__nome__icontains':busca})
    filtro=request.GET.get('situacao','pendentes')
    if filtro=='pendentes': qs=qs.filter(integracao_financeira__isnull=True)
    elif filtro=='integrados': qs=qs.filter(integracao_financeira__isnull=False)
    params=request.GET.copy(); params.pop('page',None)
    pagina=Paginator(qs.order_by('-data','-pk'),25).get_page(request.GET.get('page'))
    return render(request,'financeiro/integracoes_lista.html',dict(tipo=tipo,pagina=pagina,busca=busca,situacao=filtro,params=params.urlencode()))


class ImportarForm(forms.Form):
    plano=forms.ModelChoiceField(queryset=PlanoConta.objects.none(),label='Plano de contas')
    centro=forms.ModelChoiceField(queryset=CentroCusto.objects.none(),required=False,label='Centro de custo (opcional)')
    vencimento=forms.DateField(required=False,widget=forms.DateInput(attrs={'type':'date'},format='%Y-%m-%d'),label='Vencimento (somente documento sem parcelas)')
    conferir=forms.BooleanField(label='Conferi que não existe lançamento manual equivalente.')


@login_required
@require_http_methods(['GET','POST'])
def importar(request,tipo,pk):
    ctx=contexto(request); tipo=tipo_valido(tipo); ts.exigir(ctx,'integrar_comercial'); ts.exigir(ctx,'add_titulofinanceiro')
    obj=s.obter_documento(ctx,tipo,pk)
    vinculo=getattr(obj,'integracao_financeira',None)
    if vinculo:
        return render(request,'financeiro/integracao_detalhe.html',dict(obj=obj,vinculo=vinculo,tipo=tipo))
    form=ImportarForm(request.POST if request.method=='POST' else None,initial={'vencimento':obj.data})
    form.fields['plano'].queryset=cs.listar(ctx,PlanoConta).filter(ativo=True,analitica=True,natureza__in=['capital','despesa' if tipo=='compra' else 'receita'])
    form.fields['centro'].queryset=cs.listar(ctx,CentroCusto).filter(ativo=True,propriedade_id=obj.propriedade_id)
    parcelas=list(obj.parcelas.all())
    if parcelas: form.fields['vencimento'].disabled=True
    else: form.fields['vencimento'].required=True
    if request.method=='POST' and form.is_valid():
        d=form.cleaned_data
        try:
            i,criado=s.importar(ctx,tipo,pk,d['plano'].pk,d['centro'].pk if d['centro'] else None,d['vencimento'])
        except (ValidationError,IntegrityError) as e: form.add_error(None,'; '.join(e.messages) if isinstance(e,ValidationError) else 'Conflito de integridade.')
        else:
            messages.success(request,'Documento integrado.' if criado else 'Documento já integrado; nenhum novo título criado.')
            return redirect('financeiro:integrar_documento',tipo=tipo,pk=pk)
    form=estilo(form); form.fields['conferir'].widget.attrs['class']='form-check-input'
    return render(request,'financeiro/integracao_detalhe.html',dict(obj=obj,tipo=tipo,form=form,parcelas=parcelas,total=s.valor_parcelavel(obj)))


class LinhaRateioForm(forms.Form):
    centro=forms.ModelChoiceField(queryset=CentroCusto.objects.none(),label='Centro de custo')
    valor=forms.DecimalField(max_digits=18,decimal_places=2,min_value=Decimal('0.01'),label='Valor (R$)')
    def __init__(self,*args,centros,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields['centro'].queryset=centros
        estilo(self)


@login_required
@require_http_methods(['GET','POST'])
def ratear(request,pk):
    ctx=contexto(request); ts.exigir(ctx,'ratear_titulo'); t=ts.obter(ctx,pk)
    if t.cancelado or t.movimentos.exists(): raise PermissionDenied('Rateio indisponível após liquidação ou cancelamento.')
    centros=cs.listar(ctx,CentroCusto).filter(propriedade_id=t.propriedade_id,ativo=True)
    iniciais=[{'centro':r.centro_id,'valor':r.valor} for r in t.rateios.all()]
    if not iniciais and t.centro_id: iniciais=[{'centro':t.centro_id,'valor':t.valor}]
    F=forms.formset_factory(LinhaRateioForm,extra=max(0,20-len(iniciais)),max_num=20,absolute_max=20,validate_max=True,can_delete=True)
    formset=F(request.POST if request.method=='POST' else None,initial=iniciais,form_kwargs={'centros':centros})
    erro=''
    if request.method=='POST' and formset.is_valid():
        linhas=[(d['centro'].pk,d['valor']) for d in formset.cleaned_data if d and not d.get('DELETE')]
        try: s.substituir_rateio(ctx,pk,linhas)
        except (ValidationError,IntegrityError) as e: erro='; '.join(e.messages) if isinstance(e,ValidationError) else 'Conflito de integridade.'
        else:
            messages.success(request,'Rateio registrado.'); return redirect('financeiro:titulo_detalhe',pk=pk)
    return render(request,'financeiro/rateio_titulo.html',dict(t=t,formset=formset,erro=erro))
