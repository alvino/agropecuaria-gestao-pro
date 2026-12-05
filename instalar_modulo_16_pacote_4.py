"""Instalação incremental. Execute na raiz do projeto, após homologar os pacotes 1–3."""
from pathlib import Path
from datetime import datetime
import ast
import pprint
import subprocess
import shutil

BRANCH='desenvolvimento/modulo-16-compras-vendas'

def git(*args):
    return subprocess.check_output(['git',*args],text=True).strip()

if git('branch','--show-current')!=BRANCH: raise SystemExit('Execute na branch '+BRANCH)
if not Path('manage.py').is_file(): raise SystemExit('Execute na raiz do projeto.')
if git('diff','--name-only','--diff-filter=U') or Path(git('rev-parse','--git-path','MERGE_HEAD')).exists():
    raise SystemExit('Conclua o merge antes da instalação.')

changes={}
def read(p):
    if p in changes: return changes[p]
    if not Path(p).is_file(): raise SystemExit('Arquivo obrigatório ausente: '+p)
    return Path(p).read_text(encoding='utf-8')

def patch(p,old,new,marker):
    s=read(p)
    if marker in s: return
    if s.count(old)!=1: raise SystemExit('Trecho incompatível: '+p+' / '+old)
    changes[p]=s.replace(old,new)

def append(p,marker,block):
    s=read(p)
    if marker not in s: changes[p]=s.rstrip()+'\n\n'+block+'\n'

required={
    'apps/compras_vendas/models.py':('from .compras_models import','from .vendas_models import'),
    'apps/compras_vendas/urls.py':('compras_patterns','vendas_patterns'),
    'config/urls.py':('apps.compras_vendas.urls',),
    'apps/usuarios/perfis.py':('CV2_GESTAO','CV3_GESTAO','estoque.change_categoria','estoque.change_unidade','estoque.change_produto','estoque.change_almoxarifado'),
    'apps/estoque/complemento_services.py':('verificar_estorno(original,','_comercial=None','destino.produto.ativo'),
    'apps/animais/situacao_services.py':('verificar_reativacao(animal)',),
    'apps/compras_vendas/compras_services.py':("_comercial=('compra',c.pk)",),
    'apps/compras_vendas/vendas_services.py':("_comercial=('venda',v.pk)",),
    'apps/estoque/management/commands/auditar_estoque_homologacao.py':('auditoria_homologacao',),
    'apps/compras_vendas/protecao_comercial.py':('def verificar_estorno','def verificar_reativacao'),
    'apps/compras_vendas/management/commands/auditar_comercial.py':('def handle',),
    'apps/compras_vendas/parcelas_models.py':('class ParcelaComercial',),
    'apps/compras_vendas/comercial_final_services.py':('def validar_parcelas',),
    'apps/compras_vendas/comercial_final_urls.py':('urlpatterns',),
}
for p,marcadores in required.items():
    s=read(p)
    if not all(m in s for m in marcadores): raise SystemExit('Pré-requisito incompatível: '+p+'; revise os módulos anteriores.')

append('apps/compras_vendas/models.py','from .parcelas_models import','from .parcelas_models import ParcelaComercial')
append('apps/compras_vendas/urls.py','from .comercial_final_urls import','from .comercial_final_urls import urlpatterns as comercial_final_patterns\nurlpatterns += comercial_final_patterns')
p='apps/usuarios/perfis.py'; s=read(p)
if '# MODULO 16 PACOTE 4' not in s:
    ns=[n for n in ast.parse(s).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='PERMISSOES_POR_PAPEL' for t in n.targets)]
    if len(ns)!=1: raise SystemExit('Mapa de perfis incompatível.')
    bloco='''# MODULO 16 PACOTE 4
CV4_LEITURA = frozenset({'compras_vendas.view_parcelacomercial'})
PERMISSOES_CONSULTA |= CV4_LEITURA
PERMISSOES_OPERADOR |= CV4_LEITURA
PERMISSOES_GERENTE |= CV4_LEITURA
PERMISSOES_ADMINISTRADOR |= CV4_LEITURA

'''
    ls=s.splitlines(keepends=True); ls.insert(ns[0].lineno-1,bloco); changes[p]=''.join(ls)

