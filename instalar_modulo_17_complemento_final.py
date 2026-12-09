from pathlib import Path
import subprocess, shutil, datetime, ast
root=Path.cwd()
if not (root/'manage.py').is_file(): raise SystemExit('Execute na raiz do projeto.')
if subprocess.check_output(['git','branch','--show-current'],text=True).strip()!='desenvolvimento/modulo-17-financeiro': raise SystemExit('Branch incorreta.')
if subprocess.check_output(['git','diff','--name-only','--diff-filter=U'],text=True).strip(): raise SystemExit('Resolva conflitos primeiro.')
if Path(subprocess.check_output(['git','rev-parse','--git-path','MERGE_HEAD'],text=True).strip()).exists(): raise SystemExit('Merge pendente.')
modelos={a.name for n in ast.parse((root/'apps/financeiro/models.py').read_text()).body if isinstance(n,ast.ImportFrom) for a in n.names}
if not {'IntegracaoComercial','VinculoTituloComercial','RateioCentroCusto','TransferenciaFinanceira'}<=modelos: raise SystemExit('Registre os modelos dos pacotes 3 e 4 antes de continuar.')
changes={}
def replace(path,old,new):
    p=root/path; s=changes.get(p,p.read_text())
    if new in s: return
    if s.count(old)!=1: raise SystemExit(f'Âncora ausente ou ambígua: {path}: {old[:80]}')
    changes[p]=s.replace(old,new,1)
f='apps/financeiro/'
replace(f+'titulos_models.py','    def __str__(self): return f\'#{self.pk} {self.descricao}\'', '''    def save(self,*args,**kwargs):
        from .complemento_final import proteger_titulo
        proteger_titulo(self,kwargs.pop('_operacao_financeira',None))
        return super().save(*args,**kwargs)
    def delete(self,*args,**kwargs): raise ValidationError('Título imutável; utilize cancelamento.')
    def __str__(self): return f'#{self.pk} {self.descricao}' ''')
replace(f+'integracao_services.py','    integracao = I.objects.create(**{tipo: obj}, responsavel=ctx[\'usuario\'])','''    from .complemento_final import candidatos
    duplicados=set()
    for _,valor,data,_ in linhas:
        duplicados.update(candidatos(obj,natureza,valor,data).values_list('pk',flat=True))
    if duplicados: raise ValidationError('Possíveis títulos manuais equivalentes: '+', '.join(map(str,sorted(duplicados)))+'. Confira antes de integrar.')
    integracao = I.objects.create(**{tipo: obj}, responsavel=ctx['usuario'])''')
replace(f+'relatorios_financeiros.py','def relatorio(ctx,inicio,fim):','''from django.db import transaction
from apps.propriedades.models import Cliente
from .complemento_final import distribuicoes

@transaction.atomic
def relatorio(ctx,inicio,fim,centro_id=None):
    ts.exigir(ctx)
    Cliente.objects.select_for_update().get(pk=ctx['cliente_id'],ativo=True)''')
replace(f+'relatorios_financeiros.py','    def linha(t,data,tipo,valor,ref):','    def linha(t,data,tipo,valor,ref,partes):')
replace(f+'relatorios_financeiros.py','        for cid,v in classificacao(t,valor):','        for cid,v in partes.items():\n            if centro_id is not None and cid!=centro_id: continue\n            if not v: continue')
replace(f+'relatorios_financeiros.py','    for t in titulos:\n','    for t in titulos:\n        mapa,restantes=distribuicoes(t)\n')
replace(f+'relatorios_financeiros.py',"linha(t,x.data,'realizado',-x.valor if x.estorno_de_id else x.valor,x.pk)","linha(t,x.data,'realizado',-x.valor if x.estorno_de_id else x.valor,x.pk,mapa[x.pk])")
replace(f+'relatorios_financeiros.py',"linha(t,data,'previsto',t.aberto,None)","linha(t,data,'previsto',t.aberto,None,restantes)")
replace(f+'relatorios_financeiros.py',"vencidos[t.natureza]+=t.aberto","vencidos[t.natureza]+=t.aberto if centro_id is None else restantes.get(centro_id,ZERO)")
replace(f+'relatorios_financeiros.py',"saldo_projetado=saldo+sum", "saldo_projetado=saldo+sum") if False else None
replace(f+'relatorios_financeiros.py','if inicio<=hoje<=fim else None','if inicio<=hoje<=fim and centro_id is None else None')
replace(f+'auditoria_financeira.py','    return dict(titulos=ts.count()', '''    from .complemento_final import auditar_extra
    extras,alertas=auditar_extra(cliente_id); achados.extend(extras)
    return dict(alertas=alertas,titulos=ts.count()''')
