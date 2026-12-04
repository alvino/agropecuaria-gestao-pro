from pathlib import Path
import ast, subprocess

def main():
    branch=subprocess.check_output(['git','branch','--show-current'],text=True).strip()
    if branch!='desenvolvimento/modulo-15-estoque': raise SystemExit('Execute na branch desenvolvimento/modulo-15-estoque.')
    changes={}
    def patch(p,marker,anchor,replacement):
        s=changes.get(p,Path(p).read_text(encoding='utf-8'))
        if marker not in s:
            if s.count(anchor)!=1: raise SystemExit('Âncora incompatível: '+p)
            s=s.replace(anchor,replacement,1)
        changes[p]=s
    p='apps/estoque/models.py'; s=Path(p).read_text(); marker='from .integracoes_models import VinculoInsumo'
    changes[p]=s if marker in s else s+'\n'+marker+'\n'
    p='apps/estoque/urls.py'; s=Path(p).read_text(); changes[p]=s if 'integracoes_views' in s else s+'\nfrom . import integracoes_views\nurlpatterns += [path("cadastros/<str:grupo>/<int:pk>/editar/",integracoes_views.editar_cadastro,name="editar_cadastro"),path("baixa-vinculada/",integracoes_views.baixa,name="baixa_vinculada"),path("alertas/",integracoes_views.painel_alertas,name="alertas")]\n'
    p='apps/usuarios/perfis.py'; s=Path(p).read_text(); marker='# ESTOQUE COMPLEMENTO 2'
    if marker not in s:
        n=next(n for n in ast.parse(s).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='PERMISSOES_POR_PAPEL' for t in n.targets)); lines=s.splitlines(True); lines.insert(n.lineno-1,marker+'\nESTOQUE_EDICAO = frozenset("estoque.change_"+m for m in ("categoria","unidade","produto","almoxarifado"))\nPERMISSOES_OPERADOR |= ESTOQUE_EDICAO\nPERMISSOES_GERENTE |= ESTOQUE_EDICAO\nPERMISSOES_ADMINISTRADOR |= ESTOQUE_EDICAO\n\n'); s=''.join(lines)
    changes[p]=s
    p='apps/dashboard/views.py'; s=Path(p).read_text(); marker='"resumo_estoque":'
    if marker not in s:
        f=next(n for n in ast.parse(s).body if isinstance(n,ast.FunctionDef) and n.name=='dashboard'); n=next(n for n in ast.walk(f) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='contexto' for t in n.targets)); lines=s.splitlines(True); lines.insert(n.lineno-1,'    from apps.estoque.integracoes_services import resumo_dashboard\n'); lines.insert(n.lineno+1,'        "resumo_estoque": resumo_dashboard(usuario=request.user, cliente_id=cliente_id, propriedade_id=propriedade_selecionada.pk if propriedade_selecionada else None),\n'); s=''.join(lines)
    changes[p]=s
    anchor='{% include "dashboard/includes/resumo_pastagens.html" with resumo_pastagens=resumo_pastagens only %}'
    patch('templates/dashboard/index.html','dashboard/includes/resumo_estoque.html',anchor,anchor+'\n    {% include "dashboard/includes/resumo_estoque.html" with resumo_estoque=resumo_estoque only %}')
    patch('apps/estoque/views.py',"pode_editar_cadastro=", "titulo=grupo.capitalize(),form=form,pagina=", "titulo=grupo.capitalize(),form=form,grupo=grupo,pode_editar_cadastro=possui_permissao(request.user,'estoque.change_'+modelo._meta.model_name,cliente_id=ctx['cliente_id']),pagina=")
    patch('templates/estoque/cadastro.html',"estoque:editar_cadastro",'{{ obj }}','{{ obj }} {% if pode_editar_cadastro %}<a class="btn btn-sm btn-outline-success" href="{% url \'estoque:editar_cadastro\' grupo obj.pk %}">Editar / situação</a>{% endif %}')
    patch('templates/estoque/base.html',"estoque:alertas",'</nav>','<a class="btn btn-outline-success" href="{% url \'estoque:alertas\' %}">Alertas</a>{% if pode_baixa_vinculada %}<a class="btn btn-outline-success" href="{% url \'estoque:baixa_vinculada\' %}">Baixa vinculada</a>{% endif %}</nav>')
    patch('apps/estoque/views.py',"dados['pode_baixa_vinculada']", "    return render(request,'estoque/'+template+'.html',dados)","    dados['pode_baixa_vinculada']=possui_permissao(request.user,'estoque.add_movimento',cliente_id=ctx['cliente_id'])\n    return render(request,'estoque/'+template+'.html',dados)")
    # Block inactive dependency use in ordinary movements, including records created before this patch.
    patch('apps/estoque/services.py','produto.categoria.ativo','    q=decimal(quantidade,zero=tipo==\'inventario\')',"    if not produto.categoria.ativo or not produto.unidade.ativo or produto.categoria.cliente_id!=cliente_id or produto.unidade.cliente_id!=cliente_id: raise ValidationError('Categoria ou unidade incompatível.')\n    q=decimal(quantidade,zero=tipo=='inventario')")
    for p,s in changes.items():
        if p.endswith('.py'): ast.parse(s,filename=p)
    for p,s in changes.items():
        if Path(p).read_text(encoding='utf-8')!=s: Path(p).write_text(s,encoding='utf-8'); print('Atualizado:',p)
    print('Execute makemigrations estoque e migrate após revisar.')
if __name__=='__main__': main()
