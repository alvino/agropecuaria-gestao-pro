"""Instalador estrutural; valida todas as mudanças antes de gravar."""
import ast
from pathlib import Path
from pprint import pformat

alterados={}
def ler(path): return alterados.get(path,Path(path).read_text(encoding='utf-8'))
def gravar(path,s):
    if path.endswith('.py'): ast.parse(s,filename=path)
    alterados[path]=s

def antes(path,ancora,novo):
    s=ler(path)
    if novo in s: return
    if s.count(ancora)!=1: raise SystemExit('Âncora ambígua ou ausente: '+path+' '+ancora)
    gravar(path,s.replace(ancora,novo+ancora,1))

def inserir_contexto(path,func,expressao):
    s=ler(path)
    if expressao in s: return
    f=next(n for n in ast.parse(s).body if isinstance(n,ast.FunctionDef) and n.name==func)
    # Adiciona chave ao dicionário passado ao render ou atribuído a contexto.
    if func=='detalhe_lote':
        r=next(n for n in ast.walk(f) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='render')
        d=r.args[2]
    else:
        d=next(n.value for n in f.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='contexto' for t in n.targets) and isinstance(n.value,ast.Dict))
    linhas=s.splitlines(keepends=True)
    if not isinstance(d,ast.Dict) or linhas[d.lineno-1].strip() not in ('{','contexto = {'): raise SystemExit('Dicionário de contexto inesperado: '+path)
    linhas.insert(d.lineno,' '*(d.col_offset+4)+expressao+',\n' if func=='detalhe_lote' else '        '+expressao+',\n')
    gravar(path,''.join(linhas))

# Importação no topo, depois de eventual docstring.
def importar(path,linha):
    s=ler(path)
    if linha in s:return
    nos=ast.parse(s).body
    pos=0
    for n in nos:
        if isinstance(n,ast.Expr) and isinstance(n.value,ast.Constant) and isinstance(n.value.value,str) or isinstance(n,ast.ImportFrom) and n.module=='__future__': pos=n.end_lineno
        else: break
    ls=s.splitlines(keepends=True);ls.insert(pos,linha+'\n');gravar(path,''.join(ls))

