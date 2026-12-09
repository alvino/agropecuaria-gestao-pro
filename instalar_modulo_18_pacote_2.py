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
    for name in ('catalogo_p2','services_p2','views_p2','urls_p2','test_pacote_2'):
        if not Path(f'apps/relatorios/{name}.py').is_file(): raise SystemExit('Extraia o pacote completo.')
    if not Path('templates/relatorios/relatorio_p2.html').is_file(): raise SystemExit('Template ausente.')
    changes={}
    def acrescentar(path,anchor,bloco):
        p=Path(path); old=p.read_text(encoding='utf-8')
        if '# REL18_P2' in old:
            if bloco.strip() not in old: raise SystemExit('Bloco P2 divergente: '+path)
            return
        if anchor not in old: raise SystemExit('Âncora P1 ausente: '+path)
        changes[p]=old.rstrip()+'\n\n'+bloco.strip()+'\n'
    acrescentar('apps/relatorios/permissions.py','PERMISSOES =', '''# REL18_P2
from .catalogo_p2 import PERMISSOES as PERMISSOES_P2
PERMISSOES.update(PERMISSOES_P2)''')
    acrescentar('apps/relatorios/views_p1.py','TITULOS=', '''# REL18_P2
from .catalogo_p2 import TITULOS as TITULOS_P2
TITULOS.update(TITULOS_P2)''')
    acrescentar('apps/relatorios/urls.py',"name='lotes'",'''# REL18_P2
from .urls_p2 import urlpatterns as patterns_p2
urlpatterns += patterns_p2''')
    acrescentar('apps/usuarios/menu.py','# REL18_P1', '''# REL18_P2
from apps.relatorios.catalogo_p2 import TITULOS as _titulos_rel18_p2, PERMISSOES as _perms_rel18_p2
for _rel18_p2 in MENU_PRINCIPAL:
    if _rel18_p2.get('id') == 'menuRelatorios':
        for _tipo18, _titulo18 in _titulos_rel18_p2.items():
            _rel18_p2['filhos'].append({'titulo':_titulo18,'url':'relatorios:'+_tipo18,'permissoes':_perms_rel18_p2[_tipo18],'icone':'bi-file-earmark-text'})
        break''')
    p=Path('templates/relatorios/index.html'); old=p.read_text(encoding='utf-8')
    antes="{% if tipo == 'inventario' %}{% url 'relatorios:inventario' %}{% elif tipo == 'pesagens' %}{% url 'relatorios:pesagens' %}{% else %}{% url 'relatorios:lotes' %}{% endif %}"
    depois="{% url 'relatorios:'|add:tipo %}"
    if depois not in old:
        if old.count(antes)!=1: raise SystemExit('Âncora do template da central ausente.')
        changes[p]=old.replace(antes,depois)
    for p,s in changes.items():
        if p.suffix=='.py': ast.parse(s,filename=str(p))
    backup=Path('.git/rel18_p2_backups')/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    for p,s in changes.items():
        b=backup/p; b.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,b); p.write_text(s,encoding='utf-8')
    print(f'{len(changes)} arquivos atualizados. Backup: {backup}')
if __name__=='__main__': main()
