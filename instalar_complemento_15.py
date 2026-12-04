from pathlib import Path
import ast

def main():
    changes={}
    p=Path('apps/estoque/urls.py'); s=p.read_text()
    if 'name="consumo_csv"' not in s: s+='\nfrom . import complemento_views\nurlpatterns += [path("estorno/<int:pk>/", complemento_views.estorno, name="estorno"), path("consumo/", complemento_views.consumo, name="consumo"), path("consumo/exportar/", complemento_views.consumo_csv, name="consumo_csv")]\n'
    ast.parse(s); changes[p]=s
    p=Path('templates/estoque/base.html'); s=p.read_text(); marker="{% url 'estoque:consumo' %}"
    if marker not in s:
        if '</nav>' not in s: raise SystemExit('Navegação não encontrada.')
        s=s.replace('</nav>', '{% if pode_consultar_consumo %}<a class="btn btn-outline-success" href="'+marker+'">Consumo de suplementos</a>{% endif %}</nav>',1)
    changes[p]=s
    p=Path('templates/estoque/historico.html'); s=p.read_text(); marker="{% url 'estoque:estorno' x.pk %}"
    if marker not in s:
        anchor='{{ x.get_tipo_display }}'
        if anchor not in s: raise SystemExit('Histórico incompatível.')
        s=s.replace(anchor,anchor+' {% if pode_movimentar and x.tipo != "estorno" %}<a class="btn btn-sm btn-outline-danger" href="'+marker+'">Estornar</a>{% endif %}',1)
    changes[p]=s
    p=Path('apps/estoque/views.py'); s=p.read_text(); anchor="    return render(request,'estoque/'+template+'.html',dados)"
    if 'pode_consultar_consumo' not in s:
        if anchor not in s: raise SystemExit('Função exibir incompatível.')
        s=s.replace(anchor,"    ctx=contexto(request)\n    dados['pode_consultar_consumo']=all(possui_permissao(request.user,p,cliente_id=ctx['cliente_id']) for p in ('lotes.view_lote','animais.view_animal'))\n"+anchor,1)
    ast.parse(s); changes[p]=s
    for p,s in changes.items(): p.write_text(s,encoding='utf-8'); print('Atualizado:',p)
if __name__=='__main__': main()
