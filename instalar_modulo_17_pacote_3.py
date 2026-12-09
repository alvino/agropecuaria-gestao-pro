"""Execute na raiz, após extrair o pacote 3. Não executa migrações."""
from pathlib import Path
import ast
import datetime
import shutil
import subprocess


def git(*args):
    return subprocess.check_output(['git',*args],text=True).strip()


def main():
    if git('branch','--show-current')!='desenvolvimento/modulo-17-financeiro': raise SystemExit('Branch incorreta.')
    if git('diff','--name-only','--diff-filter=U'): raise SystemExit('Existem conflitos de merge.')
    for name in ['apps/financeiro/titulos_models.py','apps/financeiro/titulos_services.py','apps/financeiro/cadastros_services.py','apps/compras_vendas/parcelas_models.py','apps/compras_vendas/complemento_final_services.py','apps/financeiro/integracao_models.py','apps/financeiro/integracao_services.py']:
        if not Path(name).is_file(): raise SystemExit('Arquivo obrigatório ausente: '+name)
    changes={}
    def edit(name,marker,fn):
        p=Path(name); old=p.read_text(encoding='utf-8'); new=old if marker in old else fn(old)
        if marker not in new: raise ValueError('Marcador ausente: '+name)
        if p.suffix=='.py': compile(new,name,'exec')
        if new!=old: changes[p]=new
    def replace(s,a,b):
        if s.count(a)!=1: raise ValueError('Âncora incompatível: '+a)
        return s.replace(a,b,1)
    def insert_before(s,func,predicate,code):
        node=next((n for n in ast.parse(s).body if isinstance(n,ast.FunctionDef) and n.name==func),None)
        if node is None: raise ValueError('Função ausente: '+func)
        found=[n for n in node.body if predicate(n)]
        if len(found)!=1: raise ValueError('Âncora AST incompatível: '+func)
        a=found[0]; lines=s.splitlines(keepends=True); idx=a.lineno-1
        prefix=lines[idx][:a.col_offset]
        if prefix.strip(): raise ValueError('Âncora não está em linha própria: '+func)
        lines[idx:idx]=[prefix+line+'\n' for line in code.splitlines()]
        return ''.join(lines)
    edit('apps/financeiro/models.py','from .integracao_models import',lambda s:s+'\nfrom .integracao_models import IntegracaoComercial, VinculoTituloComercial, RateioCentroCusto\n')
    edit('apps/financeiro/urls.py','integracao_patterns',lambda s:s+'\nfrom .integracao_urls import urlpatterns as integracao_patterns\nurlpatterns += integracao_patterns\n')
    perms="\n# FINANCEIRO 17 PACOTE 3\nFIN17_P3 = frozenset({'financeiro.view_integracaocomercial','financeiro.view_vinculotitulocomercial','financeiro.view_rateiocentrocusto','financeiro.integrar_comercial','financeiro.ratear_titulo'})\nPERMISSOES_GERENTE |= FIN17_P3\nPERMISSOES_ADMINISTRADOR |= FIN17_P3\n\n"
    if 'FIN17_P2' not in Path('apps/usuarios/perfis.py').read_text(): raise SystemExit('Permissões do Pacote 2 ausentes.')
    edit('apps/usuarios/perfis.py','FIN17_P3 =',lambda s:replace(s,'PERMISSOES_POR_PAPEL = {',perms+'PERMISSOES_POR_PAPEL = {'))
    edit('apps/usuarios/menu.py','FIN17_P3_MENU',lambda s:s+"\n# FIN17_P3_MENU\nfor _grupo_fin3 in MENU_PRINCIPAL:\n    if _grupo_fin3.get('id') == 'menuFinanceiro':\n        _grupo_fin3['filhos'].append({'titulo':'Integração comercial','icone':'bi-link-45deg','url':'financeiro:integracoes','permissoes':('financeiro.view_titulofinanceiro','compras_vendas.view_pessoacomercial','compras_vendas.view_compra','compras_vendas.view_venda'),'rotas_ativas':('financeiro:integracoes_tipo','financeiro:integrar_documento')})\n        break\n")
    edit('templates/financeiro/painel.html','financeiro:integracoes',lambda s:replace(s,'{% endblock %}',"<div class=\"mt-3\"><a class=\"btn btn-outline-success\" href=\"{% url 'financeiro:integracoes' %}\">Integração comercial</a></div>{% endblock %}"))
    def detalhe(s):
        s=replace(s,'{% if t.liquidado == 0 %}','{% if t.liquidado == 0 and not t.origem_comercial %}')
        return replace(s,'<h2 class="h4 mt-4">Histórico de liquidações</h2>',"{% include 'financeiro/origem_rateio.html' %}<h2 class=\"h4 mt-4\">Histórico de liquidações</h2>")
    edit('templates/financeiro/titulo_detalhe.html','financeiro/origem_rateio.html',detalhe)
    def comercial(s,var):
        return insert_before(s,'cancelar',lambda n:isinstance(n,ast.ImportFrom) and n.module=='complemento_final_services' and any(x.name=='preparar_reversao' for x in n.names),f'from apps.financeiro.integracao_services import _cancelar_integracao\n_cancelar_integracao({var}, ctx, motivo)')
    for name,var in [('compras_services','c'),('vendas_services','v')]:
        edit('apps/compras_vendas/'+name+'.py','from apps.financeiro.integracao_services import _cancelar_integracao',lambda s,var=var:comercial(s,var))
    def cancelar(s):
        return insert_before(s,'cancelar',lambda n:isinstance(n,ast.If) and 't.cancelado' in ast.unparse(n.test) and 't.liquidado' in ast.unparse(n.test),'from .integracao_services import proteger_cancelamento_titulo\nproteger_cancelamento_titulo(t)')
    def liquidar(s):
        return insert_before(s,'liquidar',lambda n:isinstance(n,ast.If) and 't.cancelado' in ast.unparse(n.test) and 't.aberto' in ast.unparse(n.test),'from .integracao_services import proteger_liquidacao\nproteger_liquidacao(t)')
    # Compose both changes before writing the shared service file.
    p=Path('apps/financeiro/titulos_services.py'); old=p.read_text(encoding='utf-8'); new=old
    if 'from .integracao_services import proteger_cancelamento_titulo' not in new: new=cancelar(new)
    if 'from .integracao_services import proteger_liquidacao' not in new: new=liquidar(new)
    compile(new,str(p),'exec')
    if new!=old: changes[p]=new
    backup=Path('.git/fin17_p3_backups')/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    for p in changes:
        dest=backup/p; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,dest)
    for p,new in changes.items(): p.write_text(new,encoding='utf-8')
    print(f'Pacote 3: {len(changes)} arquivos alterados. Backup: {backup}')

if __name__=='__main__': main()