# Menu: substitui apenas o item desabilitado de compras/vendas, sem reformatar os demais.
p='apps/usuarios/menu.py'; s=read(p)
if 'menuComprasVendas' not in s:
    ar=ast.parse(s)
    candidatos=[]
    for n in ast.walk(ar):
        if isinstance(n,ast.Dict):
            props={k.value:v for k,v in zip(n.keys,n.values) if isinstance(k,ast.Constant)}
            rota=props.get('url')
            if isinstance(rota,ast.Constant) and rota.value=='compras_vendas:painel': candidatos.append(n)
    if len(candidatos)!=1: raise SystemExit('Item do menu comercial incompatível.')
    n=candidatos[0]
    def filho(titulo,rota,perms,icone='bi-list-ul',rotas=()):
        return dict(titulo=titulo,url='compras_vendas:'+rota,permissoes=tuple('compras_vendas.'+p for p in perms),icone=icone,rotas_ativas=tuple('compras_vendas:'+r for r in rotas))
    l=('view_pessoacomercial',)
    compra=l+('view_compra',); venda=l+('view_venda',)
    menu=dict(titulo='Compras e Vendas',icone='bi-cart',id='menuComprasVendas',permissao='compras_vendas.view_pessoacomercial',filhos=[
        filho('Painel comercial','dashboard_comercial',l,'bi-bar-chart',('painel',)),
        filho('Fornecedores','fornecedores',l,'bi-truck'),
        filho('Compradores','compradores',l,'bi-people'),
        filho('Cadastros comerciais','pessoas',l,'bi-person-lines-fill',('novo','detalhe','editar','inativar','reativar')),
        filho('Compras','compras',compra,'bi-bag',('compra_detalhe','compra_adicionar','compra_remover','compra_confirmar','compra_cancelar')),
        filho('Nova compra','compra_nova',compra+('add_compra',),'bi-plus-circle'),
        filho('Vendas','vendas',venda,'bi-receipt',('venda_detalhe','venda_adicionar','venda_lote','venda_remover','venda_confirmar','venda_cancelar')),
        filho('Nova venda','venda_nova',venda+('add_venda',),'bi-plus-circle'),
        filho('Relatórios comerciais','relatorios_comerciais',l,'bi-file-earmark-bar-graph',('exportar_comercial',)),
    ])
    # os índices de coluna da AST são bytes UTF-8; trabalha com bytes para manter os acentos.
    lines=s.encode('utf-8').splitlines(keepends=True)
    start=sum(map(len,lines[:n.lineno-1]))+n.col_offset
    end=sum(map(len,lines[:n.end_lineno-1]))+n.end_col_offset
    raw=s.encode('utf-8'); changes[p]=(raw[:start]+pprint.pformat(menu,width=100,sort_dicts=False).encode('utf-8')+raw[end:]).decode('utf-8')

# Integra parcelamento à confirmação e ao cancelamento dentro das transações originais.
for tipo,var,validar,situacao in [('compra','c','validar_cabecalho(c)','Compra.Situacao.CANCELADA'),('venda','v','cabecalho(v)',"'cancelada'")]:
    p=f'apps/compras_vendas/{tipo}s_services.py'
    anchor=f'rascunho({var}); {validar}\n'
    patch(p,anchor,anchor+f'    from .comercial_final_services import validar_parcelas\n    validar_parcelas({var})\n',f'validar_parcelas({var})')
    anchor=f'    {var}.situacao={situacao};'
    patch(p,anchor,f'    from .comercial_final_services import cancelar_parcelas\n    cancelar_parcelas({var})\n'+anchor,f'cancelar_parcelas({var})')

