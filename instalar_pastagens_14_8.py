from pathlib import Path


def inserir(texto, ancora, adicao):
    if adicao in texto:
        return texto
    if texto.count(ancora) != 1:
        raise SystemExit('Âncora ausente ou ambígua: '+ancora)
    return texto.replace(ancora, ancora+adicao,1)


u=Path('apps/pastagens/urls.py'); v=Path('apps/pastagens/views.py'); p=Path('apps/pastagens/pastos_views.py')
urls=inserir(u.read_text(), 'from django.urls import path\n', 'from . import cadastro_views\n')
urls=inserir(urls,'urlpatterns = [\n','    path("cadastro/", cadastro_views.painel_cadastral, name="cadastro_areas"),\n    path("pastos/<int:pk>/subdivisoes/", cadastro_views.subdivisoes, name="pasto_subdivisoes"),\n    path("pastos/<int:pk>/piquetes/novo/", cadastro_views.novo_piquete, name="pasto_piquete_novo"),\n')
views=v.read_text()
views=inserir(views,'    links = []\n',"    if permitido(request,*requisitos(Piquete)):\n        links.append(('Cadastro de áreas',reverse('pastagens:cadastro_areas')))\n")
pastos=p.read_text(); ancora='acoes=(("Editar",'; novo='acoes=(("Subdivisões", "pastagens:pasto_subdivisoes", ("pastagens.view_piquete",), lambda obj: True),("Editar",'
if novo not in pastos:
    if pastos.count(ancora)!=1: raise SystemExit('Âncora do detalhe de pasto não encontrada.')
    pastos=pastos.replace(ancora,novo,1)
for arq,conteudo in [(u,urls),(v,views),(p,pastos)]: compile(conteudo,str(arq),'exec')
for arq,conteudo in [(u,urls),(v,views),(p,pastos)]: arq.write_text(conteudo)
print('Etapa 14.8 instalada. Confira git diff.')