replace(f+'titulos_services.py',"t.save(update_fields=['cancelado'])","t.save(update_fields=['cancelado'],_operacao_financeira='cancelamento')")
replace(f+'integracao_services.py',"t.save(update_fields=['cancelado'])","t.save(update_fields=['cancelado'],_operacao_financeira='cancelamento')")
replace(f+'integracao_services.py',"t.save(update_fields=['centro'])","t.save(update_fields=['centro'],_operacao_financeira='rateio')")
replace(f+'titulos_services.py',"evento(ctx,t,'criado',{},cs.snapshot(t))","evento(ctx,t,'criado',{},dict(cs.snapshot(t),chave=str(t.chave)))")
replace(f+'relatorios_financeiros.py',"saldo=sum((saldo_ate(c,hoje) for c in contas),ZERO)","saldos=[(c,saldo_ate(c,hoje)) for c in contas]; saldo=sum((v for c,v in saldos),ZERO)")
replace(f+'relatorios_financeiros.py',"contas=[(c,saldo_ate(c,hoje)) for c in contas]","contas=saldos")
# Explicit model registry, not just checking registered tables.
for command in ('auditar_financeiro','auditar_integracao_financeira'):
    path=f+'management/commands/'+command+'.py'
    p=root/path; s=p.read_text(); anchor='    def handle(self,*args,**opts):'
    if anchor not in s: raise SystemExit('Confira assinatura: '+path)
    replace(path,anchor,anchor+'''\n        from django.apps import apps
        from django.db import connection
        esperados={'planoconta','contafinanceira','formapagamento','centrocusto','eventofinanceiro','titulofinanceiro','liquidacaofinanceira','integracaocomercial','vinculotitulocomercial','rateiocentrocusto','transferenciafinanceira'}
        registrados={m._meta.model_name:m._meta.db_table for m in apps.get_app_config('financeiro').get_models()}
        ausentes=esperados-set(registrados)
        if ausentes: raise CommandError('Modelos não registrados: '+', '.join(sorted(ausentes)))
        faltantes=set(registrados.values())-set(connection.introspection.table_names())
        if faltantes: raise CommandError('Tabelas ausentes: '+', '.join(sorted(faltantes)))''')
replace(f+'caixa_views.py','from .cadastros_models import ContaFinanceira','from .cadastros_models import ContaFinanceira, CentroCusto\nfrom apps.usuarios.permissions import possui_permissao\nfrom apps.propriedades.models import Propriedade')
replace(f+'caixa_views.py',"class Filtro(forms.Form):","""class Filtro(forms.Form):
    propriedade=forms.ModelChoiceField(queryset=Propriedade.objects.none(),required=False)
    centro=forms.ModelChoiceField(queryset=CentroCusto.objects.none(),required=False)
    def __init__(self,*args,ctx,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields['propriedade'].queryset=cs.propriedades(ctx)
        self.fields['centro'].queryset=cs.listar(ctx,CentroCusto)
""")
replace(f+'caixa_views.py',"form=estilo(Filtro(request.GET or {'inicio':hoje.replace(day=1),'fim':hoje+timedelta(days=30)}))\n    return form,r.relatorio(ctx,**form.cleaned_data) if form.is_valid() else None", """form=estilo(Filtro(request.GET or {'inicio':hoje.replace(day=1),'fim':hoje+timedelta(days=30)},ctx=ctx))
    if not form.is_valid(): return form,None
    d=form.cleaned_data; p=d['propriedade']; c=d['centro']
    if p and c and c.propriedade_id!=p.pk:
        form.add_error('centro','Centro de outra propriedade.'); return form,None
    if p: ctx=dict(ctx,propriedade_id=p.pk)
    elif c: ctx=dict(ctx,propriedade_id=c.propriedade_id)
    return form,r.relatorio(ctx,d['inicio'],d['fim'],centro_id=c.pk if c else None)""")
