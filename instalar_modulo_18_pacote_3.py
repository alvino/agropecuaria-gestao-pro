from pathlib import Path
import ast
import datetime
import shutil
import subprocess


def main():
    if subprocess.check_output(['git','branch','--show-current'],text=True).strip()!='desenvolvimento/modulo-18-relatorios':
        raise SystemExit('Branch incorreta.')
    if subprocess.check_output(['git','diff','--name-only','--diff-filter=U'],text=True).strip():
        raise SystemExit('Conflitos pendentes.')
    for name in ('catalogo_p3','services_p3','views_p3','urls_p3','test_pacote_3'):
        p=Path(f'apps/relatorios/{name}.py')
        if not p.is_file(): raise SystemExit('Extraia o pacote completo.')
        ast.parse(p.read_text(encoding='utf-8'),filename=str(p))
    if not Path('templates/relatorios/relatorio_p3.html').is_file(): raise SystemExit('Template ausente.')
    if "{% url 'relatorios:'|add:tipo %}" not in Path('templates/relatorios/index.html').read_text(encoding='utf-8'): raise SystemExit('Central P2 não instalada.')
    if not Path('apps/financeiro/complemento_final.py').is_file(): raise SystemExit('Complemento financeiro ausente.')
    changes={}
    def acrescentar(path,bloco):
        p=Path(path); old=p.read_text(encoding='utf-8')
        if '# REL18_P3' in old:
            if bloco.strip() not in old: raise SystemExit('Bloco P3 divergente: '+path)
            return
        if '# REL18_P2' not in old: raise SystemExit('Âncora P2 ausente: '+path)
        changes[p]=old.rstrip()+'\n\n'+bloco.strip()+'\n'
    acrescentar('apps/relatorios/permissions.py', '''# REL18_P3
from .catalogo_p3 import PERMISSOES as PERMISSOES_P3
PERMISSOES.update(PERMISSOES_P3)''')
    acrescentar('apps/relatorios/views_p1.py', '''# REL18_P3
from .catalogo_p3 import TITULOS as TITULOS_P3
TITULOS.update(TITULOS_P3)''')
    acrescentar('apps/relatorios/urls.py', '''# REL18_P3
from .urls_p3 import urlpatterns as patterns_p3
urlpatterns += patterns_p3''')
    acrescentar('apps/usuarios/menu.py', '''# REL18_P3
from apps.relatorios.catalogo_p3 import TITULOS as _titulos_rel18_p3, PERMISSOES as _perms_rel18_p3
for _rel18_p3 in MENU_PRINCIPAL:
    if _rel18_p3.get('id') == 'menuRelatorios':
        for _tipo18, _titulo18 in _titulos_rel18_p3.items():
            _rel18_p3['filhos'].append({'titulo':_titulo18,'url':'relatorios:'+_tipo18,'permissoes':_perms_rel18_p3[_tipo18],'icone':'bi-file-earmark-text'})
        break''')
    for p,s in changes.items(): ast.parse(s,filename=str(p))
    backup=Path('.git/rel18_p3_backups')/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    for p in changes:
        b=backup/p; b.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,b)
    try:
        for p,s in changes.items(): p.write_text(s,encoding='utf-8')
    except Exception:
        for p in changes: shutil.copy2(backup/p,p)
        raise
    print(f'{len(changes)} arquivos atualizados. Backup: {backup}')
if __name__=='__main__': main()
