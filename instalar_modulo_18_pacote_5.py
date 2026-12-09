from pathlib import Path
import ast, datetime, shutil, subprocess

BRANCH='desenvolvimento/modulo-18-relatorios'
def main():
    if subprocess.check_output(['git','branch','--show-current'],text=True).strip()!=BRANCH: raise SystemExit('Branch incorreta.')
    if subprocess.check_output(['git','diff','--name-only','--diff-filter=U'],text=True).strip(): raise SystemExit('Conflitos pendentes.')
    for name in ('services_p5','views_p5','urls_p5','auditoria_p5','test_pacote_5','management/commands/auditar_relatorios'):
        p=Path('apps/relatorios')/(name+'.py'); ast.parse(p.read_text(encoding='utf-8'),filename=str(p))
    if not Path('templates/relatorios/dashboard_p5.html').is_file(): raise SystemExit('Extraia o pacote completo.')
    if '# REL18_P3_FIX_FUSO' not in Path('apps/relatorios/services_p3.py').read_text(encoding='utf-8'): raise SystemExit('Correção temporal do P3 ausente.')
    for f in ('permissions.py','views_p1.py','urls.py'):
        if '# REL18_P4' not in (Path('apps/relatorios')/f).read_text(encoding='utf-8'): raise SystemExit('Pacote 4 incompleto: '+f)
    changes={}
    def append(path,block):
        p=Path(path); old=p.read_text(encoding='utf-8')
        if block.strip() in old: return
        if '# REL18_P5' in old or '# REL18_P4' not in old: raise SystemExit('Âncora divergente: '+path)
        changes[p]=old.rstrip()+'\n\n'+block.strip()+'\n'
    append('apps/relatorios/urls.py','''# REL18_P5
from .urls_p5 import urlpatterns as patterns_p5
urlpatterns += patterns_p5''')
    append('apps/usuarios/menu.py','''# REL18_P5
for _rel18_p5 in MENU_PRINCIPAL:
    if _rel18_p5.get('id') == 'menuRelatorios':
        _rel18_p5['filhos'].insert(1, {'titulo':'Dashboard gerencial','url':'relatorios:dashboard','permissao':'animais.view_animal','icone':'bi-speedometer2'})
        break''')
    p=Path('templates/relatorios/index.html'); old=p.read_text(encoding='utf-8'); anchor='<h1>Relatórios Gerenciais</h1>'; new=anchor+'''<div class="my-3"><a class="btn btn-success" href="{% url 'relatorios:dashboard' %}"><i class="bi bi-speedometer2"></i> Dashboard gerencial</a></div>'''
    if new not in old:
        if old.count(anchor)!=1: raise SystemExit('Âncora de central divergente.')
        changes[p]=old.replace(anchor,new,1)
    for p,s in changes.items():
        if p.suffix=='.py': ast.parse(s,filename=str(p))
    backup=Path('.git/rel18_p5_backups')/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    for p in changes:
        b=backup/p; b.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,b)
    try:
        for p,s in changes.items(): p.write_text(s,encoding='utf-8')
    except Exception:
        for p in changes: shutil.copy2(backup/p,p)
        raise
    print(f'{len(changes)} arquivos atualizados. Backup: {backup}' if changes else '0 arquivos atualizados. Pacote já instalado.')
if __name__=='__main__': main()
