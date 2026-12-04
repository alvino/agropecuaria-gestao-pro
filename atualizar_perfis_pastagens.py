"""Executar na raiz; preserva permissões anteriores."""
from pathlib import Path
p = Path('apps/usuarios/perfis.py')
s = p.read_text(encoding='utf-8')
marcador = '# PERMISSOES PASTAGENS 14.2'
bloco = '''# PERMISSOES PASTAGENS 14.2
MODELOS_PASTAGENS = ("forrageira", "pasto", "piquete", "ocupacaopastagem", "avaliacaopastagem", "manejopastagem")
PERMISSOES_PASTAGENS_CONSULTA = frozenset(f"pastagens.view_{m}" for m in MODELOS_PASTAGENS)
PERMISSOES_PASTAGENS_ESCRITA = frozenset(f"pastagens.add_{m}" for m in MODELOS_PASTAGENS) | frozenset(f"pastagens.change_{m}" for m in MODELOS_PASTAGENS[:4])
PERMISSOES_CONSULTA |= PERMISSOES_PASTAGENS_CONSULTA
PERMISSOES_OPERADOR |= PERMISSOES_PASTAGENS_CONSULTA | PERMISSOES_PASTAGENS_ESCRITA
PERMISSOES_GERENTE |= PERMISSOES_PASTAGENS_CONSULTA | PERMISSOES_PASTAGENS_ESCRITA
PERMISSOES_ADMINISTRADOR |= PERMISSOES_PASTAGENS_CONSULTA | PERMISSOES_PASTAGENS_ESCRITA


'''
if marcador in s:
    if bloco not in s:
        raise SystemExit('Bloco existente divergente; revise manualmente.')
    print('Permissões já instaladas.')
else:
    alvo = 'PERMISSOES_POR_PAPEL = {'
    if s.count(alvo) != 1:
        raise SystemExit('Estrutura inesperada; nenhuma alteração.')
    novo = s.replace(alvo, bloco + alvo)
    compile(novo, str(p), 'exec')
    p.write_text(novo, encoding='utf-8')
    print('Permissões de Pastagens instaladas.')