replace(f+'caixa_views.py',"ctx=contexto(request); qs=s.transferencias(ctx); ts.exigir(ctx,'add_transferenciafinanceira')", "ctx=contexto(request); qs=s.transferencias(ctx); adicionar=possui_permissao(ctx['usuario'],'financeiro.add_transferenciafinanceira',cliente_id=ctx['cliente_id']); pode_estornar=possui_permissao(ctx['usuario'],'financeiro.estornar_transferencia',cliente_id=ctx['cliente_id'])\n    if request.method=='POST': ts.exigir(ctx,'add_transferenciafinanceira')")
replace(f+'caixa_views.py',"not x.estorno_de_id and not hasattr(x,'estorno')","pode_estornar and not x.estorno_de_id and not hasattr(x,'estorno')")
replace(f+'caixa_views.py','dict(form=form,pagina=pagina,linhas=linhas)','dict(form=form,pagina=pagina,linhas=linhas,adicionar=adicionar)')
replace(f+'caixa_urls.py',"urlpatterns=[", "from .complemento_views import exportar_transferencias\nurlpatterns=[path('transferencias/csv/',exportar_transferencias,name='exportar_transferencias'),")
replace('templates/financeiro/transferencias.html','<form method="post" class="card card-body mb-4">','<a class="btn btn-outline-success mb-3" href="{% url \'financeiro:exportar_transferencias\' %}">Exportar transferências CSV</a>{% if adicionar %}<form method="post" class="card card-body mb-4">')
replace('templates/financeiro/transferencias.html','Registrar transferência</button></form>','Registrar transferência</button></form>{% endif %}')
replace('templates/financeiro/relatorios_final.html','&fim={{ form.cleaned_data.fim|date:\'Y-m-d\' }}','&fim={{ form.cleaned_data.fim|date:\'Y-m-d\' }}{% if form.cleaned_data.propriedade %}&propriedade={{ form.cleaned_data.propriedade.pk }}{% endif %}{% if form.cleaned_data.centro %}&centro={{ form.cleaned_data.centro.pk }}{% endif %}')
replace('templates/financeiro/dashboard_final.html','Saldo e vencidos na data atual;', 'Saldo bancário consolidado da propriedade selecionada (não rateado por centro); vencidos na data atual;')
replace(f+'titulos_views.py', 'from .cadastros_views import contexto', 'from .cadastros_views import contexto\nfrom apps.usuarios.permissions import possui_permissao')
replace(f+'titulos_views.py', 'dict(t=t,linhas=[(x,not x.estorno_de_id and x.pk not in estornados,uuid4()) for x in movimentos])', "dict(t=t,pode_liquidar=possui_permissao(request.user,'financeiro.liquidar_titulo',cliente_id=ctx['cliente_id']),pode_cancelar=possui_permissao(request.user,'financeiro.cancelar_titulo',cliente_id=ctx['cliente_id']),pode_ratear=possui_permissao(request.user,'financeiro.ratear_titulo',cliente_id=ctx['cliente_id']),linhas=[(x,possui_permissao(request.user,'financeiro.estornar_titulo',cliente_id=ctx['cliente_id']) and not x.estorno_de_id and x.pk not in estornados,uuid4()) for x in movimentos])")
replace('templates/financeiro/titulo_detalhe.html','{% if t.aberto > 0 %}','{% if pode_liquidar and t.aberto > 0 %}')
replace('templates/financeiro/titulo_detalhe.html','{% if t.liquidado == 0 and not t.origem_comercial %}','{% if pode_cancelar and t.liquidado == 0 and not t.origem_comercial %}')
replace('templates/financeiro/origem_rateio.html','{% if not t.cancelado and not t.movimentos.exists %}','{% if pode_ratear and not t.cancelado and not t.movimentos.exists %}')
replace('templates/financeiro/dashboard_final.html','Selecione período que inclua hoje.','Selecione período que inclua hoje, sem filtro por centro.')
replace('templates/financeiro/dashboard_final.html','&fim={{ form.cleaned_data.fim|date:\'Y-m-d\' }}','&fim={{ form.cleaned_data.fim|date:\'Y-m-d\' }}{% if form.cleaned_data.propriedade %}&propriedade={{ form.cleaned_data.propriedade.pk }}{% endif %}{% if form.cleaned_data.centro %}&centro={{ form.cleaned_data.centro.pk }}{% endif %}')
# Validate all Python before writes; preserve original files.
for p,s in changes.items():
    if p.suffix=='.py': compile(s,str(p),'exec')
backup=root/'.git/fin17_final_backups'/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
for p,s in changes.items():
    b=backup/p.relative_to(root); b.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,b)
for p,s in changes.items(): p.write_text(s)
print(f'{len(changes)} arquivos atualizados. Backup: {backup}')
