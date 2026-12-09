TITULOS = {'iatf':'Reprodução / IATF','sanidade':'Sanidade Animal','pastagens':'Pastagens e lotação'}
PERMISSOES = {
    'iatf': ('animais.view_animal','reproducao.view_protocoloiatf','reproducao.view_animalprotocoloiatf','reproducao.view_inseminacaoiatf','reproducao.view_diagnosticogestacao'),
    'sanidade': ('animais.view_animal', *('sanidade.view_'+m for m in ('produtosanitario','ocorrenciasanitaria','tratamentosanitario','aplicacaosanitaria','procedimentosanitario','agendamentosanitario'))),
    'pastagens': ('animais.view_animal','lotes.view_lote', *('pastagens.view_'+m for m in ('pasto','piquete','ocupacaopastagem','avaliacaopastagem','manejopastagem'))),
}