# Exibição de parcelas e do rateio em telas existentes, preservando os demais campos.
for tipo in ('compra','venda'):
    p=f'templates/compras_vendas/{tipo}_detalhe.html'
    anchor='<h3 class="h5">Histórico</h3>'
    bloco='{% include "compras_vendas/parcelas_final.html" with obj='+tipo+' tipo="'+tipo+'" %}\n'
    if tipo=='compra': bloco+='{% include "compras_vendas/rateio_final.html" %}\n'
    patch(p,anchor,bloco+anchor,'compras_vendas/parcelas_final.html')
patch('apps/compras_vendas/compras_views.py',"    return renderizar(request,'compra_detalhe',ctx,compra=c)","    from .comercial_final_services import rateio_aquisicao\n    return renderizar(request,'compra_detalhe',ctx,compra=c,rateio=rateio_aquisicao(c))",'rateio=rateio_aquisicao(c)')
patch('templates/compras_vendas/base.html','</nav>','<a class="btn btn-outline-success" href="{% url \'compras_vendas:dashboard_comercial\' %}">Dashboard</a><a class="btn btn-outline-success" href="{% url \'compras_vendas:relatorios_comerciais\' %}">Relatórios</a></nav>',"'compras_vendas:dashboard_comercial'")
patch('templates/compras_vendas/painel.html','Fundação cadastral. Compras e vendas serão habilitadas nos próximos pacotes.','Cadastros comerciais. <a href="{% url \'compras_vendas:dashboard_comercial\' %}">Acessar indicadores de compras e vendas.</a>',"'compras_vendas:dashboard_comercial'")

# Dashboard geral: usa exatamente o cliente e a propriedade que a view já validou.
p='apps/dashboard/views.py'
patch(p,'    contexto = {\n', '''    from apps.compras_vendas.comercial_relatorios import resumo as resumo_comercial
    contexto = {
        "resumo_comercial": resumo_comercial(dict(usuario=request.user, cliente_id=cliente_id, propriedade_id=propriedade_selecionada.pk if propriedade_selecionada else None)),
''','"resumo_comercial": resumo_comercial')
p='templates/dashboard/index.html'; s=read(p)
if 'dashboard/includes/resumo_comercial.html' not in s:
    anchor='{% include "dashboard/includes/resumo_pastagens.html" %}'
    anchor2="{% include 'dashboard/includes/resumo_pastagens.html' %}"
    if s.count(anchor)==1: changes[p]=s.replace(anchor,anchor+'\n{% include "dashboard/includes/resumo_comercial.html" %}')
    elif s.count(anchor2)==1: changes[p]=s.replace(anchor2,anchor2+'\n{% include "dashboard/includes/resumo_comercial.html" %}')
    else:
        # Insere no final do bloco content, antes do bloco extra_js.
        extra=s.find('{% block extra_js %}')
        end=s.rfind('{% endblock %}',0,extra) if extra!=-1 else -1
        if end==-1: raise SystemExit('Template principal incompatível: '+p)
        changes[p]=s[:end]+'{% include "dashboard/includes/resumo_comercial.html" %}\n'+s[end:]

# Validação antes de gravar. Backups fora do índice Git.
for p,s in changes.items():
    if p.endswith('.py'): compile(s,p,'exec')
if changes:
    backup=Path(git('rev-parse','--git-path','cv4_backups'))/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    for p in changes:
        dest=backup/p; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,dest)
    try:
        for p,s in changes.items(): Path(p).write_text(s,encoding='utf-8'); print('Atualizado:',p)
    except Exception:
        for p in changes: shutil.copy2(backup/p,p)
        raise
    print('Backup dos arquivos alterados:',backup)
else: print('Integração já aplicada.')
print('Pacote 4 integrado. Execute check, makemigrations, revisão do plano e migrate antes dos testes.')
