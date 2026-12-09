from pathlib import Path
import ast, subprocess, re, datetime, shutil

def main():
    root=Path.cwd()
    if subprocess.check_output(['git','branch','--show-current'],text=True).strip()!='desenvolvimento/modulo-18-relatorios': raise SystemExit('Branch incorreta.')
    if subprocess.check_output(['git','diff','--name-only','--diff-filter=U'],text=True).strip(): raise SystemExit('Conflitos pendentes.')
    if not Path('apps/financeiro/complemento_final.py').is_file(): raise SystemExit('Financeiro incompleto.')
    for p in ('apps/relatorios/urls.py','apps/relatorios/views_p1.py','apps/relatorios/permissions.py'):
        if not Path(p).is_file(): raise SystemExit('Extraia o pacote antes de instalar.')
    changes={}
    p=Path('config/urls.py'); old=p.read_text(); changes[p]=old if 'apps.relatorios.urls' in old else old+'\nurlpatterns += [path("relatorios/", include("apps.relatorios.urls"))]\n'
    p=Path('apps/usuarios/menu.py'); old=p.read_text(); new=old
    if '# REL18_P1' not in old:
        new+='''\n# REL18_P1
for _rel in MENU_PRINCIPAL:
    if _rel.get('url')=='relatorios:index':
        _rel.clear()
        _rel.update({'titulo':'Relatórios Gerenciais','icone':'bi-file-earmark-bar-graph','id':'menuRelatorios','filhos':[
            {'titulo':'Central de relatórios','url':'relatorios:index','permissao':'animais.view_animal','icone':'bi-grid'},
            {'titulo':'Inventário do rebanho','url':'relatorios:inventario','permissao':'animais.view_animal','icone':'bi-database'},
            {'titulo':'Pesagens e desempenho','url':'relatorios:pesagens','permissoes':('animais.view_animal','pesagens.view_pesagem'),'icone':'bi-graph-up'},
            {'titulo':'Lotes e movimentações','url':'relatorios:lotes','permissoes':('animais.view_animal','lotes.view_lote'),'icone':'bi-list-ul'},
        ]})
        break
'''
        if not re.search(r'["\']url["\']\s*:\s*["\']relatorios:index',old): raise SystemExit('Âncora de menu ausente.')
    changes[p]=new
    p=Path('apps/usuarios/tests.py'); old=p.read_text(); new=old
    for name in ('test_modulo_nao_implementado_fica_oculto','test_modulos_desabilitados_nao_aparecem'):
        pat=rf'(?ms)(^    def {name}\(self\):.*?)(?=^    def |^class |\Z)'
        def patch(m):
            s=m.group(1)
            if 'self.assertIn("Relatórios Gerenciais", titulos)' in s: return s
            if 'self.assertNotIn("Relatórios", titulos)' not in s: raise SystemExit('Âncora de teste ausente: '+name)
            return s.replace('self.assertNotIn("Relatórios", titulos)','self.assertNotIn("Relatórios", titulos)\n        self.assertIn("Relatórios Gerenciais", titulos)')
        new,n=re.subn(pat,patch,new)
        if n!=1: raise SystemExit('Teste não localizado: '+name)
    changes[p]=new
    for p,s in changes.items(): ast.parse(s)
    backup=Path('.git/rel18_p1_backups')/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    count=0
    for p,s in changes.items():
        if p.read_text()==s: continue
        b=backup/p; b.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,b); p.write_text(s); count+=1
    print(f'{count} arquivos atualizados. Backup: {backup}')
if __name__=='__main__': main()
