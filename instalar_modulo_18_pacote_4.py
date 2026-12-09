from pathlib import Path
import ast
import datetime
import shutil
import subprocess


def main():
    if subprocess.check_output(['git','branch','--show-current'],text=True).strip()!='desenvolvimento/modulo-18-relatorios': raise SystemExit('Branch incorreta.')
    if subprocess.check_output(['git','diff','--name-only','--diff-filter=U'],text=True).strip(): raise SystemExit('Conflitos pendentes.')
    for nome in ('catalogo_p4','services_p4','exportacoes','views_p4','urls_p4','test_pacote_4'):
        p=Path(f'apps/relatorios/{nome}.py'); ast.parse(p.read_text(encoding='utf-8'),filename=str(p))
    for nome in ('agrodefesa','exportacoes_p4'):
        if not Path(f'templates/relatorios/{nome}.html').is_file(): raise SystemExit('Extraia o pacote completo.')
    if '# REL18_P3_FIX_FUSO' not in Path('apps/relatorios/services_p3.py').read_text(encoding='utf-8'): raise SystemExit('Aplique a correção temporal do Pacote 3 antes de continuar.')
    changes={}
    def append(path,block):
        p=Path(path); old=p.read_text(encoding='utf-8')
        if block.strip() in old: return
        if '# REL18_P4' in old or '# REL18_P3' not in old: raise SystemExit('Âncora P3/P4 divergente: '+path)
        changes[p]=old.rstrip()+'\n\n'+block.strip()+'\n'
    append('apps/relatorios/permissions.py','''# REL18_P4
from .catalogo_p4 import PERMISSOES as PERMISSOES_P4
PERMISSOES.update(PERMISSOES_P4)''')
    append('apps/relatorios/views_p1.py','''# REL18_P4
from .catalogo_p4 import TITULOS as TITULOS_P4
TITULOS.update(TITULOS_P4)''')
    append('apps/relatorios/urls.py','''# REL18_P4
from .urls_p4 import urlpatterns as patterns_p4
urlpatterns += patterns_p4''')
    append('apps/usuarios/menu.py','''# REL18_P4
from apps.relatorios.catalogo_p4 import TITULOS as _titulos_rel18_p4, PERMISSOES as _perms_rel18_p4
for _rel18_p4 in MENU_PRINCIPAL:
    if _rel18_p4.get('id') == 'menuRelatorios':
        for _tipo18, _titulo18 in _titulos_rel18_p4.items():
            _rel18_p4['filhos'].append({'titulo':_titulo18,'url':'relatorios:'+_tipo18,'permissoes':_perms_rel18_p4[_tipo18],'icone':'bi-file-earmark-text'})
        break''')
    for name in ('relatorio','relatorio_p2','relatorio_p3'):
        p=Path(f'templates/relatorios/{name}.html'); old=p.read_text(encoding='utf-8'); anchor='{% if d %}'; new=anchor+"{% include 'relatorios/exportacoes_p4.html' %}"
        if new in old: continue
        if old.count(anchor)!=1: raise SystemExit('Âncora de template divergente: '+str(p))
        changes[p]=old.replace(anchor,new,1)
    p=Path('requirements/base.txt'); old=p.read_text(encoding='utf-8'); new=old
    for dep in ('openpyxl>=3.1,<4','reportlab>=4.2,<5'):
        if not any(l.strip().lower().startswith(dep.split('>=')[0]) for l in old.splitlines()): new=new.rstrip()+'\n'+dep+'\n'
    if new!=old: changes[p]=new
    for p,s in changes.items():
        if p.suffix=='.py': ast.parse(s,filename=str(p))
    backup=Path('.git/rel18_p4_backups')/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    for p in changes:
        b=backup/p; b.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,b)
    try:
        for p,s in changes.items(): p.write_text(s,encoding='utf-8')
    except Exception:
        for p in changes: shutil.copy2(backup/p,p)
        raise
    print(f'{len(changes)} arquivos atualizados. Backup: {backup}' if changes else '0 arquivos atualizados. Pacote já instalado.')
if __name__=='__main__': main()