p='apps/dashboard/views.py'; importar(p,'from apps.pastagens.integracao_services import obter_resumo_dashboard_pastagens')
inserir_contexto(p,'dashboard','"resumo_pastagens": obter_resumo_dashboard_pastagens(usuario=request.user, cliente_id=cliente_id, propriedade_id=propriedade_selecionada.pk if propriedade_selecionada else None)')
p='apps/propriedades/gerenciamento_views.py'; importar(p,'from apps.pastagens.integracao_services import obter_resumo_dashboard_pastagens')
inserir_contexto(p,'detalhe_propriedade','"resumo_pastagens": obter_resumo_dashboard_pastagens(usuario=request.user, cliente_id=cliente.pk, propriedade_id=propriedade.pk) if not ativa or ativa.pk == propriedade.pk else None')
p='apps/animais/views.py'; importar(p,'from apps.pastagens.integracao_services import obter_localizacao_animal')
inserir_contexto(p,'detalhe_animal','"localizacao_pastagem": obter_localizacao_animal(usuario=request.user, cliente_id=cliente.pk, animal_id=animal.pk, propriedade_id=propriedade_id)')
p='apps/lotes/views.py'; importar(p,'from apps.pastagens.integracao_services import obter_localizacao_lote')
inserir_contexto(p,'detalhe_lote','"localizacao_pastagem": obter_localizacao_lote(usuario=request.user, cliente_id=contexto["cliente_id"], lote_id=lote.pk, propriedade_id=request.contexto_ativo.propriedade.pk if request.contexto_ativo.propriedade else None)')
for p,ancora,inc in [
('templates/dashboard/index.html','{% include "dashboard/includes/resumo_sanidade.html" with resumo_sanidade=indicadores.resumo_sanidade only %}','{% include "dashboard/includes/resumo_pastagens.html" with resumo_pastagens=resumo_pastagens only %}'),
('templates/propriedades/detalhe.html','{% include "dashboard/includes/resumo_sanidade.html" with resumo_sanidade=resumo_sanidade only %}','{% include "dashboard/includes/resumo_pastagens.html" with resumo_pastagens=resumo_pastagens only %}'),
('templates/animais/detalhe.html','{% include "animais/includes/historico_sanidade.html" %}','{% include "pastagens/localizacao.html" %}'),
('templates/lotes/detalhe.html','{% include "lotes/includes/indicadores_zootecnicos.html" %}','{% include "pastagens/localizacao.html" %}')]: antes(p,ancora,inc+'\n')
p='apps/pastagens/urls.py';s=ler(p)
if 'name="indicadores_csv"' not in s: gravar(p,s+'\nfrom . import integracao_views\nurlpatterns += [\n    path("indicadores/", integracao_views.indicadores, name="indicadores"),\n    path("indicadores/exportar/", integracao_views.exportar, name="indicadores_csv"),\n]\n')
p='apps/pastagens/views.py';antes(p,"    return {'links_pastagens':links}","    if permitido(request,*PERMISSOES_PAINEL):\n        links.append(('Indicadores e relatórios',reverse('pastagens:indicadores')))\n")
base=('pastagens.view_forrageira',); pasto=base+('pastagens.view_pasto',); piquete=pasto+('pastagens.view_piquete',); ocup=piquete+('pastagens.view_ocupacaopastagem','lotes.view_lote'); aval=piquete+('pastagens.view_avaliacaopastagem',); manejo=piquete+('pastagens.view_manejopastagem',); painel=tuple(dict.fromkeys(ocup+aval+manejo))
filhos=[]
for titulo,rota,icone,perms,extras in [
('Painel de pastagens','painel','bi-speedometer2',painel,()),('Forrageiras','forrageiras','bi-flower1',base,('forrageira_novo','forrageira_detalhe','forrageira_editar','forrageira_inativar','forrageira_reativar')),('Cadastro de áreas','cadastro_areas','bi-map',piquete,('pasto_subdivisoes','pasto_piquete_novo')),('Pastos','pastos','bi-geo-alt',pasto,('pasto_novo','pasto_detalhe','pasto_editar','pasto_inativar','pasto_reativar','pasto_situacao')),('Piquetes','piquetes','bi-grid',piquete,('piquete_novo','piquete_detalhe','piquete_editar','piquete_inativar','piquete_reativar','piquete_situacao')),('Painel operacional','operacional','bi-activity',ocup,()),('Ocupações e movimentações','ocupacoes','bi-arrow-left-right',ocup,('ocupacao_novo','ocupacao_detalhe','ocupacao_saida','ocupacao_transferir')),('Pastejo rotacionado e descanso','rotacao','bi-arrow-repeat',ocup,('pasto_historico_rotacao','piquete_historico_rotacao')),('Avaliações','avaliacoes','bi-clipboard-check',aval,('avaliacao_novo','avaliacao_detalhe')),('Manejo de pastagens','manejos','bi-tools',manejo,('manejo_novo','manejo_detalhe')),('Indicadores e relatórios','indicadores','bi-bar-chart',painel,('indicadores_csv',))]:
    filhos.append(dict(titulo=titulo,url='pastagens:'+rota,icone=icone,permissoes=perms,rotas_ativas=tuple('pastagens:'+r for r in extras)))
p='apps/usuarios/menu.py';s=ler(p);n=next(n.value for n in ast.parse(s).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='MENU_PRINCIPAL' for t in n.targets)); item=next((x for x in n.elts if ast.literal_eval(x).get('titulo') in ('Pastagens','Gestão de Pastagens')),None)
if item is None: raise SystemExit('Menu Pastagens não encontrado')
if ast.literal_eval(item).get('titulo')=='Pastagens':
    ls=s.splitlines(keepends=True); novo=dict(titulo='Gestão de Pastagens',id='menuPastagens',icone='bi-tree',filhos=filhos); ls[item.lineno-1:item.end_lineno]=['    '+pformat(novo).replace('\n','\n    ')+',\n'];gravar(p,''.join(ls))
p='apps/usuarios/tests.py';s=ler(p);ls=s.splitlines(keepends=True)
for f in sorted([n for n in ast.walk(ast.parse(s)) if isinstance(n,ast.FunctionDef) and n.name in ('test_modulo_nao_implementado_fica_oculto','test_modulos_desabilitados_nao_aparecem')],key=lambda n:n.lineno,reverse=True):
    ls[f.lineno-1:f.end_lineno]=[l for l in ls[f.lineno-1:f.end_lineno] if l.strip() not in ('"Pastagens",',"'Pastagens',")]
gravar(p,''.join(ls))
for p,s in alterados.items():
    if Path(p).read_text(encoding='utf-8')!=s: Path(p).write_text(s,encoding='utf-8');print('Atualizado:',p)
print('Etapa 14.11 instalada. Confira git diff.')
