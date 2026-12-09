from pathlib import Path
import subprocess, re, ast, shutil, datetime

def main():
    def git(*args): return subprocess.check_output(['git',*args],text=True).strip()
    if git('branch','--show-current')!='desenvolvimento/modulo-17-financeiro': raise SystemExit('Branch incorreta.')
    if git('diff','--name-only','--diff-filter=U') or Path('.git/MERGE_HEAD').exists(): raise SystemExit('Merge pendente.')
    for p in ['apps/compras_vendas/parcelas_models.py','apps/compras_vendas/complemento_final_services.py','apps/estoque/management/commands/auditar_estoque_homologacao.py']:
        if not Path(p).is_file(): raise SystemExit('Base incompleta: '+p)
    if 'baixa_vinculada' not in Path('apps/estoque/urls.py').read_text(): raise SystemExit('Rotas de estoque incompletas.')
    changes={}
    def read(p): return Path(p).read_text()
    def add(p,s): changes[p]=s
    p='apps/financeiro/models.py'; s=read(p); marker='from .cadastros_models import PlanoConta, ContaFinanceira, FormaPagamento, CentroCusto, EventoFinanceiro'
    if marker not in s:
        if any(isinstance(n,ast.ClassDef) for n in ast.parse(s).body): raise SystemExit('Modelos financeiros existentes: revisão necessária.')
        add(p,s+'\n'+marker+'\n')
    p='apps/usuarios/perfis.py'; s=read(p)
    if not all(x in s for x in ['CV2_GESTAO','CV3_GESTAO','CV4_LEITURA','PERMISSOES_EDICAO_ESTOQUE']): raise SystemExit('Permissões anteriores incompletas.')
    if 'FIN17_LEITURA' not in s:
        anchor='PERMISSOES_POR_PAPEL = {'
        if s.count(anchor)!=1: raise SystemExit('Âncora perfis ausente.')
        block='''# FINANCEIRO 17 PACOTE 1
FIN17_LEITURA = frozenset('financeiro.view_'+m for m in ('planoconta','contafinanceira','formapagamento','centrocusto','eventofinanceiro'))
FIN17_LOCAL = frozenset('financeiro.'+a+'_'+m for a in ('add','change') for m in ('contafinanceira','centrocusto'))
FIN17_GLOBAL = frozenset('financeiro.'+a+'_'+m for a in ('add','change') for m in ('planoconta','formapagamento'))
PERMISSOES_GERENTE |= FIN17_LEITURA | FIN17_LOCAL
PERMISSOES_ADMINISTRADOR |= FIN17_LEITURA | FIN17_LOCAL | FIN17_GLOBAL

'''
        add(p,s.replace(anchor,block+anchor))
    p='config/urls.py'; s=read(p)
    if 'apps.financeiro.urls' not in s: add(p,s+'\nurlpatterns += [path("financeiro/", include("apps.financeiro.urls"))]\n')
    p='apps/usuarios/menu.py'; s=read(p)
    if 'menuFinanceiro' not in s:
        pat=r'\{\s*[\"\']titulo[\"\']:\s*[\"\']Financeiro[\"\']\s*,[^{}]*?\}'
        matches=list(re.finditer(pat,s))
        if len(matches)!=1: raise SystemExit('Âncora menu financeiro ausente.')
        # O menu atual não suporta kwargs no reverse; atalhos específicos sem argumentos.
        replacement=repr({'titulo':'Financeiro','icone':'bi-wallet2','id':'menuFinanceiro','permissao':'financeiro.view_planoconta','filhos':[{'titulo':'Cadastros financeiros','icone':'bi-list-ul','url':'financeiro:painel','permissao':'financeiro.view_planoconta','namespace':'financeiro'}]})
        m=matches[0]; add(p,s[:m.start()]+replacement+s[m.end():])
    for p,s in changes.items(): compile(s,p,'exec')
    backup=Path('.git/fin17_backups')/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    for p,s in changes.items():
        dst=backup/p; dst.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,dst)
    try:
        for p,s in changes.items(): Path(p).write_text(s)
    except Exception:
        for p in changes: shutil.copy2(backup/p,p)
        raise
    print(f'Instalador concluído: {len(changes)} arquivos alterados. Backup: {backup}')
if __name__=='__main__': main()
