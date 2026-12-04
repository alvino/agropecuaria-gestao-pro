"""Execute na raiz do projeto; valida os patches antes de gravar."""
import ast
from pathlib import Path
from pprint import pformat

def main():
    changes={}
    def read(p): return Path(p).read_text(encoding='utf-8')
    p='apps/usuarios/perfis.py'; s=read(p)
    marker='# PERMISSOES ESTOQUE 15'
    if marker not in s:
        a=next(n for n in ast.parse(s).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='PERMISSOES_POR_PAPEL' for t in n.targets))
        lines=s.splitlines(True); lines.insert(a.lineno-1,marker+'\nfrom apps.estoque.permissions import LEITURA as ESTOQUE_LEITURA, ESCRITA as ESTOQUE_ESCRITA\nPERMISSOES_CONSULTA |= frozenset(ESTOQUE_LEITURA)\nPERMISSOES_OPERADOR |= frozenset(ESTOQUE_LEITURA + ESTOQUE_ESCRITA)\nPERMISSOES_GERENTE |= frozenset(ESTOQUE_LEITURA + ESTOQUE_ESCRITA)\nPERMISSOES_ADMINISTRADOR |= frozenset(ESTOQUE_LEITURA + ESTOQUE_ESCRITA)\n\n'); s=''.join(lines)
        # permissions imports usuarios.permissions, which imports perfis: avoid cycle
        s=s.replace('from apps.estoque.permissions import LEITURA as ESTOQUE_LEITURA, ESCRITA as ESTOQUE_ESCRITA','ESTOQUE_LEITURA = tuple("estoque.view_" + m for m in ("categoria", "unidade", "produto", "almoxarifado", "saldo", "movimento"))\nESTOQUE_ESCRITA = tuple("estoque.add_" + m for m in ("categoria", "unidade", "produto", "almoxarifado", "movimento"))')
    changes[p]=s
    p='config/urls.py'; s=read(p)
    if 'apps.estoque.urls' not in s: s+='\nurlpatterns += [path("estoque/", include("apps.estoque.urls"))]\n'
    changes[p]=s
    p='apps/usuarios/menu.py'; s=read(p); tree=ast.parse(s)
    a=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='MENU_PRINCIPAL' for t in n.targets))
    nodes=[n for n in a.value.elts if isinstance(n,ast.Dict) and any(isinstance(k,ast.Constant) and k.value=='url' and isinstance(v,ast.Constant) and v.value=='estoque:painel' for k,v in zip(n.keys,n.values))]
    if nodes:
        n=nodes[0]; lines=s.splitlines(True); perms=tuple('estoque.view_'+m for m in ('categoria','unidade','produto','almoxarifado','saldo','movimento')); menu=dict(titulo='Estoque e Insumos',icone='bi-box-seam',id='menuEstoque',permissoes=perms,filhos=[dict(titulo=t,icone='bi-list-ul',url='estoque:'+u,permissoes=perms) for t,u in [('Painel de estoque','painel'),('Consultar saldos','saldos'),('Histórico de movimentações','historico')]])
        lines[n.lineno-1:n.end_lineno]=['    '+pformat(menu).replace('\n','\n    ')+',\n']; s=''.join(lines)
    elif 'menuEstoque' not in s: raise SystemExit('Menu de estoque não encontrado.')
    changes[p]=s
    p='apps/usuarios/tests.py'; s=read(p); lines=s.splitlines(True)
    for n in ast.walk(ast.parse(s)):
        if isinstance(n,ast.FunctionDef) and n.name in ('test_modulo_nao_implementado_fica_oculto','test_modulos_desabilitados_nao_aparecem'):
            for i in range(n.lineno-1,n.end_lineno):
                if lines[i].strip() in ('"Estoque",',"'Estoque',"): lines[i]=''
    changes[p]=''.join(lines)
    for p,s in changes.items(): ast.parse(s,filename=p)
    for p,s in changes.items():
        if read(p)!=s: Path(p).write_text(s,encoding='utf-8'); print('Atualizado:',p)
    print('Instalação de integração concluída. Execute makemigrations estoque e migrate.')
if __name__=='__main__': main()
