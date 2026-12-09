"""Instalador incremental, sem alterações de banco ou de branch."""
from pathlib import Path
import subprocess, ast, shutil, datetime
ROOT=Path.cwd()
def git(*args): return subprocess.check_output(['git',*args],text=True).strip()
def main():
    if not Path('manage.py').is_file() or git('branch','--show-current')!='desenvolvimento/modulo-17-financeiro': raise SystemExit('Execute na raiz e branch desenvolvimento/modulo-17-financeiro.')
    if git('diff','--name-only','--diff-filter=U') or Path(git('rev-parse','--git-path','MERGE_HEAD')).exists(): raise SystemExit('Resolva o merge pendente.')
    for f in ['apps/financeiro/caixa_models.py','apps/financeiro/caixa_services.py','apps/financeiro/caixa_urls.py','apps/financeiro/integracao_models.py','apps/financeiro/management/commands/auditar_integracao_financeira.py']:
        if not Path(f).is_file(): raise SystemExit('Arquivo obrigatório ausente: '+f)
    changes={}
    def load(f): return changes.get(f,Path(f).read_text())
    def append(f,marker,block):
        s=load(f)
        if marker not in s: changes[f]=s.rstrip()+'\n\n'+block.strip()+'\n'
    def patch(f,marker,old,new):
        s=load(f)
        if marker in s: return
        if s.count(old)!=1: raise SystemExit('Âncora incompatível: '+f+' / '+old)
        changes[f]=s.replace(old,new,1)
    f='apps/financeiro/models.py'; s=load(f)
    # Exige importação em nível de módulo, não mera ocorrência em comentário.
    imports={a.name for n in ast.parse(s).body if isinstance(n,ast.ImportFrom) and n.module=='integracao_models' for a in n.names}
    if not {'IntegracaoComercial','VinculoTituloComercial','RateioCentroCusto'}<=imports: raise SystemExit('Corrija o registro dos três modelos do Pacote 3 e aplique suas migrações antes de instalar.')
    append(f,'from .caixa_models import TransferenciaFinanceira','from .caixa_models import TransferenciaFinanceira')
    append('apps/financeiro/urls.py','from .caixa_urls import','from .caixa_urls import urlpatterns as caixa_patterns\nurlpatterns += caixa_patterns')
    f='apps/financeiro/titulos_services.py'
    patch(f,'from .caixa_services import efeito_transferencias','    return saldo\n','    from .caixa_services import efeito_transferencias\n    return saldo+efeito_transferencias(conta)\n')
    patch(f,'from .caixa_services import proteger_conta','def proteger_cadastro(obj,anterior):\n','def proteger_cadastro(obj,anterior):\n    from .caixa_services import proteger_conta\n    proteger_conta(obj,anterior)\n')
    f='apps/usuarios/perfis.py'; patch(f,'FIN17_P4 =','PERMISSOES_POR_PAPEL = {',"# FINANCEIRO 17 PACOTE 4\nFIN17_P4 = frozenset({'financeiro.view_transferenciafinanceira','financeiro.add_transferenciafinanceira','financeiro.estornar_transferencia'})\nPERMISSOES_GERENTE |= FIN17_P4\nPERMISSOES_ADMINISTRADOR |= FIN17_P4\n\nPERMISSOES_POR_PAPEL = {")
    append('apps/usuarios/menu.py','# FIN17_P4_MENU',"""# FIN17_P4_MENU
for _grupo_fin4 in MENU_PRINCIPAL:
    if _grupo_fin4.get('id')=='menuFinanceiro':
        _grupo_fin4['filhos'] += [
            {'titulo':'Dashboard financeiro','icone':'bi-speedometer2','url':'financeiro:dashboard_financeiro','permissoes':('financeiro.view_titulofinanceiro','financeiro.view_liquidacaofinanceira','financeiro.view_transferenciafinanceira')},
            {'titulo':'Transferências','icone':'bi-arrow-left-right','url':'financeiro:transferencias','permissoes':('financeiro.view_transferenciafinanceira','financeiro.add_transferenciafinanceira')},
            {'titulo':'Relatórios financeiros','icone':'bi-file-earmark-bar-graph','url':'financeiro:relatorios_financeiros','permissoes':('financeiro.view_titulofinanceiro','financeiro.view_liquidacaofinanceira','financeiro.view_transferenciafinanceira'),'rotas_ativas':('financeiro:exportar_financeiro',)},
        ]
        break""")
    f='templates/financeiro/painel.html'; patch(f,"'financeiro:dashboard_financeiro'",'{% endblock %}',"<div class=\"d-flex gap-2 flex-wrap mt-3\"><a class=\"btn btn-success\" href=\"{% url 'financeiro:dashboard_financeiro' %}\">Dashboard financeiro</a><a class=\"btn btn-outline-success\" href=\"{% url 'financeiro:transferencias' %}\">Transferências</a><a class=\"btn btn-outline-success\" href=\"{% url 'financeiro:relatorios_financeiros' %}\">Relatórios</a></div>{% endblock %}")
    for f,s in changes.items():
        if f.endswith('.py'): compile(s,f,'exec')
    backup=Path(git('rev-parse','--git-dir'))/'fin17_p4_backups'/datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    for f in changes:
        b=backup/f; b.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(f,b)
    try:
        for f,s in changes.items(): Path(f).write_text(s)
    except Exception:
        for f in changes: shutil.copy2(backup/f,f)
        raise
    print(f'Pacote 4 instalado: {len(changes)} arquivos alterados. Backup: {backup}' if changes else 'Pacote 4 já integrado: 0 arquivos alterados.')
    print('Execute check, makemigrations financeiro, revise migrate --plan e aplique migrate antes das auditorias.')
if __name__=='__main__': main()
