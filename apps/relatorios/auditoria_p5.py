"""Auditoria estrutural e, opcionalmente, dos resultados de um contexto autorizado."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.urls import reverse, resolve, NoReverseMatch
from django.template.loader import get_template
from django.utils import timezone
from datetime import timedelta
from .permissions import PERMISSOES, propriedades
from .views_p1 import TITULOS
from .views_p4 import SERVICOS
from .exportacoes import blocos

ESPERADOS={'inventario','pesagens','lotes','iatf','sanidade','pastagens','estoque','comercial','financeiro','agrodefesa'}


def validar_blocos(tipo, bs):
    erros=[]
    for titulo, colunas, linhas in bs:
        if not colunas: erros.append(f'{tipo}: seção sem colunas')
        for row in linhas:
            if len(row)!=len(colunas):
                erros.append(f'{tipo}: largura de linha divergente em {titulo}'); break
    return erros


def auditar(ctx=None):
    from apps.usuarios.menu import MENU_PRINCIPAL
    erros=[]; consultados=[]; omitidos=[]
    for nome,conjunto in [('permissões',PERMISSOES),('títulos',TITULOS),('serviços',SERVICOS)]:
        if set(conjunto)!=ESPERADOS: erros.append(f'Catálogo divergente: {nome}')
    grupos=[m for m in MENU_PRINCIPAL if m.get('id')=='menuRelatorios']
    if len(grupos)!=1: erros.append('Grupo de menu ausente ou duplicado')
    else:
        filhos=grupos[0].get('filhos',[])
        for t in sorted(ESPERADOS|{'index','dashboard'}):
            rota='relatorios:'+t; items=[m for m in filhos if m.get('url')==rota and m.get('habilitado',True)]
            if len(items)!=1: erros.append(f'Menu ausente ou duplicado: {rota}'); continue
            item=items[0]; atual=set(item.get('permissoes',()))
            if item.get('permissao'): atual.add(item['permissao'])
            esperado=set(PERMISSOES.get(t,('animais.view_animal',)))
            if atual!=esperado: erros.append(f'Permissões divergentes no menu: {rota}')
    for t in sorted(ESPERADOS|{'index','dashboard'}):
        try:
            if resolve(reverse('relatorios:'+t)).view_name!='relatorios:'+t: erros.append(f'Rota divergente: {t}')
        except NoReverseMatch: erros.append(f'Rota ausente: {t}')
        if t in ESPERADOS:
            for fmt in ('pdf','xlsx','csv'):
                try:
                    if resolve(reverse('relatorios:exportar',args=[t,fmt])).view_name!='relatorios:exportar': erros.append(f'Exportação divergente: {t}/{fmt}')
                except NoReverseMatch: erros.append(f'Exportação ausente: {t}/{fmt}')
    for template in ('index','relatorio','relatorio_p2','relatorio_p3','agrodefesa','exportacoes_p4','dashboard_p5'):
        try: get_template('relatorios/'+template+'.html')
        except Exception as e: erros.append(f'Template {template}: {type(e).__name__}')
    for dep in ('reportlab','openpyxl'):
        try: __import__(dep)
        except ImportError: erros.append(f'Dependência ausente: {dep}')
    if ctx is not None:
        # Sem acesso global implícito: um usuário real, cliente e propriedade autorizados.
        propriedades(ctx,'inventario')
        h=timezone.localdate(); f=dict(inicio=h-timedelta(days=30),fim=h,situacao='ativo')
        for tipo in sorted(ESPERADOS):
            if tipo not in SERVICOS: continue
            try:
                props=propriedades(ctx,tipo)
                if tipo=='agrodefesa' and not props.filter(estado='GO').exists(): omitidos.append(tipo); continue
                _,serv=SERVICOS[tipo]; r=serv(ctx,f)
                erros.extend(validar_blocos(tipo,blocos(TITULOS[tipo],[],r)))
                consultados.append(tipo)
            except PermissionDenied: omitidos.append(tipo)
            except (ValidationError,KeyError,TypeError,ValueError) as e: erros.append(f'{tipo}: dados inválidos ({type(e).__name__})')
    return dict(erros=len(erros),achados=erros,modo='contexto' if ctx is not None else 'estrutural',consultados=consultados,omitidos=omitidos)
