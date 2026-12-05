import csv
from datetime import date
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.http import Http404, HttpResponse, StreamingHttpResponse
from django.shortcuts import render, redirect
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from .views import contexto
from . import comercial_relatorios as rel, comercial_final_services as fs
from .comercial_final_forms import FiltrosForm, ParcelaForm, CompraColetivaForm, VendaColetivaForm
from .compras_forms import CompraForm
from .vendas_forms import VendaForm
from .parcelas_models import ParcelaComercial


def filtros(request):
    ctx=contexto(request)
    form=FiltrosForm(request.GET or None,ctx=ctx)
    if not request.GET: form=FiltrosForm({},ctx=ctx)
    valid=form.is_valid()
    d=form.cleaned_data if valid else {}
    if d.get('propriedade'): ctx['propriedade_id']=d['propriedade'].pk
    return ctx, form, d, valid

@login_required
@require_GET
def painel(request):
    ctx,form,d,ok=filtros(request)
    return render(request,'compras_vendas/painel_final.html',{'form':form,'resumo':rel.resumo(ctx,d.get('inicio'),d.get('fim')) if ok else {}})

@login_required
@require_GET
def relatorios(request):
    ctx,form,d,ok=filtros(request)
    tipos=[t for t in ('compra','venda') if rel.pode(ctx,t)]
    if not tipos: raise PermissionDenied()
    tipo=d.get('tipo') or tipos[0]; grupo=d.get('grupo') or 'documentos'
    if tipo not in tipos: raise PermissionDenied()
    linhas=rel.linhas(ctx,tipo,grupo,d.get('inicio'),d.get('fim'),d['pessoa'].pk if d.get('pessoa') else None) if ok else iter(())
    from itertools import islice
    rows=list(islice(linhas,501))
    params=request.GET.copy(); params['tipo']=tipo; params['grupo']=grupo
    return render(request,'compras_vendas/relatorios_final.html',{'form':form,'linhas':rows[:500],'limitado':len(rows)>500,'params':params.urlencode(),'valido':ok})

class Eco:
    def write(self, value): return value

def celula(v):
    # Neutraliza fórmulas em textos fornecidos por usuários. Números Decimal são preservados.
    if isinstance(v,str) and (v.startswith(('\t','\r','\n')) or v.lstrip().startswith(('=','+','-','@'))): return "'"+v
    return v

@login_required
@require_GET
def exportar(request):
    ctx,form,d,ok=filtros(request)
    if not ok: return HttpResponse('Filtros inválidos.',status=400)
    tipos=[t for t in ('compra','venda') if rel.pode(ctx,t)]
    if not tipos: raise PermissionDenied()
    tipo=d.get('tipo') or tipos[0]; grupo=d.get('grupo') or 'documentos'
    if tipo not in tipos: raise PermissionDenied()
    from .permissions import exigir
    exigir(**ctx)
    rows=rel.linhas(ctx,tipo,grupo,d.get('inicio'),d.get('fim'),d['pessoa'].pk if d.get('pessoa') else None)
    campos=('id','data','propriedade','pessoa','item','quantidade','valor','despesas')
    def stream():
        w=csv.writer(Eco(),delimiter=';')
        yield '\ufeff'+w.writerow(campos)
        for row in rows: yield w.writerow([celula(row[c]) for c in campos])
    r=StreamingHttpResponse(stream(),content_type='text/csv; charset=utf-8')
    r['Content-Disposition']='attachment; filename="relatorio_comercial.csv"'
    return r


def obter(request,tipo,pk):
    if tipo not in fs.SERVICOS: raise Http404()
    ctx=contexto(request); s=fs.SERVICOS[tipo]
    obj=s.obter(ctx,pk)
    return ctx,s,obj


def form_view(request,tipo,pk,operacao):
    ctx,s,obj=obter(request,tipo,pk)
    from .permissions import exigir
    exigir(ctx['usuario'],ctx['cliente_id'],s.VIEW,s.CHANGE,propriedade_id=obj.propriedade_id)
    if obj.situacao != 'rascunho': raise Http404('Operação não está em rascunho.')
    data=request.POST if request.method=='POST' else None
    if operacao=='editar':
        form=(CompraForm if tipo=='compra' else VendaForm)(data,instance=obj,ctx=ctx)
        form.fields['propriedade'].disabled=True
        titulo='Editar cabeçalho'
    elif operacao=='parcela':
        form=ParcelaForm(data,instance=ParcelaComercial(**{tipo:obj},responsavel=request.user)); titulo='Adicionar parcela'
    else:
        if tipo=='venda': s.acesso(ctx,'lotes.view_lote','animais.view_animal')
        form=(CompraColetivaForm if tipo=='compra' else VendaColetivaForm)(data,obj=obj); titulo='Inclusão coletiva'
    if request.method=='POST' and form.is_valid():
        d=dict(form.cleaned_data)
        try:
            if operacao=='editar':
                d.pop('propriedade',None); fs.editar_cabecalho(**ctx,tipo=tipo,pk=pk,dados=d)
            elif operacao=='parcela': fs.adicionar_parcela(**ctx,tipo=tipo,pk=pk,dados=d)
            elif tipo=='compra': fs.compra_coletiva(**ctx,pk=pk,**d)
            else:
                fs.venda_coletiva(**ctx,pk=pk,lote_id=d['lote'].pk,animais_ids=[a.pk for a in d['animais']],preco=d['preco'],global_=d['global_'])
        except (ValidationError,IntegrityError) as e: form.add_error(None,'; '.join(e.messages) if isinstance(e,ValidationError) else 'Conflito de integridade.')
        else: return redirect('compras_vendas:'+tipo+'_detalhe',pk=pk)
    return render(request,'compras_vendas/'+tipo+'_form.html',{'form':form,'titulo':titulo,tipo:obj})

@login_required
@require_http_methods(['GET','POST'])
def editar(request,tipo,pk): return form_view(request,tipo,pk,'editar')
@login_required
@require_http_methods(['GET','POST'])
def parcela(request,tipo,pk): return form_view(request,tipo,pk,'parcela')
@login_required
@require_http_methods(['GET','POST'])
def coletiva(request,tipo,pk): return form_view(request,tipo,pk,'coletiva')
@login_required
@require_POST
def remover_parcela(request,tipo,pk,parcela_id):
    ctx,s,obj=obter(request,tipo,pk)
    try: fs.remover_parcela(**ctx,tipo=tipo,pk=pk,parcela_id=parcela_id)
    except ValidationError as e: messages.error(request,'; '.join(e.messages))
    return redirect('compras_vendas:'+tipo+'_detalhe',pk=pk)
