"""Instalador estrutural, sem depender de espaçamento dos arquivos."""
import ast
from pathlib import Path

u, v = Path('apps/pastagens/urls.py'), Path('apps/pastagens/views.py')
a, b = u.read_text(), v.read_text()
if 'name="rotacao"' not in a:
    arv = ast.parse(a)
    if not any(isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id=='urlpatterns' for t in n.targets) for n in arv.body):
        raise SystemExit('urlpatterns não encontrado; nenhuma alteração realizada.')
    a += '\nfrom . import rotacao_views\nurlpatterns += [\n    path("rotacao/", rotacao_views.painel_rotacao, name="rotacao"),\n    path("pastos/<int:pk>/historico-rotacao/", rotacao_views.historico_rotacao, name="pasto_historico_rotacao"),\n    path("piquetes/<int:pk>/historico-rotacao/", rotacao_views.historico_rotacao, {"piquete": True}, name="piquete_historico_rotacao"),\n]\n'
if 'pastagens:rotacao' not in b:
    fun = [n for n in ast.parse(b).body if isinstance(n, ast.FunctionDef) and n.name=='interface']
    if len(fun)!=1: raise SystemExit('Função interface não encontrada.')
    ret = [n for n in fun[0].body if isinstance(n, ast.Return)]
    if len(ret)!=1: raise SystemExit('Retorno de interface inesperado.')
    linhas=b.splitlines(keepends=True); i=ret[0].lineno-1
    indent=' ' * ret[0].col_offset
    linhas.insert(i, indent+"if permitido(request,*requisitos(OcupacaoPastagem)):\n"+indent+"    links.append(('Pastejo rotacionado',reverse('pastagens:rotacao')))\n")
    b=''.join(linhas)
for p,t in ((u,a),(v,b)): compile(t,str(p),'exec')
for p,t in ((u,a),(v,b)): p.write_text(t)
print('Etapa 14.10 instalada. Confira git diff.')
