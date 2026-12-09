from pathlib import Path
import subprocess, ast, shutil, datetime

def git(*args): return subprocess.check_output(['git',*args],text=True).strip()
def main():
    assert git('branch','--show-current')=='desenvolvimento/modulo-17-financeiro','Branch incorreta.'
    assert not git('diff','--name-only','--diff-filter=U'),'Existem conflitos.'
    for name in ['apps/financeiro/titulos_models.py','apps/financeiro/cadastros_models.py','apps/compras_vendas/complemento_final_services.py','apps/compras_vendas/parcelas_models.py']:
        assert Path(name).is_file(),name
    changes={}
    def edit(name,marker,fn):
        p=Path(name); s=p.read_text(); n=s if marker in s else fn(s); assert marker in n,name
        if p.suffix=='.py': compile(n,name,'exec')
        if n!=s: changes[p]=n
    def replace(s,a,b):
        assert s.count(a)==1, f'Âncora incompatível: {a}'; return s.replace(a,b)
    edit('apps/financeiro/models.py','from .titulos_models import',lambda s:s+'\nfrom .titulos_models import TituloFinanceiro, LiquidacaoFinanceira\n')
    edit('apps/financeiro/urls.py','titulos_patterns',lambda s:s+'\nfrom .titulos_urls import urlpatterns as titulos_patterns\nurlpatterns += titulos_patterns\n')
    perms="\n# FINANCEIRO 17 PACOTE 2\nFIN17_P2 = frozenset({'financeiro.view_titulofinanceiro','financeiro.add_titulofinanceiro','financeiro.view_liquidacaofinanceira','financeiro.liquidar_titulo','financeiro.estornar_titulo','financeiro.cancelar_titulo'})\nPERMISSOES_GERENTE |= FIN17_P2\nPERMISSOES_ADMINISTRADOR |= FIN17_P2\n\n"
    edit('apps/usuarios/perfis.py','FIN17_P2 =',lambda s:replace(s,'PERMISSOES_POR_PAPEL = {',perms+'PERMISSOES_POR_PAPEL = {'))
    def menu(s):
        # Append to the existing group after declaration, independent of formatting.
        return s+"\n# FIN17_P2_MENU\nfor _grupo_fin in MENU_PRINCIPAL:\n    if _grupo_fin.get('id') == 'menuFinanceiro':\n        _grupo_fin['filhos'] += [\n            {'titulo':'Contas a pagar','icone':'bi-arrow-up-right','url':'financeiro:pagar','permissao':'financeiro.view_titulofinanceiro'},\n            {'titulo':'Contas a receber','icone':'bi-arrow-down-left','url':'financeiro:receber','permissao':'financeiro.view_titulofinanceiro'},\n            {'titulo':'Saldos financeiros','icone':'bi-wallet2','url':'financeiro:saldos','permissao':'financeiro.view_titulofinanceiro'},\n        ]\n        break\n"
    edit('apps/usuarios/menu.py','FIN17_P2_MENU',menu)
    def guard(s):
        # AST locates full_clean in both functions, works with semicolon and reformatted code.
        tree=ast.parse(s); lines=s.splitlines(keepends=True)
        for node in sorted([x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name in ('salvar','situacao')],key=lambda x:x.lineno,reverse=True):
            calls=[x for x in ast.walk(node) if isinstance(x,ast.Expr) and isinstance(x.value,ast.Call) and isinstance(x.value.func,ast.Attribute) and x.value.func.attr=='full_clean']
            assert len(calls)==1,node.name
            c=calls[0]; i=c.lineno-1; line=lines[i]; before=line[:c.col_offset]; after=line[c.col_offset:]; indent=' '*(len(line)-len(line.lstrip()))
            if before.strip():
                assert before.rstrip().endswith(';'); lines[i]=before.rstrip()[:-1]+'\n'+indent+'from .titulos_services import proteger_cadastro\n'+indent+'if obj.pk: proteger_cadastro(obj, anterior)\n'+indent+after
            else: lines[i]=indent+'from .titulos_services import proteger_cadastro\n'+indent+'if obj.pk: proteger_cadastro(obj, anterior)\n'+line
        return ''.join(lines)
    edit('apps/financeiro/cadastros_services.py','from .titulos_services import proteger_cadastro',guard)
    edit('templates/financeiro/painel.html','financeiro:pagar',lambda s:replace(s,'{% endblock %}', '''<div class="d-flex gap-2 flex-wrap mt-3"><a class="btn btn-success" href="{% url 'financeiro:pagar' %}">Contas a pagar</a><a class="btn btn-success" href="{% url 'financeiro:receber' %}">Contas a receber</a><a class="btn btn-outline-success" href="{% url 'financeiro:saldos' %}">Saldos financeiros</a></div>{% endblock %}''').replace('Fundação do Financeiro. Ainda não há movimentações ou saldo realizado.','Cadastros e operações financeiras.'))
    backup=Path('.git/fin17_p2_backups')/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    for p in changes:
        dest=backup/p; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,dest)
    for p,n in changes.items(): p.write_text(n)
    print(f'Pacote 2: {len(changes)} arquivos alterados. Backup: {backup}')
if __name__=='__main__': main()
